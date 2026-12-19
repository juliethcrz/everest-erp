"""Revisión de seguridad: lo que protege a toda la API y no a un módulo en particular."""

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.requests import Request

from everest_api.core.config import obtener_configuracion
from everest_api.core.red import ip_del_cliente
from everest_api.main import crear_app
from everest_api.modulos.nucleo.modelos import Usuario
from everest_api.modulos.sistema.reinicio import _celda
from tests.conftest import CrearUsuario, Encabezados

CLAVE = "clave-de-prueba-123"


def ingresar(cliente: TestClient, correo: str, contrasena: str = CLAVE) -> Any:
    return cliente.post("/api/auth/ingresar", json={"correo": correo, "contrasena": contrasena})


# --- Encabezados y documentación ---------------------------------------------------


def test_la_api_responde_con_encabezados_de_seguridad(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    respuesta = cliente.get("/api/configuracion", headers=encabezados("ventas.crear"))

    h = respuesta.headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "no-referrer"
    assert "max-age=63072000" in h["strict-transport-security"]
    assert h["cache-control"] == "no-store"
    assert "default-src 'none'" in h["content-security-policy"]


def test_en_produccion_no_se_publica_el_mapa_de_la_api() -> None:
    config = obtener_configuracion()
    produccion = TestClient(crear_app(config.model_copy(update={"entorno": "produccion"})))
    desarrollo = TestClient(crear_app(config))

    for ruta in ("/docs", "/redoc", "/openapi.json"):
        assert produccion.get(ruta).status_code == 404
    assert desarrollo.get("/openapi.json").status_code == 200


def test_una_peticion_enorme_se_rechaza_sin_leerla_completa(cliente: TestClient) -> None:
    enorme = b"x" * (obtener_configuracion().max_bytes_peticion + 1)

    respuesta = cliente.post(
        "/api/auth/ingresar", content=enorme, headers={"Content-Type": "application/json"}
    )

    assert respuesta.status_code == 413


# --- Contraseña temporal -------------------------------------------------------------


@pytest.mark.parametrize(
    "ruta", ["/api/configuracion", "/api/adjuntos/logo", "/api/sistema/modulos"]
)
def test_con_contrasena_temporal_solo_se_puede_cambiarla(
    cliente: TestClient, crear_usuario: CrearUsuario, sesion: Session, ruta: str
) -> None:
    crear_usuario(correo="nueva@everest.test", permisos=("configuracion.gestionar",))
    usuario = sesion.scalars(select(Usuario).where(Usuario.correo == "nueva@everest.test")).one()
    usuario.debe_cambiar_contrasena = True
    sesion.flush()
    token = ingresar(cliente, "nueva@everest.test").json()["token_acceso"]
    cabecera = {"Authorization": f"Bearer {token}"}

    assert cliente.get(ruta, headers=cabecera).status_code == 403
    assert cliente.get("/api/auth/yo", headers=cabecera).status_code == 200


# --- Límite por dirección ------------------------------------------------------------


@pytest.fixture
def limites_bajos(monkeypatch: pytest.MonkeyPatch) -> None:
    config = obtener_configuracion()
    monkeypatch.setattr(config, "max_fallos_por_ip", 3)
    monkeypatch.setattr(config, "max_recuperaciones_por_ip", 2)


def test_muchos_fallos_desde_una_ip_frenan_aunque_sean_cuentas_distintas(
    cliente: TestClient, crear_usuario: CrearUsuario, limites_bajos: None
) -> None:
    crear_usuario(correo="real@everest.test")
    # Ninguna cuenta llega a su propio bloqueo de 5: el límite es por dirección
    for numero in range(3):
        assert ingresar(cliente, f"falsa{numero}@everest.test").status_code == 401

    bloqueado = ingresar(cliente, "real@everest.test")

    assert bloqueado.status_code == 429
    assert bloqueado.headers["retry-after"] == "900"


def test_tambien_se_limitan_las_recuperaciones_por_ip(
    cliente: TestClient, limites_bajos: None
) -> None:
    for numero in range(2):
        pedido = cliente.post("/api/auth/recuperar", json={"correo": f"n{numero}@everest.test"})
        assert pedido.status_code == 202

    respuesta = cliente.post("/api/auth/recuperar", json={"correo": "otra@everest.test"})

    assert respuesta.status_code == 429


def _peticion(xff: str | None) -> Request:
    cabeceras = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "headers": cabeceras, "client": ("10.0.0.1", 1234)})


def test_la_ip_real_sale_del_proxy_de_confianza_no_del_cliente(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = obtener_configuracion()

    monkeypatch.setattr(config, "saltos_proxy", 0)
    assert ip_del_cliente(_peticion("1.1.1.1")) == "10.0.0.1"

    monkeypatch.setattr(config, "saltos_proxy", 1)
    # El cliente escribió 6.6.6.6; Google agregó la dirección real al final
    assert ip_del_cliente(_peticion("6.6.6.6, 190.25.1.10")) == "190.25.1.10"
    assert ip_del_cliente(_peticion(None)) == "10.0.0.1"


# --- Secretos y respaldos ------------------------------------------------------------


def test_la_clave_jwt_no_aparece_si_se_imprime_la_configuracion() -> None:
    config = obtener_configuracion()

    assert config.jwt_secreto.get_secret_value() not in repr(config)
    assert config.jwt_secreto.get_secret_value() not in str(config.model_dump())


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ('=HYPERLINK("http://x","clic")', '\'=HYPERLINK("http://x","clic")'),
        ("+57 300", "'+57 300"),
        ("@SUM(A1)", "'@SUM(A1)"),
        ("Ana Rodríguez", "Ana Rodríguez"),
        (Decimal("-5000.00"), "-5000.00"),
        (None, ""),
    ],
)
def test_el_respaldo_no_deja_formulas_ejecutables(valor: object, esperado: str) -> None:
    assert _celda(valor) == esperado
