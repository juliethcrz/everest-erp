"""Proveedores. Comparten la tabla `terceros` con los clientes.

Si alguien que ya es cliente empieza a vender a Everest, se marca también como
proveedor en el mismo registro en lugar de duplicarlo.
"""

import uuid

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from everest_api.core.errores import Conflicto, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.terceros.esquemas import ProveedorActualizar, ProveedorCrear
from everest_api.modulos.terceros.modelos import Tercero, TipoDocumento


def listar_proveedores(
    sesion: Session, buscar: str | None, limite: int, desplazamiento: int
) -> tuple[list[Tercero], int]:
    filtros: list[ColumnElement[bool]] = [Tercero.es_proveedor.is_(True), Tercero.activo.is_(True)]
    if buscar:
        patron = f"%{buscar.strip()}%"
        filtros.append(or_(Tercero.nombre.ilike(patron), Tercero.numero_documento.ilike(patron)))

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


# Documento que la DIAN usa para el consumidor final que no se identifica
CONSUMIDOR_FINAL = "222222222222"


def consumidor_final(sesion: Session) -> Tercero:
    """El cliente genérico de las ventas de mostrador. Se crea la primera vez que se usa.

    `ON CONFLICT DO NOTHING` evita que dos ventas simultáneas lo creen dos veces.
    """
    sesion.execute(
        insert(Tercero)
        .values(
            id=uuid.uuid4(),
            nombre="Consumidor final",
            tipo_documento=TipoDocumento.CC,
            numero_documento=CONSUMIDOR_FINAL,
            es_cliente=True,
            es_proveedor=False,
            activo=True,
            autoriza_tratamiento_datos=False,
            dias_credito=0,
        )
        .on_conflict_do_nothing(index_elements=["tipo_documento", "numero_documento"])
    )
    tercero = buscar_por_documento(sesion, TipoDocumento.CC, CONSUMIDOR_FINAL)
    assert tercero is not None
    return tercero


def buscar_por_documento(
    sesion: Session, tipo: TipoDocumento, numero: str | None
) -> Tercero | None:
    """Encuentra al tercero aunque esté registrado con el otro rol (cliente o proveedor)."""
    if numero is None:
        return None
    return sesion.scalars(
        select(Tercero).where(Tercero.tipo_documento == tipo, Tercero.numero_documento == numero)
    ).one_or_none()


def crear_proveedor(sesion: Session, datos: ProveedorCrear, actor: UsuarioActual) -> Tercero:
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
    antes = {campo: getattr(proveedor, campo) for campo in cambios}
    for campo, valor in cambios.items():
        setattr(proveedor, campo, valor)

    auditoria.registrar(
        sesion,
        entidad="Tercero",
        entidad_id=proveedor.id,
        accion="ACTUALIZAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes=antes,
        despues=cambios,
    )
    sesion.commit()
    return proveedor
