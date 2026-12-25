"""Leer, previsualizar y confirmar una importación (RF-061 a RF-064)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.importacion import importadores
from everest_api.modulos.importacion.campos import leer_tabla
from everest_api.modulos.importacion.esquemas import (
    ResultadoImportacion,
    TipoImportacion,
    VistaPrevia,
)
from everest_api.modulos.importacion.importadores import IMPORTADORES, Analisis
from everest_api.modulos.importacion.lectura import leer
from everest_api.modulos.importacion.plantillas import plantilla
from everest_api.modulos.nucleo.modelos import Sede

ERRORES_EN_PANTALLA = 200


def _analizar(
    sesion: Session, tipo: TipoImportacion, contenido: bytes, archivo: str, hoja: str | None
) -> Analisis:
    campos, analizar, _ = IMPORTADORES[tipo.value]
    lectura = leer_tabla(leer(contenido, archivo), campos, hoja)
    return analizar(sesion, lectura)


def descargar_plantilla(tipo: TipoImportacion) -> bytes:
    campos, _, _ = IMPORTADORES[tipo.value]
    return plantilla(tipo.value, campos)


def vista_previa(
    sesion: Session, tipo: TipoImportacion, contenido: bytes, archivo: str, hoja: str | None
) -> VistaPrevia:
    analisis = _analizar(sesion, tipo, contenido, archivo, hoja)
    lectura = analisis.lectura
    con_error = lectura.filas_con_error
    errores = sorted(lectura.errores, key=lambda e: e.fila)
    return VistaPrevia(
        tipo=tipo,
        hoja=lectura.hoja,
        fila_encabezado=lectura.fila_encabezado,
        columnas_reconocidas=lectura.columnas,
        columnas_ignoradas=lectura.ignoradas,
        filas_leidas=len(lectura.filas),
        filas_validas=len(lectura.filas) - len(con_error),
        filas_con_error=len(con_error),
        registros=len(analisis.registros),
        resumen=analisis.resumen,
        errores=errores[:ERRORES_EN_PANTALLA],
        errores_totales=len(errores),
        muestra=analisis.muestra,
    )


def _sede(sesion: Session, sede_id: uuid.UUID | None) -> uuid.UUID:
    consulta = select(Sede.id).where(Sede.activo.is_(True))
    if sede_id is not None:
        consulta = consulta.where(Sede.id == sede_id)
    encontrada = sesion.scalars(consulta.limit(1)).first()
    if encontrada is None:
        raise ErrorDeNegocio("La sede no existe o está inactiva")
    return encontrada


def confirmar(
    sesion: Session,
    tipo: TipoImportacion,
    contenido: bytes,
    archivo: str,
    hoja: str | None,
    solo_validas: bool,
    sede_id: uuid.UUID | None,
    actor: UsuarioActual,
) -> ResultadoImportacion:
    """Vuelve a leer y validar el archivo (nada se guardó en la vista previa) y lo escribe
    en una sola transacción."""
    analisis = _analizar(sesion, tipo, contenido, archivo, hoja)
    con_error = analisis.lectura.filas_con_error
    if con_error and not solo_validas:
        raise ErrorDeNegocio(
            f"Hay {len(con_error)} filas con error. Corríjalas o confirme la importación solo "
            "de las válidas"
        )
    if not analisis.registros:
        raise ErrorDeNegocio("No hay nada que importar")
    _, _, guardar = IMPORTADORES[tipo.value]
    resumen = guardar(sesion, analisis, actor, _sede(sesion, sede_id))
    importadores.registrar(sesion, tipo.value, archivo, len(analisis.registros), actor)
    sesion.commit()
    return ResultadoImportacion(
        tipo=tipo,
        creados=len(analisis.registros),
        filas_omitidas=len(con_error),
        resumen=resumen,
    )
