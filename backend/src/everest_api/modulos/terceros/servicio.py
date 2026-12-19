"""Proveedores y lo que comparten todos los terceros (documento, notas).

Clientes y proveedores viven en la misma tabla: si alguien que ya es cliente empieza a
venderle a Everest, se marca también como proveedor en el mismo registro, sin duplicarlo.
"""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.core.errores import Conflicto, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.terceros.esquemas import (
    NotaCrear,
    ProveedorActualizar,
    ProveedorCrear,
    ProveedorSalida,
)
from everest_api.modulos.terceros.modelos import NotaTercero, Tercero, TipoDocumento
from everest_api.modulos.territorio.servicio import ubicacion, validar_municipio

OBLIGATORIOS_PROVEEDOR = frozenset({"nombre", "dias_credito"})


def describir_proveedor(proveedor: Tercero) -> ProveedorSalida:
    return ProveedorSalida(
        id=proveedor.id,
        nombre=proveedor.nombre,
        tipo_documento=proveedor.tipo_documento,
        numero_documento=proveedor.numero_documento,
        celular=proveedor.celular,
        correo=proveedor.correo,
        direccion=proveedor.direccion,
        ubicacion=ubicacion(proveedor.municipio),
        dias_credito=proveedor.dias_credito,
        activo=proveedor.activo,
    )


def buscar_por_documento(
    sesion: Session, tipo: TipoDocumento, numero: str | None
) -> Tercero | None:
    """Encuentra al tercero aunque esté registrado con el otro rol (cliente o proveedor)."""
    if numero is None:
        return None
    return sesion.scalars(
        select(Tercero).where(Tercero.tipo_documento == tipo, Tercero.numero_documento == numero)
    ).one_or_none()


def aplicar_cambios(
    tercero: Tercero, cambios: dict[str, Any], obligatorios: frozenset[str]
) -> dict[str, Any]:
    """Aplica una edición parcial y devuelve los valores anteriores para la auditoría.

    Enviar null borra un dato opcional, pero nunca uno obligatorio como el nombre.
    """
    antes = {campo: getattr(tercero, campo) for campo in cambios}
    for campo, valor in cambios.items():
        if valor is None and campo in obligatorios:
            continue
        setattr(tercero, campo, valor)
    return {k: str(v) if v is not None else None for k, v in antes.items()}


# --- Proveedores ---------------------------------------------------------------------


def listar_proveedores(
    sesion: Session, buscar: str | None, limite: int, desplazamiento: int
) -> tuple[list[Tercero], int]:
    filtros: list[ColumnElement[bool]] = [Tercero.es_proveedor.is_(True), Tercero.activo.is_(True)]
    if buscar:
        filtros.append(
            or_(contiene(Tercero.nombre, buscar), contiene(Tercero.numero_documento, buscar))
        )
    total = sesion.scalar(select(func.count()).select_from(Tercero).where(*filtros)) or 0
    proveedores = sesion.scalars(
        select(Tercero)
        .where(*filtros)
        .order_by(Tercero.nombre)
        .limit(limite)
        .offset(desplazamiento)
    )
    return list(proveedores), total


def obtener_proveedor(sesion: Session, proveedor_id: uuid.UUID) -> Tercero:
    proveedor = sesion.get(Tercero, proveedor_id)
    if proveedor is None or not proveedor.es_proveedor:
        raise NoEncontrado("El proveedor no existe")
    return proveedor


def crear_proveedor(sesion: Session, datos: ProveedorCrear, actor: UsuarioActual) -> Tercero:
    validar_municipio(sesion, datos.municipio_codigo)
    existente = buscar_por_documento(sesion, datos.tipo_documento, datos.numero_documento)
    if existente is not None and existente.es_proveedor:
        raise Conflicto("Ya existe un proveedor con ese documento")

    if existente is not None:
        existente.es_proveedor = True
        existente.dias_credito = datos.dias_credito
        tercero, accion = existente, "MARCAR_PROVEEDOR"
        despues = {"es_proveedor": True, "dias_credito": datos.dias_credito}
    else:
        tercero = Tercero(**datos.model_dump(), es_proveedor=True, creado_por=actor.id)
        sesion.add(tercero)
        accion = "CREAR"
        despues = datos.model_dump(mode="json")

    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="Tercero",
        entidad_id=tercero.id,
        accion=accion,
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues=despues,
    )
    sesion.commit()
    return tercero


def actualizar_proveedor(
    sesion: Session, proveedor_id: uuid.UUID, datos: ProveedorActualizar, actor: UsuarioActual
) -> Tercero:
    proveedor = obtener_proveedor(sesion, proveedor_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "municipio_codigo" in cambios:
        validar_municipio(sesion, datos.municipio_codigo)
    antes = aplicar_cambios(proveedor, cambios, OBLIGATORIOS_PROVEEDOR)
    auditoria.registrar(
        sesion,
        entidad="Tercero",
        entidad_id=proveedor.id,
        accion="ACTUALIZAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes=antes,
        despues=datos.model_dump(mode="json", exclude_unset=True),
    )
    sesion.commit()
    return proveedor


# --- Notas (clientes y proveedores) -------------------------------------------------


def listar_notas(sesion: Session, tercero: Tercero) -> list[NotaTercero]:
    return list(
        sesion.scalars(
            select(NotaTercero)
            .where(NotaTercero.tercero_id == tercero.id)
            .order_by(NotaTercero.creado_en.desc())
        )
    )


def agregar_nota(
    sesion: Session, tercero: Tercero, datos: NotaCrear, actor: UsuarioActual
) -> NotaTercero:
    nota = NotaTercero(
        tercero_id=tercero.id, texto=datos.texto, autor_id=actor.id, autor_nombre=actor.nombre
    )
    sesion.add(nota)
    sesion.commit()
    sesion.refresh(nota)
    return nota
