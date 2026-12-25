from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from everest_api.core.base_datos import obtener_sesion
from everest_api.core.seguridad import TokenInvalido, leer_token_acceso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.auth.servicio import describir_usuario, obtener_usuario_activo

_esquema_bearer = HTTPBearer(auto_error=False)

SesionBD = Annotated[Session, Depends(obtener_sesion)]

_NO_AUTENTICADO = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Sesión no válida o vencida",
    headers={"WWW-Authenticate": "Bearer"},
)


def obtener_usuario_actual(
    sesion: SesionBD,
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema_bearer)],
) -> UsuarioActual:
    if credenciales is None:
        raise _NO_AUTENTICADO
    try:
        datos = leer_token_acceso(credenciales.credentials)
    except TokenInvalido:
        raise _NO_AUTENTICADO from None

    usuario = obtener_usuario_activo(sesion, datos.usuario_id)
    # Si cambió la versión (contraseña, rol o expulsión), el token deja de servir al instante
    if usuario is None or usuario.version_token != datos.version:
        raise _NO_AUTENTICADO
    return describir_usuario(usuario)


UsuarioAutenticado = Annotated[UsuarioActual, Depends(obtener_usuario_actual)]


def obtener_usuario_habilitado(usuario: UsuarioAutenticado) -> UsuarioActual:
    """Sesión válida y contraseña definitiva. Con la contraseña temporal que entrega el
    administrador (RF-010) solo se puede consultar quién es y cambiarla."""
    if usuario.debe_cambiar_contrasena:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Es necesario cambiar la contraseña antes de continuar",
        )
    return usuario


UsuarioHabilitado = Annotated[UsuarioActual, Depends(obtener_usuario_habilitado)]


def requiere_permiso(codigo: str) -> Callable[[UsuarioActual], UsuarioActual]:
    """Uso: `usuario: Annotated[UsuarioActual, Depends(requiere_permiso("ventas.crear"))]`."""

    def verificar(usuario: UsuarioHabilitado) -> UsuarioActual:
        if codigo not in usuario.permisos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No cuenta con permiso para realizar esta acción",
            )
        return usuario

    return verificar
