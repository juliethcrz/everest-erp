"""Cómo entra la plata y cuánto está en la calle (indicadores 39 a 41)."""

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import Abono, CuentaPorCobrar, EstadoCuenta, ReciboPago
from everest_api.modulos.estadisticas.clientes import dias_de_pago
from everest_api.modulos.estadisticas.comun import VALIDA, describir, en
from everest_api.modulos.estadisticas.esquemas import (
    CarteraDelMes,
    MedioDePago,
    RecaudoYRiesgo,
    VelocidadDePago,
)
from everest_api.modulos.estadisticas.periodo import Rango, sumar_meses
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, Periodo, porcentaje
from everest_api.modulos.ventas.modelos import DevolucionVenta, PagoVenta, Venta

MESES_CARTERA = 4
RAPIDA, LENTA = 15, 45


def cartera_al(sesion: Session, momento: datetime) -> Decimal:
    """Cuánto se debía en un momento dado, reconstruido desde los documentos.

    Lo fiado hasta ese momento, menos lo abonado y lo devuelto antes de él. Las cuentas
    anuladas no cuentan: anular una venta la borra de la historia.
    """
    vigente = (CuentaPorCobrar.estado != EstadoCuenta.ANULADA, Venta.fecha < momento)
    fiado = sesion.scalar(
        select(func.coalesce(func.sum(CuentaPorCobrar.valor_inicial), 0))
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(*vigente)
    )
    abonado = sesion.scalar(
        select(func.coalesce(func.sum(Abono.valor), 0))
        .join(ReciboPago, ReciboPago.id == Abono.recibo_id)
        .join(CuentaPorCobrar, CuentaPorCobrar.id == Abono.cuenta_id)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(*vigente, ReciboPago.eliminado_en.is_(None), Abono.fecha < momento)
    )
    devuelto = sesion.scalar(
        select(func.coalesce(func.sum(DevolucionVenta.aplicado_a_deuda), 0))
        .join(CuentaPorCobrar, CuentaPorCobrar.venta_id == DevolucionVenta.venta_id)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(*vigente, DevolucionVenta.fecha < momento)
    )
    return Decimal(fiado or 0) - Decimal(abonado or 0) - Decimal(devuelto or 0)


def _por_medio(sesion: Session, periodo: Periodo) -> list[MedioDePago]:
    """Por dónde entró la plata: lo cobrado de contado y los abonos del período."""
    medios: dict[str, Decimal] = defaultdict(lambda: CERO)
    contado = sesion.execute(
        select(PagoVenta.medio_pago, func.sum(PagoVenta.valor))
        .join(Venta, Venta.id == PagoVenta.venta_id)
        .where(VALIDA, *en(periodo))
        .group_by(PagoVenta.medio_pago)
    ).all()
    abonos = sesion.execute(
        select(ReciboPago.medio_pago, func.sum(ReciboPago.valor))
        .where(
            ReciboPago.eliminado_en.is_(None),
            ReciboPago.fecha >= periodo.inicio,
            ReciboPago.fecha < periodo.fin,
        )
        .group_by(ReciboPago.medio_pago)
    ).all()
    for medio, valor in [*contado, *abonos]:
        medios[str(medio)] += valor
    total = sum(medios.values(), CERO)
    return sorted(
        (
            MedioDePago(medio=m, valor=v, participacion_pct=porcentaje(v, total))
            for m, v in medios.items()
        ),
        key=lambda m: m.valor,
        reverse=True,
    )


def recaudo(sesion: Session, rango: Rango) -> RecaudoYRiesgo:
    periodo = rango.periodo
    vendido = (
        sesion.scalar(select(func.coalesce(func.sum(Venta.total), 0)).where(VALIDA, *en(periodo)))
        or CERO
    )
    a_credito = (
        sesion.scalar(
            select(func.coalesce(func.sum(CuentaPorCobrar.valor_inicial), 0))
            .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
            .where(VALIDA, CuentaPorCobrar.estado != EstadoCuenta.ANULADA, *en(periodo))
        )
        or CERO
    )

    # La velocidad de pago se mide con un año de abonos: un solo mes es muy poca muestra
    fin = min(periodo.fin, datetime.now(BOGOTA))
    inicio = fin - timedelta(days=365)
    dias = extract("epoch", Abono.fecha - Venta.fecha) / 86400
    promedio = sesion.scalar(
        select(func.sum(Abono.valor * dias) / func.sum(Abono.valor))
        .join(ReciboPago, ReciboPago.id == Abono.recibo_id)
        .join(CuentaPorCobrar, CuentaPorCobrar.id == Abono.cuenta_id)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(ReciboPago.eliminado_en.is_(None), Abono.fecha >= inicio, Abono.fecha < fin)
    )
    por_cliente = dias_de_pago(sesion, inicio, fin).values()

    meses = []
    ancla = periodo.hasta.replace(day=1)
    for k in range(MESES_CARTERA - 1, -1, -1):
        primero = sumar_meses(ancla, -k)
        mes = Periodo.mes(primero.year, primero.month)
        cierre = min(mes.fin, datetime.now(BOGOTA))
        ventas = resultado.resultado_ventas(sesion, mes).ventas
        cartera = cartera_al(sesion, cierre)
        meses.append(
            CarteraDelMes(
                mes=primero.strftime("%Y-%m"),
                cartera_al_cierre=cartera,
                ventas=ventas,
                cartera_sobre_ventas_pct=porcentaje(cartera, ventas),
            )
        )

    return RecaudoYRiesgo(
        periodo=describir(rango),
        vendido=vendido,
        vendido_a_credito=a_credito,
        credito_pct=porcentaje(a_credito, vendido),
        por_medio=_por_medio(sesion, periodo),
        dias_promedio_cobro=round(promedio) if promedio is not None else None,
        clientes_por_velocidad=VelocidadDePago(
            menos_de_15_dias=sum(1 for d in por_cliente if d < RAPIDA),
            de_15_a_45_dias=sum(1 for d in por_cliente if RAPIDA <= d <= LENTA),
            mas_de_45_dias=sum(1 for d in por_cliente if d > LENTA),
        ),
        cartera_sobre_ventas=meses,
    )
