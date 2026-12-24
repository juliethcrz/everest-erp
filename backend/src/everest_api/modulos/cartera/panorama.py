"""Lo que necesita la pantalla de cartera (pantalla 5): quién debe y en qué estado, la
antigüedad de lo que se debe, lo que vence pronto y lo que se ha recaudado.

Todo sale de las cuentas pendientes y de los recibos no eliminados, las mismas fuentes que
usan los abonos y el tablero.
"""

import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.modulos.cartera.esquemas import (
    DeudorCartera,
    EstadoDeudor,
    PaginaDeudores,
    PanoramaCartera,
    ProximoVencimiento,
    RecaudoDelDia,
    SaldoPorTramo,
    TramoDeMora,
)
from everest_api.modulos.cartera.modelos import CuentaPorCobrar, ReciboPago
from everest_api.modulos.cartera.servicio import BOGOTA, PENDIENTE, hoy, listar_recibos
from everest_api.modulos.finanzas.resultado import Periodo, porcentaje
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import Venta

CERO = Decimal("0.00")
DIAS_POR_VENCER = 7
TRAMOS = [
    (TramoDeMora.HASTA_30, 30),
    (TramoDeMora.HASTA_60, 60),
    (TramoDeMora.HASTA_90, 90),
]


def _consulta(dia: date) -> tuple[Select[Any], dict[str, Any]]:
    """Una fila por cliente con deuda: cuánto debe, cuánto está vencido y cuánto vence ya."""
    limite = dia + timedelta(days=DIAS_POR_VENCER)
    vence = CuentaPorCobrar.fecha_vencimiento
    ultimo_abono = (
        select(ReciboPago.cliente_id, func.max(ReciboPago.fecha).label("ultimo"))
        .where(ReciboPago.eliminado_en.is_(None))
        .group_by(ReciboPago.cliente_id)
        .subquery()
    )
    por_cliente = (
        select(
            CuentaPorCobrar.cliente_id,
            func.sum(CuentaPorCobrar.saldo).label("deuda"),
            func.sum(case((vence < dia, CuentaPorCobrar.saldo), else_=0)).label("vencido"),
            func.sum(
                case(((vence >= dia) & (vence <= limite), CuentaPorCobrar.saldo), else_=0)
            ).label("por_vencer"),
            func.count().label("cuentas"),
            func.min(vence).label("primer_vencimiento"),
        )
        .where(PENDIENTE)
        .group_by(CuentaPorCobrar.cliente_id)
        .subquery()
    )
    estado = case(
        (por_cliente.c.vencido > 0, EstadoDeudor.MORA.value),
        (por_cliente.c.por_vencer > 0, EstadoDeudor.POR_VENCER.value),
        else_=EstadoDeudor.AL_DIA.value,
    )
    consulta = (
        select(
            Tercero.id,
            Tercero.nombre,
            Tercero.celular,
            Tercero.autoriza_tratamiento_datos,
            por_cliente.c.deuda,
            por_cliente.c.vencido,
            por_cliente.c.por_vencer,
            por_cliente.c.cuentas,
            por_cliente.c.primer_vencimiento,
            estado.label("estado"),
            ultimo_abono.c.ultimo,
        )
        .join(por_cliente, por_cliente.c.cliente_id == Tercero.id)
        .outerjoin(ultimo_abono, ultimo_abono.c.cliente_id == Tercero.id)
    )
    return consulta, {"estado": estado, "por_cliente": por_cliente}


def listar(
    sesion: Session,
    buscar: str | None,
    filtro: EstadoDeudor | None,
    limite: int,
    desplazamiento: int,
) -> PaginaDeudores:
    dia = hoy().date()
    consulta, c = _consulta(dia)
    if buscar:
        consulta = consulta.where(
            contiene(Tercero.nombre, buscar) | contiene(Tercero.celular, buscar)
        )
    base = consulta.subquery()
    fila = sesion.execute(
        select(
            func.count(),
            *(func.count().filter(base.c.estado == e.value) for e in EstadoDeudor),
        ).select_from(base)
    ).one()
    conteos = dict(zip(EstadoDeudor, fila[1:], strict=True))
    if filtro:
        consulta = consulta.where(c["estado"] == filtro.value)
    filas = sesion.execute(
        # Primero quien lleva más tiempo en mora; después lo que vence más pronto
        consulta.order_by(c["por_cliente"].c.primer_vencimiento, Tercero.nombre)
        .limit(limite)
        .offset(desplazamiento)
    )
    return PaginaDeudores(
        elementos=[
            DeudorCartera(
                cliente_id=f.id,
                nombre=f.nombre,
                celular=f.celular,
                autoriza_tratamiento_datos=f.autoriza_tratamiento_datos,
                deuda=f.deuda,
                vencido=f.vencido,
                por_vencer=f.por_vencer,
                cuentas=f.cuentas,
                proximo_vencimiento=f.primer_vencimiento,
                dias_mora=max((dia - f.primer_vencimiento).days, 0),
                estado=EstadoDeudor(f.estado),
                ultimo_abono=f.ultimo,
            )
            for f in filas
        ],
        total=conteos[filtro] if filtro else fila[0],
        todos=fila[0],
        conteos=conteos,
    )


def _tramo(dias_vencida: int) -> TramoDeMora:
    if dias_vencida <= 0:
        return TramoDeMora.AL_DIA
    for tramo, hasta in TRAMOS:
        if dias_vencida <= hasta:
            return tramo
    return TramoDeMora.MAS_DE_90


def _recaudado(sesion: Session, desde: datetime, hasta: datetime) -> tuple[Decimal, int]:
    valor, recibos = sesion.execute(
        select(func.coalesce(func.sum(ReciboPago.valor), 0), func.count()).where(
            ReciboPago.eliminado_en.is_(None),
            ReciboPago.fecha >= desde,
            ReciboPago.fecha < hasta,
        )
    ).one()
    return Decimal(valor), recibos


def panorama(sesion: Session) -> PanoramaCartera:
    ahora = hoy()
    dia = ahora.date()
    filas = sesion.execute(
        select(CuentaPorCobrar, Venta.numero, Tercero.id, Tercero.nombre)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .join(Tercero, Tercero.id == CuentaPorCobrar.cliente_id)
        .where(PENDIENTE)
        .order_by(CuentaPorCobrar.fecha_vencimiento)
    ).all()

    valores: dict[TramoDeMora, Decimal] = dict.fromkeys(TramoDeMora, CERO)
    cuentas: dict[TramoDeMora, int] = dict.fromkeys(TramoDeMora, 0)
    total = vencido = por_vencer = CERO
    en_mora: set[uuid.UUID] = set()
    for cuenta, _, cliente_id, _ in filas:
        atraso = (dia - cuenta.fecha_vencimiento).days
        tramo = _tramo(atraso)
        valores[tramo] += cuenta.saldo
        cuentas[tramo] += 1
        total += cuenta.saldo
        if atraso > 0:
            vencido += cuenta.saldo
            en_mora.add(cliente_id)
        elif -atraso <= DIAS_POR_VENCER:
            por_vencer += cuenta.saldo

    # El mes en curso hasta hoy contra el mismo tramo del mes anterior
    mes = Periodo(dia.replace(day=1), dia)
    anterior = mes.mes_anterior()
    comparable = Periodo(anterior.desde, min(anterior.desde + (dia - mes.desde), anterior.hasta))
    recaudado, recibos = _recaudado(sesion, mes.inicio, mes.fin)
    antes, _ = _recaudado(sesion, comparable.inicio, comparable.fin)

    desde = datetime.combine(dia - timedelta(days=29), time.min, BOGOTA)
    dia_local = func.date(func.timezone("America/Bogota", ReciboPago.fecha))
    por_dia: dict[date, Decimal] = {
        d: Decimal(v)
        for d, v in sesion.execute(
            select(dia_local, func.sum(ReciboPago.valor))
            .where(ReciboPago.eliminado_en.is_(None), ReciboPago.fecha >= desde)
            .group_by(dia_local)
        )
    }

    proximos = [
        ProximoVencimiento(
            cliente_id=cliente_id,
            nombre=nombre,
            venta_numero=numero,
            saldo=cuenta.saldo,
            vence=cuenta.fecha_vencimiento,
            dias=(cuenta.fecha_vencimiento - dia).days,
        )
        for cuenta, numero, cliente_id, nombre in filas
        if cuenta.fecha_vencimiento >= dia
    ][:6]

    clientes = {cliente_id for _, _, cliente_id, _ in filas}
    recientes, _ = listar_recibos(sesion, None, False, 5, 0)
    return PanoramaCartera(
        total=total,
        vencido=vencido,
        por_vencer_7_dias=por_vencer,
        clientes_con_deuda=len(clientes),
        clientes_en_mora=len(en_mora),
        recaudado_mes=recaudado,
        recibos_mes=recibos,
        recaudado_variacion_pct=porcentaje(recaudado - antes, antes) if antes else None,
        antiguedad=[
            SaldoPorTramo(tramo=t, valor=valores[t], cuentas=cuentas[t]) for t in TramoDeMora
        ],
        recaudo_por_dia=[
            RecaudoDelDia(dia=d, total=Decimal(por_dia.get(d, 0)))
            for d in (dia - timedelta(days=29 - i) for i in range(30))
        ],
        proximos_vencimientos=proximos,
        recibos_recientes=recientes,
    )
