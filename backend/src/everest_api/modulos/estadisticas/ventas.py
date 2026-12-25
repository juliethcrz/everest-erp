"""Pulso del período, evolución mes a mes, cierre del año y estacionalidad."""

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.estadisticas.comun import (
    VALIDA,
    ItemNeto,
    cifra,
    describir,
    en,
    porcentaje_comparado,
    redondo,
    variacion,
)
from everest_api.modulos.estadisticas.esquemas import (
    CierreDelAnio,
    Estacionalidad,
    EstacionalidadCategoria,
    Evolucion,
    MesEvolucion,
    Pulso,
)
from everest_api.modulos.estadisticas.periodo import Rango, primera_venta, sumar_meses
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import (
    DevolucionVenta,
    ItemDevolucionVenta,
    ItemVenta,
    Venta,
)

MESES_DE_ANTICIPACION = 2  # Pedir dos meses antes del pico: llega con tiempo de exhibirlo


def _unidades(sesion: Session, periodo: Periodo) -> int:
    """Lo que salió en el período menos lo que volvió en el período (misma regla que las ventas)."""
    vendidas = sesion.scalar(
        select(func.coalesce(func.sum(ItemVenta.cantidad), 0))
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .where(VALIDA, *en(periodo))
    )
    devueltas = sesion.scalar(
        select(func.coalesce(func.sum(ItemDevolucionVenta.cantidad), 0))
        .join(DevolucionVenta, DevolucionVenta.id == ItemDevolucionVenta.devolucion_id)
        .join(Venta, Venta.id == DevolucionVenta.venta_id)
        .where(
            VALIDA,
            DevolucionVenta.fecha >= periodo.inicio,
            DevolucionVenta.fecha < periodo.fin,
        )
    )
    return int(vendidas or 0) - int(devueltas or 0)


def _ticket(datos: resultado.ResultadoVentas) -> Decimal:
    return redondo(datos.ventas / datos.numero_ventas) if datos.numero_ventas else CERO


def pulso(sesion: Session, rango: Rango) -> Pulso:
    actual = resultado.resultado_ventas(sesion, rango.periodo)
    antes = resultado.resultado_ventas(sesion, rango.comparable) if rango.comparable else None
    unidades = _unidades(sesion, rango.periodo)
    gastos = resultado.gastos(sesion, rango.periodo)
    registradas = sesion.scalar(
        select(func.count()).where(Tercero.es_cliente.is_(True), Tercero.activo.is_(True))
    )
    return Pulso(
        periodo=describir(rango),
        ventas=cifra(actual.ventas, antes.ventas if antes else None),
        ganancia_bruta=cifra(actual.ganancia_bruta, antes.ganancia_bruta if antes else None),
        margen_bruto_pct=porcentaje_comparado(
            actual.margen_bruto_pct, antes.margen_bruto_pct if antes else None
        ),
        ticket_promedio=cifra(_ticket(actual), _ticket(antes) if antes else None),
        numero_ventas=cifra(
            Decimal(actual.numero_ventas), Decimal(antes.numero_ventas) if antes else None
        ),
        clientes=cifra(Decimal(actual.clientes), Decimal(antes.clientes) if antes else None),
        clientes_registradas=registradas or 0,
        unidades=unidades,
        unidades_por_venta=(
            (Decimal(unidades) / actual.numero_ventas).quantize(Decimal("0.1"), ROUND_HALF_UP)
            if actual.numero_ventas
            else None
        ),
        gastos=gastos,
        resultado=actual.ganancia_bruta - gastos,
    )


def _ventas_dias(sesion: Session, desde: date, hasta: date) -> Decimal:
    if hasta < desde:
        return CERO
    return resultado.resultado_ventas(sesion, Periodo(desde, hasta)).ventas


def _cierre(sesion: Session, ultimo: date, meses: list[MesEvolucion]) -> CierreDelAnio:
    anio = ultimo.year
    fin_anio = date(anio, 12, 31)
    acumulado = _ventas_dias(sesion, date(anio, 1, 1), ultimo)
    corridos = (ultimo - date(anio, 1, 1)).days + 1
    dias_del_anio = (fin_anio - date(anio, 1, 1)).days + 1
    a_este_ritmo = redondo(acumulado * dias_del_anio / corridos)

    # El año pasado dice cuánto pesa lo que falta: si octubre a diciembre fueron el 30 %
    # del año, el cierre no es una línea recta
    anterior_total = _ventas_dias(sesion, date(anio - 1, 1, 1), date(anio - 1, 12, 31))
    mismo_tramo = _ventas_dias(sesion, date(anio - 1, 1, 1), sumar_meses(ultimo, -12))
    tiene_historia = (primera_venta(sesion) or ultimo) <= date(anio - 1, 1, 31)
    con_temporada = (
        redondo(acumulado * anterior_total / mismo_tramo)
        if tiene_historia and mismo_tramo and ultimo < fin_anio
        else None
    )
    diciembre = _ventas_dias(sesion, date(anio - 1, 12, 1), date(anio - 1, 12, 31))
    return CierreDelAnio(
        anio=anio,
        acumulado=acumulado,
        dias_corridos=corridos,
        a_este_ritmo=a_este_ritmo if ultimo < fin_anio else acumulado,
        con_temporada=con_temporada,
        peso_diciembre_pct=porcentaje(diciembre, anterior_total) if anterior_total else None,
        meses_sobre_meta=sum(
            1
            for m in meses
            if m.mes.startswith(str(anio)) and not m.en_curso and m.cumplimiento_pct >= 100
        ),
    )


def evolucion(sesion: Session, ancla: date, meses: int = 12) -> Evolucion:
    """Los últimos `meses` hasta el mes elegido, con tres meses más atrás para comparar."""
    dia = hoy()
    meta = obtener_empresa(sesion).meta_ventas_mensual
    inicio = sumar_meses(ancla, -(meses - 1 + 3))
    datos: list[tuple[Periodo, resultado.ResultadoVentas, bool]] = []
    for i in range(meses + 3):
        primero = sumar_meses(inicio, i)
        completo = Periodo.mes(primero.year, primero.month)
        en_curso = completo.desde <= dia <= completo.hasta
        periodo = Periodo(completo.desde, min(completo.hasta, dia))
        datos.append((periodo, resultado.resultado_ventas(sesion, periodo), en_curso))

    salida = []
    for i in range(3, len(datos)):
        periodo, mes, en_curso = datos[i]
        previos = [d[1].ventas for d in datos[i - 3 : i]]
        salida.append(
            MesEvolucion(
                mes=periodo.desde.strftime("%Y-%m"),
                en_curso=en_curso,
                ventas=mes.ventas,
                ganancia_bruta=mes.ganancia_bruta,
                margen_bruto_pct=mes.margen_bruto_pct,
                meta=meta,
                cumplimiento_pct=porcentaje(mes.ventas, meta),
                contra_mes_anterior_pct=variacion(mes.ventas, previos[-1]),
                contra_promedio_3_pct=variacion(mes.ventas, sum(previos, CERO) / 3),
            )
        )
    ultimo = datos[-1][0].hasta
    return Evolucion(meses=salida, cierre=_cierre(sesion, ultimo, salida))


def estacionalidad(sesion: Session) -> Estacionalidad:
    """Cuánto vende cada categoría en cada mes del calendario, en promedio.

    Se divide por cuántas veces ha pasado cada mes en la historia: con 20 meses, octubre
    ocurrió dos veces y enero una, y sumarlos sin más inflaría octubre.
    """
    dia = hoy()
    primera = primera_venta(sesion)
    if primera is None:
        return Estacionalidad(meses_de_historia=0, confiable=False, categorias=[])
    mes_local = extract("month", func.timezone("America/Bogota", Venta.fecha))
    filas = sesion.execute(
        select(Categoria.nombre, mes_local, func.sum(ItemNeto.valor))
        .select_from(ItemVenta)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .outerjoin(ItemNeto.devuelto, ItemNeto.devuelto.c.item_venta_id == ItemVenta.id)
        .join(Variante, Variante.id == ItemVenta.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(VALIDA)
        .group_by(Categoria.nombre, mes_local)
    ).all()

    veces = [0] * 12
    cursor = primera.replace(day=1)
    while cursor <= dia:
        veces[cursor.month - 1] += 1
        cursor = sumar_meses(cursor, 1)

    por_categoria: dict[str, list[Decimal]] = defaultdict(lambda: [CERO] * 12)
    for nombre, mes, valor in filas:
        por_categoria[nombre][int(mes) - 1] = valor / veces[int(mes) - 1]

    categorias = []
    for nombre, promedios in por_categoria.items():
        maximo = max(promedios)
        if maximo <= 0:
            continue
        pico = promedios.index(maximo) + 1
        categorias.append(
            EstacionalidadCategoria(
                categoria=nombre,
                indices=[int(redondo(100 * v / maximo)) if v > 0 else 0 for v in promedios],
                mes_pico=pico,
                pedir_en=(pico - 1 - MESES_DE_ANTICIPACION) % 12 + 1,
            )
        )
    historia = sum(veces)
    categorias.sort(key=lambda c: c.categoria)
    return Estacionalidad(
        meses_de_historia=historia, confiable=historia >= 12, categorias=categorias
    )
