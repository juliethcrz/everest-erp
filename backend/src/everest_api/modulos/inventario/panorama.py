"""Lo que necesita la pantalla de inventario: existencias con su estado, panorama y ficha.

Todo sale de los lotes y del kardex, nunca de un stock guardado aparte. Las cuentas se
hacen en una sola consulta por pantalla: cada variante con su stock en la sede, lo que
costó (PEPS) y cuánto se vendió en los últimos 30 y 90 días.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, case, func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.core.errores import NoEncontrado
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.finanzas.resultado import porcentaje
from everest_api.modulos.inventario.esquemas import (
    EstadoStock,
    FichaInventario,
    FiltroExistencias,
    LoteEnBodega,
    PaginaExistencias,
    PanoramaInventario,
    ProductoEnBodega,
    ValorPorCategoria,
)
from everest_api.modulos.inventario.modelos import Lote, Movimiento, TipoMovimiento
from everest_api.modulos.inventario.servicio import CENTAVO, obtener_kardex, validar_sede

CERO = Decimal(0)
CIEN = Decimal(100)
DIAS_SIN_VENTAS = 90


def _consulta(sesion: Session, sede_id: uuid.UUID) -> tuple[Select[Any], dict[str, Any]]:
    """Una fila por variante activa con su stock, valor y ventas recientes en la sede."""
    ahora = datetime.now(UTC)
    stock = (
        select(
            Lote.variante_id,
            func.sum(Lote.cantidad_disponible).label("cantidad"),
            func.sum(Lote.cantidad_disponible * Lote.costo_unitario).label("valor"),
        )
        .where(Lote.sede_id == sede_id, Lote.cantidad_disponible > 0)
        .group_by(Lote.variante_id)
        .subquery()
    )
    hace_30 = ahora - timedelta(days=30)
    ventas = (
        select(
            Movimiento.variante_id,
            func.sum(case((Movimiento.fecha >= hace_30, Movimiento.cantidad), else_=0)).label(
                "v30"
            ),
            func.sum(Movimiento.cantidad).label("v90"),
            func.max(Movimiento.fecha).label("ultima"),
        )
        .where(
            Movimiento.sede_id == sede_id,
            Movimiento.tipo == TipoMovimiento.SALIDA_VENTA,
            Movimiento.fecha >= ahora - timedelta(days=DIAS_SIN_VENTAS),
        )
        .group_by(Movimiento.variante_id)
        .subquery()
    )
    cantidad = func.coalesce(stock.c.cantidad, 0)
    estado = case(
        (cantidad == 0, EstadoStock.AGOTADO.value),
        (cantidad <= Variante.stock_minimo, EstadoStock.BAJO.value),
        else_=EstadoStock.DISPONIBLE.value,
    )
    # Hay unidades pero ninguna salió por venta en 90 días: plata quieta en la bodega
    sin_ventas = and_(cantidad > 0, ventas.c.v90.is_(None))
    columnas = {
        "cantidad": cantidad,
        "valor": func.coalesce(stock.c.valor, 0),
        "estado": estado,
        "sin_ventas": sin_ventas,
        "v30": func.coalesce(ventas.c.v30, 0),
        "v90": func.coalesce(ventas.c.v90, 0),
    }
    consulta = (
        select(
            Variante,
            Producto.nombre.label("producto"),
            Producto.id.label("id_producto"),
            Producto.iva_pct,
            Categoria.nombre.label("categoria"),
            cantidad.label("cantidad"),
            columnas["valor"].label("valor"),
            estado.label("estado"),
            sin_ventas.label("sin_ventas"),
            columnas["v30"].label("v30"),
            columnas["v90"].label("v90"),
            ventas.c.ultima,
        )
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .outerjoin(stock, stock.c.variante_id == Variante.id)
        .outerjoin(ventas, ventas.c.variante_id == Variante.id)
        .where(Variante.activo.is_(True), Producto.activo.is_(True))
    )
    return consulta, columnas


def _filtro(columnas: dict[str, Any], filtro: FiltroExistencias) -> ColumnElement[bool]:
    if filtro == FiltroExistencias.SIN_VENTAS:
        return columnas["sin_ventas"]  # type: ignore[no-any-return]
    return columnas["estado"] == filtro.value  # type: ignore[no-any-return]


def _producto(fila: Any, ver_costos: bool) -> ProductoEnBodega:
    variante: Variante = fila.Variante
    valor = Decimal(fila.valor)
    return ProductoEnBodega(
        variante_id=variante.id,
        producto_id=fila.id_producto,
        sku=variante.sku,
        nombre=fila.producto,
        detalle=" · ".join(str(v) for v in variante.atributos.values()),
        categoria=fila.categoria,
        precio=variante.precio_venta,
        cantidad=fila.cantidad,
        stock_minimo=variante.stock_minimo,
        estado=EstadoStock(fila.estado),
        sin_ventas=fila.sin_ventas,
        costo_promedio=(valor / fila.cantidad).quantize(CENTAVO)
        if ver_costos and fila.cantidad
        else None,
        valor=valor.quantize(CENTAVO) if ver_costos else None,
        vendidas_30_dias=fila.v30,
        ultima_venta=fila.ultima,
    )


def _conteos(
    sesion: Session, consulta: Select[Any], columnas: dict[str, Any]
) -> tuple[int, dict[FiltroExistencias, int]]:
    base = consulta.subquery()
    fila = sesion.execute(
        select(
            func.count(),
            *(
                func.count().filter(
                    base.c.sin_ventas
                    if f == FiltroExistencias.SIN_VENTAS
                    else base.c.estado == f.value
                )
                for f in FiltroExistencias
            ),
        ).select_from(base)
    ).one()
    return fila[0], dict(zip(FiltroExistencias, fila[1:], strict=True))


def listar(
    sesion: Session,
    sede_id: uuid.UUID,
    buscar: str | None,
    filtro: FiltroExistencias | None,
    categoria_id: uuid.UUID | None,
    ver_costos: bool,
    limite: int,
    desplazamiento: int,
) -> PaginaExistencias:
    validar_sede(sesion, sede_id)
    consulta, columnas = _consulta(sesion, sede_id)
    if buscar:
        consulta = consulta.where(
            or_(
                contiene(Producto.nombre, buscar),
                contiene(Producto.codigo, buscar),
                contiene(Variante.sku, buscar),
            )
        )
    if categoria_id:
        consulta = consulta.where(Producto.categoria_id == categoria_id)
    todos, conteos = _conteos(sesion, consulta, columnas)
    if filtro:
        consulta = consulta.where(_filtro(columnas, filtro))
    total = todos if filtro is None else conteos[filtro]
    filas = sesion.execute(
        consulta.order_by(Producto.nombre, Variante.sku).limit(limite).offset(desplazamiento)
    )
    return PaginaExistencias(
        elementos=[_producto(f, ver_costos) for f in filas],
        total=total,
        todos=todos,
        conteos=conteos,
    )


def panorama(sesion: Session, sede_id: uuid.UUID, ver_costos: bool) -> PanoramaInventario:
    validar_sede(sesion, sede_id)
    consulta, columnas = _consulta(sesion, sede_id)
    filas = sesion.execute(consulta).all()
    referencias, conteos = _conteos(sesion, consulta, columnas)

    unidades = sum(f.cantidad for f in filas)
    valor_costo = sum((Decimal(f.valor) for f in filas), CERO)
    valor_venta = sum((f.Variante.precio_venta * f.cantidad for f in filas), CERO)
    # El margen se mide sin IVA: el precio de catálogo lo incluye y ese dinero no es de Everest
    venta_neta = sum(
        (f.Variante.precio_venta * f.cantidad * CIEN / (CIEN + f.iva_pct) for f in filas), CERO
    )
    quietas = [f for f in filas if f.sin_ventas]

    por_categoria: dict[str, list[Decimal]] = {}
    for f in filas:
        valor = Decimal(f.valor) if ver_costos else f.Variante.precio_venta * f.cantidad
        acumulado = por_categoria.setdefault(f.categoria, [CERO, CERO])
        acumulado[0] += f.cantidad
        acumulado[1] += valor
    total_categorias = sum((v for _, v in por_categoria.values()), CERO)

    # Lo que conviene pedir primero: agotado o bajo el mínimo, y que más se vende
    por_reponer = sorted(
        (f for f in filas if f.estado != EstadoStock.DISPONIBLE.value),
        key=lambda f: (-f.v30, f.cantidad, f.producto),
    )[:6]

    hace_30 = datetime.now(UTC) - timedelta(days=30)
    entradas, salidas = sesion.execute(
        select(
            func.coalesce(
                func.sum(Movimiento.cantidad).filter(Movimiento.tipo.startswith("ENTRADA")), 0
            ),
            func.coalesce(
                func.sum(Movimiento.cantidad).filter(Movimiento.tipo.startswith("SALIDA")), 0
            ),
        ).where(Movimiento.sede_id == sede_id, Movimiento.fecha >= hace_30)
    ).one()

    return PanoramaInventario(
        referencias=referencias,
        unidades=unidades,
        valor_costo=valor_costo.quantize(CENTAVO) if ver_costos else None,
        valor_venta=valor_venta.quantize(CENTAVO),
        margen_potencial_pct=(
            porcentaje(venta_neta - valor_costo, venta_neta) if ver_costos else None
        ),
        conteos=conteos,
        valor_sin_ventas=(
            sum((Decimal(f.valor) for f in quietas), CERO).quantize(CENTAVO) if ver_costos else None
        ),
        unidades_sin_ventas=sum(f.cantidad for f in quietas),
        entradas_30_dias=entradas,
        salidas_30_dias=salidas,
        por_categoria=sorted(
            (
                ValorPorCategoria(
                    categoria=nombre,
                    unidades=int(u),
                    valor=v.quantize(CENTAVO),
                    participacion_pct=porcentaje(v, total_categorias),
                )
                for nombre, (u, v) in por_categoria.items()
                if u
            ),
            key=lambda c: -c.valor,
        ),
        por_reponer=[_producto(f, ver_costos) for f in por_reponer],
    )


def ficha(
    sesion: Session, variante_id: uuid.UUID, sede_id: uuid.UUID, ver_costos: bool
) -> FichaInventario:
    validar_sede(sesion, sede_id)
    consulta, _ = _consulta(sesion, sede_id)
    fila = sesion.execute(consulta.where(Variante.id == variante_id)).one_or_none()
    if fila is None:
        raise NoEncontrado("El producto no existe o está inactivo")
    lotes = sesion.scalars(
        select(Lote)
        .where(
            Lote.variante_id == variante_id, Lote.sede_id == sede_id, Lote.cantidad_disponible > 0
        )
        .order_by(Lote.fecha_entrada, Lote.creado_en, Lote.id)
    )
    return FichaInventario(
        producto=_producto(fila, ver_costos),
        lotes=[
            LoteEnBodega(
                fecha_entrada=lote.fecha_entrada,
                origen=lote.origen_tipo,
                cantidad_inicial=lote.cantidad_inicial,
                cantidad_disponible=lote.cantidad_disponible,
                costo_unitario=lote.costo_unitario if ver_costos else None,
            )
            for lote in lotes
        ],
        vendidas_90_dias=fila.v90,
        kardex=obtener_kardex(sesion, variante_id, sede_id, ver_costos, 12).movimientos,
    )
