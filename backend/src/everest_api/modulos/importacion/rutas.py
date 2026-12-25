"""Importar desde Excel o CSV (RF-061 a RF-064).

La vista previa y la confirmación reciben el mismo archivo: el servidor no guarda nada
entre los dos pasos, así no queda un archivo a medio procesar ni datos de una sesión
mezclados con otra.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.importacion import servicio
from everest_api.modulos.importacion.esquemas import (
    ResultadoImportacion,
    TipoImportacion,
    VistaPrevia,
)
from everest_api.modulos.importacion.lectura import TAMANO_MAXIMO

router = APIRouter(prefix="/api/importacion", tags=["importacion"])

PuedeImportar = Annotated[UsuarioActual, Depends(requiere_permiso("datos.importar"))]
Archivo = Annotated[UploadFile, File(description=".xlsx, .xls o .csv de hasta 5 MB")]
Hoja = Annotated[str | None, Form(description="Si el libro tiene varias hojas")]


async def _contenido(archivo: UploadFile) -> bytes:
    # Se lee un byte de más para saber si se pasó del límite sin cargar archivos gigantes
    contenido = await archivo.read(TAMANO_MAXIMO + 1)
    if len(contenido) > TAMANO_MAXIMO:
        raise ErrorDeNegocio(
            "El archivo supera el tamaño máximo de 5 MB. Divida la información en varios archivos"
        )
    return contenido


@router.get("/{tipo}/plantilla", response_class=Response)
def plantilla(tipo: TipoImportacion, _: PuedeImportar) -> Response:
    nombre = f"Plantilla {tipo.value}.xlsx"
    return Response(
        servicio.descargar_plantilla(tipo),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.post("/{tipo}/vista-previa")
async def vista_previa(
    tipo: TipoImportacion, archivo: Archivo, sesion: SesionBD, _: PuedeImportar, hoja: Hoja = None
) -> VistaPrevia:
    contenido = await _contenido(archivo)
    return servicio.vista_previa(sesion, tipo, contenido, archivo.filename or "", hoja)


@router.post("/{tipo}/confirmar")
async def confirmar(
    tipo: TipoImportacion,
    archivo: Archivo,
    sesion: SesionBD,
    actor: PuedeImportar,
    hoja: Hoja = None,
    solo_validas: Annotated[bool, Form()] = False,
    sede_id: Annotated[uuid.UUID | None, Form()] = None,
) -> ResultadoImportacion:
    contenido = await _contenido(archivo)
    return servicio.confirmar(
        sesion, tipo, contenido, archivo.filename or "", hoja, solo_validas, sede_id, actor
    )
