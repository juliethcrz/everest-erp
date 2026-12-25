"""Órdenes de compra y su recepción (RF-052 a RF-054 y RF-108).

La orden es lo que se le pidió al proveedor; la recepción, lo que de verdad llegó. Pueden
no coincidir: llegan menos (la orden queda recibida a medias y lo que falta sigue
pendiente), llegan más, o llegan productos que no se pidieron. El inventario siempre se
mueve contra lo recibido, nunca contra lo pedido.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.compras import servicio as recepciones
from everest_api.modulos.compras.esquemas import (
    CompraCrear,
    ItemCompraCrear,
    ItemOrdenSalida,
    OrdenCrear,
    OrdenSalida,
    RecepcionCrear,
)
from everest_api.modulos.compras.modelos import Compra, EstadoOrden, ItemOrdenCompra, OrdenCompra
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero

DOCUMENTO = "ORDEN_COMPRA"
ABIERTAS = (EstadoOrden.POR_LLEGAR, EstadoOrden.RECIBIDA_A_MEDIAS)


def _descripcion(item: ItemOrdenCompra) -> str:
    detalle = " ".join(str(v) for v in item.variante.atributos.values())
    return f"{item.variante.producto.nombre} {detalle}".strip()


def describir(orden: OrdenCompra) -> OrdenSalida:
    items = [
        ItemOrdenSalida(
            variante_id=item.variante_id,
            sku=item.variante.sku,
            descripcion=_descripcion(item),
            cantidad=item.cantidad,
            cantidad_recibida=item.cantidad_recibida,
            pendiente=max(item.cantidad - item.cantidad_recibida, 0),
            costo_acordado=item.costo_acordado,
            valor=item.costo_acordado * item.cantidad,
        )
        for item in orden.items
    ]
    return OrdenSalida(
        id=orden.id,
        numero=orden.numero,
        fecha=orden.fecha,
        proveedor_id=orden.proveedor_id,
        proveedor=orden.proveedor.nombre,
        sede_id=orden.sede_id,
        forma_pago=orden.forma_pago,
        llegada_esperada=orden.llegada_esperada,
        estado=orden.estado,
        desde_sugerencias=orden.desde_sugerencias,
        observaciones=orden.observaciones,
        unidades=sum(i.cantidad for i in items),
        recibidas=sum(min(i.cantidad_recibida, i.cantidad) for i in items),
        valor=sum((i.valor for i in items), Decimal(0)),
        items=items,
    )


def _cargar(sesion: Session, orden_id: uuid.UUID, bloquear: bool = False) -> OrdenCompra:
    consulta = (
        select(OrdenCompra)
        .options(
            selectinload(OrdenCompra.items)
            .selectinload(ItemOrdenCompra.variante)
            .selectinload(Variante.producto),
            selectinload(OrdenCompra.proveedor),
        )
        .where(OrdenCompra.id == orden_id)
    )
    if bloquear:
        consulta = consulta.with_for_update(of=OrdenCompra)
    orden = sesion.scalars(consulta).one_or_none()
    if orden is None:
        raise NoEncontrado("La orden de compra no existe")
    return orden


def obtener_orden(sesion: Session, orden_id: uuid.UUID) -> OrdenCompra:
    return _cargar(sesion, orden_id)


def listar_ordenes(
    sesion: Session,
    estado: EstadoOrden | None,
    solo_abiertas: bool,
    proveedor_id: uuid.UUID | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[OrdenCompra], int]:
    filtros: list[ColumnElement[bool]] = []
    if estado:
        filtros.append(OrdenCompra.estado == estado)
    elif solo_abiertas:
        filtros.append(OrdenCompra.estado.in_(ABIERTAS))
    if proveedor_id:
        filtros.append(OrdenCompra.proveedor_id == proveedor_id)
    total = sesion.scalar(select(func.count()).select_from(OrdenCompra).where(*filtros)) or 0
    ordenes = sesion.scalars(
        select(OrdenCompra)
        .options(
            selectinload(OrdenCompra.items)
            .selectinload(ItemOrdenCompra.variante)
            .selectinload(Variante.producto),
            selectinload(OrdenCompra.proveedor),
        )
        .where(*filtros)
        .order_by(OrdenCompra.fecha.desc(), OrdenCompra.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    return list(ordenes), total


def _auditar(
    sesion: Session, orden: OrdenCompra, accion: str, actor: UsuarioActual, **datos: object
) -> None:
    auditoria.registrar(
        sesion,
        entidad="OrdenCompra",
        entidad_id=orden.id,
        accion=accion,
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": orden.numero, **{k: str(v) for k, v in datos.items()}},
    )


def crear_orden(sesion: Session, datos: OrdenCrear, actor: UsuarioActual) -> OrdenCompra:
    recepciones.validar_proveedor(sesion, datos.proveedor_id)
    validar_sede(sesion, datos.sede_id)
    recepciones.validar_variantes(sesion, [item.variante_id for item in datos.items])

    orden = OrdenCompra(
        numero=siguiente_numero(sesion, DOCUMENTO),
        fecha=datetime.now(UTC),
        proveedor_id=datos.proveedor_id,
        sede_id=datos.sede_id,
        forma_pago=datos.forma_pago,
        llegada_esperada=datos.llegada_esperada,
        desde_sugerencias=datos.desde_sugerencias,
        observaciones=datos.observaciones,
        creado_por=actor.id,
        items=[
            ItemOrdenCompra(
                variante_id=i.variante_id, cantidad=i.cantidad, costo_acordado=i.costo_acordado
            )
            for i in datos.items
        ],
    )
    sesion.add(orden)
    sesion.flush()
    origen = "sugerencias de compra" if datos.desde_sugerencias else "a mano"
    _auditar(sesion, orden, "CREAR", actor, origen=origen)
    sesion.commit()
    return _cargar(sesion, orden.id)


def recibir(
    sesion: Session, orden_id: uuid.UUID, datos: RecepcionCrear, actor: UsuarioActual
) -> Compra:
    """Registra lo que llegó de una orden y actualiza cuánto falta por recibir."""
    orden = _cargar(sesion, orden_id, bloquear=True)
    if orden.estado not in ABIERTAS:
        raise ErrorDeNegocio("La orden ya está cerrada o cancelada")

    pedidos = {item.variante_id: item for item in orden.items}
    llegados = [item.variante_id for item in datos.items]
    if len(llegados) != len(set(llegados)):
        raise ErrorDeNegocio("Cada producto debe aparecer una sola vez; sume las cantidades")
    adicionales = frozenset(v for v in llegados if v not in pedidos)

    recepcion = recepciones.registrar_compra(
        sesion,
        CompraCrear(
            proveedor_id=orden.proveedor_id,
            sede_id=orden.sede_id,
            fecha=datos.fecha,
            forma_pago=orden.forma_pago,
            transporte=datos.transporte,
            reparto_flete=datos.reparto_flete,
            saldo_aplicado=datos.saldo_aplicado,
            factura_proveedor=datos.factura_proveedor,
            transportadora=datos.transportadora,
            observaciones=datos.observaciones,
            items=[
                ItemCompraCrear(
                    variante_id=i.variante_id, cantidad=i.cantidad, costo_unitario=i.costo_unitario
                )
                for i in datos.items
            ],
        ),
        actor,
        orden=orden,
        adicionales=adicionales,
    )

    for item in datos.items:
        if item.variante_id in pedidos:
            pedidos[item.variante_id].cantidad_recibida += item.cantidad
    completa = all(i.cantidad_recibida >= i.cantidad for i in orden.items)
    orden.estado = EstadoOrden.CERRADA if completa else EstadoOrden.RECIBIDA_A_MEDIAS
    _auditar(sesion, orden, "RECIBIR", actor, recepcion=recepcion.numero, estado=orden.estado)
    sesion.commit()
    return recepciones.obtener_compra(sesion, recepcion.id)


def cerrar(sesion: Session, orden_id: uuid.UUID, motivo: str, actor: UsuarioActual) -> OrdenCompra:
    """Cierra una orden recibida a medias cuando lo que falta ya no va a llegar."""
    orden = _cargar(sesion, orden_id, bloquear=True)
    if orden.estado != EstadoOrden.RECIBIDA_A_MEDIAS:
        raise ErrorDeNegocio("Solo se cierra a mano una orden recibida a medias")
    orden.estado = EstadoOrden.CERRADA
    _auditar(sesion, orden, "CERRAR", actor, motivo=motivo)
    sesion.commit()
    return _cargar(sesion, orden.id)


def cancelar(
    sesion: Session, orden_id: uuid.UUID, motivo: str, actor: UsuarioActual
) -> OrdenCompra:
    orden = _cargar(sesion, orden_id, bloquear=True)
    if orden.estado != EstadoOrden.POR_LLEGAR:
        raise ErrorDeNegocio("Una orden con mercancía recibida no se puede cancelar; debe cerrarse")
    orden.estado = EstadoOrden.CANCELADA
    _auditar(sesion, orden, "CANCELAR", actor, motivo=motivo)
    sesion.commit()
    return _cargar(sesion, orden.id)
