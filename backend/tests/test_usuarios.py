import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.nucleo.modelos import Permiso, RegistroAuditoria, Rol
from tests.conftest import Encabezados

ADMIN = "usuarios.gestionar"
CLAVE = "clave-larga-de-prueba"


@pytest.fixture
def rol_vendedor(sesion: Session) -> Rol:
    rol = Rol(nombre="Vendedor", permisos=[Permiso(codigo="ventas.crear", descripcion="Vender")])
    sesion.add(rol)
    sesion.flush()
    return rol


@pytest.fixture
def admin(encabezados: Encabezados) -> dict[str, str]:
    return encabezados(ADMIN)


def _nuevo(cliente: TestClient, admin: dict[str, str], rol: Rol, **extra: Any) -> Any:
    datos = {
        "correo": "  Ana@Everest.test ",
        "nombre": "Ana Pérez",
        "contrasena": CLAVE,
        "roles": [str(rol.id)],
    } | extra
    return cliente.post("/api/usuarios", json=datos, headers=admin)


def _ingresar(cliente: TestClient, correo: str, clave: str) -> Any:
    return cliente.post("/api/auth/ingresar", json={"correo": correo, "contrasena": clave})


def _token(cliente: TestClient, correo: str = "ana@everest.test") -> dict[str, str]:
    token = _ingresar(cliente, correo, CLAVE).json()["token_acceso"]
    return {"Authorization": f"Bearer {token}"}


def test_crear_usuario_normaliza_el_correo_y_permite_ingresar(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol
) -> None:
    respuesta = _nuevo(cliente, admin, rol_vendedor)

    assert respuesta.status_code == 201
    assert respuesta.json()["correo"] == "ana@everest.test"
    assert respuesta.json()["roles"] == ["Vendedor"]
    assert _ingresar(cliente, "ana@everest.test", CLAVE).status_code == 200


def test_no_permite_correos_repetidos(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol
) -> None:
    _nuevo(cliente, admin, rol_vendedor)

    assert _nuevo(cliente, admin, rol_vendedor, correo="ana@everest.test").status_code == 409


def test_exige_contrasena_de_al_menos_12_caracteres(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol
) -> None:
    assert _nuevo(cliente, admin, rol_vendedor, contrasena="corta123").status_code == 422


def test_sin_permiso_no_se_gestionan_usuarios(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    respuesta = cliente.get("/api/usuarios", headers=encabezados("catalogo.ver"))

    assert respuesta.status_code == 403


def test_desactivar_expulsa_al_usuario_al_instante(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol
) -> None:
    usuario_id = _nuevo(cliente, admin, rol_vendedor).json()["id"]
    sesion_de_ana = _token(cliente)

    cliente.post(f"/api/usuarios/{usuario_id}/desactivar", headers=admin)

    assert cliente.get("/api/auth/yo", headers=sesion_de_ana).status_code == 401
    assert _ingresar(cliente, "ana@everest.test", CLAVE).status_code == 401


def test_cambiar_roles_invalida_la_sesion_abierta(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol, sesion: Session
) -> None:
    otro_rol = Rol(nombre="Bodega")
    sesion.add(otro_rol)
    sesion.flush()
    usuario_id = _nuevo(cliente, admin, rol_vendedor).json()["id"]
    sesion_de_ana = _token(cliente)

    respuesta = cliente.patch(
        f"/api/usuarios/{usuario_id}", json={"roles": [str(otro_rol.id)]}, headers=admin
    )

    assert respuesta.json()["roles"] == ["Bodega"]
    assert cliente.get("/api/auth/yo", headers=sesion_de_ana).status_code == 401


def test_nadie_puede_desactivarse_a_si_mismo(cliente: TestClient, admin: dict[str, str]) -> None:
    mi_id = cliente.get("/api/auth/yo", headers=admin).json()["id"]

    respuesta = cliente.post(f"/api/usuarios/{mi_id}/desactivar", headers=admin)

    assert respuesta.status_code == 422


def test_restablecer_contrasena_no_deja_rastro_del_hash(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol, sesion: Session
) -> None:
    usuario_id = _nuevo(cliente, admin, rol_vendedor).json()["id"]
    nueva = "otra-clave-bien-larga"

    respuesta = cliente.put(
        f"/api/usuarios/{usuario_id}/contrasena", json={"contrasena": nueva}, headers=admin
    )

    assert respuesta.status_code == 204
    assert _ingresar(cliente, "ana@everest.test", CLAVE).status_code == 401
    assert _ingresar(cliente, "ana@everest.test", nueva).status_code == 200
    registros = sesion.scalars(
        select(RegistroAuditoria).where(RegistroAuditoria.entidad_id == usuario_id)
    ).all()
    assert "argon2" not in json.dumps([[r.antes, r.despues] for r in registros])


def test_listar_roles_muestra_sus_permisos(
    cliente: TestClient, admin: dict[str, str], rol_vendedor: Rol
) -> None:
    roles = cliente.get("/api/usuarios/roles", headers=admin).json()

    vendedor = next(r for r in roles if r["nombre"] == "Vendedor")
    assert vendedor["permisos"] == ["ventas.crear"]
