import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.auth.dependencias import requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from tests.conftest import CrearUsuario

CORREO = "vendedora@everest.test"
CLAVE = "clave-de-prueba-123"


def ingresar(cliente: TestClient, correo: str = CORREO, contrasena: str = CLAVE):  # type: ignore[no-untyped-def]
    return cliente.post("/api/auth/ingresar", json={"correo": correo, "contrasena": contrasena})


def test_ingreso_correcto_entrega_token_y_cookie_protegida(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()

    respuesta = ingresar(cliente)

    assert respuesta.status_code == 200
    assert respuesta.json()["usuario"]["permisos"] == ["ventas.crear"]
    cookie = respuesta.headers["set-cookie"]
    assert "everest_refresco=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie


def test_el_token_de_acceso_identifica_al_usuario(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    token = ingresar(cliente).json()["token_acceso"]

    respuesta = cliente.get("/api/auth/yo", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 200
    assert respuesta.json()["correo"] == CORREO


@pytest.mark.parametrize(
    ("correo", "contrasena"), [(CORREO, "clave-equivocada"), ("nadie@everest.test", CLAVE)]
)
def test_credenciales_invalidas_dan_el_mismo_mensaje(
    cliente: TestClient, crear_usuario: CrearUsuario, correo: str, contrasena: str
) -> None:
    crear_usuario()

    respuesta = ingresar(cliente, correo, contrasena)

    # El mismo mensaje en ambos casos: no se revela qué correos existen
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"] == "Correo o contraseña incorrectos"


def test_se_bloquea_tras_cinco_intentos_fallidos(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    for _ in range(5):
        ingresar(cliente, contrasena="clave-equivocada")

    respuesta = ingresar(cliente)

    assert respuesta.status_code == 429


@pytest.mark.parametrize("cabecera", [{}, {"Authorization": "Bearer token-falso"}])
def test_sin_token_valido_no_hay_acceso(cliente: TestClient, cabecera: dict[str, str]) -> None:
    assert cliente.get("/api/auth/yo", headers=cabecera).status_code == 401


def test_renovar_rota_el_token_de_refresco(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    ingresar(cliente)
    primero = cliente.cookies.get("everest_refresco")

    respuesta = cliente.post("/api/auth/renovar")

    assert respuesta.status_code == 200
    assert cliente.cookies.get("everest_refresco") != primero


def test_reutilizar_un_token_rotado_cierra_todas_las_sesiones(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    ingresar(cliente)
    robado = cliente.cookies.get("everest_refresco")
    cliente.post("/api/auth/renovar")
    vigente = cliente.cookies.get("everest_refresco")

    cliente.cookies.clear()
    reuso = cliente.post("/api/auth/renovar", headers={"Cookie": f"everest_refresco={robado}"})
    despues = cliente.post("/api/auth/renovar", headers={"Cookie": f"everest_refresco={vigente}"})

    assert reuso.status_code == 401
    assert despues.status_code == 401


def test_cambiar_la_version_invalida_el_token_de_acceso(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    usuario = crear_usuario()
    token = ingresar(cliente).json()["token_acceso"]

    usuario.version_token += 1  # type: ignore[attr-defined]
    sesion.flush()

    respuesta = cliente.get("/api/auth/yo", headers={"Authorization": f"Bearer {token}"})
    assert respuesta.status_code == 401


def test_salir_revoca_el_token_de_refresco(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    ingresar(cliente)
    token = cliente.cookies.get("everest_refresco")

    cliente.post("/api/auth/salir")
    respuesta = cliente.post("/api/auth/renovar", headers={"Cookie": f"everest_refresco={token}"})

    assert respuesta.status_code == 401


def _usuario(permisos: list[str]) -> UsuarioActual:
    return UsuarioActual(
        id="00000000-0000-0000-0000-000000000001",  # type: ignore[arg-type]
        nombre="Prueba",
        correo="p@everest.test",
        sede_id=None,
        roles=[],
        permisos=permisos,
    )


def test_requiere_permiso_deja_pasar_a_quien_lo_tiene() -> None:
    verificar = requiere_permiso("ventas.anular")
    assert verificar(_usuario(["ventas.anular"])).correo == "p@everest.test"


def test_requiere_permiso_rechaza_con_403_a_quien_no_lo_tiene() -> None:
    verificar = requiere_permiso("ventas.anular")
    with pytest.raises(HTTPException) as error:
        verificar(_usuario(["ventas.crear"]))
    assert error.value.status_code == 403


def test_recordarme_decide_si_la_sesion_sobrevive_al_navegador(
    cliente: TestClient, crear_usuario: CrearUsuario
) -> None:
    crear_usuario()
    datos = {"correo": CORREO, "contrasena": CLAVE}

    sin_recordar = cliente.post("/api/auth/ingresar", json=datos).headers["set-cookie"]
    recordando = cliente.post("/api/auth/ingresar", json=datos | {"recordarme": True}).headers[
        "set-cookie"
    ]

    assert "Max-Age" not in sin_recordar
    assert "Max-Age=604800" in recordando
    # Al renovar, la sesión recordada sigue siendo recordada
    renovada = cliente.post("/api/auth/renovar").headers["set-cookie"]
    assert "Max-Age=604800" in renovada
