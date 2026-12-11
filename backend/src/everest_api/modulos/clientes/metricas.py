"""Métricas de clientes calculadas desde las ventas y la cartera.

Nada se guarda precalculado: cada cifra sale de los documentos que la originan, así que
anular una venta corrige al instante el total, la ganancia y el segmento del cliente.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Row, Select, Subquery, case, cast, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import Abono, CuentaPorCobrar, EstadoCuenta
from everest_api.modulos.clientes import rfm
from everest_api.modulos.clientes.esquemas import (
    ClienteDestacado,
    EstadoCartera,
    IndicadoresClientes,
    MesFacturado,
    ProductoFavorito,
    ResumenCompras,
    SegmentoRFM,
)
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.terceros.servicio import CONSUMIDOR_FINAL
from everest_api.modulos.ventas.modelos import (
    DevolucionVenta,
    EstadoVenta,
    ItemDevolucionVenta,
    ItemVenta,
    Venta,
)

BOGOTA = ZoneInfo("America/Bogota")
CENTAVO = Decimal("0.01")
CERO = Decimal("0.00")

VALIDA = Venta.estado == EstadoVenta.CONFIRMADA

# Lo devuelto de cada venta. Las cifras del cliente son netas: un edredón devuelto deja de
# contar en lo que compró y en la ganancia que dejó
_DEVUELTO = (
    select(
        DevolucionVenta.venta_id,
        func.sum(DevolucionVenta.valor).label("valor"),
        func.sum(DevolucionVenta.valor - DevolucionVenta.iva - DevolucionVenta.costo).label(
            "ganancia"
        ),
    )
    .group_by(DevolucionVenta.venta_id)
    .subquery()
)
TOTAL_NETO = Venta.total - func.coalesce(_DEVUELTO.c.valor, 0)
# Ganancia: lo cobrado sin IVA menos el costo PEPS de lo que salió, neto de devoluciones
GANANCIA = Venta.total - Venta.iva - Venta.costo_total - func.coalesce(_DEVUELTO.c.ganancia, 0)


def hoy() -> date:
    return datetime.now(BOGOTA).date()


@dataclass(frozen=True)
class Agregado:
    numero_compras: int
    total: Decimal
    ganancia: Decimal
    primera: datetime | None
    ultima: datetime | None
    compras_ultimo_anio: int

    @property
    def dias_desde_ultima(self) -> int | None:
        return None if self.ultima is None else (hoy() - self.ultima.astimezone(BOGOTA).date()).days


SIN_COMPRAS = Agregado(0, CERO, CERO, None, None, 0)

# cliente, compras, total, ganancia, primera, última, compras del último año
type ConsultaAgregados = Select[uuid.UUID, int, Decimal, Decimal, datetime, datetime, int]
type FilaAgregado = Row[uuid.UUID, int, Decimal, Decimal, datetime, datetime, int]


def _consulta_agregados() -> ConsultaAgregados:
    hace_un_anio = datetime.now(BOGOTA) - timedelta(days=365)
    return (
        select(
            Venta.cliente_id,
            func.count(Venta.id).label("numero_compras"),
            func.sum(TOTAL_NETO).label("total"),
            func.sum(GANANCIA).label("ganancia"),
            func.min(Venta.fecha).label("primera"),
            func.max(Venta.fecha).label("ultima"),
            func.count(Venta.id).filter(Venta.fecha >= hace_un_anio).label("ultimo_anio"),
        )
        .outerjoin(_DEVUELTO, _DEVUELTO.c.venta_id == Venta.id)
        .where(VALIDA)
        .group_by(Venta.cliente_id)
    )


def agregados_subconsulta() -> Subquery:
    return _consulta_agregados().subquery()


def _a_agregado(fila: FilaAgregado) -> Agregado:
    return Agregado(
        numero_compras=fila.numero_compras,
        total=fila.total,
        ganancia=fila.ganancia,
        primera=fila.primera,
        ultima=fila.ultima,
        compras_ultimo_anio=fila.ultimo_anio,
    )


def agregados(sesion: Session, ids: list[uuid.UUID] | None = None) -> dict[uuid.UUID, Agregado]:
    consulta = _consulta_agregados()
    if ids is not None:
        consulta = consulta.where(Venta.cliente_id.in_(ids))
    return {fila.cliente_id: _a_agregado(fila) for fila in sesion.execute(consulta)}


def puntualidad(sesion: Session, ids: list[uuid.UUID] | None = None) -> dict[uuid.UUID, float]:
    """Proporción de créditos pagados a tiempo o todavía dentro del plazo.

    Un crédito cuenta como impuntual si se terminó de pagar después del vencimiento o si
    sigue con saldo y ya venció.
    """
    ultimo_abono = (
        select(Abono.cuenta_id, func.max(Abono.fecha).label("fecha"))
        .group_by(Abono.cuenta_id)
        .subquery()
    )
    pagado_el = cast(func.timezone("America/Bogota", ultimo_abono.c.fecha), Date)
    tarde = case(
        (CuentaPorCobrar.saldo == 0, pagado_el > CuentaPorCobrar.fecha_vencimiento),
        else_=CuentaPorCobrar.fecha_vencimiento < hoy(),
    )
    consulta = (
        select(
            CuentaPorCobrar.cliente_id,
            func.count().label("cuentas"),
            func.count().filter(tarde).label("tarde"),
        )
        .outerjoin(ultimo_abono, ultimo_abono.c.cuenta_id == CuentaPorCobrar.id)
        .where(CuentaPorCobrar.estado != EstadoCuenta.ANULADA)
        .group_by(CuentaPorCobrar.cliente_id)
    )
    if ids is not None:
        consulta = consulta.where(CuentaPorCobrar.cliente_id.in_(ids))
    return {f.cliente_id: 1 - f.tarde / f.cuentas for f in sesion.execute(consulta)}


def segmento_y_puntaje(
    agregado: Agregado, puntualidad_cliente: float | None
) -> tuple[SegmentoRFM, int | None]:
    dias = agregado.dias_desde_ultima
    return (
        rfm.segmentar(dias, agregado.compras_ultimo_anio),
        rfm.puntaje_fidelidad(dias, agregado.compras_ultimo_anio, puntualidad_cliente),
    )


def resumen_compras(agregado: Agregado, ver_costos: bool) -> ResumenCompras:
    n = agregado.numero_compras
    cada_cuantos = None
    if n >= 2 and agregado.primera and agregado.ultima:
        cada_cuantos = round((agregado.ultima - agregado.primera).days / (n - 1))
    margen = None
    if ver_costos and agregado.total:
        margen = (100 * agregado.ganancia / agregado.total).quantize(CENTAVO, ROUND_HALF_UP)
    return ResumenCompras(
        total_comprado=agregado.total,
        numero_compras=n,
        ticket_promedio=(agregado.total / n).quantize(CENTAVO, ROUND_HALF_UP) if n else None,
        primera_compra=agregado.primera,
        ultima_compra=agregado.ultima,
        dias_desde_ultima=agregado.dias_desde_ultima,
        cada_cuantos_dias=cada_cuantos,
        ganancia=agregado.ganancia if ver_costos else None,
        margen_pct=margen,
    )


def estado_cartera(
    sesion: Session, cliente: Tercero, puntualidad_cliente: float | None
) -> EstadoCartera:
    abiertas = list(
        sesion.scalars(
            select(CuentaPorCobrar).where(
                CuentaPorCobrar.cliente_id == cliente.id,
                CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE,
            )
        )
    )
    deuda = sum((c.saldo for c in abiertas), CERO)
    moras = [(hoy() - c.fecha_vencimiento).days for c in abiertas if c.fecha_vencimiento < hoy()]
    cupo = cliente.cupo_credito
    return EstadoCartera(
        saldo_a_favor=cartera.saldo_a_favor(sesion, cliente.id),
        deuda=deuda,
        cupo_credito=cupo,
        cupo_disponible=None if cupo is None else max(cupo - deuda, CERO),
        cuentas_vencidas=len(moras),
        mayor_mora_dias=max(moras, default=0),
        puntualidad_pct=None if puntualidad_cliente is None else round(100 * puntualidad_cliente),
    )


def facturacion_mensual(
    sesion: Session, cliente_id: uuid.UUID, ver_costos: bool, meses: int = 12
) -> list[MesFacturado]:
    """Los últimos `meses` meses en hora de Bogotá, con ceros donde no hubo compras."""
    inicio = hoy().replace(day=1)
    for _ in range(meses - 1):
        inicio = (inicio - timedelta(days=1)).replace(day=1)

    mes = func.to_char(func.timezone("America/Bogota", Venta.fecha), "YYYY-MM")
    filas = sesion.execute(
        select(mes.label("mes"), func.sum(TOTAL_NETO), func.sum(GANANCIA))
        .outerjoin(_DEVUELTO, _DEVUELTO.c.venta_id == Venta.id)
        .where(
            VALIDA,
            Venta.cliente_id == cliente_id,
            Venta.fecha >= datetime.combine(inicio, datetime.min.time(), BOGOTA),
        )
        .group_by(mes)
    )
    por_mes = {f[0]: (f[1], f[2]) for f in filas}

    resultado = []
    actual = inicio
    for _ in range(meses):
        clave = actual.strftime("%Y-%m")
        total, ganancia = por_mes.get(clave, (CERO, CERO))
        resultado.append(
            MesFacturado(mes=clave, total=total, ganancia=ganancia if ver_costos else None)
        )
        actual = (actual + timedelta(days=32)).replace(day=1)
    return resultado


def productos_favoritos(
    sesion: Session, cliente_id: uuid.UUID, limite: int = 5
) -> list[ProductoFavorito]:
    devuelto = (
        select(
            ItemDevolucionVenta.item_venta_id,
            func.sum(ItemDevolucionVenta.cantidad).label("unidades"),
            func.sum(ItemDevolucionVenta.valor).label("valor"),
        )
        .group_by(ItemDevolucionVenta.item_venta_id)
        .subquery()
    )
    unidades = func.sum(ItemVenta.cantidad - func.coalesce(devuelto.c.unidades, 0))
    total = func.sum(ItemVenta.total - func.coalesce(devuelto.c.valor, 0))
    filas = sesion.execute(
        select(ItemVenta.sku, func.max(ItemVenta.descripcion), unidades, total)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .outerjoin(devuelto, devuelto.c.item_venta_id == ItemVenta.id)
        .where(VALIDA, Venta.cliente_id == cliente_id)
        .group_by(ItemVenta.sku)
        .having(unidades > 0)
        .order_by(unidades.desc(), ItemVenta.sku)
        .limit(limite)
    )
    return [ProductoFavorito(sku=f[0], descripcion=f[1], unidades=f[2], total=f[3]) for f in filas]


def indicadores(sesion: Session) -> IndicadoresClientes:
    clientes = list(
        sesion.execute(
            select(Tercero.id, Tercero.nombre, Tercero.creado_en).where(
                Tercero.es_cliente.is_(True),
                Tercero.activo.is_(True),
                # Las ventas de mostrador no son un cliente real: no cuentan en el CRM
                Tercero.numero_documento.is_distinct_from(CONSUMIDOR_FINAL),
            )
        )
    )
    por_cliente = agregados(sesion)
    pagos = puntualidad(sesion)
    inicio_mes = datetime.combine(hoy().replace(day=1), datetime.min.time(), BOGOTA)

    conteo = dict.fromkeys(SegmentoRFM, 0)
    con_compras = []
    for cliente in clientes:
        agregado = por_cliente.get(cliente.id, SIN_COMPRAS)
        segmento, _ = segmento_y_puntaje(agregado, pagos.get(cliente.id))
        conteo[segmento] += 1
        if agregado.numero_compras:
            con_compras.append((cliente, agregado))

    total_vendido = sum((a.total for _, a in con_compras), CERO)
    recompran = sum(1 for _, a in con_compras if a.numero_compras >= 2)
    top = sorted(con_compras, key=lambda par: par[1].total, reverse=True)[:10]
    return IndicadoresClientes(
        total_activos=len(clientes),
        nuevos_del_mes=sum(1 for c in clientes if c.creado_en >= inicio_mes),
        valor_promedio=(
            (total_vendido / len(con_compras)).quantize(CENTAVO, ROUND_HALF_UP)
            if con_compras
            else CERO
        ),
        en_riesgo=conteo[SegmentoRFM.EN_RIESGO] + conteo[SegmentoRFM.PERDIDOS],
        retencion_pct=round(100 * recompran / len(con_compras)) if con_compras else 0,
        top_10=[ClienteDestacado(id=c.id, nombre=c.nombre, total_comprado=a.total) for c, a in top],
        por_segmento=conteo,
    )
