"""Piezas que comparten los bloques de Estadísticas."""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, Subquery, func, select

from everest_api.modulos.estadisticas.esquemas import Cifra, PeriodoMirado, Porcentaje
from everest_api.modulos.estadisticas.periodo import Rango
from everest_api.modulos.finanzas.resultado import Periodo
from everest_api.modulos.ventas.modelos import EstadoVenta, ItemDevolucionVenta, ItemVenta, Venta

VALIDA = Venta.estado == EstadoVenta.CONFIRMADA
UNO = Decimal(1)


def en(periodo: Periodo) -> tuple[ColumnElement[bool], ColumnElement[bool]]:
    return Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin


def redondo(valor: Decimal | float) -> Decimal:
    return Decimal(valor).quantize(UNO, ROUND_HALF_UP)


def variacion(actual: Decimal, anterior: Decimal | None) -> Decimal | None:
    if not anterior:
        return None
    return (100 * (actual - anterior) / anterior).quantize(Decimal("0.1"), ROUND_HALF_UP)


def cifra(actual: Decimal, anterior: Decimal | None) -> Cifra:
    return Cifra(actual=actual, anterior=anterior, variacion_pct=variacion(actual, anterior))


def porcentaje_comparado(actual: Decimal, anterior: Decimal | None) -> Porcentaje:
    return Porcentaje(
        actual=actual,
        anterior=anterior,
        diferencia_puntos=None if anterior is None else actual - anterior,
    )


def describir(rango: Rango) -> PeriodoMirado:
    return PeriodoMirado(
        vista=rango.vista,
        etiqueta=rango.etiqueta,
        desde=rango.periodo.desde,
        hasta=rango.periodo.hasta,
        en_curso=rango.en_curso,
        compara_desde=rango.comparable.desde if rango.comparable else None,
        compara_hasta=rango.comparable.hasta if rango.comparable else None,
    )


class ItemNeto:
    """Cada línea vendida menos lo que se devolvió de ella.

    Las cifras por producto y por cliente son netas de devoluciones, como en la ficha del
    cliente: un edredón devuelto deja de contar en lo vendido y en la ganancia.
    """

    devuelto: Subquery = (
        select(
            ItemDevolucionVenta.item_venta_id,
            func.sum(ItemDevolucionVenta.cantidad).label("unidades"),
            func.sum(ItemDevolucionVenta.valor).label("valor"),
            func.sum(ItemDevolucionVenta.iva).label("iva"),
            func.sum(ItemDevolucionVenta.costo).label("costo"),
        )
        .group_by(ItemDevolucionVenta.item_venta_id)
        .subquery()
    )
    unidades = ItemVenta.cantidad - func.coalesce(devuelto.c.unidades, 0)
    valor = ItemVenta.total - func.coalesce(devuelto.c.valor, 0)
    ganancia = (
        ItemVenta.total
        - ItemVenta.iva_valor
        - ItemVenta.costo_total
        - func.coalesce(devuelto.c.valor - devuelto.c.iva - devuelto.c.costo, 0)
    )
    # La parte de la línea que sigue vendida: sirve para prorratear el descuento
    proporcion = unidades / func.nullif(ItemVenta.cantidad, 0)
