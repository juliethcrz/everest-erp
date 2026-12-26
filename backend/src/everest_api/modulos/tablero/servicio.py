"""El tablero: el estado del negocio de un vistazo (RF-058 a RF-060, RF-083 y RF-084).

No calcula cifras propias: las toma del resultado del periodo, de la cartera y del CRM,
para que el tablero nunca diga algo distinto de las demás pantallas.
"""

import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, Date, Subquery, cast, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.clientes import metricas
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, Periodo, porcentaje
from everest_api.modulos.gastos import servicio as gastos
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.tablero.esquemas import (
    AvanceEquilibrio,
    IndicadorCaja,
    IndicadorCartera,
    IndicadorMargen,
    IndicadorVentas,
    MesCaja,
    MesVentas,
    MetaDelMes,
    ParticipacionCategoria,
    ProductoQueMueve,
    PuntoSerie,
    Resumen,
    Segmentacion,
    Territorio,
    TipoPeriodo,
    VentasDepartamento,
    VentasMunicipio,
)
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.territorio.modelos import Departamento, Municipio
from everest_api.modulos.ventas.modelos import (
    DevolucionVenta,
    EstadoVenta,
    ItemDevolucionVenta,
    ItemVenta,
    Venta,
)

VALIDA = Venta.estado == EstadoVenta.CONFIRMADA
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def hoy() -> date:
    return datetime.now(BOGOTA).date()


def periodo_de(tipo: TipoPeriodo, dia: date | None = None) -> Periodo:
    """El periodo hasta hoy: el mes va del 1 a hoy, la semana del lunes a hoy."""
    dia = dia or hoy()
    if tipo == TipoPeriodo.HOY:
        return Periodo(dia, dia)
    if tipo == TipoPeriodo.SEMANA:
        return Periodo(dia - timedelta(days=dia.weekday()), dia)
    if tipo == TipoPeriodo.MES:
        return Periodo(dia.replace(day=1), dia)
    return Periodo(dia.replace(month=1, day=1), dia)


def _comparable(tipo: TipoPeriodo, periodo: Periodo) -> Periodo:
    """El mismo tramo del periodo anterior: del 1 al 11 de noviembre contra el 1 al 11 de
    diciembre, no contra noviembre completo."""
    if tipo == TipoPeriodo.MES:
        inicio = periodo.mes_anterior().desde
        fin_mes = periodo.mes_anterior().hasta
        return Periodo(inicio, min(inicio + (periodo.hasta - periodo.desde), fin_mes))
    if tipo == TipoPeriodo.ANIO:
        inicio = periodo.desde.replace(year=periodo.desde.year - 1)
        return Periodo(inicio, periodo.hasta.replace(year=periodo.hasta.year - 1))
    return periodo.anterior()


def ventas_por_dia(sesion: Session, periodo: Periodo) -> dict[date, Decimal]:
    dia_venta = cast(func.timezone("America/Bogota", Venta.fecha), Date)
    dia_devolucion = cast(func.timezone("America/Bogota", DevolucionVenta.fecha), Date)
    vendido = sesion.execute(
        select(dia_venta, func.sum(Venta.total))
        .where(VALIDA, Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin)
        .group_by(dia_venta)
    ).all()
    devuelto = sesion.execute(
        select(dia_devolucion, func.sum(DevolucionVenta.valor))
        .join(Venta, Venta.id == DevolucionVenta.venta_id)
        .where(VALIDA, DevolucionVenta.fecha >= periodo.inicio, DevolucionVenta.fecha < periodo.fin)
        .group_by(dia_devolucion)
    ).all()
    dias: dict[date, Decimal] = defaultdict(lambda: CERO)
    for dia, valor in vendido:
        dias[dia] += valor
    for dia, valor in devuelto:
        dias[dia] -= valor
    return dias


def _serie(sesion: Session, tipo: TipoPeriodo, periodo: Periodo) -> list[PuntoSerie]:
    if tipo == TipoPeriodo.ANIO:
        return [
            PuntoSerie(
                etiqueta=MESES[m - 1],
                valor=resultado.resultado_ventas(sesion, Periodo.mes(periodo.desde.year, m)).ventas,
            )
            for m in range(1, periodo.hasta.month + 1)
        ]
    # Hoy se compara con los seis días anteriores para que la línea tenga forma
    rango = (
        Periodo(periodo.hasta - timedelta(days=6), periodo.hasta)
        if tipo == TipoPeriodo.HOY
        else periodo
    )
    dias = ventas_por_dia(sesion, rango)
    total = (rango.hasta - rango.desde).days + 1
    return [
        PuntoSerie(
            etiqueta=(rango.desde + timedelta(d)).isoformat(),
            valor=dias.get(rango.desde + timedelta(d), CERO),
        )
        for d in range(total)
    ]


def meta_del_mes(sesion: Session, dia: date) -> MetaDelMes:
    meta = obtener_empresa(sesion).meta_ventas_mensual
    mes = Periodo.mes(dia.year, dia.month)
    vendido = resultado.resultado_ventas(sesion, Periodo(mes.desde, dia))
    dias_corridos = dia.day
    dias_restantes = (mes.hasta - dia).days
    falta = max(meta - vendido.ventas, CERO)
    ticket = vendido.ventas / vendido.numero_ventas if vendido.numero_ventas else None
    return MetaDelMes(
        meta=meta,
        vendido=vendido.ventas,
        avance_pct=porcentaje(vendido.ventas, meta),
        falta=falta,
        dias_restantes=dias_restantes,
        ritmo_necesario_diario=(falta / dias_restantes).quantize(Decimal(1), ROUND_HALF_UP)
        if dias_restantes
        else None,
        ritmo_actual_diario=(vendido.ventas / dias_corridos).quantize(Decimal(1), ROUND_HALF_UP),
        ventas_que_faltan=math.ceil(falta / ticket) if ticket else None,
    )


def resumen(sesion: Session, tipo: TipoPeriodo, ver_costos: bool) -> Resumen:
    dia = hoy()
    periodo = periodo_de(tipo, dia)
    actual = resultado.resultado_ventas(sesion, periodo)
    anterior = resultado.resultado_ventas(sesion, _comparable(tipo, periodo))
    caja = resultado.flujo_de_caja(sesion, periodo)
    estado_cartera = cartera.resumen(sesion)
    cuentas, vencidas = sesion.execute(
        select(
            func.count(),
            func.count().filter(CuentaPorCobrar.fecha_vencimiento < dia),
        ).where(cartera.PENDIENTE)
    ).one()

    margen = equilibrio_del_mes = None
    if ver_costos:
        objetivo = obtener_empresa(sesion).margen_objetivo_pct
        margen = IndicadorMargen(
            margen_pct=actual.margen_bruto_pct,
            objetivo_pct=objetivo,
            diferencia_pts=actual.margen_bruto_pct - objetivo,
        )
        mes = resultado.resultado_ventas(sesion, Periodo(dia.replace(day=1), dia))
        equilibrio = resultado.punto_de_equilibrio(gastos.total_fijos(sesion), mes.margen_bruto_pct)
        falta = max(equilibrio - mes.ventas, CERO) if equilibrio else None
        ticket = mes.ventas / mes.numero_ventas if mes.numero_ventas else None
        equilibrio_del_mes = AvanceEquilibrio(
            punto_de_equilibrio=equilibrio,
            ventas=mes.ventas,
            cubierto_pct=porcentaje(mes.ventas, equilibrio) if equilibrio else None,
            falta=falta,
            ventas_que_faltan=math.ceil(falta / ticket) if falta and ticket else None,
        )

    return Resumen(
        periodo=tipo,
        desde=periodo.desde,
        hasta=periodo.hasta,
        ventas=IndicadorVentas(
            total=actual.ventas,
            numero_ventas=actual.numero_ventas,
            variacion_pct=porcentaje(actual.ventas - anterior.ventas, anterior.ventas)
            if anterior.ventas
            else None,
            serie=_serie(sesion, tipo, periodo),
        ),
        caja=IndicadorCaja(entro=caja.entro, salio=caja.salio, neto=caja.neto),
        margen=margen,
        cartera=IndicadorCartera(
            pendiente=estado_cartera.total,
            cuentas_activas=cuentas,
            cuentas_vencidas=vencidas,
            en_mora=estado_cartera.vencido,
        ),
        equilibrio=equilibrio_del_mes,
        meta=meta_del_mes(sesion, dia),
    )


def _ultimos_meses(meses: int) -> list[Periodo]:
    actual = Periodo.mes(hoy().year, hoy().month)
    periodos = [actual]
    for _ in range(meses - 1):
        periodos.insert(0, periodos[0].mes_anterior())
    return periodos


def historial(sesion: Session, meses: int, ver_costos: bool) -> list[MesVentas]:
    meta = obtener_empresa(sesion).meta_ventas_mensual
    salida = []
    for periodo in _ultimos_meses(meses):
        datos = resultado.resultado_ventas(sesion, periodo)
        salida.append(
            MesVentas(
                mes=periodo.desde.strftime("%Y-%m"),
                ventas=datos.ventas,
                margen_pct=datos.margen_bruto_pct if ver_costos else None,
                meta=meta,
            )
        )
    return salida


def flujo_mensual(sesion: Session, meses: int) -> list[MesCaja]:
    salida = []
    for periodo in _ultimos_meses(meses):
        caja = resultado.flujo_de_caja(sesion, periodo)
        salida.append(
            MesCaja(
                mes=periodo.desde.strftime("%Y-%m"),
                entro=caja.entro,
                salio=caja.salio,
                neto=caja.neto,
            )
        )
    return salida


def _neto_por_item() -> tuple[Subquery, ColumnElement[int], ColumnElement[Decimal]]:
    devuelto = (
        select(
            ItemDevolucionVenta.item_venta_id,
            func.sum(ItemDevolucionVenta.cantidad).label("unidades"),
            func.sum(ItemDevolucionVenta.valor).label("valor"),
        )
        .group_by(ItemDevolucionVenta.item_venta_id)
        .subquery()
    )
    unidades = ItemVenta.cantidad - func.coalesce(devuelto.c.unidades, 0)
    valor = ItemVenta.total - func.coalesce(devuelto.c.valor, 0)
    return devuelto, unidades, valor


def mezcla_categorias(sesion: Session, tipo: TipoPeriodo) -> list[ParticipacionCategoria]:
    periodo = periodo_de(tipo)
    devuelto, _, valor = _neto_por_item()
    filas = sesion.execute(
        select(Categoria.nombre, func.sum(valor))
        .select_from(ItemVenta)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .outerjoin(devuelto, devuelto.c.item_venta_id == ItemVenta.id)
        .join(Variante, Variante.id == ItemVenta.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(VALIDA, Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin)
        .group_by(Categoria.nombre)
        .order_by(func.sum(valor).desc())
    ).all()
    total = sum((f[1] for f in filas), CERO)
    return [
        ParticipacionCategoria(categoria=n, ventas=v, participacion_pct=porcentaje(v, total))
        for n, v in filas
    ]


def productos_que_mueven(sesion: Session, tipo: TipoPeriodo, limite: int) -> list[ProductoQueMueve]:
    periodo = periodo_de(tipo)
    devuelto, unidades, valor = _neto_por_item()
    filas = sesion.execute(
        select(
            ItemVenta.variante_id,
            func.max(ItemVenta.sku),
            func.max(ItemVenta.descripcion),
            func.sum(unidades),
            func.sum(valor),
        )
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .outerjoin(devuelto, devuelto.c.item_venta_id == ItemVenta.id)
        .where(VALIDA, Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin)
        .group_by(ItemVenta.variante_id)
        .having(func.sum(unidades) > 0)
        .order_by(func.sum(valor).desc())
        .limit(limite)
    ).all()
    total = resultado.resultado_ventas(sesion, periodo).ventas
    ids = [f[0] for f in filas]
    stock = dict(
        sesion.execute(
            select(Lote.variante_id, func.sum(Lote.cantidad_disponible))
            .where(Lote.variante_id.in_(ids))
            .group_by(Lote.variante_id)
        ).all()
    )
    minimos = dict(
        sesion.execute(select(Variante.id, Variante.stock_minimo).where(Variante.id.in_(ids))).all()
    )
    salida = []
    for variante_id, sku, descripcion, n, v in filas:
        existencias = int(stock.get(variante_id, 0))
        estado = (
            "AGOTADO"
            if existencias == 0
            else "BAJO"
            if existencias <= minimos.get(variante_id, 0)
            else "OK"
        )
        salida.append(
            ProductoQueMueve(
                variante_id=variante_id,
                sku=sku,
                descripcion=descripcion,
                unidades=n,
                ventas=v,
                participacion_pct=porcentaje(v, total),
                stock=existencias,
                estado_stock=estado,
            )
        )
    return salida


def territorio(sesion: Session, tipo: TipoPeriodo | None) -> Territorio:
    """Dónde está comprando Colombia (RF-083 y RF-084).

    La venta se ubica por el municipio del cliente. Sin periodo, es toda la historia: el
    mapa de la expansión del negocio.
    """
    filtros = [VALIDA]
    if tipo is not None:
        periodo = periodo_de(tipo)
        filtros += [Venta.fecha >= periodo.inicio, Venta.fecha < periodo.fin]
    devuelto = (
        select(DevolucionVenta.venta_id, func.sum(DevolucionVenta.valor).label("valor"))
        .group_by(DevolucionVenta.venta_id)
        .subquery()
    )
    neto = Venta.total - func.coalesce(devuelto.c.valor, 0)
    filas = sesion.execute(
        select(
            Municipio.codigo,
            Municipio.nombre,
            Municipio.departamento_codigo,
            Departamento.nombre,
            Municipio.latitud,
            Municipio.longitud,
            func.sum(neto),
            func.count(func.distinct(Venta.cliente_id)),
            func.min(Venta.fecha),
        )
        .select_from(Venta)
        .outerjoin(devuelto, devuelto.c.venta_id == Venta.id)
        .join(Tercero, Tercero.id == Venta.cliente_id)
        .join(Municipio, Municipio.codigo == Tercero.municipio_codigo)
        .join(Departamento, Departamento.codigo == Municipio.departamento_codigo)
        .where(*filtros)
        .group_by(Municipio.codigo, Departamento.nombre)
        .order_by(func.sum(neto).desc())
    ).all()
    municipios = [
        VentasMunicipio(
            codigo=f[0],
            nombre=f[1],
            departamento_codigo=f[2],
            departamento=f[3],
            latitud=f[4],
            longitud=f[5],
            ventas=f[6],
            clientes=f[7],
            primera_venta=f[8],
        )
        for f in filas
    ]
    departamentos: dict[str, VentasDepartamento] = {}
    for m in municipios:
        actual = departamentos.get(m.departamento_codigo)
        departamentos[m.departamento_codigo] = VentasDepartamento(
            codigo=m.departamento_codigo,
            nombre=m.departamento,
            ventas=(actual.ventas if actual else CERO) + m.ventas,
            clientes=(actual.clientes if actual else 0) + m.clientes,
        )
    sin_municipio = (
        sesion.scalar(
            select(func.count()).where(
                Tercero.es_cliente.is_(True),
                Tercero.activo.is_(True),
                Tercero.municipio_codigo.is_(None),
            )
        )
        or 0
    )
    return Territorio(
        departamentos_con_ventas=len(departamentos),
        total_departamentos=sesion.scalar(select(func.count()).select_from(Departamento)) or 0,
        municipios_con_ventas=len(municipios),
        total_municipios=sesion.scalar(select(func.count()).select_from(Municipio)) or 0,
        clientes_sin_municipio=sin_municipio,
        por_departamento=sorted(departamentos.values(), key=lambda d: d.ventas, reverse=True),
        por_municipio=municipios,
    )


def segmentacion(sesion: Session) -> Segmentacion:
    indicadores = metricas.indicadores(sesion)
    return Segmentacion(
        total_clientes=indicadores.total_activos, por_segmento=indicadores.por_segmento
    )
