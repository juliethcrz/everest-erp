"""Cálculo del valor de cada línea de la venta, sin base de datos.

Los precios del catálogo ya incluyen el IVA, como se acostumbra en el comercio al detal:
el IVA se separa del total, no se suma encima.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENTAVO = Decimal("0.01")
CIEN = Decimal(100)


def _redondear(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Linea:
    bruto: Decimal
    descuento: Decimal
    descuento_efectivo_pct: Decimal
    iva_valor: Decimal
    total: Decimal


def liquidar(
    precio: Decimal,
    cantidad: int,
    descuento_pct: Decimal,
    global_pct: Decimal,
    iva_pct: Decimal,
    descuento_valor: Decimal = Decimal(0),
) -> Linea:
    """El descuento global se aplica después del de la línea: 10 % y luego 10 % es 19 %, no 20 %.

    El descuento de la línea puede venir en porcentaje o en pesos; en pesos se descuenta del
    valor de toda la línea, no de cada unidad.
    """
    bruto = precio * cantidad
    if descuento_valor > bruto:
        raise ValueError("El descuento no puede ser mayor que el valor de la línea")
    con_descuento = (
        bruto - descuento_valor if descuento_valor else bruto * (1 - descuento_pct / CIEN)
    )
    total = _redondear(con_descuento * (1 - global_pct / CIEN))
    factor = total / bruto if bruto else Decimal(1)
    return Linea(
        bruto=bruto,
        descuento=bruto - total,
        descuento_efectivo_pct=_redondear((1 - factor) * CIEN),
        iva_valor=_redondear(total * iva_pct / (CIEN + iva_pct)),
        total=total,
    )
