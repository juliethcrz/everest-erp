"""Gestión de usuarios y roles.

Toda acción que reduzca lo que alguien puede hacer (desactivarlo, cambiarle los roles,
restablecerle la contraseña) sube su `version_token` y revoca sus tokens de refresco:
la sesión abierta deja de servir en la siguiente petición, sin esperar a que venza.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core import contrasenas
from everest_api.core.busqueda import contiene
from everest_api.core.errores import Conflicto, ErrorDeNegocio, NoEncontrado
from everest_api.core.seguridad import hashear_contrasena
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.auth.servicio import revocar_sesiones
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.modelos import Permiso, Rol, Sede, Usuario
from everest_api.modulos.usuarios.esquemas import (
    NuevaContrasena,
    RolSalida,
    UsuarioActualizar,
    UsuarioCrear,
    UsuarioSalida,
)


def describir(usuario: Usuario) -> UsuarioSalida:
    return UsuarioSalida(
        id=usuario.id,
        correo=usuario.correo,
        nombre=usuario.nombre,
        sede_id=usuario.sede_id,
        activo=usuario.activo,
        ultimo_acceso=usuario.ultimo_acceso,
        roles=sorted(rol.nombre for rol in usuario.roles),
    )


def listar_permisos(sesion: Session) -> list[Permiso]:
    return list(sesion.scalars(select(Permiso).order_by(Permiso.codigo)))


def listar_roles(sesion: Session) -> list[RolSalida]:
    roles = sesion.scalars(select(Rol).options(selectinload(Rol.permisos)).order_by(Rol.nombre))
    return [
        RolSalida(
            id=rol.id,
            nombre=rol.nombre,
            descripcion=rol.descripcion,
            es_del_sistema=rol.es_del_sistema,
            permisos=sorted(p.codigo for p in rol.permisos),
        )
        for rol in roles
    ]


def listar_usuarios(
    sesion: Session, buscar: str | None, solo_activos: bool, limite: int, desplazamiento: int
) -> tuple[list[Usuario], int]:
    filtros: list[ColumnElement[bool]] = []
    if buscar:
        filtros.append(or_(contiene(Usuario.nombre, buscar), contiene(Usuario.correo, buscar)))
    if solo_activos:
        filtros.append(Usuario.activo.is_(True))

    total = sesion.scalar(select(func.count()).select_from(Usuario).where(*filtros)) or 0
    usuarios = sesion.scalars(
        select(Usuario)
        .options(selectinload(Usuario.roles))
        .where(*filtros)
        .order_by(Usuario.nombre)
        .limit(limite)
        .offset(desplazamiento)
    )
    return list(usuarios), total


def obtener_usuario(sesion: Session, usuario_id: uuid.UUID) -> Usuario:
    usuario = sesion.scalars(
        select(Usuario).options(selectinload(Usuario.roles)).where(Usuario.id == usuario_id)
    ).one_or_none()
    if usuario is None:
        raise NoEncontrado("El usuario no existe")
    return usuario


def _cargar_roles(sesion: Session, ids: list[uuid.UUID]) -> list[Rol]:
    unicos = set(ids)
    roles = list(sesion.scalars(select(Rol).where(Rol.id.in_(unicos))))
    if len(roles) != len(unicos):
        raise ErrorDeNegocio("Uno o más roles no existen")
    return roles


def _validar_sede(sesion: Session, sede_id: uuid.UUID | None) -> None:
    if sede_id is not None and sesion.get(Sede, sede_id) is None:
        raise ErrorDeNegocio("La sede no existe")


def _validar_contrasena(contrasena: str, correo: str, nombre: str) -> None:
    try:
        contrasenas.validar(contrasena, correo=correo, nombre=nombre)
    except contrasenas.ContrasenaDebil as error:
        raise ErrorDeNegocio(str(error)) from None


def _cerrar_sesiones(sesion: Session, usuario: Usuario) -> None:
    usuario.version_token += 1
    revocar_sesiones(sesion, usuario.id, datetime.now(UTC))


def _no_sobre_si_mismo(usuario: Usuario, actor: UsuarioActual, accion: str) -> None:
    # Evita que el único administrador se deje por fuera del sistema por error
    if usuario.id == actor.id:
        raise ErrorDeNegocio(f"No es posible {accion} el propio usuario")


def _auditar(
    sesion: Session,
    usuario: Usuario,
    actor: UsuarioActual,
    accion: str,
    antes: dict[str, Any] | None = None,
    despues: dict[str, Any] | None = None,
) -> None:
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id=usuario.id,
        accion=accion,
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes=antes,
        despues=despues,
    )


def crear_usuario(sesion: Session, datos: UsuarioCrear, actor: UsuarioActual) -> Usuario:
    if sesion.scalar(select(Usuario.id).where(Usuario.correo == datos.correo)):
        raise Conflicto("Ya existe un usuario con ese correo")
    _validar_sede(sesion, datos.sede_id)

    _validar_contrasena(datos.contrasena, datos.correo, datos.nombre)
    usuario = Usuario(
        correo=datos.correo,
        nombre=datos.nombre,
        hash_contrasena=hashear_contrasena(datos.contrasena),
        # No hay registro público: el administrador entrega una clave temporal (RF-010)
        debe_cambiar_contrasena=True,
        sede_id=datos.sede_id,
        roles=_cargar_roles(sesion, datos.roles),
        creado_por=actor.id,
    )
    sesion.add(usuario)
    sesion.flush()
    # La contraseña nunca entra a la auditoría, ni siquiera su hash
    _auditar(sesion, usuario, actor, "CREAR", despues=describir(usuario).model_dump(mode="json"))
    sesion.commit()
    return usuario


def actualizar_usuario(
    sesion: Session, usuario_id: uuid.UUID, datos: UsuarioActualizar, actor: UsuarioActual
) -> Usuario:
    usuario = obtener_usuario(sesion, usuario_id)
    antes = describir(usuario).model_dump(mode="json")
    cambios = datos.model_dump(exclude_unset=True)

    if "nombre" in cambios and datos.nombre is not None:
        usuario.nombre = datos.nombre
    if "sede_id" in cambios:
        _validar_sede(sesion, datos.sede_id)
        usuario.sede_id = datos.sede_id
    if datos.roles is not None:
        nuevos = _cargar_roles(sesion, datos.roles)
        if {r.id for r in nuevos} != {r.id for r in usuario.roles}:
            _no_sobre_si_mismo(usuario, actor, "cambiar los roles de")
            usuario.roles = nuevos
            _cerrar_sesiones(sesion, usuario)

    sesion.flush()
    _auditar(
        sesion, usuario, actor, "ACTUALIZAR", antes, describir(usuario).model_dump(mode="json")
    )
    sesion.commit()
    return usuario


def cambiar_estado(
    sesion: Session, usuario_id: uuid.UUID, activo: bool, actor: UsuarioActual
) -> Usuario:
    usuario = obtener_usuario(sesion, usuario_id)
    if usuario.activo == activo:
        return usuario
    if not activo:
        _no_sobre_si_mismo(usuario, actor, "desactivar")
        _cerrar_sesiones(sesion, usuario)
    usuario.activo = activo
    _auditar(sesion, usuario, actor, "ACTIVAR" if activo else "DESACTIVAR")
    sesion.commit()
    return usuario


def restablecer_contrasena(
    sesion: Session, usuario_id: uuid.UUID, datos: NuevaContrasena, actor: UsuarioActual
) -> None:
    usuario = obtener_usuario(sesion, usuario_id)
    _validar_contrasena(datos.contrasena, usuario.correo, usuario.nombre)
    usuario.hash_contrasena = hashear_contrasena(datos.contrasena)
    usuario.debe_cambiar_contrasena = True
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    _cerrar_sesiones(sesion, usuario)
    _auditar(sesion, usuario, actor, "RESTABLECER_CONTRASENA")
    sesion.commit()
