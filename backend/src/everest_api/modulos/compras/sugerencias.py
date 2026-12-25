"""Qué conviene pedir y cuánto (RF-089).

El stock mínimo solo mira cuánto queda; esto mira además qué tan rápido sale. Un producto
bajo el mínimo que no se vende hace tres meses no se sugiere: pedirlo es plata quieta en la
bodega. Y uno que se vende rápido se sugiere aunque todavía no toque el mínimo.

Regla: se pide para cubrir `SEMANAS_DE_COBERTURA` de venta más el mínimo, descontando lo que
hay y lo que ya viene en órdenes abiertas.
"""

import math
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Producto, Variante
from everest_api.modulos.compras.esquemas import EstadoSugerencia, Sugerencia
from everest_api.modulos.compras.modelos import (
    Compra,
    EstadoCompra,
    EstadoOrden,
    ItemCompra,
    ItemOrdenCompra,
    OrdenCompra,
)
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import (
    EstadoVenta,
    ItemDevolucionVenta,
    ItemVenta,
    Venta,
)

SEMANAS_DE_HISTORIA = 8
SEMANAS_DE_COBERTURA = 3
DIAS_PARA_ESTANCADO = 90


@dataclass(frozen=True)
class Datos:
    stock: int
    stock_minimo: int
    en_camino: int
    vendidas_en_historia: int
    dias_sin_vender: int | None


def calcular(datos: Datos) -> tuple[EstadoSugerencia | None, int, str]:
    """Regla pura: devuelve el estado, la cantidad sugerida y la explicación."""
    semanal = Decimal(datos.vendidas_en_historia) / SEMANAS_DE_HISTORIA
    estancado = datos.dias_sin_vender is not None and datos.dias_sin_vender > DIAS_PARA_ESTANCADO
    if estancado and datos.stock <= datos.stock_minimo:
        return (
            EstadoSugerencia.ESTANCADO,
            0,
            f"{datos.dias_sin_vender} días sin ventas. Está bajo el mínimo, "
            "pero no se recomienda reponerlo",
        )
    if estancado:
        return None, 0, ""

    objetivo = math.ceil(semanal * SEMANAS_DE_COBERTURA) + datos.stock_minimo
    sugerido = max(objetivo - datos.stock - datos.en_camino, 0)
    diario = semanal / 7
    alcanza = int(datos.stock / diario) if diario else None

    if datos.stock == 0:
        estado = EstadoSugerencia.AGOTADO
        razon = "Agotado"
        if diario and datos.dias_sin_vender:
            perdidas = int((diario * datos.dias_sin_vender).to_integral_value(ROUND_HALF_UP))
            if perdidas:
                razon += (
                    f" hace {datos.dias_sin_vender} días: ventas no realizadas estimadas en "
                    f"{perdidas} unidades"
                )
    elif alcanza is not None and alcanza < SEMANAS_DE_COBERTURA * 7:
        estado = EstadoSugerencia.POR_AGOTARSE
        razon = (
            f"Quedan {datos.stock} y se venden {semanal:.1f} por semana: cobertura de "
            f"{alcanza} días"
        )
    elif datos.stock <= datos.stock_minimo:
        estado = EstadoSugerencia.BAJO_MINIMO
        razon = f"Quedan {datos.stock}, el mínimo es {datos.stock_minimo}"
    else:
        return None, 0, ""

    if datos.en_camino:
        razon += f". {datos.en_camino} en tránsito en órdenes abiertas"
    return estado, sugerido, razon


def sugerir(sesion: Session, sede_id: uuid.UUID) -> list[Sugerencia]:
    validar_sede(sesion, sede_id)
    ahora = datetime.now(UTC)
    desde = ahora - timedelta(weeks=SEMANAS_DE_HISTORIA)

    stock: dict[uuid.UUID, int] = dict(
        sesion.execute(
            select(Lote.variante_id, func.sum(Lote.cantidad_disponible))
            .where(Lote.sede_id == sede_id)
            .group_by(Lote.variante_id)
        ).all()
    )
    devuelto = (
        select(ItemDevolucionVenta.item_venta_id, func.sum(ItemDevolucionVenta.cantidad).label("n"))
        .group_by(ItemDevolucionVenta.item_venta_id)
        .subquery()
    )
    netas = ItemVenta.cantidad - func.coalesce(devuelto.c.n, 0)
    ventas = {
        variante: (vendidas, ultima)
        for variante, vendidas, ultima in sesion.execute(
            select(
                ItemVenta.variante_id,
                func.sum(netas).filter(Venta.fecha >= desde),
                func.max(Venta.fecha),
            )
            .join(Venta, Venta.id == ItemVenta.venta_id)
            .outerjoin(devuelto, devuelto.c.item_venta_id == ItemVenta.id)
            .where(Venta.estado == EstadoVenta.CONFIRMADA, Venta.sede_id == sede_id)
            .group_by(ItemVenta.variante_id)
        )
    }
    en_camino: dict[uuid.UUID, int] = dict(
        sesion.execute(
            select(
                ItemOrdenCompra.variante_id,
                func.sum(
                    func.greatest(ItemOrdenCompra.cantidad - ItemOrdenCompra.cantidad_recibida, 0)
                ),
            )
            .join(OrdenCompra, OrdenCompra.id == ItemOrdenCompra.orden_id)
            .where(
                OrdenCompra.sede_id == sede_id,
                OrdenCompra.estado.in_((EstadoOrden.POR_LLEGAR, EstadoOrden.RECIBIDA_A_MEDIAS)),
            )
            .group_by(ItemOrdenCompra.variante_id)
        ).all()
    )
    # Último proveedor y último costo de cada variante: con quién pedir y cuánto costará
    ultima_compra = {
        variante: (proveedor_id, nombre, costo)
        for variante, proveedor_id, nombre, costo in sesion.execute(
            select(
                ItemCompra.variante_id,
                Compra.proveedor_id,
                Tercero.nombre,
                ItemCompra.costo_unitario,
            )
            .join(Compra, Compra.id == ItemCompra.compra_id)
            .join(Tercero, Tercero.id == Compra.proveedor_id)
            .where(Compra.estado == EstadoCompra.REGISTRADA)
            .ext(distinct_on(ItemCompra.variante_id))
            .order_by(ItemCompra.variante_id, Compra.fecha.desc())
        )
    }

    resultado = []
    variantes = sesion.execute(
        select(Variante, Producto.nombre)
        .join(Producto, Producto.id == Variante.producto_id)
        .where(Variante.activo.is_(True), Producto.activo.is_(True))
        .order_by(Producto.nombre, Variante.sku)
    )
    for variante, producto in variantes:
        vendidas, ultima = ventas.get(variante.id, (0, None))
        datos = Datos(
            stock=int(stock.get(variante.id, 0)),
            stock_minimo=variante.stock_minimo,
            en_camino=int(en_camino.get(variante.id, 0)),
            vendidas_en_historia=int(vendidas or 0),
            dias_sin_vender=(ahora - ultima).days if ultima else None,
        )
        estado, cantidad, razon = calcular(datos)
        if estado is None:
            continue
        proveedor_id, proveedor, costo = ultima_compra.get(variante.id, (None, None, None))
        semanal = (Decimal(datos.vendidas_en_historia) / SEMANAS_DE_HISTORIA).quantize(
            Decimal("0.1"), ROUND_HALF_UP
        )
        diario = semanal / 7
        detalle = " ".join(str(v) for v in variante.atributos.values())
        resultado.append(
            Sugerencia(
                variante_id=variante.id,
                sku=variante.sku,
                descripcion=f"{producto} {detalle}".strip(),
                estado=estado,
                stock=datos.stock,
                stock_minimo=datos.stock_minimo,
                en_camino=datos.en_camino,
                venta_semanal=semanal,
                dias_que_alcanza=int(datos.stock / diario) if diario else None,
                cantidad_sugerida=cantidad,
                costo_estimado=costo * cantidad if costo is not None else None,
                proveedor_id=proveedor_id,
                proveedor=proveedor,
                razon=razon,
            )
        )
    orden = list(EstadoSugerencia)
    return sorted(resultado, key=lambda s: (orden.index(s.estado), s.dias_que_alcanza or 0))
