"""La API sirve el frontend compilado desde el mismo dominio (ADR 004)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from everest_api.core.config import obtener_configuracion
from everest_api.main import crear_app


@pytest.fixture
def pantallas(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Everest</title>")
    (tmp_path / "assets" / "app-1a2b3c.js").write_text("console.log('hola')")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    config = obtener_configuracion().model_copy(update={"carpeta_frontend": str(tmp_path)})
    return TestClient(crear_app(config))


def test_cualquier_ruta_del_navegador_recibe_la_aplicacion(pantallas: TestClient) -> None:
    for ruta in ("/", "/ventas", "/clientes/123", "/restablecer?token=abc"):
        respuesta = pantallas.get(ruta)
        assert respuesta.status_code == 200
        assert "<title>Everest</title>" in respuesta.text
        assert respuesta.headers["cache-control"] == "no-cache"
        assert "default-src 'self'" in respuesta.headers["content-security-policy"]


def test_los_archivos_compilados_se_guardan_en_cache(pantallas: TestClient) -> None:
    respuesta = pantallas.get("/assets/app-1a2b3c.js")

    assert respuesta.status_code == 200
    assert "immutable" in respuesta.headers["cache-control"]
    assert pantallas.get("/favicon.svg").status_code == 200


def test_una_ruta_de_api_que_no_existe_no_devuelve_la_aplicacion(pantallas: TestClient) -> None:
    respuesta = pantallas.get("/api/no-existe")

    assert respuesta.status_code == 404
    assert respuesta.headers["content-type"].startswith("application/json")


def test_no_se_puede_leer_fuera_de_la_carpeta(pantallas: TestClient) -> None:
    for ruta in ("/../../etc/passwd", "/%2e%2e/%2e%2e/etc/passwd"):
        assert "root:" not in pantallas.get(ruta).text


def test_sin_frontend_compilado_solo_responde_la_api() -> None:
    cliente = TestClient(crear_app(obtener_configuracion()))

    assert cliente.get("/ventas").status_code == 404
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_cada_operacion_tiene_un_nombre_unico_y_legible() -> None:
    contrato = crear_app(obtener_configuracion()).openapi()
    nombres = [op["operationId"] for ruta in contrato["paths"].values() for op in ruta.values()]

    assert len(nombres) == len(set(nombres))
    assert "auth_ingresar" in nombres
    assert all("_api_" not in nombre for nombre in nombres)
