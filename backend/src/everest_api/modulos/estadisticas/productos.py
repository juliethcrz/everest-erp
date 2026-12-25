"""Qué mover, qué pedir y qué sacar: productos, categorías, rotación y canastas."""

import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.estadisticas.comun import VALIDA, ItemNeto, describir, en, redondo
from everest_api.modulos.estadisticas.esquemas import (
    Acompanante,
    Canasta,
    CategoriaEstadistica,
    ComoCompran,
    DescuentoCategoria,
    EstadoRotacion,
    Inventario,
    MargenRealContraCatalogo,
    OrdenProductos,
    ProductoDeEntrada,
    ProductoEstadistica,
    Productos,
    RotacionProducto,
    TramoAntiguedad,
    ValorPorAntiguedad,
)
from everest_api.modulos.estadisticas.periodo import Rango
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, porcentaje
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.ventas.modelos import ItemVenta, Venta

CIEN = Decimal(100)
DIAS_ROTACION = 90
# Días de inventario que definen cada estado: lo que se acaba en dos semanas vuela
VUELA_HASTA, NORMAL_HASTA, LENTO_HASTA = 15, 45, 90


def _base_sin_iva(valor: Decimal | float, iva_pct: Decimal | float) -> Decimal:
    return Decimal(valor) * CIEN / (CIEN + Decimal(iva_pct))


def productos(sesion: Session, rango: Rango, orden: OrdenProductos, limite: int) -> Productos:
    filas = sesion.execute(
        select(
            Producto.id,
            Producto.codigo,
            Producto.nombre,
            Categoria.nombre,
            func.sum(ItemNeto.unidades),
            func.sum(ItemNeto.valor),
            func.sum(ItemNeto.ganancia),
            # Sin IVA, para que el margen salga sobre la misma base que la ganancia
            func.sum(ItemNeto.valor * 100 / (100 + ItemVenta.iva_pct)),
        )
        .select_from(ItemVenta)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .outerjoin(ItemNeto.devuelto, ItemNeto.devuelto.c.item_venta_id == ItemVenta.id)
        .join(Variante, Variante.id == ItemVenta.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(VALIDA, *en(rango.periodo))
        .group_by(Producto.id, Categoria.nombre)
        .having(func.sum(ItemNeto.unidades) > 0)
    ).all()
    total_ventas = sum((f[5] for f in filas), CERO)
    total_ganancia = sum((f[6] for f in filas), CERO)

    lista = [
        ProductoEstadistica(
            producto_id=pid,
            codigo=codigo,
            nombre=nombre,
            categoria=categoria,
            unidades=int(unidades),
            ventas=ventas,
            ganancia=ganancia,
            margen_pct=porcentaje(ganancia, base),
            participacion_ventas_pct=porcentaje(ventas, total_ventas),
            participacion_ganancia_pct=porcentaje(ganancia, total_ganancia),
        )
        for pid, codigo, nombre, categoria, unidades, ventas, ganancia, base in filas
    ]
    clave = {
        OrdenProductos.GANANCIA: lambda p: p.ganancia,
        OrdenProductos.VENTAS: lambda p: p.ventas,
        OrdenProductos.UNIDADES: lambda p: Decimal(p.unidades),
        OrdenProductos.MARGEN: lambda p: p.margen_pct,
    }[orden]
    lista.sort(key=clave, reverse=True)

    categorias: dict[str, list[Decimal]] = defaultdict(lambda: [CERO, CERO, CERO, CERO])
    for _, _, _, categoria, unidades, ventas, ganancia, base in filas:
        acumulado = categorias[categoria]
        for i, valor in enumerate((Decimal(unidades), ventas, ganancia, base)):
            acumulado[i] += valor
    resumen_categorias = sorted(
        (
            CategoriaEstadistica(
                categoria=nombre,
                unidades=int(u),
                ventas=v,
                ganancia=g,
                margen_pct=porcentaje(g, b),
                participacion_ventas_pct=porcentaje(v, total_ventas),
            )
            for nombre, (u, v, g, b) in categorias.items()
        ),
        key=lambda c: c.margen_pct,
        reverse=True,
    )
    return Productos(
        periodo=describir(rango),
        productos=lista[:limite],
        categorias=resumen_categorias,
        margen=margen_contra_catalogo(sesion, rango),
    )


def margen_contra_catalogo(sesion: Session, rango: Rango) -> MargenRealContraCatalogo:
    """Cuánto margen se va en descuentos.

    El margen de catálogo es el que habría quedado si cada unidad se hubiera cobrado al
    precio de lista del momento de la venta; el real es el que de verdad quedó.
    """
    filas = sesion.execute(
        select(
            Categoria.nombre,
            ItemVenta.precio_unitario,
            ItemVenta.descuento,
            ItemVenta.iva_pct,
            ItemNeto.unidades,
            ItemNeto.valor,
            ItemNeto.ganancia,
            ItemVenta.cantidad,
        )
        .select_from(ItemVenta)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .outerjoin(ItemNeto.devuelto, ItemNeto.devuelto.c.item_venta_id == ItemVenta.id)
        .join(Variante, Variante.id == ItemVenta.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(VALIDA, *en(rango.periodo))
    ).all()
    base_real = base_lista = ganancia_real = descuentos = CERO
    por_categoria: dict[str, Decimal] = defaultdict(lambda: CERO)
    for categoria, precio, descuento, iva, unidades, valor, ganancia, cantidad in filas:
        if unidades <= 0:
            continue
        descuento_neto = descuento * unidades / cantidad
        base_real += _base_sin_iva(valor, iva)
        base_lista += _base_sin_iva(precio * unidades, iva)
        ganancia_real += ganancia
        descuentos += descuento_neto
        por_categoria[categoria] += descuento_neto
    real = porcentaje(ganancia_real, base_real)
    # La ganancia de lista es la real más lo que se dejó de cobrar (sin IVA)
    catalogo = porcentaje(ganancia_real + base_lista - base_real, base_lista)
    return MargenRealContraCatalogo(
        margen_catalogo_pct=catalogo,
        margen_real_pct=real,
        diferencia_puntos=real - catalogo,
        descuentos=redondo(descuentos),
        por_categoria=sorted(
            (
                DescuentoCategoria(categoria=n, descuentos=redondo(d))
                for n, d in por_categoria.items()
                if d > 0
            ),
            key=lambda d: d.descuentos,
            reverse=True,
        ),
    )


@dataclass
class _Existencias:
    nombre: str
    categoria: str
    stock: int = 0
    valor: Decimal = CERO
    quieta: Decimal = CERO


def _tramo(entrada: datetime, ahora: datetime) -> TramoAntiguedad:
    dias = (ahora - entrada).days
    if dias < 30:
        return TramoAntiguedad.MENOS_DE_30
    if dias <= DIAS_ROTACION:
        return TramoAntiguedad.DE_30_A_90
    return TramoAntiguedad.MAS_DE_90


def _estado(dias: int | None) -> EstadoRotacion:
    if dias is None or dias > LENTO_HASTA:
        return EstadoRotacion.SIN_ROTACION
    if dias <= VUELA_HASTA:
        return EstadoRotacion.ALTA
    if dias <= NORMAL_HASTA:
        return EstadoRotacion.MEDIA
    return EstadoRotacion.BAJA


def inventario(sesion: Session) -> Inventario:
    """La foto de hoy: cuánta plata hay en la bodega, desde cuándo y qué tan rápido sale.

    No depende del período elegido: la rotación se mide con lo vendido en los últimos 90
    días y la del año con el costo de lo vendido en los últimos 365.
    """
    ahora = datetime.now(BOGOTA)
    lotes = sesion.execute(
        select(
            Producto.id,
            Producto.nombre,
            Categoria.nombre,
            Lote.fecha_entrada,
            Lote.cantidad_disponible,
            Lote.costo_unitario,
        )
        .join(Variante, Variante.id == Lote.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(Lote.cantidad_disponible > 0)
    ).all()

    def vendido_desde(dias: int) -> dict[uuid.UUID, tuple[int, Decimal]]:
        filas = sesion.execute(
            select(
                Variante.producto_id,
                func.sum(ItemNeto.unidades),
                func.sum(ItemVenta.costo_total * ItemNeto.proporcion),
            )
            .select_from(ItemVenta)
            .join(Venta, Venta.id == ItemVenta.venta_id)
            .outerjoin(ItemNeto.devuelto, ItemNeto.devuelto.c.item_venta_id == ItemVenta.id)
            .join(Variante, Variante.id == ItemVenta.variante_id)
            .where(VALIDA, Venta.fecha >= ahora - timedelta(days=dias))
            .group_by(Variante.producto_id)
        ).all()
        return {pid: (int(u or 0), Decimal(c or 0)) for pid, u, c in filas}

    ultimos_90 = vendido_desde(DIAS_ROTACION)
    ultimo_anio = vendido_desde(365)

    por_tramo: dict[TramoAntiguedad, Decimal] = dict.fromkeys(TramoAntiguedad, CERO)
    existencias: dict[uuid.UUID, _Existencias] = {}
    for pid, nombre, categoria, entrada, cantidad, costo in lotes:
        valor = cantidad * costo
        tramo = _tramo(entrada, ahora)
        por_tramo[tramo] += valor
        fila = existencias.setdefault(pid, _Existencias(nombre, categoria))
        fila.stock += cantidad
        fila.valor += valor
        if tramo == TramoAntiguedad.MAS_DE_90:
            fila.quieta += valor

    productos_salida = []
    for pid, fila in existencias.items():
        vendidas, _ = ultimos_90.get(pid, (0, CERO))
        _, costo_anio = ultimo_anio.get(pid, (0, CERO))
        dias = round(fila.stock / (vendidas / DIAS_ROTACION)) if vendidas > 0 else None
        productos_salida.append(
            RotacionProducto(
                producto_id=pid,
                nombre=fila.nombre,
                categoria=fila.categoria,
                stock=fila.stock,
                valor=fila.valor,
                vendidas_90_dias=vendidas,
                rotacion_anual=(costo_anio / fila.valor).quantize(Decimal("0.1"), ROUND_HALF_UP)
                if fila.valor
                else None,
                dias_de_inventario=dias,
                inventario_inmovilizado=fila.quieta,
                estado=_estado(dias),
            )
        )
    # Primero lo que más plata tiene quieta: es lo que pide una decisión
    productos_salida.sort(key=lambda p: (p.inventario_inmovilizado, p.valor), reverse=True)
    total = sum(por_tramo.values(), CERO)
    no_rotan = [p for p in productos_salida if p.estado == EstadoRotacion.SIN_ROTACION]
    return Inventario(
        valor_total=total,
        por_antiguedad=[
            ValorPorAntiguedad(tramo=t, valor=v, participacion_pct=porcentaje(v, total))
            for t, v in por_tramo.items()
        ],
        productos_que_no_rotan=len(no_rotan),
        valor_que_no_rota=sum((p.valor for p in no_rotan), CERO),
        productos=productos_salida,
    )


def como_compran(sesion: Session, rango: Rango, limite: int = 8) -> ComoCompran:
    """Qué se lleva junto con qué, y con qué producto llegan los clientes que vuelven."""
    lineas = sesion.execute(
        select(Venta.id, Producto.nombre)
        .join(ItemVenta, ItemVenta.venta_id == Venta.id)
        .join(Variante, Variante.id == ItemVenta.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .where(VALIDA, *en(rango.periodo))
    ).all()
    canastas: dict[uuid.UUID, set[str]] = defaultdict(set)
    for venta_id, producto in lineas:
        canastas[venta_id].add(producto)

    presencia: Counter[str] = Counter()
    juntos: dict[str, Counter[str]] = defaultdict(Counter)
    for productos_venta in canastas.values():
        for producto in productos_venta:
            presencia[producto] += 1
            for otro in productos_venta - {producto}:
                juntos[producto][otro] += 1

    salida_canastas = [
        Canasta(
            producto=producto,
            ventas=veces,
            va_solo_pct=porcentaje(
                Decimal(sum(1 for c in canastas.values() if c == {producto})), Decimal(veces)
            ),
            acompanantes=[
                Acompanante(producto=o, veces=n, porcentaje=porcentaje(Decimal(n), Decimal(veces)))
                for o, n in juntos[producto].most_common(3)
            ],
        )
        for producto, veces in presencia.most_common(limite)
    ]
    return ComoCompran(
        periodo=describir(rango),
        ventas_analizadas=len(canastas),
        canastas=salida_canastas,
        entrada=_productos_de_entrada(sesion, rango),
    )


def _productos_de_entrada(sesion: Session, rango: Rango) -> list[ProductoDeEntrada]:
    """El producto principal de la primera compra de cada cliente, y si volvió a comprar.

    Se mira toda la historia hasta el final del período: con los clientes de un solo mes no
    alcanza para saber cuál producto retiene.
    """
    ventas = sesion.execute(
        select(Venta.id, Venta.cliente_id, Venta.fecha)
        .where(VALIDA, Venta.fecha < rango.periodo.fin)
        .order_by(Venta.fecha)
    ).all()
    primeras: dict[uuid.UUID, uuid.UUID] = {}
    compras: Counter[uuid.UUID] = Counter()
    for venta_id, cliente_id, _ in ventas:
        primeras.setdefault(cliente_id, venta_id)
        compras[cliente_id] += 1
    if not primeras:
        return []
    principal = dict(
        sesion.execute(
            select(ItemVenta.venta_id, Producto.nombre)
            .join(Variante, Variante.id == ItemVenta.variante_id)
            .join(Producto, Producto.id == Variante.producto_id)
            .where(ItemVenta.venta_id.in_(primeras.values()))
            .order_by(ItemVenta.venta_id, ItemVenta.total.desc())
            .ext(distinct_on(ItemVenta.venta_id))
        ).all()
    )
    llegaron: Counter[str] = Counter()
    volvieron: Counter[str] = Counter()
    for cliente_id, venta_id in primeras.items():
        producto = principal.get(venta_id)
        if producto is None:
            continue
        llegaron[producto] += 1
        if compras[cliente_id] > 1:
            volvieron[producto] += 1
    return [
        ProductoDeEntrada(
            producto=p,
            clientes=n,
            volvieron=volvieron[p],
            volvieron_pct=porcentaje(Decimal(volvieron[p]), Decimal(n)),
        )
        for p, n in llegaron.most_common(8)
    ]
