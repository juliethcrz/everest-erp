"""El resultado de un periodo: cuánto se vendió, cuánto costó y cuánto quedó.

Es la única fuente de estas cifras para Gastos, el tablero y las proyecciones: si cada
pantalla las calculara por su cuenta, tarde o temprano dirían números distintos.

Reglas:
- Las ventas anuladas no cuentan.
- Una devolución resta en el periodo en que ocurre, no en el de la venta: así un mes ya
  cerrado no cambia porque un cliente devolvió algo después.
- El costo es el PEPS real de lo que salió; el flete ya está dentro de él.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar, EstadoCuenta, ReciboPago
from everest_api.modulos.compras.modelos import (
    Compra,
    DevolucionCompra,
    EstadoCompra,
    FormaPagoCompra,
    FormaReintegro,
    PagoProveedor,
)
from everest_api.modulos.gastos.modelos import EstadoGasto, Gasto
from everest_api.modulos.ventas.modelos import DevolucionVenta, EstadoVenta, PagoVenta, Venta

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
    credito_pendiente: Decimal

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
        credito_pendiente=fiado or CERO,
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


@dataclass(frozen=True)
class FlujoDeCaja:
    """Plata que de verdad entró y salió: no lo vendido, que puede estar fiado."""

    cobrado_de_contado: Decimal
    abonos_de_cartera: Decimal
    reembolsos_de_proveedores: Decimal
    gastos: Decimal
    compras_de_contado: Decimal
    pagos_a_proveedores: Decimal
    reembolsos_a_clientes: Decimal

    @property
    def entro(self) -> Decimal:
        return self.cobrado_de_contado + self.abonos_de_cartera + self.reembolsos_de_proveedores

    @property
    def salio(self) -> Decimal:
        return (
            self.gastos
            + self.compras_de_contado
            + self.pagos_a_proveedores
            + self.reembolsos_a_clientes
        )

    @property
    def neto(self) -> Decimal:
        return self.entro - self.salio


def flujo_de_caja(sesion: Session, periodo: Periodo) -> FlujoDeCaja:
    def suma(consulta: Any) -> Decimal:
        return sesion.scalar(consulta) or CERO

    inicio, fin = periodo.inicio, periodo.fin
    # Entra: lo cobrado de contado, los abonos y lo que un proveedor devolvió en efectivo
    contado = suma(
        select(func.sum(PagoVenta.valor))
        .join(Venta, Venta.id == PagoVenta.venta_id)
        .where(Venta.estado == EstadoVenta.CONFIRMADA, Venta.fecha >= inicio, Venta.fecha < fin)
    )
    abonos = suma(
        select(func.sum(ReciboPago.valor)).where(
            ReciboPago.eliminado_en.is_(None), ReciboPago.fecha >= inicio, ReciboPago.fecha < fin
        )
    )
    reembolsos_proveedor = suma(
        select(func.sum(DevolucionCompra.valor - DevolucionCompra.aplicado_a_deuda)).where(
            DevolucionCompra.forma_reintegro == FormaReintegro.REEMBOLSO,
            DevolucionCompra.fecha >= inicio,
            DevolucionCompra.fecha < fin,
        )
    )
    # Sale: los gastos, las compras de contado, los pagos a proveedores y lo que se le
    # reembolsó a un cliente
    compras = suma(
        select(func.sum(Compra.total - Compra.saldo_aplicado)).where(
            Compra.estado == EstadoCompra.REGISTRADA,
            Compra.forma_pago == FormaPagoCompra.CONTADO,
            Compra.fecha >= inicio,
            Compra.fecha < fin,
        )
    )
    # Las compras a crédito salen de la caja cuando se pagan, no cuando se reciben
    pagos_proveedor = suma(
        select(func.sum(PagoProveedor.valor)).where(
            PagoProveedor.anulado_en.is_(None),
            PagoProveedor.fecha >= inicio,
            PagoProveedor.fecha < fin,
        )
    )
    reembolsos_clientes = suma(
        select(func.sum(DevolucionVenta.valor - DevolucionVenta.aplicado_a_deuda)).where(
            DevolucionVenta.forma_reintegro == FormaReintegro.REEMBOLSO,
            DevolucionVenta.fecha >= inicio,
            DevolucionVenta.fecha < fin,
        )
    )
    return FlujoDeCaja(
        cobrado_de_contado=contado,
        abonos_de_cartera=abonos,
        reembolsos_de_proveedores=reembolsos_proveedor,
        gastos=gastos(sesion, periodo),
        compras_de_contado=compras,
        pagos_a_proveedores=pagos_proveedor,
        reembolsos_a_clientes=reembolsos_clientes,
    )
