"""Compras: la única puerta normal de entrada de mercancía.

Registrar una compra, en una sola transacción:
1. toma el consecutivo (CMP-000001),
2. reparte el transporte entre los ítems para obtener el costo real de cada unidad,
3. crea un lote PEPS por ítem y su movimiento de entrada en el kardex.
Si cualquier paso falla, no queda nada a medias.
"""

import uuid
from datetime import UTC, date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.compras.esquemas import (
    Anulacion,
    CompraCrear,
    CompraSalida,
    DevolucionCrear,
    ItemCompraCrear,
    ItemCompraSalida,
)
from everest_api.modulos.compras.modelos import (
    Compra,
    DevolucionCompra,
    EstadoCompra,
    FormaReintegro,
    ItemCompra,
    ItemDevolucionCompra,
    MovimientoSaldoProveedor,
    TipoMovimientoSaldo,
)
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.terceros.modelos import Tercero

CENTAVO = Decimal("0.01")
BOGOTA = ZoneInfo("America/Bogota")
DOCUMENTO = "COMPRA"
DEVOLUCION = "DEVOLUCION_COMPRA"


def costos_con_transporte(items: list[ItemCompraCrear], transporte: Decimal) -> list[Decimal]:
    """Costo unitario final de cada ítem con el transporte repartido según su valor.

    Un edredón de 40.000 absorbe el doble de flete que una funda de 20.000: repartir por
    unidades inflaría el costo de lo barato y escondería el de lo caro. Si todo llegó sin
    costo (una muestra, por ejemplo), se reparte por unidades.
    """
    # Peso de cada ítem en el reparto: su valor, o sus unidades si la compra costó 0
    pesos = [item.costo_unitario * item.cantidad for item in items]
    if not any(pesos):
        pesos = [Decimal(item.cantidad) for item in items]
    base = sum(pesos, Decimal(0))
    finales = []
    for item, peso in zip(items, pesos, strict=True):
        final = item.costo_unitario + transporte * peso / base / item.cantidad
        finales.append(final.quantize(CENTAVO, rounding=ROUND_HALF_UP))
    return finales


def describir(compra: Compra) -> CompraSalida:
    return CompraSalida(
        id=compra.id,
        numero=compra.numero,
        fecha=compra.fecha,
        proveedor_id=compra.proveedor_id,
        proveedor=compra.proveedor.nombre,
        sede_id=compra.sede_id,
        forma_pago=compra.forma_pago,
        estado=compra.estado,
        subtotal=compra.subtotal,
        transporte=compra.transporte,
        total=compra.total,
        saldo_aplicado=compra.saldo_aplicado,
        por_pagar=compra.total - compra.saldo_aplicado,
        observaciones=compra.observaciones,
        items=[
            ItemCompraSalida(
                variante_id=item.variante_id,
                sku=item.variante.sku,
                cantidad=item.cantidad,
                costo_unitario=item.costo_unitario,
                costo_unitario_final=item.costo_unitario_final,
                total=item.total,
            )
            for item in compra.items
        ],
    )


def listar_compras(
    sesion: Session,
    proveedor_id: uuid.UUID | None,
    desde: date | None,
    hasta: date | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[Compra], int]:
    filtros: list[ColumnElement[bool]] = []
    if proveedor_id:
        filtros.append(Compra.proveedor_id == proveedor_id)
    # Los días se cuentan en hora de Bogotá, aunque en la base todo esté en UTC
    if desde:
        filtros.append(Compra.fecha >= datetime.combine(desde, time.min, BOGOTA))
    if hasta:
        filtros.append(Compra.fecha <= datetime.combine(hasta, time.max, BOGOTA))

    total = sesion.scalar(select(func.count()).select_from(Compra).where(*filtros)) or 0
    compras = sesion.scalars(
        select(Compra)
        .where(*filtros)
        .order_by(Compra.fecha.desc(), Compra.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    return list(compras), total


def obtener_compra(sesion: Session, compra_id: uuid.UUID) -> Compra:
    compra = sesion.scalars(
        select(Compra)
        .options(
            selectinload(Compra.items).selectinload(ItemCompra.variante),
            selectinload(Compra.proveedor),
        )
        .where(Compra.id == compra_id)
    ).one_or_none()
    if compra is None:
        raise NoEncontrado("La compra no existe")
    return compra


def _validar_proveedor(sesion: Session, proveedor_id: uuid.UUID) -> None:
    # La fila del proveedor queda bloqueada hasta el commit: dos compras simultáneas no
    # pueden gastar el mismo saldo a favor
    proveedor = sesion.get(Tercero, proveedor_id, with_for_update=True)
    if proveedor is None or not proveedor.es_proveedor or not proveedor.activo:
        raise ErrorDeNegocio("El proveedor no existe o está inactivo")


def saldo_a_favor(sesion: Session, proveedor_id: uuid.UUID) -> Decimal:
    total = sesion.scalar(
        select(func.sum(MovimientoSaldoProveedor.valor)).where(
            MovimientoSaldoProveedor.proveedor_id == proveedor_id
        )
    )
    return total or Decimal("0.00")


def movimientos_saldo(sesion: Session, proveedor_id: uuid.UUID) -> list[MovimientoSaldoProveedor]:
    return list(
        sesion.scalars(
            select(MovimientoSaldoProveedor)
            .where(MovimientoSaldoProveedor.proveedor_id == proveedor_id)
            .order_by(MovimientoSaldoProveedor.fecha, MovimientoSaldoProveedor.creado_en)
        )
    )


def _mover_saldo(
    sesion: Session,
    proveedor_id: uuid.UUID,
    tipo: TipoMovimientoSaldo,
    valor: Decimal,
    documento_tipo: str,
    documento_id: uuid.UUID,
    actor: UsuarioActual,
) -> None:
    sesion.add(
        MovimientoSaldoProveedor(
            proveedor_id=proveedor_id,
            fecha=datetime.now(UTC),
            tipo=tipo,
            valor=valor,
            documento_tipo=documento_tipo,
            documento_id=documento_id,
            creado_por=actor.id,
        )
    )


def _validar_variantes(sesion: Session, ids: list[uuid.UUID]) -> None:
    activas = sesion.scalars(
        select(func.count())
        .select_from(Variante)
        .where(Variante.id.in_(ids), Variante.activo.is_(True))
    ).one()
    if activas != len(ids):
        raise ErrorDeNegocio("Una o más variantes no existen o están inactivas")


def registrar_compra(sesion: Session, datos: CompraCrear, actor: UsuarioActual) -> Compra:
    _validar_proveedor(sesion, datos.proveedor_id)
    validar_sede(sesion, datos.sede_id)
    _validar_variantes(sesion, [item.variante_id for item in datos.items])
    if datos.saldo_aplicado > saldo_a_favor(sesion, datos.proveedor_id):
        raise ErrorDeNegocio("El saldo aplicado supera el saldo a favor con este proveedor")

    fecha = datos.fecha or datetime.now(UTC)
    subtotal = sum((i.costo_unitario * i.cantidad for i in datos.items), Decimal(0))
    compra = Compra(
        numero=siguiente_numero(sesion, DOCUMENTO),
        fecha=fecha,
        proveedor_id=datos.proveedor_id,
        sede_id=datos.sede_id,
        forma_pago=datos.forma_pago,
        transporte=datos.transporte,
        subtotal=subtotal,
        total=subtotal + datos.transporte,
        saldo_aplicado=datos.saldo_aplicado,
        observaciones=datos.observaciones,
        creado_por=actor.id,
    )
    sesion.add(compra)
    sesion.flush()

    for item, costo_final in zip(
        datos.items, costos_con_transporte(datos.items, datos.transporte), strict=True
    ):
        costo_total = costo_final * item.cantidad
        compra.items.append(
            ItemCompra(
                variante_id=item.variante_id,
                cantidad=item.cantidad,
                costo_unitario=item.costo_unitario,
                costo_unitario_final=costo_final,
                total=costo_total,
            )
        )
        lote = Lote(
            variante_id=item.variante_id,
            sede_id=datos.sede_id,
            fecha_entrada=fecha,
            costo_unitario=costo_final,
            cantidad_inicial=item.cantidad,
            cantidad_disponible=item.cantidad,
            origen_tipo=DOCUMENTO,
            origen_id=compra.id,
            creado_por=actor.id,
        )
        sesion.add(lote)
        sesion.flush()
        sesion.add(
            Movimiento(
                variante_id=item.variante_id,
                sede_id=datos.sede_id,
                tipo=TipoMovimiento.ENTRADA_COMPRA,
                fecha=fecha,
                cantidad=item.cantidad,
                costo_total=costo_total,
                documento_tipo=DOCUMENTO,
                documento_id=compra.id,
                creado_por=actor.id,
                lotes=[
                    MovimientoLote(
                        lote_id=lote.id, cantidad=item.cantidad, costo_unitario=costo_final
                    )
                ],
            )
        )

    if datos.saldo_aplicado:
        _mover_saldo(
            sesion,
            datos.proveedor_id,
            TipoMovimientoSaldo.USO_EN_COMPRA,
            -datos.saldo_aplicado,
            DOCUMENTO,
            compra.id,
            actor,
        )

    auditoria.registrar(
        sesion,
        entidad="Compra",
        entidad_id=compra.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": compra.numero, "total": str(compra.total)},
    )
    sesion.commit()
    return obtener_compra(sesion, compra.id)


def anular_compra(
    sesion: Session, compra_id: uuid.UUID, datos: Anulacion, actor: UsuarioActual
) -> Compra:
    """Retira del inventario lo que entró con la compra.

    Solo se permite si ninguna unidad de sus lotes se ha vendido o ajustado: devolver
    unidades que ya salieron dejaría el kardex y el costo de las ventas sin sentido.
    """
    compra = sesion.scalars(
        select(Compra).where(Compra.id == compra_id).with_for_update()
    ).one_or_none()
    if compra is None:
        raise NoEncontrado("La compra no existe")
    if compra.estado == EstadoCompra.ANULADA:
        raise ErrorDeNegocio("La compra ya está anulada")

    lotes = list(
        sesion.scalars(
            select(Lote)
            .where(Lote.origen_tipo == DOCUMENTO, Lote.origen_id == compra.id)
            .with_for_update()
        )
    )
    if any(lote.cantidad_disponible != lote.cantidad_inicial for lote in lotes):
        raise ErrorDeNegocio("No se puede anular: parte de esta mercancía ya se vendió o se ajustó")

    ahora = datetime.now(UTC)
    for lote in lotes:
        sesion.add(
            Movimiento(
                variante_id=lote.variante_id,
                sede_id=lote.sede_id,
                tipo=TipoMovimiento.SALIDA_ANULACION_COMPRA,
                fecha=ahora,
                cantidad=lote.cantidad_inicial,
                costo_total=lote.costo_unitario * lote.cantidad_inicial,
                documento_tipo=DOCUMENTO,
                documento_id=compra.id,
                observaciones=datos.motivo,
                creado_por=actor.id,
                lotes=[
                    MovimientoLote(
                        lote_id=lote.id,
                        cantidad=lote.cantidad_inicial,
                        costo_unitario=lote.costo_unitario,
                    )
                ],
            )
        )
        lote.cantidad_disponible = 0

    if compra.saldo_aplicado:
        _mover_saldo(
            sesion,
            compra.proveedor_id,
            TipoMovimientoSaldo.REINTEGRO_ANULACION,
            compra.saldo_aplicado,
            DOCUMENTO,
            compra.id,
            actor,
        )
    compra.estado = EstadoCompra.ANULADA
    auditoria.registrar(
        sesion,
        entidad="Compra",
        entidad_id=compra.id,
        accion="ANULAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes={"estado": EstadoCompra.REGISTRADA},
        despues={"estado": EstadoCompra.ANULADA, "motivo": datos.motivo},
    )
    sesion.commit()
    return obtener_compra(sesion, compra.id)


def listar_devoluciones(sesion: Session, compra_id: uuid.UUID) -> list[DevolucionCompra]:
    return list(
        sesion.scalars(
            select(DevolucionCompra)
            .options(selectinload(DevolucionCompra.items))
            .where(DevolucionCompra.compra_id == compra_id)
            .order_by(DevolucionCompra.fecha)
        )
    )


def registrar_devolucion(
    sesion: Session, compra_id: uuid.UUID, datos: DevolucionCrear, actor: UsuarioActual
) -> DevolucionCompra:
    """Regresa al proveedor parte de lo que llegó en una compra.

    Solo se devuelven unidades de esa compra que sigan en bodega. El proveedor reconoce el
    precio que se le pagó; el flete de esas unidades no se recupera y queda como pérdida.
    """
    compra = sesion.scalars(
        select(Compra)
        .options(selectinload(Compra.items).selectinload(ItemCompra.variante))
        .where(Compra.id == compra_id)
        .with_for_update()
    ).one_or_none()
    if compra is None:
        raise NoEncontrado("La compra no existe")
    if compra.estado == EstadoCompra.ANULADA:
        raise ErrorDeNegocio("La compra está anulada")

    items_compra = {item.variante_id: item for item in compra.items}
    lotes = {
        lote.variante_id: lote
        for lote in sesion.scalars(
            select(Lote)
            .where(Lote.origen_tipo == DOCUMENTO, Lote.origen_id == compra.id)
            .with_for_update()
        )
    }

    ahora = datetime.now(UTC)
    devolucion = DevolucionCompra(
        # El id se asigna aquí porque los movimientos lo necesitan antes de guardar
        id=uuid.uuid4(),
        numero=siguiente_numero(sesion, DEVOLUCION),
        fecha=ahora,
        compra_id=compra.id,
        proveedor_id=compra.proveedor_id,
        forma_reintegro=datos.forma_reintegro,
        motivo=datos.motivo,
        valor=Decimal(0),
        costo_inventario=Decimal(0),
        creado_por=actor.id,
    )
    sesion.add(devolucion)

    for pedido in datos.items:
        item = items_compra.get(pedido.variante_id)
        if item is None:
            raise ErrorDeNegocio("Una de las variantes no hace parte de esta compra")
        lote = lotes[pedido.variante_id]
        if pedido.cantidad > lote.cantidad_disponible:
            raise ErrorDeNegocio(
                f"De {item.variante.sku} quedan {lote.cantidad_disponible} unidades "
                "de esta compra en bodega"
            )

        lote.cantidad_disponible -= pedido.cantidad
        costo_salida = item.costo_unitario_final * pedido.cantidad
        devolucion.valor += item.costo_unitario * pedido.cantidad
        devolucion.costo_inventario += costo_salida
        devolucion.items.append(
            ItemDevolucionCompra(
                variante_id=item.variante_id,
                cantidad=pedido.cantidad,
                costo_unitario=item.costo_unitario,
                costo_unitario_final=item.costo_unitario_final,
            )
        )
        sesion.add(
            Movimiento(
                variante_id=item.variante_id,
                sede_id=compra.sede_id,
                tipo=TipoMovimiento.SALIDA_DEVOLUCION_PROVEEDOR,
                fecha=ahora,
                cantidad=pedido.cantidad,
                costo_total=costo_salida,
                documento_tipo=DEVOLUCION,
                documento_id=devolucion.id,
                observaciones=datos.motivo,
                creado_por=actor.id,
                lotes=[
                    MovimientoLote(
                        lote_id=lote.id,
                        cantidad=pedido.cantidad,
                        costo_unitario=item.costo_unitario_final,
                    )
                ],
            )
        )

    if datos.forma_reintegro == FormaReintegro.SALDO_A_FAVOR:
        _mover_saldo(
            sesion,
            compra.proveedor_id,
            TipoMovimientoSaldo.ABONO_DEVOLUCION,
            devolucion.valor,
            DEVOLUCION,
            devolucion.id,
            actor,
        )

    auditoria.registrar(
        sesion,
        entidad="DevolucionCompra",
        entidad_id=devolucion.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={
            "numero": devolucion.numero,
            "compra": compra.numero,
            "valor": str(devolucion.valor),
            "forma_reintegro": datos.forma_reintegro,
            "motivo": datos.motivo,
        },
    )
    sesion.commit()
    return devolucion
