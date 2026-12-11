"""El resultado de un periodo: cuánto se vendió, cuánto costó y cuánto quedó.

Es la única fuente de estas cifras para Gastos, el tablero y las proyecciones: si cada
pantalla las calculara por su cuenta, tarde o temprano dirían números distintos.

Reglas:
- Las ventas anuladas no cuentan.
- Una devolución resta en el periodo en que ocurre, no en el de la venta: así un mes ya
  cerrado no cambia porque una clienta devolvió algo después.
- El costo es el PEPS real de lo que salió; el flete ya está dentro de él.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar, EstadoCuenta
from everest_api.modulos.gastos.modelos import EstadoGasto, Gasto
from everest_api.modulos.ventas.modelos import DevolucionVenta, EstadoVenta, Venta

BOGOTA = ZoneInfo("America/Bogota")
CERO = Decimal("0.00")


@dataclass(frozen=True)
class Periodo:
    """Días completos en hora de Bogotá, ambos incluidos."""

    desde: date
    hasta: date

    @classmethod
    def mes(cls, anio: int, mes: int) -> Periodo:
        inicio = date(anio, mes, 1)
        siguiente = (inicio + timedelta(days=32)).replace(day=1)
        return cls(inicio, siguiente - timedelta(days=1))

    @property
    def inicio(self) -> datetime:
        return datetime.combine(self.desde, time.min, BOGOTA)

    @property
    def fin(self) -> datetime:
        """Primer instante después del periodo (límite abierto)."""
        return datetime.combine(self.hasta + timedelta(days=1), time.min, BOGOTA)

    def mes_anterior(self) -> Periodo:
        """El mes calendario anterior (no los mismos días hacia atrás)."""
        inicio = (self.desde - timedelta(days=1)).replace(day=1)
        return Periodo.mes(inicio.year, inicio.month)

    def anterior(self) -> Periodo:
        """El periodo del mismo largo justo antes: para comparar semanas o rangos."""
        dias = (self.hasta - self.desde).days + 1
        return Periodo(self.desde - timedelta(days=dias), self.desde - timedelta(days=1))


def porcentaje(parte: Decimal, total: Decimal) -> Decimal:
    if not total:
        return Decimal("0.0")
    return (100 * parte / total).quantize(Decimal("0.1"), ROUND_HALF_UP)


@dataclass(frozen=True)
class ResultadoVentas:
    ventas: Decimal
    iva: Decimal
    costo: Decimal
    numero_ventas: int
    clientes: int
    fiado_pendiente: Decimal

    @property
    def ganancia_bruta(self) -> Decimal:
        return self.ventas - self.iva - self.costo

    @property
    def margen_bruto_pct(self) -> Decimal:
        return porcentaje(self.ganancia_bruta, self.ventas - self.iva)


def resultado_ventas(sesion: Session, periodo: Periodo) -> ResultadoVentas:
    en_periodo = (Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin)
    vendido = sesion.execute(
        select(
            func.coalesce(func.sum(Venta.total), 0),
            func.coalesce(func.sum(Venta.iva), 0),
            func.coalesce(func.sum(Venta.costo_total), 0),
            func.count(Venta.id),
            func.count(func.distinct(Venta.cliente_id)),
        ).where(Venta.estado == EstadoVenta.CONFIRMADA, *en_periodo)
    ).one()
    devuelto = sesion.execute(
        select(
            func.coalesce(func.sum(DevolucionVenta.valor), 0),
            func.coalesce(func.sum(DevolucionVenta.iva), 0),
            func.coalesce(func.sum(DevolucionVenta.costo), 0),
        )
        .join(Venta, Venta.id == DevolucionVenta.venta_id)
        .where(
            Venta.estado == EstadoVenta.CONFIRMADA,
            DevolucionVenta.fecha >= periodo.inicio,
            DevolucionVenta.fecha < periodo.fin,
        )
    ).one()
    fiado = sesion.scalar(
        select(func.coalesce(func.sum(CuentaPorCobrar.saldo), 0))
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE, *en_periodo)
    )
    return ResultadoVentas(
        ventas=vendido[0] - devuelto[0],
        iva=vendido[1] - devuelto[1],
        costo=vendido[2] - devuelto[2],
        numero_ventas=vendido[3],
        clientes=vendido[4],
        fiado_pendiente=fiado or CERO,
    )


def gastos(sesion: Session, periodo: Periodo) -> Decimal:
    total = sesion.scalar(
        select(func.coalesce(func.sum(Gasto.valor), 0)).where(
            Gasto.estado == EstadoGasto.REGISTRADO,
            Gasto.fecha >= periodo.desde,
            Gasto.fecha <= periodo.hasta,
        )
    )
    return total or CERO


def punto_de_equilibrio(gastos_fijos: Decimal, margen_bruto_pct: Decimal) -> Decimal | None:
    """Cuánto hay que vender para que la ganancia bruta pague los gastos fijos (RF-093).

    Con un margen del 44 %, cada $100 vendidos dejan $44: para cubrir $1.539.000 de fijos
    hay que vender $1.539.000 / 0,44 = $3.497.727.
    """
    if margen_bruto_pct <= 0:
        return None
    return (gastos_fijos * 100 / margen_bruto_pct).quantize(Decimal(1), ROUND_HALF_UP)
