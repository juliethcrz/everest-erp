"""El panorama de la pantalla de ventas (pantalla 2): indicadores de arriba, el conteo de
cada pestaña y los bloques de abajo. Las cifras salen de las mismas funciones que usa el
tablero, así las dos pantallas nunca dicen cosas distintas.
"""

import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from everest_api.core.tipos import MedioPago
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.tablero.servicio import hoy, ventas_por_dia
from everest_api.modulos.ventas.esquemas import (
    AvisoVentas,
    IndicadorHistorico,
    IndicadorMargenVentas,
    IndicadorMes,
    IndicadorTicket,
    MejorCliente,
    PanoramaVentas,
    ParticipacionMedio,
    SituacionVenta,
    TotalesFiltro,
    VentaDelDia,
)
from everest_api.modulos.ventas.lista import CONDICION, CONFIRMADA, filtros
from everest_api.modulos.ventas.modelos import PagoVenta, Venta

# Un descuento mayor a esta parte del precio merece una segunda mirada
DESCUENTO_ALTO = Decimal("0.15")
DIAS_POR_VENCER = 7


def _comparable(periodo: Periodo) -> Periodo:
    """El mismo tramo del mes anterior: del 1 al 20 contra el 1 al 20."""
    anterior = periodo.mes_anterior() if periodo.desde.day == 1 else periodo.anterior()
    largo = periodo.hasta - periodo.desde
    return Periodo(anterior.desde, min(anterior.desde + largo, anterior.hasta))


def _variacion(actual: Decimal, antes: Decimal) -> Decimal | None:
    return porcentaje(actual - antes, antes) if antes else None


def calcular(
    sesion: Session,
    desde: date | None,
    hasta: date | None,
    medio_pago: MedioPago | None,
    buscar: str | None,
    ver_costos: bool,
) -> PanoramaVentas:
    dia = hoy()
    periodo = Periodo(desde or dia.replace(day=1), hasta or dia)
    empresa = obtener_empresa(sesion)
    actual = resultado.resultado_ventas(sesion, periodo)
    antes = resultado.resultado_ventas(sesion, _comparable(periodo))

    dias_mes = calendar.monthrange(periodo.hasta.year, periodo.hasta.month)[1]
    meta = empresa.meta_ventas_mensual
    mes = IndicadorMes(
        total=actual.ventas,
        numero_ventas=actual.numero_ventas,
        variacion_pct=_variacion(actual.ventas, antes.ventas),
        meta=meta,
        meta_diaria=(meta / dias_mes).quantize(Decimal(1), ROUND_HALF_UP),
    )
    margen = None
    if ver_costos:
        margen = IndicadorMargenVentas(
            margen_pct=actual.margen_bruto_pct,
            objetivo_pct=empresa.margen_objetivo_pct,
            diferencia_pts=actual.margen_bruto_pct - empresa.margen_objetivo_pct,
            costo=actual.costo,
        )
    ticket_actual = actual.ventas / actual.numero_ventas if actual.numero_ventas else None
    ticket_antes = antes.ventas / antes.numero_ventas if antes.numero_ventas else None
    ticket = IndicadorTicket(
        promedio=ticket_actual.quantize(Decimal(1), ROUND_HALF_UP) if ticket_actual else None,
        variacion_pct=_variacion(ticket_actual, ticket_antes)
        if ticket_actual and ticket_antes
        else None,
    )

    primera = sesion.scalar(select(func.min(Venta.fecha)).where(CONFIRMADA))
    historico_ventas = (
        resultado.resultado_ventas(
            sesion, Periodo(primera.astimezone(resultado.BOGOTA).date(), dia)
        )
        if primera
        else None
    )
    pendiente_total = cartera.resumen(sesion).total
    historico = IndicadorHistorico(
        total=historico_ventas.ventas if historico_ventas else CERO,
        numero_ventas=historico_ventas.numero_ventas if historico_ventas else 0,
        primera_venta=primera.astimezone(resultado.BOGOTA).date() if primera else None,
        cobrado=(historico_ventas.ventas if historico_ventas else CERO) - pendiente_total,
        pendiente=pendiente_total,
    )

    # Conteo de cada pestaña y totales, con los mismos filtros que la lista
    condiciones = filtros(periodo.desde, periodo.hasta, medio_pago=medio_pago, buscar=buscar)
    unidas = select(Venta).outerjoin(CuentaPorCobrar, CuentaPorCobrar.venta_id == Venta.id)
    conteos = {
        s: sesion.scalar(select(func.count()).select_from(unidas.where(*condiciones, c).subquery()))
        or 0
        for s, c in CONDICION.items()
    }
    total_filtro, pendiente_filtro = sesion.execute(
        select(
            func.coalesce(func.sum(Venta.total), 0),
            func.coalesce(func.sum(func.greatest(CuentaPorCobrar.saldo, 0)), 0),
        )
        .outerjoin(CuentaPorCobrar, CuentaPorCobrar.venta_id == Venta.id)
        .where(CONFIRMADA, *condiciones)
    ).one()
    totales = TotalesFiltro(
        total=total_filtro, cobrado=total_filtro - pendiente_filtro, pendiente=pendiente_filtro
    )

    dias = ventas_por_dia(sesion, periodo)
    por_dia = [
        VentaDelDia(
            dia=periodo.desde + timedelta(d), total=dias.get(periodo.desde + timedelta(d), CERO)
        )
        for d in range((periodo.hasta - periodo.desde).days + 1)
    ]

    return PanoramaVentas(
        desde=periodo.desde,
        hasta=periodo.hasta,
        mes=mes,
        margen=margen,
        ticket=ticket,
        historico=historico,
        conteos={SituacionVenta(k): v for k, v in conteos.items()},
        totales=totales,
        por_dia=por_dia,
        medios=_medios(sesion, periodo),
        mejores_clientes=_mejores_clientes(sesion, periodo),
        avisos=_avisos(sesion, periodo, dia),
    )


def _en(periodo: Periodo) -> tuple[ColumnElement[bool], ColumnElement[bool]]:
    return Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin


def _medios(sesion: Session, periodo: Periodo) -> list[ParticipacionMedio]:
    """Cómo pagaron: cada medio de las ventas de contado, y lo fiado como «CREDITO»."""
    por_medio = sesion.execute(
        select(PagoVenta.medio_pago, func.sum(PagoVenta.valor))
        .join(Venta, Venta.id == PagoVenta.venta_id)
        .where(CONFIRMADA, *_en(periodo))
        .group_by(PagoVenta.medio_pago)
    ).all()
    fiado = sesion.scalar(
        select(func.coalesce(func.sum(CuentaPorCobrar.valor_inicial), 0))
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(CONFIRMADA, *_en(periodo))
    )
    valores = {str(m): v for m, v in por_medio}
    if fiado:
        valores["CREDITO"] = fiado
    total = sum(valores.values(), CERO)
    return sorted(
        (
            ParticipacionMedio(medio=m, valor=v, participacion_pct=porcentaje(v, total))
            for m, v in valores.items()
        ),
        key=lambda x: x.valor,
        reverse=True,
    )


def _mejores_clientes(sesion: Session, periodo: Periodo, cuantos: int = 5) -> list[MejorCliente]:
    filas = sesion.execute(
        select(
            Venta.cliente_id,
            func.max(Venta.cliente_nombre),
            func.count(Venta.id),
            func.sum(Venta.total).label("total"),
        )
        .where(CONFIRMADA, *_en(periodo))
        .group_by(Venta.cliente_id)
        .order_by(func.sum(Venta.total).desc())
        .limit(cuantos)
    ).all()
    return [MejorCliente(cliente_id=c, nombre=n, compras=k, total=t) for c, n, k, t in filas]


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _pesos(valor: Decimal) -> str:
    return "$" + f"{valor:,.0f}".replace(",", ".")


def _avisos(sesion: Session, periodo: Periodo, dia: date) -> list[AvisoVentas]:
    avisos: list[AvisoVentas] = []
    por_vencer = sesion.execute(
        select(func.count(), func.coalesce(func.sum(CuentaPorCobrar.saldo), 0)).where(
            cartera.PENDIENTE,
            CuentaPorCobrar.saldo > 0,
            CuentaPorCobrar.fecha_vencimiento >= dia,
            CuentaPorCobrar.fecha_vencimiento <= dia + timedelta(days=DIAS_POR_VENCER),
        )
    ).one()
    if por_vencer[0]:
        avisos.append(
            AvisoVentas(
                tipo="por_vencer",
                titulo=_plural(
                    por_vencer[0], "crédito vence esta semana", "créditos vencen esta semana"
                ),
                detalle=f"Total: {_pesos(por_vencer[1])}. Se recomienda un recordatorio antes del "
                "vencimiento.",
                accion="cobrar",
                enlace="/cartera",
            )
        )
    vencidas = sesion.execute(
        select(func.count(), func.coalesce(func.sum(CuentaPorCobrar.saldo), 0)).where(
            cartera.PENDIENTE, CuentaPorCobrar.saldo > 0, CuentaPorCobrar.fecha_vencimiento < dia
        )
    ).one()
    if vencidas[0]:
        avisos.append(
            AvisoVentas(
                tipo="vencidas",
                titulo=_plural(
                    vencidas[0], "venta a crédito ya venció", "ventas a crédito ya vencieron"
                ),
                detalle=f"Deben {_pesos(vencidas[1])} en total.",
                accion="cobrar",
                enlace="/cartera",
            )
        )
    con_descuento = sesion.scalar(
        select(func.count()).where(
            CONFIRMADA, *_en(periodo), Venta.descuento > Venta.subtotal * DESCUENTO_ALTO
        )
    )
    if con_descuento:
        avisos.append(
            AvisoVentas(
                tipo="descuento_alto",
                titulo=_plural(
                    con_descuento,
                    "venta con descuento mayor al 15%",
                    "ventas con descuento mayor al 15%",
                ),
                detalle="Revisar su justificación: reducen el margen del mes.",
                accion="ver",
                enlace="/ventas",
            )
        )
    primera_compra = (
        select(Venta.cliente_id, func.min(Venta.fecha).label("primera"))
        .where(CONFIRMADA)
        .group_by(Venta.cliente_id)
        .subquery()
    )
    nuevos = sesion.scalar(
        select(func.count()).where(
            primera_compra.c.primera >= periodo.inicio, primera_compra.c.primera < periodo.fin
        )
    )
    if nuevos:
        avisos.append(
            AvisoVentas(
                tipo="clientes_nuevos",
                titulo=_plural(
                    nuevos, "cliente nuevo en el periodo", "clientes nuevos en el periodo"
                ),
                detalle="Primera compra en el período: oportunidad para un mensaje de bienvenida.",
                accion="escribir",
                enlace="/clientes",
            )
        )
    return avisos
