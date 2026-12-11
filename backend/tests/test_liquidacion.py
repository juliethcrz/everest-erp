from decimal import Decimal

from everest_api.modulos.ventas.liquidacion import liquidar


def test_sin_descuento_ni_iva() -> None:
    linea = liquidar(Decimal(200000), 3, Decimal(0), Decimal(0), Decimal(0))

    assert linea.bruto == linea.total == Decimal(600000)
    assert linea.descuento == 0


def test_el_iva_se_separa_del_precio_no_se_suma() -> None:
    linea = liquidar(Decimal(80000), 1, Decimal(0), Decimal(0), Decimal(19))

    assert linea.total == Decimal(80000)
    assert linea.iva_valor == Decimal("12773.11")


def test_los_descuentos_se_encadenan() -> None:
    linea = liquidar(Decimal(100000), 1, Decimal(10), Decimal(10), Decimal(0))

    assert linea.total == Decimal("81000.00")
    assert linea.descuento_efectivo_pct == Decimal("19.00")
