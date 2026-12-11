"""Devoluciones y anulación de ventas.

Cada unidad devuelta vuelve al mismo lote del que salió y con el mismo costo, gracias a
que la venta guardó de qué lotes tomó cada unidad. Así el inventario, el kardex y la
ganancia quedan como si esas unidades nunca se hubieran vendido.

Con el dinero se sigue este orden: primero se rebaja lo que la clienta todavía debe en
esa venta, y lo que ya había pagado se le reintegra como saldo a favor (para un cambio)
o se le reembolsa.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import TipoMovimientoSaldoCliente
from everest_api.modulos.compras.modelos import FormaReintegro
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.terceros.servicio import CONSUMIDOR_FINAL
from everest_api.modulos.ventas.esquemas import (
    DevolucionVentaCrear,
    ItemDevolucionVentaCrear,
    Reintegro,
)
from everest_api.modulos.ventas.modelos import (
    DevolucionVenta,
    EstadoVenta,
    ItemDevolucionVenta,
    ItemVenta,
    Venta,
)

CENTAVO = Decimal("0.01")
DOCUMENTO_VENTA = "VENTA"
DOCUMENTO = "DEVOLUCION_VENTA"


@dataclass
class _Linea:
    item: ItemVenta
    cantidad: int
    valor: Decimal
    iva: Decimal


def listar(sesion: Session, venta_id: uuid.UUID) -> list[DevolucionVenta]:
    return list(
        sesion.scalars(
            select(DevolucionVenta)
            .options(selectinload(DevolucionVenta.items))
            .where(DevolucionVenta.venta_id == venta_id)
            .order_by(DevolucionVenta.fecha)
        )
    )


def _ya_devuelto(sesion: Session, venta: Venta) -> dict[uuid.UUID, tuple[int, Decimal, Decimal]]:
    """Por cada ítem de la venta: unidades, valor e IVA devueltos antes."""
    filas = sesion.execute(
        select(
            ItemDevolucionVenta.item_venta_id,
            func.sum(ItemDevolucionVenta.cantidad),
            func.sum(ItemDevolucionVenta.valor),
            func.sum(ItemDevolucionVenta.iva),
        )
        .join(DevolucionVenta, DevolucionVenta.id == ItemDevolucionVenta.devolucion_id)
        .where(DevolucionVenta.venta_id == venta.id)
        .group_by(ItemDevolucionVenta.item_venta_id)
    )
    return {f[0]: (f[1], f[2], f[3]) for f in filas}


def _lineas(
    sesion: Session, venta: Venta, pedidos: list[ItemDevolucionVentaCrear] | None
) -> list[_Linea]:
    """Valida lo que se devuelve. Sin pedidos (anulación) se devuelve todo lo que queda."""
    devuelto = _ya_devuelto(sesion, venta)
    por_variante = {item.variante_id: item for item in venta.items}
    if pedidos is None:
        pedidos = [
            ItemDevolucionVentaCrear(
                variante_id=item.variante_id,
                cantidad=item.cantidad - devuelto.get(item.id, (0, 0, 0))[0],
            )
            for item in venta.items
            if item.cantidad > devuelto.get(item.id, (0, 0, 0))[0]
        ]
        if not pedidos:
            raise ErrorDeNegocio("Todo lo de esta venta ya fue devuelto")

    lineas = []
    for pedido in pedidos:
        item = por_variante.get(pedido.variante_id)
        if item is None:
            raise ErrorDeNegocio("Uno de los productos no hace parte de esta venta")
        unidades, valor_previo, iva_previo = devuelto.get(item.id, (0, Decimal(0), Decimal(0)))
        quedan = item.cantidad - unidades
        if pedido.cantidad > quedan:
            raise ErrorDeNegocio(f"De {item.sku} se pueden devolver máximo {quedan} unidades")
        if pedido.cantidad == quedan:
            # La última devolución toma exactamente lo que falta: sin centavos perdidos
            valor, iva = item.total - valor_previo, item.iva_valor - iva_previo
        else:
            proporcion = Decimal(pedido.cantidad) / item.cantidad
            valor = (item.total * proporcion).quantize(CENTAVO, ROUND_HALF_UP)
            iva = (item.iva_valor * proporcion).quantize(CENTAVO, ROUND_HALF_UP)
        lineas.append(_Linea(item, pedido.cantidad, valor, iva))
    return lineas


def _lotes_por_devolver(
    sesion: Session, venta: Venta, variante_id: uuid.UUID
) -> list[tuple[uuid.UUID, int, Decimal]]:
    """De qué lotes salió esta variante y cuánto falta por devolverle a cada uno."""
    salidas = sesion.execute(
        select(MovimientoLote.lote_id, MovimientoLote.cantidad, MovimientoLote.costo_unitario)
        .join(Movimiento, Movimiento.id == MovimientoLote.movimiento_id)
        .where(
            Movimiento.documento_tipo == DOCUMENTO_VENTA,
            Movimiento.documento_id == venta.id,
            Movimiento.variante_id == variante_id,
        )
    ).all()
    devoluciones = select(DevolucionVenta.id).where(DevolucionVenta.venta_id == venta.id)
    regresado: dict[uuid.UUID, int] = defaultdict(int)
    for lote_id, cantidad in sesion.execute(
        select(MovimientoLote.lote_id, MovimientoLote.cantidad)
        .join(Movimiento, Movimiento.id == MovimientoLote.movimiento_id)
        .where(
            Movimiento.documento_tipo == DOCUMENTO,
            Movimiento.documento_id.in_(devoluciones),
            Movimiento.variante_id == variante_id,
        )
    ):
        regresado[lote_id] += cantidad
    return [(lote_id, n - regresado[lote_id], costo) for lote_id, n, costo in salidas]


def _registrar(
    sesion: Session,
    venta: Venta,
    lineas: list[_Linea],
    datos: Reintegro,
    actor: UsuarioActual,
    anular: bool,
) -> DevolucionVenta:
    valor = sum((linea.valor for linea in lineas), Decimal(0))

    ahora = datetime.now(UTC)
    devolucion = DevolucionVenta(
        id=uuid.uuid4(),
        numero=siguiente_numero(sesion, DOCUMENTO),
        fecha=ahora,
        venta_id=venta.id,
        cliente_id=venta.cliente_id,
        motivo=datos.motivo,
        valor=valor,
        iva=sum((linea.iva for linea in lineas), Decimal(0)),
        costo=Decimal(0),
        aplicado_a_deuda=Decimal(0),
        creado_por=actor.id,
    )
    tipo = (
        TipoMovimiento.ENTRADA_ANULACION_VENTA
        if anular
        else TipoMovimiento.ENTRADA_DEVOLUCION_VENTA
    )

    for linea in lineas:
        # Se devuelve primero al lote más reciente de los que se usaron: es el inverso de
        # PEPS, así lo que queda vendido conserva los costos más antiguos
        pendientes = [p for p in _lotes_por_devolver(sesion, venta, linea.item.variante_id) if p[1]]
        lotes = {
            lote.id: lote
            for lote in sesion.scalars(
                select(Lote).where(Lote.id.in_([p[0] for p in pendientes])).with_for_update()
            )
        }
        pendientes.sort(
            key=lambda p: (lotes[p[0]].fecha_entrada, lotes[p[0]].creado_en), reverse=True
        )

        faltan, costo, regresos = linea.cantidad, Decimal(0), []
        for lote_id, disponible, costo_unitario in pendientes:
            if faltan == 0:
                break
            n = min(disponible, faltan)
            lotes[lote_id].cantidad_disponible += n
            regresos.append(
                MovimientoLote(lote_id=lote_id, cantidad=n, costo_unitario=costo_unitario)
            )
            costo += costo_unitario * n
            faltan -= n

        devolucion.costo += costo
        devolucion.items.append(
            ItemDevolucionVenta(
                item_venta_id=linea.item.id,
                variante_id=linea.item.variante_id,
                cantidad=linea.cantidad,
                valor=linea.valor,
                iva=linea.iva,
                costo=costo,
            )
        )
        sesion.add(
            Movimiento(
                variante_id=linea.item.variante_id,
                sede_id=venta.sede_id,
                tipo=tipo,
                fecha=ahora,
                cantidad=linea.cantidad,
                costo_total=costo,
                documento_tipo=DOCUMENTO,
                documento_id=devolucion.id,
                observaciones=datos.motivo,
                creado_por=actor.id,
                lotes=regresos,
            )
        )

    devolucion.aplicado_a_deuda = cartera.descontar_de_la_deuda(sesion, venta.id, valor, anular)
    reintegro = valor - devolucion.aplicado_a_deuda
    if reintegro > 0:
        if (
            datos.forma_reintegro == FormaReintegro.SALDO_A_FAVOR
            and venta.cliente_numero_documento == CONSUMIDOR_FINAL
        ):
            raise ErrorDeNegocio(
                "Una venta a Consumidor final no puede dejar saldo a favor: elige reembolso"
            )
        devolucion.forma_reintegro = datos.forma_reintegro
        if datos.forma_reintegro == FormaReintegro.SALDO_A_FAVOR:
            cartera.mover_saldo(
                sesion,
                venta.cliente_id,
                TipoMovimientoSaldoCliente.ABONO_DEVOLUCION,
                reintegro,
                DOCUMENTO,
                devolucion.id,
                actor,
            )

    if anular:
        venta.estado = EstadoVenta.ANULADA
        venta.anulada_en = ahora
        venta.anulada_por = actor.id
        venta.motivo_anulacion = datos.motivo

    sesion.add(devolucion)
    auditoria.registrar(
        sesion,
        entidad="Venta",
        entidad_id=venta.id,
        accion="ANULAR" if anular else "DEVOLVER",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={
            "devolucion": devolucion.numero,
            "valor": str(valor),
            "aplicado_a_deuda": str(devolucion.aplicado_a_deuda),
            "reintegro": str(reintegro),
            "forma_reintegro": devolucion.forma_reintegro,
            "motivo": datos.motivo,
        },
    )
    sesion.commit()
    return devolucion


def _venta_bloqueada(sesion: Session, venta_id: uuid.UUID) -> Venta:
    venta = sesion.scalars(
        select(Venta)
        .options(selectinload(Venta.items))
        .where(Venta.id == venta_id)
        .with_for_update()
    ).one_or_none()
    if venta is None:
        raise NoEncontrado("La venta no existe")
    if venta.estado == EstadoVenta.ANULADA:
        raise ErrorDeNegocio("La venta ya está anulada")
    return venta


def devolver(
    sesion: Session, venta_id: uuid.UUID, datos: DevolucionVentaCrear, actor: UsuarioActual
) -> DevolucionVenta:
    venta = _venta_bloqueada(sesion, venta_id)
    return _registrar(sesion, venta, _lineas(sesion, venta, datos.items), datos, actor, False)


def anular(
    sesion: Session, venta_id: uuid.UUID, datos: Reintegro, actor: UsuarioActual
) -> DevolucionVenta:
    venta = _venta_bloqueada(sesion, venta_id)
    return _registrar(sesion, venta, _lineas(sesion, venta, None), datos, actor, True)
