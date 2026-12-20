"""La lista de ventas de la pantalla 2: filtros, búsqueda y cómo va el cobro de cada una."""

import uuid
from datetime import date, datetime, time

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core.busqueda import contiene
from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, porcentaje
from everest_api.modulos.ventas.esquemas import SituacionVenta, VentaResumen
from everest_api.modulos.ventas.modelos import EstadoVenta, ItemVenta, MedioPago, PagoVenta, Venta

CONFIRMADA = Venta.estado == EstadoVenta.CONFIRMADA
SIN_DEUDA = or_(CuentaPorCobrar.id.is_(None), CuentaPorCobrar.saldo <= 0)
CON_DEUDA = and_(CuentaPorCobrar.saldo > 0)

# Cada pestaña en SQL, sobre ventas unidas (outer join) a su cuenta por cobrar
CONDICION: dict[SituacionVenta, ColumnElement[bool]] = {
    SituacionVenta.ANULADA: Venta.estado == EstadoVenta.ANULADA,
    SituacionVenta.COBRADA: and_(CONFIRMADA, SIN_DEUDA),
    SituacionVenta.CREDITO: and_(
        CONFIRMADA, CON_DEUDA, CuentaPorCobrar.saldo >= CuentaPorCobrar.valor_inicial
    ),
    SituacionVenta.PENDIENTE: and_(
        CONFIRMADA, CON_DEUDA, CuentaPorCobrar.saldo < CuentaPorCobrar.valor_inicial
    ),
}


def situacion(venta: Venta, cuenta: CuentaPorCobrar | None) -> SituacionVenta:
    if venta.estado == EstadoVenta.ANULADA:
        return SituacionVenta.ANULADA
    if cuenta is None or cuenta.saldo <= 0:
        return SituacionVenta.COBRADA
    if cuenta.saldo >= cuenta.valor_inicial:
        return SituacionVenta.CREDITO
    return SituacionVenta.PENDIENTE


def filtros(
    desde: date | None,
    hasta: date | None,
    cliente_id: uuid.UUID | None = None,
    sede_id: uuid.UUID | None = None,
    medio_pago: MedioPago | None = None,
    buscar: str | None = None,
) -> list[ColumnElement[bool]]:
    """Los filtros de RF-048 menos la pestaña, que el panorama cuenta por separado."""
    salida: list[ColumnElement[bool]] = []
    if desde:
        salida.append(Venta.fecha >= datetime.combine(desde, time.min, BOGOTA))
    if hasta:
        salida.append(Venta.fecha <= datetime.combine(hasta, time.max, BOGOTA))
    if cliente_id:
        salida.append(Venta.cliente_id == cliente_id)
    if sede_id:
        salida.append(Venta.sede_id == sede_id)
    if medio_pago:
        salida.append(Venta.pagos.any(PagoVenta.medio_pago == medio_pago))
    if buscar and buscar.strip():
        salida.append(
            or_(
                contiene(Venta.cliente_nombre, buscar),
                contiene(Venta.numero, buscar),
                Venta.items.any(contiene(ItemVenta.descripcion, buscar)),
            )
        )
    return salida


def listar(
    sesion: Session,
    condiciones: list[ColumnElement[bool]],
    pestana: SituacionVenta | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[tuple[Venta, CuentaPorCobrar | None]], int]:
    donde = [*condiciones, *([CONDICION[pestana]] if pestana else [])]
    base = select(Venta).outerjoin(CuentaPorCobrar, CuentaPorCobrar.venta_id == Venta.id)
    total = sesion.scalar(select(func.count()).select_from(base.where(*donde).subquery())) or 0
    filas = sesion.execute(
        select(Venta, CuentaPorCobrar)
        .outerjoin(CuentaPorCobrar, CuentaPorCobrar.venta_id == Venta.id)
        .options(selectinload(Venta.pagos), selectinload(Venta.items))
        .where(*donde)
        .order_by(Venta.fecha.desc(), Venta.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    ).all()
    return [(v, c) for v, c in filas], total


def resumir(venta: Venta, cuenta: CuentaPorCobrar | None, ver_costos: bool) -> VentaResumen:
    ganancia = margen = None
    if ver_costos and venta.estado == EstadoVenta.CONFIRMADA:
        base = venta.total - venta.iva
        ganancia = base - venta.costo_total
        margen = porcentaje(ganancia, base) if base else None
    return VentaResumen(
        id=venta.id,
        numero=venta.numero,
        fecha=venta.fecha,
        cliente_id=venta.cliente_id,
        cliente_nombre=venta.cliente_nombre,
        forma_pago=venta.forma_pago,
        medios_pago=[p.medio_pago for p in venta.pagos],
        estado=venta.estado,
        situacion=situacion(venta, cuenta),
        total=venta.total,
        saldo=cuenta.saldo if cuenta and venta.estado == EstadoVenta.CONFIRMADA else CERO,
        vence=cuenta.fecha_vencimiento if cuenta and cuenta.saldo > 0 else None,
        unidades=sum(i.cantidad for i in venta.items),
        lineas=len(venta.items),
        producto=venta.items[0].descripcion if venta.items else "",
        ganancia=ganancia,
        margen_pct=margen,
    )
