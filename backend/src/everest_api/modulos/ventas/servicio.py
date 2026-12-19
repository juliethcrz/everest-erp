"""Ventas de contado.

Una venta, en una sola transacción:
1. valida precios y descuentos contra el catálogo y el tope permitido,
2. bloquea los lotes de cada variante en la sede y reparte las unidades con PEPS,
3. descuenta el inventario y deja en el kardex de qué lote salió cada unidad,
4. guarda el costo real de lo vendido, que es la base de la ganancia.

Dos ventas de la última unidad al mismo tiempo: la segunda espera el bloqueo de la
primera, encuentra el lote en cero y se rechaza. El inventario nunca queda negativo.
"""

import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import TipoMovimientoSaldoCliente
from everest_api.modulos.catalogo.modelos import Producto, Variante
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.inventario.peps import LoteDisponible, StockInsuficiente, asignar_peps
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.sistema import modulos
from everest_api.modulos.sistema.modelos import CodigoModulo
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.esquemas import (
    ItemVentaSalida,
    PagoCrear,
    VentaCrear,
    VentaResumen,
    VentaSalida,
)
from everest_api.modulos.ventas.liquidacion import liquidar
from everest_api.modulos.ventas.modelos import (
    EstadoVenta,
    FormaPago,
    ItemVenta,
    MedioPago,
    PagoVenta,
    Venta,
)

BOGOTA = ZoneInfo("America/Bogota")
DOCUMENTO = "VENTA"
PERMISO_SIN_TOPE = "ventas.descuento_sin_tope"
PERMISO_EXCEDER_CUPO = "cartera.exceder_cupo"
DEVOLUCION = "DEVOLUCION_VENTA"


def describir(venta: Venta, ver_costos: bool) -> VentaSalida:
    return VentaSalida(
        id=venta.id,
        numero=venta.numero,
        fecha=venta.fecha,
        sede_id=venta.sede_id,
        cliente_id=venta.cliente_id,
        cliente_nombre=venta.cliente_nombre,
        cliente_tipo_documento=venta.cliente_tipo_documento,
        cliente_numero_documento=venta.cliente_numero_documento,
        forma_pago=venta.forma_pago,
        pagos=[PagoCrear(medio_pago=p.medio_pago, valor=p.valor) for p in venta.pagos],
        estado=venta.estado,
        subtotal=venta.subtotal,
        descuento=venta.descuento,
        iva=venta.iva,
        total=venta.total,
        saldo_aplicado=venta.saldo_aplicado,
        costo_total=venta.costo_total if ver_costos else None,
        ganancia=venta.total - venta.iva - venta.costo_total if ver_costos else None,
        observaciones=venta.observaciones,
        items=[
            ItemVentaSalida(
                variante_id=item.variante_id,
                sku=item.sku,
                descripcion=item.descripcion,
                cantidad=item.cantidad,
                precio_unitario=item.precio_unitario,
                descuento=item.descuento,
                iva_pct=item.iva_pct,
                iva_valor=item.iva_valor,
                total=item.total,
                costo_total=item.costo_total if ver_costos else None,
            )
            for item in venta.items
        ],
    )


def resumir(venta: Venta) -> VentaResumen:
    return VentaResumen(
        id=venta.id,
        numero=venta.numero,
        fecha=venta.fecha,
        cliente_nombre=venta.cliente_nombre,
        forma_pago=venta.forma_pago,
        medios_pago=[p.medio_pago for p in venta.pagos],
        estado=venta.estado,
        total=venta.total,
    )


def obtener_venta(sesion: Session, venta_id: uuid.UUID) -> Venta:
    venta = sesion.scalars(
        select(Venta)
        .options(selectinload(Venta.items), selectinload(Venta.pagos))
        .where(Venta.id == venta_id)
    ).one_or_none()
    if venta is None:
        raise NoEncontrado("La venta no existe")
    return venta


def listar_ventas(
    sesion: Session,
    sede_id: uuid.UUID | None,
    cliente_id: uuid.UUID | None,
    desde: date | None,
    hasta: date | None,
    estado: EstadoVenta | None,
    medio_pago: MedioPago | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[Venta], int]:
    """Filtros de RF-048: fechas, cliente, estado y medio de pago."""
    filtros: list[ColumnElement[bool]] = []
    if estado:
        filtros.append(Venta.estado == estado)
    if medio_pago:
        filtros.append(Venta.pagos.any(PagoVenta.medio_pago == medio_pago))
    if sede_id:
        filtros.append(Venta.sede_id == sede_id)
    if cliente_id:
        filtros.append(Venta.cliente_id == cliente_id)
    if desde:
        filtros.append(Venta.fecha >= datetime.combine(desde, time.min, BOGOTA))
    if hasta:
        filtros.append(Venta.fecha <= datetime.combine(hasta, time.max, BOGOTA))

    total = sesion.scalar(select(func.count()).select_from(Venta).where(*filtros)) or 0
    ventas = sesion.scalars(
        select(Venta)
        .options(selectinload(Venta.pagos))
        .where(*filtros)
        .order_by(Venta.fecha.desc(), Venta.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    return list(ventas), total


def _buscar_por_clave(sesion: Session, clave: str) -> Venta | None:
    venta_id = sesion.scalar(select(Venta.id).where(Venta.clave_idempotencia == clave))
    return None if venta_id is None else obtener_venta(sesion, venta_id)


def _cliente(sesion: Session, cliente_id: uuid.UUID, bloquear: bool) -> Tercero:
    # Con crédito o saldo a favor se bloquea al cliente: dos ventas simultáneas no pueden
    # gastar el mismo cupo ni el mismo saldo
    cliente = sesion.get(Tercero, cliente_id, with_for_update=bloquear)
    if cliente is None or not cliente.es_cliente or not cliente.activo:
        raise ErrorDeNegocio("El cliente no existe o está inactivo")
    return cliente


def _variantes(sesion: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, Variante]:
    variantes = {
        v.id: v
        for v in sesion.scalars(
            select(Variante)
            .join(Producto)
            .options(selectinload(Variante.producto))
            .where(Variante.id.in_(ids), Variante.activo.is_(True), Producto.activo.is_(True))
        )
    }
    if len(variantes) != len(ids):
        raise ErrorDeNegocio("Uno o más productos no existen o están inactivos")
    return variantes


def _bloquear_lotes(
    sesion: Session, sede_id: uuid.UUID, ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[Lote]]:
    # Siempre en el mismo orden: dos ventas que compiten por los mismos lotes los piden en
    # igual secuencia y una simplemente espera a la otra, sin bloqueo mutuo (deadlock)
    lotes = sesion.scalars(
        select(Lote)
        .where(Lote.variante_id.in_(ids), Lote.sede_id == sede_id, Lote.cantidad_disponible > 0)
        .order_by(Lote.variante_id, Lote.fecha_entrada, Lote.creado_en, Lote.id)
        .with_for_update()
    )
    por_variante: dict[uuid.UUID, list[Lote]] = {i: [] for i in ids}
    for lote in lotes:
        por_variante[lote.variante_id].append(lote)
    return por_variante


def registrar_venta(
    sesion: Session, datos: VentaCrear, clave: str, actor: UsuarioActual
) -> tuple[Venta, bool]:
    """Devuelve la venta y si es nueva. Repetir la misma clave devuelve la venta original."""
    if existente := _buscar_por_clave(sesion, clave):
        return existente, False

    validar_sede(sesion, datos.sede_id)
    a_credito = datos.forma_pago == FormaPago.CREDITO
    if a_credito and not modulos.esta_activo(sesion, CodigoModulo.CARTERA):
        raise ErrorDeNegocio("Para vender a crédito hay que activar el módulo de Cartera")
    cliente = _cliente(sesion, datos.cliente_id, bloquear=a_credito or datos.saldo_aplicado > 0)
    ids = [item.variante_id for item in datos.items]
    variantes = _variantes(sesion, ids)
    tope = obtener_empresa(sesion).descuento_maximo_pct
    puede_sin_tope = PERMISO_SIN_TOPE in actor.permisos

    # Primera pasada: se valida todo sin tocar nada. Si un ítem falla, el inventario sigue
    # intacto y no se gasta un consecutivo
    lotes = _bloquear_lotes(sesion, datos.sede_id, ids)
    preparadas = []
    for pedido in datos.items:
        variante = variantes[pedido.variante_id]
        try:
            linea = liquidar(
                variante.precio_venta,
                pedido.cantidad,
                pedido.descuento_pct,
                datos.descuento_global_pct,
                variante.producto.iva_pct,
                pedido.descuento_valor,
            )
        except ValueError as error:
            raise ErrorDeNegocio(f"{variante.sku}: {error}") from None
        if linea.descuento_efectivo_pct > tope and not puede_sin_tope:
            raise ErrorDeNegocio(
                f"El descuento de {variante.sku} ({linea.descuento_efectivo_pct} %) supera el "
                f"máximo permitido ({tope} %). Pide autorización a un administrador"
            )
        disponibles = lotes[variante.id]
        try:
            consumos = asignar_peps(
                [
                    LoteDisponible(lote.id, lote.cantidad_disponible, lote.costo_unitario)
                    for lote in disponibles
                ],
                pedido.cantidad,
            )
        except StockInsuficiente as error:
            raise ErrorDeNegocio(
                f"No hay suficiente {variante.sku}: pediste {error.solicitado} "
                f"y hay {error.disponible}"
            ) from None
        preparadas.append((pedido, variante, linea, consumos, disponibles))

    por_cobrar, pagos = _validar_pago(
        sesion, datos, cliente, sum((p[2].total for p in preparadas), Decimal(0)), actor
    )

    # Segunda pasada: todo cuadra, se registra la venta
    ahora = datetime.now(UTC)
    venta = Venta(
        id=uuid.uuid4(),
        # El consecutivo bloquea su fila hasta el commit: la numeración queda sin saltos,
        # como lo exigirá la factura electrónica (ADR 010)
        numero=siguiente_numero(sesion, DOCUMENTO),
        fecha=ahora,
        cliente_id=cliente.id,
        sede_id=datos.sede_id,
        forma_pago=datos.forma_pago,
        saldo_aplicado=datos.saldo_aplicado,
        pagos=[PagoVenta(medio_pago=p.medio_pago, valor=p.valor) for p in pagos],
        estado=EstadoVenta.CONFIRMADA,
        clave_idempotencia=clave,
        cliente_tipo_documento=cliente.tipo_documento,
        cliente_numero_documento=cliente.numero_documento,
        cliente_nombre=cliente.nombre,
        observaciones=datos.observaciones,
        creado_por=actor.id,
    )
    subtotal = descuento = iva = total = costo = Decimal(0)

    for pedido, variante, linea, consumos, disponibles in preparadas:
        por_id = {lote.id: lote for lote in disponibles}
        for consumo in consumos:
            por_id[consumo.lote_id].cantidad_disponible -= consumo.cantidad
        costo_linea = sum((c.costo_total for c in consumos), Decimal(0))

        venta.items.append(
            ItemVenta(
                variante_id=variante.id,
                sku=variante.sku,
                descripcion=_descripcion(variante),
                cantidad=pedido.cantidad,
                precio_unitario=variante.precio_venta,
                descuento=linea.descuento,
                iva_pct=variante.producto.iva_pct,
                iva_valor=linea.iva_valor,
                total=linea.total,
                costo_total=costo_linea,
            )
        )
        sesion.add(
            Movimiento(
                variante_id=variante.id,
                sede_id=datos.sede_id,
                tipo=TipoMovimiento.SALIDA_VENTA,
                fecha=ahora,
                cantidad=pedido.cantidad,
                costo_total=costo_linea,
                documento_tipo=DOCUMENTO,
                documento_id=venta.id,
                creado_por=actor.id,
                lotes=[
                    MovimientoLote(
                        lote_id=c.lote_id, cantidad=c.cantidad, costo_unitario=c.costo_unitario
                    )
                    for c in consumos
                ],
            )
        )
        subtotal += linea.bruto
        descuento += linea.descuento
        iva += linea.iva_valor
        total += linea.total
        costo += costo_linea

    venta.subtotal, venta.descuento, venta.iva = subtotal, descuento, iva
    venta.total, venta.costo_total = total, costo
    sesion.add(venta)
    # La cuenta por cobrar apunta a la venta: la venta debe existir antes en la base
    sesion.flush()
    if datos.saldo_aplicado:
        cartera.mover_saldo(
            sesion,
            cliente.id,
            TipoMovimientoSaldoCliente.USO_EN_VENTA,
            -datos.saldo_aplicado,
            DOCUMENTO,
            venta.id,
            actor,
        )
    if a_credito:
        cartera.abrir_cuenta(sesion, venta, por_cobrar, cliente.dias_credito)
    auditoria.registrar(
        sesion,
        entidad="Venta",
        entidad_id=venta.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={
            "numero": venta.numero,
            "forma_pago": datos.forma_pago,
            "total": str(total),
            "descuento": str(descuento),
        },
    )

    try:
        sesion.commit()
    except IntegrityError:
        # Otro reintento con la misma clave ganó la carrera: se responde con esa venta
        sesion.rollback()
        if existente := _buscar_por_clave(sesion, clave):
            return existente, False
        raise
    return obtener_venta(sesion, venta.id), True


def _validar_pago(
    sesion: Session, datos: VentaCrear, cliente: Tercero, total: Decimal, actor: UsuarioActual
) -> tuple[Decimal, list[PagoCrear]]:
    """Revisa saldo a favor, pagos y cupo. Devuelve lo que queda por cobrar y los pagos."""
    if datos.saldo_aplicado > total:
        raise ErrorDeNegocio("El saldo aplicado no puede superar el total de la venta")
    if datos.saldo_aplicado > cartera.saldo_a_favor(sesion, cliente.id):
        raise ErrorDeNegocio(f"{cliente.nombre} no tiene ese saldo a favor")
    por_cobrar = total - datos.saldo_aplicado

    if datos.forma_pago == FormaPago.CONTADO:
        if datos.pagos:
            pagado = sum((p.valor for p in datos.pagos), Decimal(0))
            if pagado != por_cobrar:
                raise ErrorDeNegocio(
                    f"Los pagos suman {pagado} y la venta es por {por_cobrar}: deben coincidir"
                )
            return por_cobrar, datos.pagos
        if por_cobrar == 0:
            return por_cobrar, []
        if datos.medio_pago is None:
            raise ErrorDeNegocio("Indica el medio de pago")
        return por_cobrar, [PagoCrear(medio_pago=datos.medio_pago, valor=por_cobrar)]

    if por_cobrar == 0:
        raise ErrorDeNegocio("El saldo a favor cubre toda la venta: regístrala de contado")

    # Política de Everest: el crédito se da solo a quien el administrador le asignó cupo
    cupo = cliente.cupo_credito or Decimal(0)
    debe = cartera.deuda(sesion, cliente.id)
    if debe + por_cobrar > cupo and PERMISO_EXCEDER_CUPO not in actor.permisos:
        if cupo == 0:
            raise ErrorDeNegocio(f"{cliente.nombre} no tiene cupo de crédito asignado")
        raise ErrorDeNegocio(
            f"La venta supera el cupo de {cliente.nombre}: debe {debe}, su cupo es {cupo} "
            f"y le quedan {max(cupo - debe, Decimal(0))}. Pide autorización a un administrador"
        )
    return por_cobrar, []


def _descripcion(variante: Variante) -> str:
    detalle = " ".join(str(valor) for valor in variante.atributos.values())
    return f"{variante.producto.nombre} {detalle}".strip()[:200]
