import uuid
from decimal import Decimal
from typing import Any
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.core.seguridad import crear_token_acceso
from everest_api.modulos.documentos.pdf import pesos
from everest_api.modulos.nucleo.modelos import Secuencia
from everest_api.modulos.terceros.modelos import Tercero
from tests.conftest import Encabezados
from tests.test_ventas import Local, _vender, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)

CAJERA = ("ventas.crear", "ventas.ver", "cartera.ver", "cartera.abonar")


@pytest.fixture
def rosa(sesion: Session, local: Local) -> Tercero:
    sesion.add(Secuencia(codigo="RECIBO", prefijo="RC"))
    cliente = Tercero(
        nombre="ROSA Pinzón",
        es_cliente=True,
        celular="3112223344",
        municipio_codigo="15001",
        cupo_credito=Decimal(1000000),
        autoriza_tratamiento_datos=True,
    )
    sesion.add(cliente)
    sesion.flush()
    return cliente


def _venta_de(cliente: TestClient, cabecera: dict[str, str], local: Local, **extra: Any) -> Any:
    return _vender(cliente, cabecera, _venta(local, (local.edredon, 1, 0), **extra)).json()


def test_pesos_colombianos() -> None:
    assert pesos(Decimal("1234567")) == "$1.234.567"
    assert pesos(Decimal("12773.11")) == "$12.773,11"
    assert pesos(Decimal("0")) == "$0"


def test_comprobante_de_venta_en_pdf(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _venta_de(cliente, cabecera, local)

    respuesta = cliente.get(f"/api/ventas/{venta['id']}/comprobante.pdf", headers=cabecera)

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.content.startswith(b"%PDF")
    assert 'filename="VTA-000001.pdf"' in respuesta.headers["content-disposition"]
    assert respuesta.headers["cache-control"] == "private, no-store"


def test_whatsapp_de_la_venta_con_enlace_publico(
    cliente: TestClient, encabezados: Encabezados, local: Local, rosa: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _venta_de(cliente, cabecera, local, cliente_id=str(rosa.id))

    whatsapp = cliente.get(f"/api/ventas/{venta['id']}/whatsapp", headers=cabecera).json()
    sin_sesion = cliente.get(whatsapp["enlace_pdf"].replace("http://testserver", ""))

    assert whatsapp["celular"] == "573112223344"
    assert whatsapp["url_whatsapp"].startswith("https://wa.me/573112223344?text=Hola%20Rosa")
    assert "comprobante VTA-000001 por $200.000" in unquote(whatsapp["url_whatsapp"])
    assert whatsapp["autoriza_tratamiento_datos"] is True
    assert sin_sesion.status_code == 200
    assert sin_sesion.content.startswith(b"%PDF")


def test_el_mensaje_de_una_venta_a_credito_trae_el_plazo(
    cliente: TestClient, encabezados: Encabezados, local: Local, rosa: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _venta_de(
        cliente, cabecera, local, cliente_id=str(rosa.id), forma_pago="CREDITO", medio_pago=None
    )

    mensaje = cliente.get(f"/api/ventas/{venta['id']}/whatsapp", headers=cabecera).json()["mensaje"]

    assert "Quedó a crédito por $200.000" in mensaje


@pytest.mark.parametrize(
    "token",
    ["inventado", "SESION"],
    ids=["enlace alterado", "token de sesión usado como enlace"],
)
def test_los_enlaces_no_se_pueden_falsificar(
    cliente: TestClient, crear_usuario: Any, token: str
) -> None:
    if token == "SESION":
        token = crear_token_acceso(uuid.uuid4(), 1)

    respuesta = cliente.get(f"/api/documentos/{token}")

    assert respuesta.status_code == 404


def test_recibo_de_abono_y_su_mensaje(
    cliente: TestClient, encabezados: Encabezados, local: Local, rosa: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    _venta_de(
        cliente, cabecera, local, cliente_id=str(rosa.id), forma_pago="CREDITO", medio_pago=None
    )
    recibo = cliente.post(
        "/api/cartera/abonos",
        json={"cliente_id": str(rosa.id), "valor": "50000", "medio_pago": "NEQUI"},
        headers=cabecera | {"Idempotency-Key": str(uuid.uuid4())},
    ).json()

    pdf = cliente.get(f"/api/cartera/recibos/{recibo['id']}/recibo.pdf", headers=cabecera)
    mensaje = cliente.get(f"/api/cartera/recibos/{recibo['id']}/whatsapp", headers=cabecera).json()

    assert pdf.content.startswith(b"%PDF")
    assert "recibimos tu abono de $50.000" in mensaje["mensaje"]
    assert "Tu saldo pendiente queda en $150.000" in mensaje["mensaje"]


def test_recordatorio_de_cobro(
    cliente: TestClient, encabezados: Encabezados, local: Local, rosa: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    sin_deuda = cliente.get(f"/api/cartera/clientes/{rosa.id}/whatsapp-cobro", headers=cabecera)
    _venta_de(
        cliente, cabecera, local, cliente_id=str(rosa.id), forma_pago="CREDITO", medio_pago=None
    )

    cobro = cliente.get(f"/api/cartera/clientes/{rosa.id}/whatsapp-cobro", headers=cabecera).json()

    assert sin_deuda.status_code == 422
    assert "saldo pendiente de $200.000" in cobro["mensaje"]
    assert cobro["enlace_pdf"] is None


def test_sin_celular_no_hay_whatsapp(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    local.cliente.celular = None
    sesion.flush()
    cabecera = encabezados(*CAJERA)
    venta = _venta_de(cliente, cabecera, local)

    respuesta = cliente.get(f"/api/ventas/{venta['id']}/whatsapp", headers=cabecera)

    assert respuesta.status_code == 422
