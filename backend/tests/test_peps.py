import uuid
from decimal import Decimal

import pytest

from everest_api.modulos.inventario.peps import (
    LoteDisponible,
    StockInsuficiente,
    asignar_peps,
)

VIEJO = LoteDisponible(uuid.uuid4(), 3, Decimal(20000))
MEDIO = LoteDisponible(uuid.uuid4(), 0, Decimal(25000))
NUEVO = LoteDisponible(uuid.uuid4(), 10, Decimal(30000))


def test_sale_primero_del_lote_mas_antiguo() -> None:
    consumos = asignar_peps([VIEJO, NUEVO], 2)

    assert [(c.lote_id, c.cantidad) for c in consumos] == [(VIEJO.id, 2)]


def test_cuando_un_lote_no_alcanza_completa_con_el_siguiente() -> None:
    consumos = asignar_peps([VIEJO, NUEVO], 5)

    assert [(c.lote_id, c.cantidad) for c in consumos] == [(VIEJO.id, 3), (NUEVO.id, 2)]
    # 3 a 20.000 y 2 a 30.000: el costo real de la venta, no un promedio
    assert sum(c.costo_total for c in consumos) == Decimal(120000)


def test_salta_los_lotes_agotados() -> None:
    consumos = asignar_peps([MEDIO, NUEVO], 1)

    assert [c.lote_id for c in consumos] == [NUEVO.id]


def test_puede_vaciar_todo_el_inventario_exacto() -> None:
    consumos = asignar_peps([VIEJO, NUEVO], 13)

    assert sum(c.cantidad for c in consumos) == 13


def test_si_no_alcanza_no_reparte_nada() -> None:
    with pytest.raises(StockInsuficiente) as error:
        asignar_peps([VIEJO, NUEVO], 14)

    assert (error.value.solicitado, error.value.disponible) == (14, 13)


def test_sin_lotes_no_hay_stock() -> None:
    with pytest.raises(StockInsuficiente):
        asignar_peps([], 1)


@pytest.mark.parametrize("cantidad", [0, -1])
def test_la_cantidad_debe_ser_positiva(cantidad: int) -> None:
    with pytest.raises(ValueError):
        asignar_peps([NUEVO], cantidad)
