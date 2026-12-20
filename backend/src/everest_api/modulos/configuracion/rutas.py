from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response

from everest_api.modulos.adjuntos import servicio as adjuntos
from everest_api.modulos.adjuntos.modelos import EntidadAdjunto
from everest_api.modulos.auth.dependencias import SesionBD, UsuarioHabilitado, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.configuracion import servicio
from everest_api.modulos.configuracion.esquemas import EmpresaActualizar, EmpresaSalida, Marca

router = APIRouter(prefix="/api/configuracion", tags=["configuracion"])

PuedeGestionar = Annotated[UsuarioActual, Depends(requiere_permiso("configuracion.gestionar"))]


@router.get("")
def obtener(sesion: SesionBD, _: UsuarioHabilitado) -> EmpresaSalida:
    # Todos la leen: el tablero y el formulario de venta usan la meta y el tope de descuento
    return EmpresaSalida.model_validate(servicio.obtener_empresa(sesion))


@router.patch("")
def actualizar(datos: EmpresaActualizar, sesion: SesionBD, actor: PuedeGestionar) -> EmpresaSalida:
    return EmpresaSalida.model_validate(servicio.actualizar_empresa(sesion, datos, actor))


# --- Sin sesión: la pantalla de ingreso muestra el nombre y el logo de la empresa ------


@router.get("/marca")
def marca(sesion: SesionBD) -> Marca:
    empresa = servicio.obtener_empresa(sesion)
    claro = adjuntos.logo(sesion, EntidadAdjunto.EMPRESA)
    oscuro = adjuntos.logo(sesion, EntidadAdjunto.LOGO_OSCURO)
    return Marca(
        nombre=empresa.nombre,
        logo_version=claro.sha256[:12] if claro else None,
        logo_oscuro_version=oscuro.sha256[:12] if oscuro else None,
        correo=empresa.correo,
        telefono=empresa.telefono,
    )


@router.get("/marca/logo", responses={200: {"content": {"image/png": {}}}})
def logo_publico(sesion: SesionBD, fondo: Literal["claro", "oscuro"] = "claro") -> Response:
    version = EntidadAdjunto.LOGO_OSCURO if fondo == "oscuro" else EntidadAdjunto.EMPRESA
    contenido = adjuntos.logo_en_bytes(sesion, version)
    if contenido is None:
        raise HTTPException(status_code=404, detail="La empresa no tiene logo")
    return Response(
        content=contenido,
        media_type="image/png",
        headers={
            "X-Content-Type-Options": "nosniff",
            # Público y por poco tiempo: un logo nuevo se ve a los pocos minutos
            "Cache-Control": "public, max-age=300",
        },
    )
