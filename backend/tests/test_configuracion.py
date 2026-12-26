import uuid

from fastapi.testclient import TestClient

from tests.conftest import Encabezados
from tests.test_ventas import VENDEDOR, Local, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)


def test_todos_leen_la_configuracion(cliente: TestClient, encabezados: Encabezados) -> None:
    empresa = cliente.get("/api/configuracion", headers=encabezados()).json()

    assert empresa["meta_ventas_mensual"] == "7000000.00"
    assert empresa["descuento_maximo_pct"] == "20.00"


def test_solo_el_administrador_la_cambia(cliente: TestClient, encabezados: Encabezados) -> None:
    cambio = {"meta_ventas_mensual": "8500000"}

    vendedora = cliente.patch("/api/configuracion", json=cambio, headers=encabezados())
    admin = cliente.patch(
        "/api/configuracion", json=cambio, headers=encabezados("configuracion.gestionar")
    )

    assert vendedora.status_code == 403
    assert admin.json()["meta_ventas_mensual"] == "8500000.00"


def test_el_tope_de_descuento_sale_de_la_configuracion(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cliente.patch(
        "/api/configuracion",
        json={"descuento_maximo_pct": "10"},
        headers=encabezados("configuracion.gestionar"),
    )

    respuesta = cliente.post(
        "/api/ventas",
        json=_venta(local, (local.edredon, 1, 15)),
        headers=encabezados(*VENDEDOR) | {"Idempotency-Key": str(uuid.uuid4())},
    )

    assert respuesta.status_code == 422
    assert "máximo permitido (10.00 %)" in respuesta.json()["detail"]


def test_correo_del_contador(cliente: TestClient, encabezados: Encabezados) -> None:
    cabecera = encabezados("configuracion.gestionar")

    invalido = cliente.patch(
        "/api/configuracion", json={"correo_contador": "contadora"}, headers=cabecera
    )
    valido = cliente.patch(
        "/api/configuracion", json={"correo_contador": "contadora@estudio.co"}, headers=cabecera
    )

    assert invalido.status_code == 422
    assert valido.json()["correo_contador"] == "contadora@estudio.co"
