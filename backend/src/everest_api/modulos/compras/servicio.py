"""Compras: la única puerta normal de entrada de mercancía.

Registrar una compra, en una sola transacción:
1. toma el consecutivo (CMP-000001),
2. reparte el transporte entre los ítems para obtener el costo real de cada unidad,
3. crea un lote PEPS por ítem y su movimiento de entrada en el kardex.
Si cualquier paso falla, no queda nada a medias.
"""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.compras import pagar
from everest_api.modulos.compras.esquemas import (
    Anulacion,
    CompraCrear,
    CompraSalida,
    ComprasDeProveedor,
    DevolucionCrear,
    ItemCompraCrear,
    ItemCompraSalida,
    ResumenCompras,
    UltimoCosto,
)
from everest_api.modulos.compras.modelos import (
    Compra,
    DevolucionCompra,
    EstadoCompra,
    EstadoOrden,
    FormaPagoCompra,
    FormaReintegro,
    ItemCompra,
    ItemDevolucionCompra,
    ItemOrdenCompra,
    MovimientoSaldoProveedor,
    OrdenCompra,
    RepartoFlete,
    TipoMovimientoSaldo,
)
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.terceros.modelos import Tercero

CENTAVO = Decimal("0.01")
BOGOTA = ZoneInfo("America/Bogota")
CERO_COMPRAS = Decimal(0)
DOCUMENTO = "COMPRA"
DEVOLUCION = "DEVOLUCION_COMPRA"


def _nombre(variante: Variante) -> str:
    detalle = " ".join(str(v) for v in variante.atributos.values())
    return f"{variante.producto.nombre} {detalle}".strip()


def costos_con_transporte(
    items: list[ItemCompraCrear],
    transporte: Decimal,
    reparto: RepartoFlete = RepartoFlete.POR_VALOR,
) -> list[Decimal]:
    """Costo unitario final de cada ítem con el transporte repartido (RF-037).

    Por valor (lo normal): un edredón de 40.000 absorbe el doble de flete que una funda de
    20.000; repartir por unidades inflaría el costo de lo barato y escondería el de lo caro.
    Por unidades: cuando el flete se cobra por bulto y todo pesa parecido. Si todo llegó sin
    costo (una muestra, por ejemplo), se reparte por unidades.
    """
    # Peso de cada ítem en el reparto: su valor, o sus unidades
    pesos = [item.costo_unitario * item.cantidad for item in items]
    if reparto == RepartoFlete.POR_UNIDADES or not any(pesos):
        pesos = [Decimal(item.cantidad) for item in items]
    base = sum(pesos, Decimal(0))
    finales = []
    for item, peso in zip(items, pesos, strict=True):
        final = item.costo_unitario + transporte * peso / base / item.cantidad
        finales.append(final.quantize(CENTAVO, rounding=ROUND_HALF_UP))
    return finales


def porcentaje_flete(transporte: Decimal, mercancia: Decimal) -> Decimal:
    if not mercancia:
        return Decimal("0.0")
    return (100 * transporte / mercancia).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def por_proveedor(sesion: Session) -> list[ComprasDeProveedor]:
    """Lo comprado en 12 meses, la deuda y el saldo a favor de cada proveedor con movimiento."""
    desde = datetime.now(UTC) - timedelta(days=365)
    compras = sesion.execute(
        select(
            Compra.proveedor_id,
            func.coalesce(func.sum(Compra.total).filter(Compra.fecha >= desde), 0),
            func.coalesce(func.sum(Compra.subtotal).filter(Compra.fecha >= desde), 0),
            func.coalesce(func.sum(Compra.transporte).filter(Compra.fecha >= desde), 0),
            func.count().filter(Compra.fecha >= desde),
            func.max(Compra.fecha),
        )
        .where(Compra.estado == EstadoCompra.REGISTRADA)
        .group_by(Compra.proveedor_id)
    ).all()
    deudas = {d.proveedor_id: d for d in pagar.resumen(sesion).por_proveedor}
    a_favor = dict(
        sesion.execute(
            select(
                MovimientoSaldoProveedor.proveedor_id, func.sum(MovimientoSaldoProveedor.valor)
            ).group_by(MovimientoSaldoProveedor.proveedor_id)
        ).all()
    )
    ids = {c[0] for c in compras} | set(deudas) | set(a_favor)
    datos = {c[0]: c for c in compras}
    salida = []
    for proveedor_id in ids:
        fila = datos.get(proveedor_id)
        deuda = deudas.get(proveedor_id)
        mercancia = Decimal(fila[2]) if fila else CERO_COMPRAS
        salida.append(
            ComprasDeProveedor(
                proveedor_id=proveedor_id,
                comprado_12_meses=Decimal(fila[1]) if fila else CERO_COMPRAS,
                numero_compras=fila[4] if fila else 0,
                ultima_compra=fila[5].astimezone(BOGOTA).date() if fila and fila[5] else None,
                flete_pct=porcentaje_flete(Decimal(fila[3]), mercancia) if fila else CERO_COMPRAS,
                por_pagar=deuda.saldo if deuda else CERO_COMPRAS,
                vencido=deuda.vencido if deuda else CERO_COMPRAS,
                saldo_a_favor=Decimal(a_favor.get(proveedor_id) or 0),
            )
        )
    return sorted(salida, key=lambda p: p.comprado_12_meses, reverse=True)


def ultimos_costos(
    sesion: Session, proveedor_id: uuid.UUID, variantes: list[uuid.UUID]
) -> list[UltimoCosto]:
    """El costo unitario de la compra más reciente a ese proveedor, por producto.

    Sale del costo acordado (sin flete), que es lo que se escribe al registrar. Un producto
    que nunca se le compró a ese proveedor no aparece: el formulario usa el costo promedio.
    """
    if not variantes:
        return []
    reciente = (
        select(
            ItemCompra.variante_id,
            ItemCompra.costo_unitario,
            Compra.fecha,
            Compra.numero,
            func.row_number()
            .over(partition_by=ItemCompra.variante_id, order_by=Compra.fecha.desc())
            .label("orden"),
        )
        .join(Compra, Compra.id == ItemCompra.compra_id)
        .where(
            Compra.proveedor_id == proveedor_id,
            Compra.estado == EstadoCompra.REGISTRADA,
            ItemCompra.variante_id.in_(variantes),
        )
        .subquery()
    )
    filas = sesion.execute(
        select(
            reciente.c.variante_id, reciente.c.costo_unitario, reciente.c.fecha, reciente.c.numero
        ).where(reciente.c.orden == 1)
    ).all()
    return [
        UltimoCosto(
            variante_id=v,
            costo_unitario=c,
            fecha=f.astimezone(BOGOTA).date(),
            compra=n,
        )
        for v, c, f, n in filas
    ]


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
        reparto_flete=compra.reparto_flete,
        flete_pct=porcentaje_flete(compra.transporte, compra.subtotal),
        orden_id=compra.orden_id,
        factura_proveedor=compra.factura_proveedor,
        transportadora=compra.transportadora,
        observaciones=compra.observaciones,
        items=[
            ItemCompraSalida(
                variante_id=item.variante_id,
                sku=item.variante.sku,
                descripcion=_nombre(item.variante),
                cantidad=item.cantidad,
                costo_unitario=item.costo_unitario,
                costo_unitario_final=item.costo_unitario_final,
                total=item.total,
                es_adicional=item.es_adicional,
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
        # El nombre del proveedor va en cada fila: se carga de una vez, no compra por compra
        .options(selectinload(Compra.proveedor))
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
            selectinload(Compra.items)
            .selectinload(ItemCompra.variante)
            .selectinload(Variante.producto),
            selectinload(Compra.proveedor),
        )
        .where(Compra.id == compra_id)
    ).one_or_none()
    if compra is None:
        raise NoEncontrado("La compra no existe")
    return compra


def validar_proveedor(sesion: Session, proveedor_id: uuid.UUID) -> None:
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


def validar_variantes(sesion: Session, ids: list[uuid.UUID]) -> None:
    activas = sesion.scalars(
        select(func.count())
        .select_from(Variante)
        .where(Variante.id.in_(ids), Variante.activo.is_(True))
    ).one()
    if activas != len(ids):
        raise ErrorDeNegocio("Una o más variantes no existen o están inactivas")


def registrar_compra(
    sesion: Session,
    datos: CompraCrear,
    actor: UsuarioActual,
    orden: OrdenCompra | None = None,
    adicionales: frozenset[uuid.UUID] = frozenset(),
) -> Compra:
    """Registra una recepción. Con `orden`, queda ligada a ella; `adicionales` son las
    variantes que llegaron sin estar pedidas."""
    validar_proveedor(sesion, datos.proveedor_id)
    validar_sede(sesion, datos.sede_id)
    validar_variantes(sesion, [item.variante_id for item in datos.items])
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
        factura_proveedor=datos.factura_proveedor,
        transportadora=datos.transportadora,
        reparto_flete=datos.reparto_flete,
        orden_id=orden.id if orden else None,
        creado_por=actor.id,
    )
    sesion.add(compra)
    sesion.flush()

    for item, costo_final in zip(
        datos.items,
        costos_con_transporte(datos.items, datos.transporte, datos.reparto_flete),
        strict=True,
    ):
        costo_total = costo_final * item.cantidad
        compra.items.append(
            ItemCompra(
                variante_id=item.variante_id,
                cantidad=item.cantidad,
                costo_unitario=item.costo_unitario,
                costo_unitario_final=costo_final,
                total=costo_total,
                es_adicional=item.variante_id in adicionales,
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
    if datos.forma_pago == FormaPagoCompra.CREDITO and compra.total > compra.saldo_aplicado:
        pagar.abrir_cuenta(sesion, compra, datos.pago_inicial, datos.medio_pago_inicial, actor)

    auditoria.registrar(
        sesion,
        entidad="Compra",
        entidad_id=compra.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": compra.numero, "total": str(compra.total)},
    )
    if orden is None:
        sesion.commit()
        return obtener_compra(sesion, compra.id)
    # Con orden, quien llama actualiza lo recibido y confirma todo junto
    return compra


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

    # Lo que ya se había abonado de una compra a crédito no se pierde: queda a favor
    reintegro = compra.saldo_aplicado + pagar.anular_cuenta(sesion, compra.id)
    if reintegro:
        _mover_saldo(
            sesion,
            compra.proveedor_id,
            TipoMovimientoSaldo.REINTEGRO_ANULACION,
            reintegro,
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
        .options(
            selectinload(Compra.items)
            .selectinload(ItemCompra.variante)
            .selectinload(Variante.producto)
        )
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

    # Si la compra se debía, la devolución rebaja primero esa deuda; solo lo que sobre
    # queda a favor o se reembolsa
    devolucion.aplicado_a_deuda = pagar.rebajar_por_devolucion(sesion, compra.id, devolucion.valor)
    restante = devolucion.valor - devolucion.aplicado_a_deuda
    if restante and datos.forma_reintegro == FormaReintegro.SALDO_A_FAVOR:
        _mover_saldo(
            sesion,
            compra.proveedor_id,
            TipoMovimientoSaldo.ABONO_DEVOLUCION,
            restante,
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


def resumen(sesion: Session) -> ResumenCompras:
    """Los indicadores de la cabecera de Compras."""
    ahora = datetime.now(BOGOTA)
    inicio_mes = ahora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    inicio_anterior = (inicio_mes - timedelta(days=1)).replace(day=1)
    valida = Compra.estado == EstadoCompra.REGISTRADA

    def comprado(desde: datetime, hasta: datetime) -> tuple[Decimal, Decimal, Decimal, int]:
        fila = sesion.execute(
            select(
                func.coalesce(func.sum(Compra.total), 0),
                func.coalesce(func.sum(Compra.subtotal), 0),
                func.coalesce(func.sum(Compra.transporte), 0),
                func.count(),
            ).where(valida, Compra.fecha >= desde, Compra.fecha < hasta)
        ).one()
        return fila[0], fila[1], fila[2], fila[3]

    total_mes, mercancia_mes, flete_mes, recepciones_mes = comprado(
        inicio_mes, ahora + timedelta(1)
    )
    total_anterior, *_ = comprado(inicio_anterior, inicio_mes)

    abiertas = OrdenCompra.estado.in_((EstadoOrden.POR_LLEGAR, EstadoOrden.RECIBIDA_A_MEDIAS))
    pendiente = func.greatest(ItemOrdenCompra.cantidad - ItemOrdenCompra.cantidad_recibida, 0)
    fila = sesion.execute(
        select(
            func.count(func.distinct(OrdenCompra.id)),
            func.coalesce(func.sum(pendiente * ItemOrdenCompra.costo_acordado), 0),
            func.min(OrdenCompra.llegada_esperada),
        )
        .join(ItemOrdenCompra, ItemOrdenCompra.orden_id == OrdenCompra.id)
        .where(abiertas)
    ).one()
    saldo = sesion.scalar(select(func.coalesce(func.sum(MovimientoSaldoProveedor.valor), 0)))
    return ResumenCompras(
        comprado_mes=total_mes,
        comprado_mes_anterior=total_anterior,
        recepciones_mes=recepciones_mes,
        ordenes_abiertas=fila[0],
        pendiente_por_recibir=fila[1],
        proxima_llegada=fila[2],
        flete_mes=flete_mes,
        flete_mes_pct=porcentaje_flete(flete_mes, mercancia_mes),
        saldo_a_favor_proveedores=saldo or Decimal(0),
    )
