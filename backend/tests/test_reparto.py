import uuid
from decimal import Decimal

import pytest

from everest_api.modulos.cartera.reparto import Deuda, PagoExcedeDeuda, repartir_pago

DICIEMBRE_1 = Deuda(uuid.uuid4(), Decimal(200000))
DICIEMBRE_15 = Deuda(uuid.uuid4(), Decimal(150000))


def test_el_abono_va_primero_a_la_deuda_mas_antigua() -> None:
    aplicado = repartir_pago([DICIEMBRE_1, DICIEMBRE_15], Decimal(100000))

    assert [(a.cuenta_id, a.valor) for a in aplicado] == [(DICIEMBRE_1.cuenta_id, Decimal(100000))]


def test_lo_que_sobra_pasa_a_la_siguiente() -> None:
    aplicado = repartir_pago([DICIEMBRE_1, DICIEMBRE_15], Decimal(250000))

    assert [a.valor for a in aplicado] == [Decimal(200000), Decimal(50000)]


def test_puede_pagar_todo_exacto() -> None:
    assert sum(a.valor for a in repartir_pago([DICIEMBRE_1, DICIEMBRE_15], Decimal(350000))) == (
        350000
    )


def test_no_acepta_mas_de_lo_que_debe() -> None:
    with pytest.raises(PagoExcedeDeuda):
        repartir_pago([DICIEMBRE_1, DICIEMBRE_15], Decimal(350001))


def test_el_abono_debe_ser_positivo() -> None:
    with pytest.raises(ValueError):
        repartir_pago([DICIEMBRE_1], Decimal(0))
