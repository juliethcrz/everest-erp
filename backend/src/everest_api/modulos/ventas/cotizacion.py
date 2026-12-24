"""Lo que necesita la pantalla de nueva venta antes de confirmar.

La cotización hace los mismos cálculos que la venta (liquidación de cada línea, tope de
descuento, PEPS para el costo) sin registrar ni bloquear nada. Así los totales que ve la
vendedora son exactamente los que va a guardar la venta, y la pantalla no repite reglas de
dinero en TypeScript.
"""

import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.modelos import Producto, Variante
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.finanzas.resultado import porcentaje
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.inventario.peps import LoteDisponible, StockInsuficiente, asignar_peps
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.ventas.esquemas import (
    Cotizacion,
    CotizacionPedido,
    LineaCotizada,
    ProductoParaVender,
)
from everest_api.modulos.ventas.liquidacion import liquidar
from everest_api.modulos.ventas.servicio import (
    PERMISO_SIN_TOPE,
    descripcion,
    lotes_disponibles,
    variantes_activas,
)

CERO = Decimal(0)


def buscar_productos(
    sesion: Session, sede_id: uuid.UUID, buscar: str, limite: int
) -> list[ProductoParaVender]:
    """Variantes activas que coinciden por nombre, código o SKU; primero las que hay."""
    validar_sede(sesion, sede_id)
    disponible = (
        select(func.coalesce(func.sum(Lote.cantidad_disponible), 0))
        .where(Lote.variante_id == Variante.id, Lote.sede_id == sede_id)
        .correlate(Variante)
        .scalar_subquery()
    )
    filas = sesion.execute(
        select(Variante, Producto, disponible)
        .join(Producto)
        .where(
            Variante.activo.is_(True),
            Producto.activo.is_(True),
            or_(
                contiene(Producto.nombre, buscar),
                contiene(Producto.codigo, buscar),
                contiene(Variante.sku, buscar),
            ),
        )
        .order_by((disponible > 0).desc(), Producto.nombre, Variante.sku)
        .limit(limite)
    )
    return [
        ProductoParaVender(
            variante_id=variante.id,
            sku=variante.sku,
            nombre=producto.nombre,
            detalle=" · ".join(str(valor) for valor in variante.atributos.values()),
            precio=variante.precio_venta,
            iva_pct=producto.iva_pct,
            disponible=int(cantidad),
            stock_minimo=variante.stock_minimo,
        )
        for variante, producto, cantidad in filas
    ]


def cotizar(sesion: Session, pedido: CotizacionPedido, actor: UsuarioActual) -> Cotizacion:
    validar_sede(sesion, pedido.sede_id)
    ver_costos = "costos.ver" in actor.permisos
    ids = [item.variante_id for item in pedido.items]
    variantes = variantes_activas(sesion, ids)
    lotes = lotes_disponibles(sesion, pedido.sede_id, ids, bloquear=False)
    tope = obtener_empresa(sesion).descuento_maximo_pct
    puede_sin_tope = PERMISO_SIN_TOPE in actor.permisos

    lineas: list[LineaCotizada] = []
    costo_total: Decimal | None = CERO
    for item in pedido.items:
        variante = variantes[item.variante_id]
        hay = sum(lote.cantidad_disponible for lote in lotes[variante.id])
        problema: str | None = None
        try:
            linea = liquidar(
                variante.precio_venta,
                item.cantidad,
                item.descuento_pct,
                pedido.descuento_global_pct,
                variante.producto.iva_pct,
                item.descuento_valor,
            )
        except ValueError as error:
            # El descuento en pesos supera la línea: se muestra la línea sin descuento
            problema = str(error)
            linea = liquidar(
                variante.precio_venta, item.cantidad, CERO, CERO, variante.producto.iva_pct
            )
        if problema is None and linea.descuento_efectivo_pct > tope and not puede_sin_tope:
            problema = f"El descuento supera el máximo permitido ({tope} %)"

        costo: Decimal | None = None
        try:
            consumos = asignar_peps(
                [
                    LoteDisponible(lote.id, lote.cantidad_disponible, lote.costo_unitario)
                    for lote in lotes[variante.id]
                ],
                item.cantidad,
            )
            costo = sum((c.costo_total for c in consumos), CERO)
        except StockInsuficiente:
            problema = "Agotado" if hay == 0 else f"Solo hay {hay}"
        if costo is None or costo_total is None:
            costo_total = None
        else:
            costo_total += costo

        base = linea.total - linea.iva_valor
        lineas.append(
            LineaCotizada(
                variante_id=variante.id,
                sku=variante.sku,
                descripcion=descripcion(variante),
                cantidad=item.cantidad,
                precio_unitario=variante.precio_venta,
                bruto=linea.bruto,
                descuento=linea.descuento,
                descuento_pct=linea.descuento_efectivo_pct,
                iva=linea.iva_valor,
                total=linea.total,
                disponible=hay,
                costo=costo if ver_costos else None,
                ganancia=base - costo if ver_costos and costo is not None else None,
                problema=problema,
            )
        )

    total = sum((linea.total for linea in lineas), CERO)
    iva = sum((linea.iva for linea in lineas), CERO)
    ganancia = None
    if ver_costos and costo_total is not None:
        ganancia = total - iva - costo_total
    return Cotizacion(
        lineas=lineas,
        unidades=sum(linea.cantidad for linea in lineas),
        subtotal=sum((linea.bruto for linea in lineas), CERO),
        descuento=sum((linea.descuento for linea in lineas), CERO),
        iva=iva,
        total=total,
        costo=costo_total if ver_costos else None,
        ganancia=ganancia,
        margen_pct=porcentaje(ganancia, total - iva) if ganancia is not None else None,
        descuento_maximo_pct=tope,
        valida=all(linea.problema is None for linea in lineas),
    )
