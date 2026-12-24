"""La pantalla de cartera: estado de cada deudor, antigüedad, vencimientos y recaudo."""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.cartera.servicio import hoy
from everest_api.modulos.terceros.modelos import Tercero
from tests.conftest import Encabezados
from tests.test_credito_y_devoluciones import CAJERA, _a_credito, _abonar
from tests.test_credito_y_devoluciones import marta as marta  # noqa: F401  (fixture)
from tests.test_ventas import Local, _vender
from tests.test_ventas import local as local  # noqa: F401  (fixture)


@pytest.fixture
def cartera(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> dict[str, str]:
    """Marta debe 400.000 vencidos hace 40 días; Ana debe 200.000 que vencen en 3 días."""
    cabecera = encabezados(*CAJERA)
    ana = local.cliente
    ana.cupo_credito, ana.dias_credito = Decimal(500000), 3
    sesion.flush()
    _vender(cliente, cabecera, _a_credito(local, marta, 2))
    _vender(cliente, cabecera, _a_credito(local, ana, 1))
    cuenta = sesion.scalars(
        select(CuentaPorCobrar).where(CuentaPorCobrar.cliente_id == marta.id)
    ).one()
    cuenta.fecha_vencimiento = hoy().date() - timedelta(days=40)
    sesion.flush()
    return cabecera


def _get(cliente: TestClient, cabecera: dict[str, str], url: str) -> Any:
    respuesta = cliente.get(url, headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def test_cada_deudor_trae_su_estado(
    cliente: TestClient, cartera: dict[str, str], marta: Tercero
) -> None:
    pagina = _get(cliente, cartera, "/api/cartera/clientes")

    por_nombre = {d["nombre"]: d for d in pagina["elementos"]}
    assert [d["nombre"] for d in pagina["elementos"]] == ["Marta Gómez", "Ana Rodríguez"]
    assert por_nombre["Marta Gómez"]["estado"] == "MORA"
    assert por_nombre["Marta Gómez"]["dias_mora"] == 40
    assert por_nombre["Ana Rodríguez"]["estado"] == "POR_VENCER"
    assert Decimal(por_nombre["Ana Rodríguez"]["por_vencer"]) == 200000
    assert pagina["conteos"] == {"MORA": 1, "POR_VENCER": 1, "AL_DIA": 0}


def test_filtrar_solo_los_que_estan_en_mora(cliente: TestClient, cartera: dict[str, str]) -> None:
    pagina = _get(cliente, cartera, "/api/cartera/clientes?filtro=MORA")

    assert [d["nombre"] for d in pagina["elementos"]] == ["Marta Gómez"]
    assert pagina["total"] == 1
    assert pagina["todos"] == 2


def test_panorama_de_cartera(cliente: TestClient, cartera: dict[str, str], marta: Tercero) -> None:
    assert _abonar(cliente, cartera, marta, "100000").status_code == 201

    panorama = _get(cliente, cartera, "/api/cartera/panorama")

    assert Decimal(panorama["total"]) == 500000
    assert Decimal(panorama["vencido"]) == 300000
    assert Decimal(panorama["por_vencer_7_dias"]) == 200000
    assert panorama["clientes_en_mora"] == 1
    assert Decimal(panorama["recaudado_mes"]) == 100000
    assert panorama["recibos_mes"] == 1
    tramos = {t["tramo"]: Decimal(t["valor"]) for t in panorama["antiguedad"]}
    assert tramos["HASTA_60"] == 300000
    assert tramos["AL_DIA"] == 200000
    assert [p["nombre"] for p in panorama["proximos_vencimientos"]] == ["Ana Rodríguez"]
    assert panorama["proximos_vencimientos"][0]["dias"] == 3
    assert Decimal(panorama["recaudo_por_dia"][-1]["total"]) == 100000
    assert len(panorama["recaudo_por_dia"]) == 30
    assert panorama["recibos_recientes"][0]["cliente_nombre"] == "Marta Gómez"


def test_la_cartera_exige_permiso(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get("/api/cartera/panorama", headers=encabezados("ventas.ver"))

    assert respuesta.status_code == 403
