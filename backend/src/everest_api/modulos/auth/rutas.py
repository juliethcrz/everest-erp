from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status

from everest_api.core.config import obtener_configuracion
from everest_api.modulos.auth import servicio
from everest_api.modulos.auth.dependencias import SesionBD, UsuarioAutenticado
from everest_api.modulos.auth.esquemas import Credenciales, Sesion, UsuarioActual

router = APIRouter(prefix="/api/auth", tags=["autenticación"])

COOKIE_REFRESCO = "everest_refresco"


def _poner_cookie(respuesta: Response, token: str) -> None:
    config = obtener_configuracion()
    respuesta.set_cookie(
        COOKIE_REFRESCO,
        token,
        max_age=config.dias_token_refresco * 24 * 3600,
        httponly=True,  # JavaScript no puede leerla
        secure=config.cookie_segura,
        samesite="strict",
        path="/api/auth",  # Solo viaja a las rutas de sesión
    )


@router.post("/ingresar")
def ingresar(
    credenciales: Credenciales, sesion: SesionBD, request: Request, response: Response
) -> Sesion:
    ip = request.client.host if request.client else None
    try:
        datos, token_refresco = servicio.ingresar(
            sesion, credenciales.correo, credenciales.contrasena, ip
        )
    except servicio.UsuarioBloqueado:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos fallidos. Intenta de nuevo en unos minutos.",
        ) from None
    except servicio.CredencialesInvalidas:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Correo o contraseña incorrectos"
        ) from None
    _poner_cookie(response, token_refresco)
    return datos


@router.post("/renovar")
def renovar(
    sesion: SesionBD,
    response: Response,
    everest_refresco: Annotated[str | None, Cookie()] = None,
) -> Sesion:
    if everest_refresco is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sin sesión activa")
    try:
        datos, nuevo_token = servicio.renovar(sesion, everest_refresco)
    except servicio.SesionInvalida:
        response.delete_cookie(COOKIE_REFRESCO, path="/api/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión no válida o vencida"
        ) from None
    _poner_cookie(response, nuevo_token)
    return datos


@router.post("/salir", status_code=status.HTTP_204_NO_CONTENT)
def salir(
    sesion: SesionBD,
    response: Response,
    everest_refresco: Annotated[str | None, Cookie()] = None,
) -> None:
    servicio.salir(sesion, everest_refresco)
    response.delete_cookie(COOKIE_REFRESCO, path="/api/auth")


@router.get("/yo")
def yo(usuario: UsuarioAutenticado) -> UsuarioActual:
    return usuario
