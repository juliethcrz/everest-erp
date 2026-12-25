import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.adjuntos import servicio
from everest_api.modulos.adjuntos.archivos import MAX_BYTES
from everest_api.modulos.adjuntos.esquemas import AdjuntoSalida
from everest_api.modulos.adjuntos.modelos import EntidadAdjunto
from everest_api.modulos.auth.dependencias import SesionBD, UsuarioHabilitado

router = APIRouter(prefix="/api/adjuntos", tags=["adjuntos"])


def _entregar(nombre: str, tipo: str, contenido: bytes) -> Response:
    return Response(
        content=contenido,
        media_type=tipo,
        headers={
            # Siempre como descarga: el navegador nunca lo ejecuta dentro de la página
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def subir(
    entidad: Annotated[EntidadAdjunto, Form()],
    archivo: Annotated[UploadFile, File()],
    sesion: SesionBD,
    usuario: UsuarioHabilitado,
    entidad_id: Annotated[uuid.UUID | None, Form()] = None,
) -> AdjuntoSalida:
    # Se lee solo un byte más del límite: un archivo enorme no llega a la memoria completo
    datos = archivo.file.read(MAX_BYTES + 1)
    if len(datos) > MAX_BYTES:
        raise ErrorDeNegocio("El archivo supera el tamaño máximo de 5 MB")
    adjunto = servicio.subir(sesion, entidad, entidad_id, archivo.filename, datos, usuario)
    return AdjuntoSalida.model_validate(adjunto)


@router.get("")
def listar(
    entidad: Annotated[EntidadAdjunto, Query()],
    entidad_id: Annotated[uuid.UUID, Query()],
    sesion: SesionBD,
    usuario: UsuarioHabilitado,
) -> list[AdjuntoSalida]:
    return [
        AdjuntoSalida.model_validate(a)
        for a in servicio.listar(sesion, entidad, entidad_id, usuario)
    ]


@router.get("/logo")
def logo(sesion: SesionBD, usuario: UsuarioHabilitado) -> Response:
    actual = servicio.logo(sesion)
    if actual is None:
        raise NoEncontrado("La empresa no tiene logo")
    adjunto, contenido = servicio.descargar(sesion, actual.id, usuario)
    return _entregar(adjunto.nombre, adjunto.tipo, contenido)


@router.get("/{adjunto_id}/archivo")
def descargar(adjunto_id: uuid.UUID, sesion: SesionBD, usuario: UsuarioHabilitado) -> Response:
    adjunto, contenido = servicio.descargar(sesion, adjunto_id, usuario)
    return _entregar(adjunto.nombre, adjunto.tipo, contenido)


@router.delete("/{adjunto_id}")
def eliminar(adjunto_id: uuid.UUID, sesion: SesionBD, usuario: UsuarioHabilitado) -> AdjuntoSalida:
    return AdjuntoSalida.model_validate(servicio.eliminar(sesion, adjunto_id, usuario))


@router.post("/{adjunto_id}/restaurar")
def restaurar(adjunto_id: uuid.UUID, sesion: SesionBD, usuario: UsuarioHabilitado) -> AdjuntoSalida:
    return AdjuntoSalida.model_validate(servicio.restaurar(sesion, adjunto_id, usuario))
