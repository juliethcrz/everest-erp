from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, HTTPException, Request, Response, status

from everest_api.core.config import obtener_configuracion
from everest_api.core.contrasenas import ContrasenaDebil
from everest_api.core.correo import enviar
from everest_api.core.red import ip_del_cliente
from everest_api.modulos.auth import servicio
from everest_api.modulos.auth.dependencias import SesionBD, UsuarioAutenticado
from everest_api.modulos.auth.esquemas import (
    CambioContrasena,
    Credenciales,
    Restablecimiento,
    Sesion,
    SolicitudRecuperacion,
    UsuarioActual,
)

router = APIRouter(prefix="/api/auth", tags=["autenticacion"])

COOKIE_REFRESCO = "everest_refresco"
_DEMASIADOS = HTTPException(
    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
    detail="Demasiados intentos. Intente de nuevo en unos minutos.",
    headers={"Retry-After": "900"},
)


def _poner_cookie(respuesta: Response, token: str, recordar: bool) -> None:
    config = obtener_configuracion()
    respuesta.set_cookie(
        COOKIE_REFRESCO,
        token,
        # Sin max_age es una cookie de sesión: el navegador la borra al cerrarse
        max_age=config.dias_token_refresco * 24 * 3600 if recordar else None,
        httponly=True,  # JavaScript no puede leerla
        secure=config.cookie_segura,
        samesite="strict",
        path="/api/auth",  # Solo viaja a las rutas de sesión
    )


@router.post("/ingresar")
def ingresar(
    credenciales: Credenciales, sesion: SesionBD, request: Request, response: Response
) -> Sesion:
    ip = ip_del_cliente(request)
    try:
        datos, token_refresco = servicio.ingresar(
            sesion, credenciales.correo, credenciales.contrasena, ip, credenciales.recordarme
        )
    except servicio.UsuarioBloqueado, servicio.DemasiadosIntentos:
        raise _DEMASIADOS from None
    except servicio.CredencialesInvalidas:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Correo o contraseña incorrectos"
        ) from None
    _poner_cookie(response, token_refresco, credenciales.recordarme)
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
        datos, nuevo_token, recordar = servicio.renovar(sesion, everest_refresco)
    except servicio.SesionInvalida:
        response.delete_cookie(COOKIE_REFRESCO, path="/api/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión no válida o vencida"
        ) from None
    _poner_cookie(response, nuevo_token, recordar)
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


@router.post("/contrasena", status_code=status.HTTP_204_NO_CONTENT)
def cambiar_contrasena(
    datos: CambioContrasena, usuario: UsuarioAutenticado, sesion: SesionBD, request: Request
) -> Response:
    ip = ip_del_cliente(request)
    try:
        servicio.cambiar_contrasena(sesion, usuario.id, datos.actual, datos.nueva, ip)
    except servicio.CredencialesInvalidas:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="La contraseña actual no es correcta"
        ) from None
    except ContrasenaDebil as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
        ) from None
    # Todas las sesiones quedaron cerradas: también se borra la cookie de este navegador
    respuesta = Response(status_code=status.HTTP_204_NO_CONTENT)
    respuesta.delete_cookie(COOKIE_REFRESCO, path="/api/auth")
    return respuesta


@router.post("/recuperar", status_code=status.HTTP_202_ACCEPTED)
def recuperar(
    datos: SolicitudRecuperacion, sesion: SesionBD, request: Request, tareas: BackgroundTasks
) -> dict[str, str]:
    ip = ip_del_cliente(request)
    try:
        correo = servicio.solicitar_recuperacion(sesion, datos.correo, ip)
    except servicio.DemasiadosIntentos:
        raise _DEMASIADOS from None
    if correo is not None:
        # El envío va después de responder: la respuesta tarda lo mismo exista o no la
        # cuenta, y no se puede deducir por el tiempo
        tareas.add_task(enviar, correo)
    return {
        "detail": "Si el correo está registrado, recibirá un enlace para restablecer la "
        "contraseña. Revise también la carpeta de correo no deseado."
    }


@router.post("/restablecer", status_code=status.HTTP_204_NO_CONTENT)
def restablecer(datos: Restablecimiento, sesion: SesionBD, request: Request) -> Response:
    ip = ip_del_cliente(request)
    try:
        servicio.restablecer_contrasena(sesion, datos.token, datos.nueva, ip)
    except servicio.EnlaceInvalido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido o ya venció. Solicite uno nuevo.",
        ) from None
    except ContrasenaDebil as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
