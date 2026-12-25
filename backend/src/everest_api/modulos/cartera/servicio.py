"""Cartera: lo que deben los clientes, sus pagos y su saldo a favor."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, Subquery, case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from everest_api.core.busqueda import contiene
from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera.esquemas import (
    AbonoCrear,
    AplicacionSalida,
    CuentaSalida,
    DeudorSalida,
    EstadoCuentaCliente,
    ReciboResumen,
    ReciboSalida,
    ResumenCartera,
)
from everest_api.modulos.cartera.modelos import (
    Abono,
    CuentaPorCobrar,
    EstadoCuenta,
    MovimientoSaldoCliente,
    ReciboPago,
    TipoMovimientoSaldoCliente,
)
from everest_api.modulos.cartera.reparto import Deuda, PagoExcedeDeuda, repartir_pago
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import Venta

BOGOTA = ZoneInfo("America/Bogota")
CERO = Decimal("0.00")
PENDIENTE = CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE


def hoy() -> datetime:
    return datetime.now(BOGOTA)


# --- Saldo a favor -------------------------------------------------------------------


def saldo_a_favor(sesion: Session, cliente_id: uuid.UUID) -> Decimal:
    total = sesion.scalar(
        select(func.sum(MovimientoSaldoCliente.valor)).where(
            MovimientoSaldoCliente.cliente_id == cliente_id
        )
    )
    return total or CERO


def mover_saldo(
    sesion: Session,
    cliente_id: uuid.UUID,
    tipo: TipoMovimientoSaldoCliente,
    valor: Decimal,
    documento_tipo: str,
    documento_id: uuid.UUID,
    actor: UsuarioActual,
) -> None:
    sesion.add(
        MovimientoSaldoCliente(
            cliente_id=cliente_id,
            fecha=datetime.now(UTC),
            tipo=tipo,
            valor=valor,
            documento_tipo=documento_tipo,
            documento_id=documento_id,
            creado_por=actor.id,
        )
    )


# --- Deuda ---------------------------------------------------------------------------


def deuda(sesion: Session, cliente_id: uuid.UUID) -> Decimal:
    total = sesion.scalar(
        select(func.sum(CuentaPorCobrar.saldo)).where(
            CuentaPorCobrar.cliente_id == cliente_id, PENDIENTE
        )
    )
    return total or CERO


def abrir_cuenta(sesion: Session, venta: Venta, valor: Decimal, dias_credito: int) -> None:
    sesion.add(
        CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=venta.cliente_id,
            valor_inicial=valor,
            saldo=valor,
            fecha_vencimiento=venta.fecha.astimezone(BOGOTA).date() + timedelta(days=dias_credito),
        )
    )


def descontar_de_la_deuda(
    sesion: Session, venta_id: uuid.UUID, valor: Decimal, anular: bool
) -> Decimal:
    """Rebaja la deuda de una venta por una devolución. Devuelve cuánto se rebajó.

    Lo que exceda lo que todavía se debe es dinero ya pagado, y se reintegra aparte.
    """
    cuenta = sesion.scalars(
        select(CuentaPorCobrar).where(CuentaPorCobrar.venta_id == venta_id).with_for_update()
    ).one_or_none()
    if cuenta is None or cuenta.estado != EstadoCuenta.PENDIENTE:
        if cuenta is not None and anular:
            cuenta.estado = EstadoCuenta.ANULADA
        return CERO

    rebaja = min(valor, cuenta.saldo)
    cuenta.saldo -= rebaja
    if anular:
        cuenta.estado = EstadoCuenta.ANULADA
    elif cuenta.saldo == 0:
        cuenta.estado = EstadoCuenta.PAGADA
    return rebaja


# --- Abonos --------------------------------------------------------------------------


def _describir_recibo(sesion: Session, recibo: ReciboPago) -> ReciboSalida:
    filas = sesion.execute(
        select(Venta.numero, Abono.valor, CuentaPorCobrar.saldo)
        .join(CuentaPorCobrar, CuentaPorCobrar.id == Abono.cuenta_id)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(Abono.recibo_id == recibo.id)
        .order_by(Venta.fecha)
    )
    return ReciboSalida(
        id=recibo.id,
        numero=recibo.numero,
        fecha=recibo.fecha,
        cliente_id=recibo.cliente_id,
        valor=recibo.valor,
        medio_pago=recibo.medio_pago,
        referencia=recibo.referencia,
        eliminado_en=recibo.eliminado_en,
        deuda_restante=deuda(sesion, recibo.cliente_id),
        aplicado_a=[
            AplicacionSalida(venta_numero=numero, valor=valor, saldo_restante=saldo)
            for numero, valor, saldo in filas
        ],
    )


def registrar_abono(
    sesion: Session, datos: AbonoCrear, clave: str, actor: UsuarioActual
) -> tuple[ReciboSalida, bool]:
    """Registra un pago del cliente y lo reparte desde su deuda más antigua."""
    existente = sesion.scalars(
        select(ReciboPago).where(ReciboPago.clave_idempotencia == clave)
    ).one_or_none()
    if existente is not None:
        return _describir_recibo(sesion, existente), False

    # Bloquear al cliente serializa sus pagos: dos abonos simultáneos no se reparten
    # sobre el mismo saldo
    cliente = sesion.get(Tercero, datos.cliente_id, with_for_update=True)
    if cliente is None or not cliente.es_cliente:
        raise NoEncontrado("El cliente no existe")

    cuentas = list(
        sesion.scalars(
            select(CuentaPorCobrar)
            .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
            .where(CuentaPorCobrar.cliente_id == cliente.id, PENDIENTE)
            .order_by(Venta.fecha, Venta.numero)
            .with_for_update(of=CuentaPorCobrar)
        )
    )
    try:
        aplicaciones = repartir_pago([Deuda(c.id, c.saldo) for c in cuentas], datos.valor)
    except PagoExcedeDeuda as error:
        raise ErrorDeNegocio(
            f"El abono de {error.valor} supera el saldo de {cliente.nombre} ({error.deuda})"
        ) from None

    ahora = datetime.now(UTC)
    recibo = ReciboPago(
        numero=siguiente_numero(sesion, "RECIBO"),
        cliente_id=cliente.id,
        fecha=ahora,
        valor=datos.valor,
        medio_pago=datos.medio_pago,
        referencia=datos.referencia,
        clave_idempotencia=clave,
        creado_por=actor.id,
    )
    por_id = {c.id: c for c in cuentas}
    for aplicacion in aplicaciones:
        cuenta = por_id[aplicacion.cuenta_id]
        cuenta.saldo -= aplicacion.valor
        if cuenta.saldo == 0:
            cuenta.estado = EstadoCuenta.PAGADA
        recibo.abonos.append(Abono(cuenta_id=cuenta.id, fecha=ahora, valor=aplicacion.valor))
    sesion.add(recibo)
    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="ReciboPago",
        entidad_id=recibo.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": recibo.numero, "cliente": cliente.nombre, "valor": str(datos.valor)},
    )
    try:
        sesion.commit()
    except IntegrityError:
        sesion.rollback()
        repetido = sesion.scalars(
            select(ReciboPago).where(ReciboPago.clave_idempotencia == clave)
        ).one_or_none()
        if repetido is None:
            raise
        return _describir_recibo(sesion, repetido), False
    return _describir_recibo(sesion, recibo), True


# --- Consultas -----------------------------------------------------------------------


def _por_deudor() -> Subquery:
    hoy_bogota = hoy().date()
    vencido = case((CuentaPorCobrar.fecha_vencimiento < hoy_bogota, CuentaPorCobrar.saldo), else_=0)
    return (
        select(
            CuentaPorCobrar.cliente_id,
            func.sum(CuentaPorCobrar.saldo).label("deuda"),
            func.sum(vencido).label("vencido"),
            func.min(Venta.fecha).label("desde"),
            func.min(CuentaPorCobrar.fecha_vencimiento).label("primer_vencimiento"),
        )
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(PENDIENTE)
        .group_by(CuentaPorCobrar.cliente_id)
        .subquery()
    )


def listar_deudores(
    sesion: Session, buscar: str | None, solo_en_mora: bool, limite: int, desplazamiento: int
) -> tuple[list[DeudorSalida], int]:
    deudores = _por_deudor()
    filtros: list[ColumnElement[bool]] = []
    if buscar:
        filtros.append(contiene(Tercero.nombre, buscar))
    if solo_en_mora:
        filtros.append(deudores.c.vencido > 0)
    consulta = (
        select(Tercero.id, Tercero.nombre, Tercero.celular, deudores)
        .join(deudores, deudores.c.cliente_id == Tercero.id)
        .where(*filtros)
    )
    total = sesion.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    hoy_bogota = hoy().date()
    filas = sesion.execute(
        # Primero quien lleva más tiempo en mora: es a quien hay que cobrarle hoy
        consulta.order_by(deudores.c.primer_vencimiento, Tercero.nombre)
        .limit(limite)
        .offset(desplazamiento)
    )
    return [
        DeudorSalida(
            cliente_id=f.id,
            nombre=f.nombre,
            celular=f.celular,
            deuda=f.deuda,
            vencido=f.vencido,
            deuda_desde=f.desde,
            dias_mora=max((hoy_bogota - f.primer_vencimiento).days, 0),
        )
        for f in filas
    ], total


def resumen(sesion: Session) -> ResumenCartera:
    deudores = _por_deudor()
    fila = sesion.execute(
        select(
            func.coalesce(func.sum(deudores.c.deuda), 0),
            func.coalesce(func.sum(deudores.c.vencido), 0),
            func.count(),
            func.count().filter(deudores.c.vencido > 0),
        )
    ).one()
    return ResumenCartera(
        total=fila[0], vencido=fila[1], clientes_con_deuda=fila[2], clientes_en_mora=fila[3]
    )


def estado_de_cuenta(sesion: Session, cliente_id: uuid.UUID) -> EstadoCuentaCliente:
    cliente = sesion.get(Tercero, cliente_id)
    if cliente is None or not cliente.es_cliente:
        raise NoEncontrado("El cliente no existe")
    filas = sesion.execute(
        select(CuentaPorCobrar, Venta.numero, Venta.fecha)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(CuentaPorCobrar.cliente_id == cliente_id, PENDIENTE)
        .order_by(Venta.fecha)
    )
    cuentas = [
        CuentaSalida(
            venta_id=cuenta.venta_id,
            venta_numero=numero,
            fecha=fecha,
            valor_inicial=cuenta.valor_inicial,
            saldo=cuenta.saldo,
            vence=cuenta.fecha_vencimiento,
        )
        for cuenta, numero, fecha in filas
    ]
    return EstadoCuentaCliente(
        cliente_id=cliente_id,
        deuda=sum((c.saldo for c in cuentas), CERO),
        saldo_a_favor=saldo_a_favor(sesion, cliente_id),
        cuentas=cuentas,
    )


def obtener_recibo(sesion: Session, recibo_id: uuid.UUID) -> ReciboSalida:
    recibo = sesion.scalars(
        select(ReciboPago)
        .options(selectinload(ReciboPago.abonos))
        .where(ReciboPago.id == recibo_id)
    ).one_or_none()
    if recibo is None:
        raise NoEncontrado("El recibo no existe")
    return _describir_recibo(sesion, recibo)


# --- Eliminar y restaurar abonos (RF-074) ----------------------------------------------


def _recibo_bloqueado(sesion: Session, recibo_id: uuid.UUID) -> ReciboPago:
    recibo = sesion.scalars(
        select(ReciboPago)
        .options(selectinload(ReciboPago.abonos))
        .where(ReciboPago.id == recibo_id)
        .with_for_update(of=ReciboPago)
    ).one_or_none()
    if recibo is None:
        raise NoEncontrado("El recibo no existe")
    return recibo


def _cuentas_del_recibo(sesion: Session, recibo: ReciboPago) -> dict[uuid.UUID, CuentaPorCobrar]:
    ids = [abono.cuenta_id for abono in recibo.abonos]
    return {
        c.id: c
        for c in sesion.scalars(
            select(CuentaPorCobrar).where(CuentaPorCobrar.id.in_(ids)).with_for_update()
        )
    }


def eliminar_recibo(
    sesion: Session, recibo_id: uuid.UUID, motivo: str, actor: UsuarioActual
) -> ReciboSalida:
    """Deshace un pago: la deuda vuelve a como estaba. El recibo queda tachado, no se borra.

    Todo en una transacción: o se revierten todas las cuentas del recibo o ninguna (RF-067).
    """
    recibo = _recibo_bloqueado(sesion, recibo_id)
    if recibo.eliminado_en is not None:
        raise ErrorDeNegocio("El recibo ya está eliminado")
    cuentas = _cuentas_del_recibo(sesion, recibo)
    if any(c.estado == EstadoCuenta.ANULADA for c in cuentas.values()):
        raise ErrorDeNegocio("No se puede eliminar: una de las ventas que pagó ya fue anulada")

    for abono in recibo.abonos:
        cuenta = cuentas[abono.cuenta_id]
        cuenta.saldo += abono.valor
        cuenta.estado = EstadoCuenta.PENDIENTE
    recibo.eliminado_en = datetime.now(UTC)
    recibo.eliminado_por = actor.id
    recibo.motivo_eliminacion = motivo
    auditoria.registrar(
        sesion,
        entidad="ReciboPago",
        entidad_id=recibo.id,
        accion="ELIMINAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": recibo.numero, "valor": str(recibo.valor), "motivo": motivo},
    )
    sesion.commit()
    return _describir_recibo(sesion, recibo)


def restaurar_recibo(sesion: Session, recibo_id: uuid.UUID, actor: UsuarioActual) -> ReciboSalida:
    recibo = _recibo_bloqueado(sesion, recibo_id)
    if recibo.eliminado_en is None:
        raise ErrorDeNegocio("El recibo no está eliminado")
    cuentas = _cuentas_del_recibo(sesion, recibo)
    for abono in recibo.abonos:
        cuenta = cuentas[abono.cuenta_id]
        if cuenta.estado != EstadoCuenta.PENDIENTE or cuenta.saldo < abono.valor:
            raise ErrorDeNegocio(
                "No se puede restaurar: esa deuda ya se pagó con otro abono. "
                "Si el cliente pagó de más, registre un abono nuevo"
            )
    for abono in recibo.abonos:
        cuenta = cuentas[abono.cuenta_id]
        cuenta.saldo -= abono.valor
        if cuenta.saldo == 0:
            cuenta.estado = EstadoCuenta.PAGADA
    recibo.eliminado_en = recibo.eliminado_por = recibo.motivo_eliminacion = None
    auditoria.registrar(
        sesion,
        entidad="ReciboPago",
        entidad_id=recibo.id,
        accion="RESTAURAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": recibo.numero, "valor": str(recibo.valor)},
    )
    sesion.commit()
    return _describir_recibo(sesion, recibo)


def listar_recibos(
    sesion: Session,
    cliente_id: uuid.UUID | None,
    incluir_eliminados: bool,
    limite: int,
    desplazamiento: int,
) -> tuple[list[ReciboResumen], int]:
    filtros: list[ColumnElement[bool]] = []
    if cliente_id:
        filtros.append(ReciboPago.cliente_id == cliente_id)
    if not incluir_eliminados:
        filtros.append(ReciboPago.eliminado_en.is_(None))
    total = sesion.scalar(select(func.count()).select_from(ReciboPago).where(*filtros)) or 0
    filas = sesion.execute(
        select(ReciboPago, Tercero.nombre)
        .join(Tercero, Tercero.id == ReciboPago.cliente_id)
        .where(*filtros)
        .order_by(ReciboPago.fecha.desc(), ReciboPago.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    return [
        ReciboResumen(
            id=r.id,
            numero=r.numero,
            fecha=r.fecha,
            cliente_id=r.cliente_id,
            cliente_nombre=nombre,
            valor=r.valor,
            medio_pago=r.medio_pago,
            referencia=r.referencia,
            eliminado_en=r.eliminado_en,
            motivo_eliminacion=r.motivo_eliminacion,
        )
        for r, nombre in filas
    ], total
