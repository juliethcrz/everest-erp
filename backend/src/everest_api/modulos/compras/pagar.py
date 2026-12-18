"""Cuentas por pagar a proveedores (RF-081).

Cada compra a crédito abre una cuenta que vence según el plazo del proveedor. Se paga por
cuenta, no por saldo general, porque así cobran los proveedores: factura por factura.

- Un pago no se borra: se anula con motivo y su valor vuelve a la cuenta.
- Anular la compra anula su cuenta; lo que ya se había pagado queda como saldo a favor
  con el proveedor (eso lo hace el servicio de compras).
- Una devolución al proveedor rebaja primero lo que se le debe por esa compra.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from everest_api.core.errores import Conflicto, ErrorDeNegocio, NoEncontrado
from everest_api.core.tipos import MedioPago
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras.esquemas import (
    CuentaPorPagarDetalle,
    CuentaPorPagarSalida,
    DeudaConProveedor,
    PagoProveedorCrear,
    PagoProveedorSalida,
    ResumenPorPagar,
)
from everest_api.modulos.compras.modelos import (
    Compra,
    CuentaPorPagar,
    DevolucionCompra,
    EstadoCuentaPorPagar,
    PagoProveedor,
)
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.terceros.modelos import Tercero

SECUENCIA = "PAGO_PROVEEDOR"
VIGENTE = PagoProveedor.anulado_en.is_(None)


def _hoy() -> date:
    return datetime.now(BOGOTA).date()


def _nuevo_pago(
    sesion: Session,
    cuenta: CuentaPorPagar,
    valor: Decimal,
    medio: MedioPago,
    referencia: str | None,
    clave: str,
    fecha: datetime,
    actor: UsuarioActual,
) -> PagoProveedor:
    pago = PagoProveedor(
        numero=siguiente_numero(sesion, SECUENCIA),
        cuenta_id=cuenta.id,
        proveedor_id=cuenta.proveedor_id,
        fecha=fecha,
        valor=valor,
        medio_pago=medio,
        referencia=referencia,
        clave_idempotencia=clave,
        creado_por=actor.id,
    )
    cuenta.saldo -= valor
    if cuenta.saldo == 0:
        cuenta.estado = EstadoCuentaPorPagar.PAGADA
    sesion.add(pago)
    return pago


def abrir_cuenta(
    sesion: Session,
    compra: Compra,
    pago_inicial: Decimal,
    medio_inicial: MedioPago | None,
    actor: UsuarioActual,
) -> CuentaPorPagar:
    """La cuenta de una compra a crédito, con el pago al recibir si lo hubo."""
    proveedor = sesion.get(Tercero, compra.proveedor_id)
    plazo = proveedor.dias_credito if proveedor else 30
    valor = compra.total - compra.saldo_aplicado
    cuenta = CuentaPorPagar(
        compra_id=compra.id,
        proveedor_id=compra.proveedor_id,
        valor_inicial=valor,
        saldo=valor,
        fecha_vencimiento=compra.fecha.astimezone(BOGOTA).date() + timedelta(days=plazo),
        estado=EstadoCuentaPorPagar.PENDIENTE,
    )
    sesion.add(cuenta)
    sesion.flush()
    if pago_inicial and medio_inicial is not None:
        _nuevo_pago(
            sesion,
            cuenta,
            pago_inicial,
            medio_inicial,
            "Pago al recibir",
            f"compra-{compra.id}",
            compra.fecha,
            actor,
        )
    return cuenta


def cuenta_de(sesion: Session, compra_id: uuid.UUID) -> CuentaPorPagar | None:
    return sesion.scalars(
        select(CuentaPorPagar).where(CuentaPorPagar.compra_id == compra_id).with_for_update()
    ).one_or_none()


def anular_cuenta(sesion: Session, compra_id: uuid.UUID) -> Decimal:
    """Anula la cuenta de una compra que se anula. Devuelve lo que ya se había pagado."""
    cuenta = cuenta_de(sesion, compra_id)
    if cuenta is None:
        return CERO
    pagado = cuenta.valor_inicial - cuenta.saldo - _devuelto(sesion, compra_id)
    cuenta.saldo = CERO
    cuenta.estado = EstadoCuentaPorPagar.ANULADA
    return max(pagado, CERO)


def _devuelto(sesion: Session, compra_id: uuid.UUID) -> Decimal:
    return (
        sesion.scalar(
            select(func.coalesce(func.sum(DevolucionCompra.aplicado_a_deuda), 0)).where(
                DevolucionCompra.compra_id == compra_id
            )
        )
        or CERO
    )


def rebajar_por_devolucion(sesion: Session, compra_id: uuid.UUID, valor: Decimal) -> Decimal:
    """Descuenta la devolución de lo que se debe por esa compra. Devuelve lo descontado."""
    cuenta = cuenta_de(sesion, compra_id)
    if cuenta is None or cuenta.estado != EstadoCuentaPorPagar.PENDIENTE:
        return CERO
    aplicado = min(valor, cuenta.saldo)
    cuenta.saldo -= aplicado
    if cuenta.saldo == 0:
        cuenta.estado = EstadoCuentaPorPagar.PAGADA
    return aplicado


def registrar_pago(
    sesion: Session,
    cuenta_id: uuid.UUID,
    datos: PagoProveedorCrear,
    clave: str,
    actor: UsuarioActual,
) -> tuple[CuentaPorPagarDetalle, bool]:
    existente = sesion.scalars(
        select(PagoProveedor).where(PagoProveedor.clave_idempotencia == clave)
    ).one_or_none()
    if existente is not None:
        if existente.cuenta_id != cuenta_id:
            raise Conflicto("Esa clave de idempotencia ya se usó para otro pago")
        return obtener(sesion, cuenta_id), False

    cuenta = sesion.get(CuentaPorPagar, cuenta_id, with_for_update=True)
    if cuenta is None:
        raise NoEncontrado("La cuenta por pagar no existe")
    if cuenta.estado != EstadoCuentaPorPagar.PENDIENTE:
        raise ErrorDeNegocio("Esta cuenta no tiene nada pendiente")
    if datos.valor > cuenta.saldo:
        raise ErrorDeNegocio(f"El pago de {datos.valor} supera lo que se debe ({cuenta.saldo})")
    pago = _nuevo_pago(
        sesion,
        cuenta,
        datos.valor,
        datos.medio_pago,
        datos.referencia,
        clave,
        datetime.now(UTC),
        actor,
    )
    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="PagoProveedor",
        entidad_id=pago.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": pago.numero, "valor": str(pago.valor), "cuenta": str(cuenta.id)},
    )
    sesion.commit()
    return obtener(sesion, cuenta_id), True


def anular_pago(
    sesion: Session, pago_id: uuid.UUID, motivo: str, actor: UsuarioActual
) -> CuentaPorPagarDetalle:
    pago = sesion.get(PagoProveedor, pago_id, with_for_update=True)
    if pago is None:
        raise NoEncontrado("El pago no existe")
    if pago.anulado_en is not None:
        raise ErrorDeNegocio("El pago ya está anulado")
    cuenta = sesion.get(CuentaPorPagar, pago.cuenta_id, with_for_update=True)
    assert cuenta is not None
    if cuenta.estado == EstadoCuentaPorPagar.ANULADA:
        raise ErrorDeNegocio("La compra de este pago está anulada")
    pago.anulado_en = datetime.now(UTC)
    pago.anulado_por = actor.id
    pago.motivo_anulacion = motivo
    cuenta.saldo += pago.valor
    cuenta.estado = EstadoCuentaPorPagar.PENDIENTE
    auditoria.registrar(
        sesion,
        entidad="PagoProveedor",
        entidad_id=pago.id,
        accion="ANULAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes={"valor": str(pago.valor)},
        despues={"motivo": motivo},
    )
    sesion.commit()
    return obtener(sesion, cuenta.id)


# --- Consultas --------------------------------------------------------------------


def _describir(cuenta: CuentaPorPagar, hoy: date) -> CuentaPorPagarSalida:
    return CuentaPorPagarSalida(
        id=cuenta.id,
        compra_id=cuenta.compra_id,
        compra_numero=cuenta.compra.numero,
        factura_proveedor=cuenta.compra.factura_proveedor,
        proveedor_id=cuenta.proveedor_id,
        proveedor=cuenta.proveedor.nombre,
        fecha_compra=cuenta.compra.fecha,
        valor_inicial=cuenta.valor_inicial,
        pagado=cuenta.valor_inicial - cuenta.saldo,
        saldo=cuenta.saldo,
        fecha_vencimiento=cuenta.fecha_vencimiento,
        dias_para_vencer=(cuenta.fecha_vencimiento - hoy).days,
        estado=cuenta.estado,
    )


def _con_relaciones() -> Select[CuentaPorPagar]:
    return select(CuentaPorPagar).options(
        joinedload(CuentaPorPagar.compra), joinedload(CuentaPorPagar.proveedor)
    )


def listar(
    sesion: Session,
    estado: EstadoCuentaPorPagar | None,
    proveedor_id: uuid.UUID | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[CuentaPorPagarSalida], int]:
    filtros = []
    if estado is not None:
        filtros.append(CuentaPorPagar.estado == estado)
    if proveedor_id is not None:
        filtros.append(CuentaPorPagar.proveedor_id == proveedor_id)
    total = sesion.scalar(select(func.count()).select_from(CuentaPorPagar).where(*filtros)) or 0
    cuentas = sesion.scalars(
        _con_relaciones()
        .where(*filtros)
        .order_by(CuentaPorPagar.fecha_vencimiento, CuentaPorPagar.creado_en)
        .limit(limite)
        .offset(desplazamiento)
    )
    hoy = _hoy()
    return [_describir(c, hoy) for c in cuentas], total


def obtener(sesion: Session, cuenta_id: uuid.UUID) -> CuentaPorPagarDetalle:
    cuenta = sesion.scalars(_con_relaciones().where(CuentaPorPagar.id == cuenta_id)).one_or_none()
    if cuenta is None:
        raise NoEncontrado("La cuenta por pagar no existe")
    pagos = sesion.scalars(
        select(PagoProveedor)
        .where(PagoProveedor.cuenta_id == cuenta_id)
        .order_by(PagoProveedor.fecha)
    )
    return CuentaPorPagarDetalle(
        **_describir(cuenta, _hoy()).model_dump(),
        pagos=[PagoProveedorSalida.model_validate(p) for p in pagos],
    )


def resumen(sesion: Session) -> ResumenPorPagar:
    hoy = _hoy()
    filas = sesion.execute(
        select(
            CuentaPorPagar.proveedor_id,
            Tercero.nombre,
            CuentaPorPagar.saldo,
            CuentaPorPagar.fecha_vencimiento,
        )
        .join(Tercero, Tercero.id == CuentaPorPagar.proveedor_id)
        .where(CuentaPorPagar.estado == EstadoCuentaPorPagar.PENDIENTE)
    ).all()
    por_proveedor: dict[uuid.UUID, DeudaConProveedor] = {}
    vencido = proximo = CERO
    for proveedor_id, nombre, saldo, vence in filas:
        deuda = por_proveedor.setdefault(
            proveedor_id,
            DeudaConProveedor(
                proveedor_id=proveedor_id, proveedor=nombre, saldo=CERO, vencido=CERO
            ),
        )
        deuda.saldo += saldo
        if vence < hoy:
            deuda.vencido += saldo
            vencido += saldo
        elif vence <= hoy + timedelta(days=7):
            proximo += saldo
    return ResumenPorPagar(
        total=sum((f[2] for f in filas), CERO),
        vencido=vencido,
        vence_en_7_dias=proximo,
        cuentas=len(filas),
        por_proveedor=sorted(por_proveedor.values(), key=lambda d: d.saldo, reverse=True),
    )


def por_pagar_al(sesion: Session, momento: datetime) -> Decimal:
    """Lo que se le debía a los proveedores en un momento dado, desde los documentos."""
    vigente = (CuentaPorPagar.estado != EstadoCuentaPorPagar.ANULADA, Compra.fecha < momento)
    deuda = sesion.scalar(
        select(func.coalesce(func.sum(CuentaPorPagar.valor_inicial), 0))
        .join(Compra, Compra.id == CuentaPorPagar.compra_id)
        .where(*vigente)
    )
    pagado = sesion.scalar(
        select(func.coalesce(func.sum(PagoProveedor.valor), 0))
        .join(CuentaPorPagar, CuentaPorPagar.id == PagoProveedor.cuenta_id)
        .join(Compra, Compra.id == CuentaPorPagar.compra_id)
        .where(*vigente, VIGENTE, PagoProveedor.fecha < momento)
    )
    devuelto = sesion.scalar(
        select(func.coalesce(func.sum(DevolucionCompra.aplicado_a_deuda), 0))
        .join(CuentaPorPagar, CuentaPorPagar.compra_id == DevolucionCompra.compra_id)
        .join(Compra, Compra.id == CuentaPorPagar.compra_id)
        .where(*vigente, DevolucionCompra.fecha < momento)
    )
    return Decimal(deuda or 0) - Decimal(pagado or 0) - Decimal(devuelto or 0)


def pagado_entre(sesion: Session, inicio: datetime, fin: datetime) -> Decimal:
    """Lo que de verdad salió de la caja hacia los proveedores por compras a crédito."""
    return (
        sesion.scalar(
            select(func.coalesce(func.sum(PagoProveedor.valor), 0)).where(
                VIGENTE, PagoProveedor.fecha >= inicio, PagoProveedor.fecha < fin
            )
        )
        or CERO
    )
