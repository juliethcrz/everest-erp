"""Recuperar la contraseña por correo (RF-007)."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.correo import BANDEJA_DE_PRUEBA
from everest_api.modulos.nucleo.modelos import TokenRecuperacion, TokenRefresco, Usuario
from tests.conftest import CrearUsuario

CORREO = "vendedora@everest.test"
NUEVA = "otra-clave-segura-456"


@pytest.fixture(autouse=True)
def bandeja_vacia() -> Iterator[None]:
    BANDEJA_DE_PRUEBA.clear()
    yield
    BANDEJA_DE_PRUEBA.clear()


def la_usuaria(sesion: Session) -> Usuario:
    return sesion.scalars(select(Usuario).where(Usuario.correo == CORREO)).one()


def pedir(cliente: TestClient, correo: str = CORREO):  # type: ignore[no-untyped-def]
    return cliente.post("/api/auth/recuperar", json={"correo": correo})


def token_del_correo() -> str:
    correo = BANDEJA_DE_PRUEBA[-1]
    enlace = next(p for p in correo.texto.split() if p.startswith("http"))
    return parse_qs(urlparse(enlace).query)["token"][0]


def restablecer(cliente: TestClient, token: str, nueva: str = NUEVA):  # type: ignore[no-untyped-def]
    return cliente.post("/api/auth/restablecer", json={"token": token, "nueva": nueva})


def test_la_respuesta_es_igual_exista_o_no_la_cuenta(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()

    existe = pedir(cliente)
    no_existe = pedir(cliente, "nadie@everest.test")

    assert existe.status_code == no_existe.status_code == 202
    assert existe.json() == no_existe.json()
    assert [c.para for c in BANDEJA_DE_PRUEBA] == [CORREO]


def test_el_enlace_cambia_la_contrasena_y_cierra_las_sesiones(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    crear_usuario()
    usuario = la_usuaria(sesion)
    version = usuario.version_token
    assert (
        cliente.post(
            "/api/auth/ingresar", json={"correo": CORREO, "contrasena": "clave-de-prueba-123"}
        ).status_code
        == 200
    )
    pedir(cliente)

    assert restablecer(cliente, token_del_correo()).status_code == 204

    sesion.expire_all()
    assert la_usuaria(sesion).version_token == version + 1
    abiertas = sesion.scalars(
        select(TokenRefresco).where(
            TokenRefresco.usuario_id == usuario.id, TokenRefresco.revocado_en.is_(None)
        )
    ).all()
    assert abiertas == []
    ingreso = cliente.post("/api/auth/ingresar", json={"correo": CORREO, "contrasena": NUEVA})
    assert ingreso.status_code == 200


def test_el_enlace_sirve_una_sola_vez(cliente: TestClient, crear_usuario: CrearUsuario) -> None:
    crear_usuario()
    pedir(cliente)
    token = token_del_correo()

    assert restablecer(cliente, token).status_code == 204
    segunda = restablecer(cliente, token, "una-tercera-clave-789")
    assert segunda.status_code == 400


def test_el_enlace_vencido_no_sirve(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    crear_usuario()
    pedir(cliente)
    for registro in sesion.scalars(select(TokenRecuperacion)):
        registro.expira_en = datetime.now(UTC) - timedelta(seconds=1)
    sesion.flush()

    assert restablecer(cliente, token_del_correo()).status_code == 400


def test_pedir_otro_enlace_anula_el_anterior(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    pedir(cliente)
    viejo = token_del_correo()
    pedir(cliente)
    nuevo = token_del_correo()

    assert restablecer(cliente, viejo).status_code == 400
    assert restablecer(cliente, nuevo).status_code == 204


def test_hay_un_limite_de_correos_por_hora(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()

    respuestas = [pedir(cliente) for _ in range(5)]

    assert all(r.status_code == 202 for r in respuestas)
    assert len(BANDEJA_DE_PRUEBA) == 3


def test_en_la_base_no_queda_el_token_sino_su_huella(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    crear_usuario()
    pedir(cliente)
    token = token_del_correo()

    guardado = sesion.scalars(select(TokenRecuperacion.hash_token)).one()
    assert token not in guardado
    assert len(guardado) == 64


def test_la_contrasena_nueva_cumple_las_reglas(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    pedir(cliente)
    token = token_del_correo()

    debil = restablecer(cliente, token, "123456")
    assert debil.status_code == 422
    # Una contraseña rechazada no gasta el enlace
    assert restablecer(cliente, token).status_code == 204


def test_restablecer_desbloquea_la_cuenta(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    crear_usuario()
    usuario = la_usuaria(sesion)
    usuario.intentos_fallidos = 5
    usuario.bloqueado_hasta = datetime.now(UTC) + timedelta(minutes=15)
    sesion.flush()
    pedir(cliente)

    restablecer(cliente, token_del_correo())

    sesion.expire_all()
    recargado = la_usuaria(sesion)
    assert recargado.bloqueado_hasta is None
    assert recargado.intentos_fallidos == 0


def test_un_usuario_inactivo_no_recibe_enlace(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    crear_usuario()
    la_usuaria(sesion).activo = False
    sesion.flush()

    assert pedir(cliente).status_code == 202
    assert BANDEJA_DE_PRUEBA == []
