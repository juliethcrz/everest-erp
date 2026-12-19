import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.usuarios import servicio
from everest_api.modulos.usuarios.esquemas import (
    NuevaContrasena,
    PermisoSalida,
    RolSalida,
    UsuarioActualizar,
    UsuarioCrear,
    UsuarioSalida,
)

router = APIRouter(prefix="/api/usuarios", tags=["usuarios"])

Administrador = Annotated[UsuarioActual, Depends(requiere_permiso("usuarios.gestionar"))]


@router.get("/roles")
def listar_roles(sesion: SesionBD, _: Administrador) -> list[RolSalida]:
    return servicio.listar_roles(sesion)


@router.get("/permisos")
def listar_permisos(sesion: SesionBD, _: Administrador) -> list[PermisoSalida]:
    return [PermisoSalida.model_validate(p) for p in servicio.listar_permisos(sesion)]


@router.get("")
def listar_usuarios(
    sesion: SesionBD,
    _: Administrador,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    solo_activos: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[UsuarioSalida]:
    usuarios, total = servicio.listar_usuarios(sesion, buscar, solo_activos, limite, desplazamiento)
    return Pagina(elementos=[servicio.describir(u) for u in usuarios], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def crear_usuario(datos: UsuarioCrear, sesion: SesionBD, actor: Administrador) -> UsuarioSalida:
    return servicio.describir(servicio.crear_usuario(sesion, datos, actor))


@router.get("/{usuario_id}")
def obtener_usuario(usuario_id: uuid.UUID, sesion: SesionBD, _: Administrador) -> UsuarioSalida:
    return servicio.describir(servicio.obtener_usuario(sesion, usuario_id))


@router.patch("/{usuario_id}")
def actualizar_usuario(
    usuario_id: uuid.UUID, datos: UsuarioActualizar, sesion: SesionBD, actor: Administrador
) -> UsuarioSalida:
    return servicio.describir(servicio.actualizar_usuario(sesion, usuario_id, datos, actor))


@router.post("/{usuario_id}/desactivar")
def desactivar_usuario(
    usuario_id: uuid.UUID, sesion: SesionBD, actor: Administrador
) -> UsuarioSalida:
    return servicio.describir(servicio.cambiar_estado(sesion, usuario_id, False, actor))


@router.post("/{usuario_id}/activar")
def activar_usuario(usuario_id: uuid.UUID, sesion: SesionBD, actor: Administrador) -> UsuarioSalida:
    return servicio.describir(servicio.cambiar_estado(sesion, usuario_id, True, actor))


@router.put("/{usuario_id}/contrasena", status_code=status.HTTP_204_NO_CONTENT)
def restablecer_contrasena(
    usuario_id: uuid.UUID, datos: NuevaContrasena, sesion: SesionBD, actor: Administrador
) -> None:
    servicio.restablecer_contrasena(sesion, usuario_id, datos, actor)
