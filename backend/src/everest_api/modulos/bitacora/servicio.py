"""Bitácora y reversión desde un solo lugar (RF-066 y RF-067).

La bitácora ya se graba en cada operación (`nucleo.auditoria`), en la misma transacción que
el cambio. Aquí se consulta con filtros y, para las acciones que se pueden deshacer, se
ofrece un botón que llama a la anulación que ya existe en su módulo: no hay una segunda
forma de anular nada, así que revertir desde aquí deja exactamente lo mismo que anular
desde la pantalla de origen (saldos, inventario, caja), en una sola transacción.

Revertir exige el mismo permiso que la anulación original.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.bitacora.esquemas import (
    FiltrosBitacora,
    RegistroBitacora,
    Reversion,
    RevertidoSalida,
    RevertirPedido,
)
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import ReciboPago
from everest_api.modulos.compras import pagar
from everest_api.modulos.compras import servicio as compras
from everest_api.modulos.compras.esquemas import Anulacion
from everest_api.modulos.compras.modelos import Compra, EstadoCompra, PagoProveedor
from everest_api.modulos.documentos.pdf import pesos
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.gastos import servicio as gastos
from everest_api.modulos.gastos.modelos import EstadoGasto, Gasto
from everest_api.modulos.nucleo.modelos import RegistroAuditoria
from everest_api.modulos.ventas import devoluciones
from everest_api.modulos.ventas.esquemas import Reintegro
from everest_api.modulos.ventas.modelos import EstadoVenta, Venta

VERBOS = {
    "CREAR": "Creó",
    "ACTUALIZAR": "Modificó",
    "ANULAR": "Anuló",
    "ELIMINAR": "Eliminó",
    "RESTAURAR": "Restauró",
    "DEVOLVER": "Registró una devolución de",
    "GUARDAR": "Guardó",
}
NOMBRES = {
    "Venta": "la venta",
    "Compra": "la compra",
    "ReciboPago": "el abono",
    "Gasto": "el gasto",
    "PagoProveedor": "el pago a proveedor",
    "DevolucionCompra": "la devolución a proveedor",
    "OrdenCompra": "la orden de compra",
    "Producto": "el producto",
    "Variante": "la variante",
    "Tercero": "el tercero",
    "Usuario": "el usuario",
    "Empresa": "los datos de la empresa",
    "Presupuesto": "el presupuesto",
    "SupuestosProyeccion": "los supuestos de proyección",
}
SOLO_USUARIO = {
    "INGRESO": "Inició sesión",
    "INGRESO_FALLIDO": "Intento de ingreso fallido",
    "CAMBIAR_CONTRASENA": "Cambió la contraseña",
}


# --- Qué se puede revertir --------------------------------------------------------


@dataclass(frozen=True)
class _Reversible:
    etiqueta: str
    permiso: str
    # Devuelve None si se puede revertir hoy, o la razón por la que ya no
    impedimento: Callable[[Session, uuid.UUID], str | None]
    revertir: Callable[[Session, uuid.UUID, RevertirPedido, UsuarioActual], str]


def _venta(sesion: Session, i: uuid.UUID) -> str | None:
    venta = sesion.get(Venta, i)
    if venta is None:
        return "La venta ya no existe"
    return None if venta.estado == EstadoVenta.CONFIRMADA else "La venta ya está anulada"


def _anular_venta(sesion: Session, i: uuid.UUID, p: RevertirPedido, a: UsuarioActual) -> str:
    devolucion = devoluciones.anular(
        sesion, i, Reintegro(motivo=p.motivo, forma_reintegro=p.forma_reintegro), a
    )
    venta = sesion.get(Venta, devolucion.venta_id)
    return f"La venta {venta.numero if venta else ''} quedó anulada"


def _compra(sesion: Session, i: uuid.UUID) -> str | None:
    compra = sesion.get(Compra, i)
    if compra is None:
        return "La compra ya no existe"
    return None if compra.estado == EstadoCompra.REGISTRADA else "La compra ya está anulada"


def _anular_compra(sesion: Session, i: uuid.UUID, p: RevertirPedido, a: UsuarioActual) -> str:
    compra = compras.anular_compra(sesion, i, Anulacion(motivo=p.motivo), a)
    return f"La compra {compra.numero} quedó anulada"


def _recibo(vigente: bool) -> Callable[[Session, uuid.UUID], str | None]:
    def revisar(sesion: Session, i: uuid.UUID) -> str | None:
        recibo = sesion.get(ReciboPago, i)
        if recibo is None:
            return "El abono ya no existe"
        if vigente and recibo.eliminado_en is not None:
            return "El abono ya está eliminado"
        if not vigente and recibo.eliminado_en is None:
            return "El abono ya está restaurado"
        return None

    return revisar


def _eliminar_abono(sesion: Session, i: uuid.UUID, p: RevertirPedido, a: UsuarioActual) -> str:
    recibo = cartera.eliminar_recibo(sesion, i, p.motivo, a)
    return f"El abono {recibo.numero} quedó eliminado y el saldo de la cuenta se restableció"


def _restaurar_abono(sesion: Session, i: uuid.UUID, p: RevertirPedido, a: UsuarioActual) -> str:
    recibo = cartera.restaurar_recibo(sesion, i, a)
    return f"El abono {recibo.numero} quedó restaurado"


def _gasto(sesion: Session, i: uuid.UUID) -> str | None:
    gasto = sesion.get(Gasto, i)
    if gasto is None:
        return "El gasto ya no existe"
    return None if gasto.estado == EstadoGasto.REGISTRADO else "El gasto ya está anulado"


def _anular_gasto(sesion: Session, i: uuid.UUID, p: RevertirPedido, a: UsuarioActual) -> str:
    gasto = gastos.anular(sesion, i, p.motivo, a)
    return f"El gasto {gasto.numero} quedó anulado"


def _pago(sesion: Session, i: uuid.UUID) -> str | None:
    pago = sesion.get(PagoProveedor, i)
    if pago is None:
        return "El pago ya no existe"
    return None if pago.anulado_en is None else "El pago ya está anulado"


def _anular_pago(sesion: Session, i: uuid.UUID, p: RevertirPedido, a: UsuarioActual) -> str:
    pago = sesion.get(PagoProveedor, i)
    pagar.anular_pago(sesion, i, p.motivo, a)
    return (
        f"El pago {pago.numero if pago else ''} quedó anulado y el saldo de la cuenta por "
        "pagar se restableció"
    )


REVERSIBLES: dict[tuple[str, str], _Reversible] = {
    ("Venta", "CREAR"): _Reversible("Anular la venta", "ventas.anular", _venta, _anular_venta),
    ("Compra", "CREAR"): _Reversible("Anular la compra", "compras.anular", _compra, _anular_compra),
    ("ReciboPago", "CREAR"): _Reversible(
        "Eliminar el abono", "cartera.eliminar_abono", _recibo(vigente=True), _eliminar_abono
    ),
    ("ReciboPago", "ELIMINAR"): _Reversible(
        "Restaurar el abono", "cartera.eliminar_abono", _recibo(vigente=False), _restaurar_abono
    ),
    ("Gasto", "CREAR"): _Reversible("Anular el gasto", "gastos.registrar", _gasto, _anular_gasto),
    ("PagoProveedor", "CREAR"): _Reversible("Anular el pago", "compras.pagar", _pago, _anular_pago),
}


# --- Consulta ---------------------------------------------------------------------


def _monto(datos: dict[str, Any] | None) -> str:
    for clave in ("total", "valor"):
        if datos and datos.get(clave) is not None:
            try:
                return f" por {pesos(Decimal(str(datos[clave])))}"
            except InvalidOperation:
                return ""
    return ""


def describir(r: RegistroAuditoria) -> str:
    """Una línea que se entienda sin abrir el detalle."""
    if r.accion in SOLO_USUARIO:
        return SOLO_USUARIO[r.accion]
    verbo = VERBOS.get(r.accion, r.accion.capitalize())
    nombre = NOMBRES.get(r.entidad, r.entidad)
    datos = r.despues or {}
    numero = datos.get("numero") or datos.get("nombre") or datos.get("descripcion") or ""
    return f"{verbo} {nombre} {numero}".strip() + _monto(datos)


def _reversion(sesion: Session, r: RegistroAuditoria, actor: UsuarioActual) -> Reversion | None:
    regla = REVERSIBLES.get((r.entidad, r.accion))
    if regla is None:
        return None
    try:
        impedimento = regla.impedimento(sesion, uuid.UUID(r.entidad_id))
    except ValueError:
        impedimento = "El registro no apunta a un documento válido"
    if impedimento is None and regla.permiso not in actor.permisos:
        impedimento = "No cuenta con permiso para esta reversión"
    return Reversion(
        etiqueta=regla.etiqueta,
        permiso=regla.permiso,
        disponible=impedimento is None,
        motivo_no_disponible=impedimento,
    )


def _salida(sesion: Session, r: RegistroAuditoria, actor: UsuarioActual) -> RegistroBitacora:
    return RegistroBitacora(
        id=r.id,
        fecha=r.creado_en,
        usuario=r.usuario_correo or "Sistema",
        entidad=r.entidad,
        entidad_id=r.entidad_id,
        accion=r.accion,
        descripcion=describir(r),
        antes=r.antes,
        despues=r.despues,
        ip=r.ip,
        reversion=_reversion(sesion, r, actor),
    )


def listar(
    sesion: Session,
    actor: UsuarioActual,
    usuario: str | None,
    entidad: str | None,
    accion: str | None,
    desde: date | None,
    hasta: date | None,
    entidad_id: str | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[RegistroBitacora], int]:
    filtros = []
    if usuario:
        filtros.append(RegistroAuditoria.usuario_correo == usuario)
    if entidad:
        filtros.append(RegistroAuditoria.entidad == entidad)
    if accion:
        filtros.append(RegistroAuditoria.accion == accion)
    if entidad_id:
        filtros.append(RegistroAuditoria.entidad_id == entidad_id)
    if desde:
        filtros.append(RegistroAuditoria.creado_en >= datetime.combine(desde, time.min, BOGOTA))
    if hasta:
        fin = datetime.combine(hasta + timedelta(days=1), time.min, BOGOTA)
        filtros.append(RegistroAuditoria.creado_en < fin)
    total = sesion.scalar(select(func.count()).select_from(RegistroAuditoria).where(*filtros))
    registros = sesion.scalars(
        select(RegistroAuditoria)
        .where(*filtros)
        .order_by(RegistroAuditoria.creado_en.desc(), RegistroAuditoria.id.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    return [_salida(sesion, r, actor) for r in registros], total or 0


def filtros(sesion: Session) -> FiltrosBitacora:
    def distintos(columna: Any) -> list[str]:
        return sorted(v for v in sesion.scalars(select(columna).distinct()) if v)

    return FiltrosBitacora(
        usuarios=distintos(RegistroAuditoria.usuario_correo),
        entidades=distintos(RegistroAuditoria.entidad),
        acciones=distintos(RegistroAuditoria.accion),
    )


def revertir(
    sesion: Session, registro_id: int, pedido: RevertirPedido, actor: UsuarioActual
) -> RevertidoSalida:
    registro = sesion.get(RegistroAuditoria, registro_id)
    if registro is None:
        raise NoEncontrado("El registro no existe")
    regla = REVERSIBLES.get((registro.entidad, registro.accion))
    if regla is None:
        raise ErrorDeNegocio("Esta acción no se puede revertir")
    reversion = _reversion(sesion, registro, actor)
    assert reversion is not None
    if not reversion.disponible:
        raise ErrorDeNegocio(reversion.motivo_no_disponible or "No se puede revertir")
    documento = uuid.UUID(registro.entidad_id)
    # La anulación de cada módulo valida, bloquea, deja su propio rastro y confirma la
    # transacción: si algo falla, no queda nada a medias
    resultado = regla.revertir(sesion, documento, pedido, actor)
    return RevertidoSalida(
        registro_id=registro_id,
        entidad=registro.entidad,
        entidad_id=documento,
        resultado=resultado,
    )
