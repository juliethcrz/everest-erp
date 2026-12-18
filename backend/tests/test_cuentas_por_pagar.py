import uuid
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.finanzas.resultado import BOGOTA, Periodo, flujo_de_caja
from everest_api.modulos.nucleo.modelos import Secuencia
from tests.conftest import Encabezados
from tests.test_compras import Escenario, _registrar
from tests.test_compras import escenario as escenario  # noqa: F401  (fixture)

PAGADORA = ("compras.registrar", "compras.anular", "compras.pagar")


@pytest.fixture
def cabecera(sesion: Session, encabezados: Encabezados, escenario: Escenario) -> dict[str, str]:
    sesion.add(Secuencia(codigo="PAGO_PROVEEDOR", prefijo="PGP"))
    sesion.flush()
    return encabezados(*PAGADORA)


def _cuentas(cliente: TestClient, cabecera: dict[str, str], estado: str = "PENDIENTE") -> Any:
    return cliente.get(f"/api/compras/cuentas-por-pagar?estado={estado}", headers=cabecera).json()


def _pagar(
    cliente: TestClient,
    cabecera: dict[str, str],
    cuenta_id: str,
    valor: str,
    clave: str | None = None,
) -> Any:
    return cliente.post(
        f"/api/compras/cuentas-por-pagar/{cuenta_id}/pagos",
        json={"valor": valor, "medio_pago": "TRANSFERENCIA"},
        headers=cabecera | {"Idempotency-Key": clave or str(uuid.uuid4())},
    )


def test_una_compra_a_credito_abre_su_cuenta(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    _registrar(cliente, cabecera, escenario)
    _registrar(cliente, cabecera, escenario, forma_pago="CONTADO")

    pagina = _cuentas(cliente, cabecera)

    assert pagina["total"] == 1  # la de contado no abre cuenta
    cuenta = pagina["elementos"][0]
    assert (cuenta["valor_inicial"], cuenta["saldo"]) == ("440000.00", "440000.00")
    assert cuenta["proveedor"] == "Samytex"
    assert cuenta["dias_para_vencer"] == 30  # el plazo del proveedor


def test_el_50_por_ciento_al_despachar(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    _registrar(cliente, cabecera, escenario, pago_inicial="220000", medio_pago_inicial="NEQUI")

    cuenta_id = _cuentas(cliente, cabecera)["elementos"][0]["id"]
    detalle = cliente.get(f"/api/compras/cuentas-por-pagar/{cuenta_id}", headers=cabecera).json()

    assert (detalle["pagado"], detalle["saldo"]) == ("220000.00", "220000.00")
    assert [p["referencia"] for p in detalle["pagos"]] == ["Pago al recibir"]
    assert detalle["pagos"][0]["medio_pago"] == "NEQUI"


@pytest.mark.parametrize(
    "extra",
    [
        {"forma_pago": "CONTADO", "pago_inicial": "1000", "medio_pago_inicial": "NEQUI"},
        {"pago_inicial": "440000", "medio_pago_inicial": "NEQUI"},
        {"pago_inicial": "1000"},
    ],
    ids=["de contado", "lo paga todo", "sin medio de pago"],
)
def test_pago_inicial_invalido(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario, extra: dict[str, str]
) -> None:
    assert _registrar(cliente, cabecera, escenario, **extra).status_code == 422


def test_pagos_parciales_hasta_saldarla(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    _registrar(cliente, cabecera, escenario)
    cuenta_id = _cuentas(cliente, cabecera)["elementos"][0]["id"]

    primero = _pagar(cliente, cabecera, cuenta_id, "140000", clave="pago-samytex-0001")
    repetido = _pagar(cliente, cabecera, cuenta_id, "140000", clave="pago-samytex-0001")
    de_mas = _pagar(cliente, cabecera, cuenta_id, "300001")
    ultimo = _pagar(cliente, cabecera, cuenta_id, "300000")
    despues = _pagar(cliente, cabecera, cuenta_id, "1")

    assert (primero.status_code, repetido.status_code) == (201, 200)
    assert repetido.json()["saldo"] == "300000.00"  # el reintento no pagó dos veces
    assert de_mas.status_code == 422
    assert (ultimo.json()["estado"], ultimo.json()["saldo"]) == ("PAGADA", "0.00")
    assert despues.status_code == 422


def test_anular_un_pago_devuelve_la_deuda(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    _registrar(cliente, cabecera, escenario)
    cuenta_id = _cuentas(cliente, cabecera)["elementos"][0]["id"]
    pago_id = _pagar(cliente, cabecera, cuenta_id, "440000").json()["pagos"][0]["id"]

    anulada = cliente.post(
        f"/api/compras/pagos-proveedor/{pago_id}/anular",
        json={"motivo": "La transferencia rebotó"},
        headers=cabecera,
    ).json()

    assert (anulada["estado"], anulada["saldo"]) == ("PENDIENTE", "440000.00")
    assert anulada["pagos"][0]["motivo_anulacion"] == "La transferencia rebotó"


def test_anular_la_compra_deja_lo_pagado_a_favor(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    compra = _registrar(
        cliente, cabecera, escenario, pago_inicial="100000", medio_pago_inicial="EFECTIVO"
    ).json()

    cliente.post(
        f"/api/compras/{compra['id']}/anular",
        json={"motivo": "Llegó otra mercancía"},
        headers=cabecera,
    )
    saldo = cliente.get(f"/api/proveedores/{escenario.proveedor.id}/saldo", headers=cabecera).json()

    assert _cuentas(cliente, cabecera, "ANULADA")["elementos"][0]["saldo"] == "0.00"
    assert saldo["saldo"] == "100000.00"


def test_una_devolucion_rebaja_primero_la_deuda(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    compra = _registrar(cliente, cabecera, escenario).json()

    cliente.post(
        f"/api/compras/{compra['id']}/devoluciones",
        json={
            "forma_reintegro": "SALDO_A_FAVOR",
            "motivo": "Dos sábanas manchadas",
            "items": [{"variante_id": str(escenario.sabana.id), "cantidad": 2}],
        },
        headers=cabecera,
    )
    saldo = cliente.get(f"/api/proveedores/{escenario.proveedor.id}/saldo", headers=cabecera).json()

    # Las 2 sábanas valían 40.000: se descuentan de lo que se debe, no quedan a favor
    assert _cuentas(cliente, cabecera)["elementos"][0]["saldo"] == "400000.00"
    assert saldo["saldo"] == "0.00"


def test_resumen_con_lo_vencido(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario
) -> None:
    hace_40_dias = (datetime.now(BOGOTA) - timedelta(days=40)).isoformat()
    _registrar(cliente, cabecera, escenario, fecha=hace_40_dias)
    _registrar(cliente, cabecera, escenario)

    resumen = cliente.get("/api/compras/cuentas-por-pagar/resumen", headers=cabecera).json()

    assert (resumen["total"], resumen["vencido"], resumen["cuentas"]) == (
        "880000.00",
        "440000.00",
        2,
    )
    assert resumen["por_proveedor"][0]["proveedor"] == "Samytex"


def test_la_compra_a_credito_sale_de_la_caja_cuando_se_paga(
    cliente: TestClient, cabecera: dict[str, str], escenario: Escenario, sesion: Session
) -> None:
    _registrar(cliente, cabecera, escenario, pago_inicial="220000", medio_pago_inicial="NEQUI")
    hoy = datetime.now(BOGOTA).date()

    caja = flujo_de_caja(sesion, Periodo(hoy, hoy))

    # Salió solo el 50 % pagado al recibir; el resto sale el día que se pague
    assert caja.salio == 220000


def test_sin_permiso_no_ve_lo_que_se_debe(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get(
        "/api/compras/cuentas-por-pagar", headers=encabezados("compras.registrar")
    )

    assert respuesta.status_code == 403
