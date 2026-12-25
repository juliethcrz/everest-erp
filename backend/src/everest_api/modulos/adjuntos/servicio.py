import hashlib
import logging
import re
import unicodedata
import uuid
from dataclasses import dataclass

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.core.almacenamiento import ArchivoNoEncontrado, obtener_almacen
from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.adjuntos.archivos import limpiar
from everest_api.modulos.adjuntos.modelos import Adjunto, EntidadAdjunto
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras.modelos import Compra
from everest_api.modulos.gastos.modelos import Gasto
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.modelos import Empresa

MAX_POR_REGISTRO = 10
# Las dos versiones del logo: para fondos claros (EMPRESA) y para fondos oscuros
LOGOS = (EntidadAdjunto.EMPRESA, EntidadAdjunto.LOGO_OSCURO)
registro = logging.getLogger("everest_api.adjuntos")


@dataclass(frozen=True)
class Reglas:
    """Qué permiso pide cada cosa: ver los adjuntos y subir o quitarlos."""

    ver: str | None
    gestionar: str


REGLAS = {
    EntidadAdjunto.COMPRA: Reglas(ver="compras.registrar", gestionar="compras.registrar"),
    EntidadAdjunto.GASTO: Reglas(ver="gastos.ver", gestionar="gastos.registrar"),
    # El logo lo ve cualquiera que haya iniciado sesión: sale en pantallas y documentos
    EntidadAdjunto.EMPRESA: Reglas(ver=None, gestionar="configuracion.gestionar"),
    EntidadAdjunto.LOGO_OSCURO: Reglas(ver=None, gestionar="configuracion.gestionar"),
    # Un respaldo trae todos los datos del negocio: solo quien puede reiniciar lo descarga
    EntidadAdjunto.RESPALDO: Reglas(ver="sistema.reiniciar", gestionar="sistema.reiniciar"),
}


class SinPermiso(ErrorDeNegocio):
    codigo_http = status.HTTP_403_FORBIDDEN

    def __init__(self) -> None:
        super().__init__("No cuenta con permiso para realizar esta acción")


def exigir(usuario: UsuarioActual, permiso: str | None) -> None:
    if permiso is not None and permiso not in usuario.permisos:
        raise SinPermiso


def _nombre_seguro(nombre: str | None, extension: str) -> str:
    """Solo para mostrar y descargar: el archivo se guarda con una clave del sistema."""
    base = unicodedata.normalize("NFKC", (nombre or "").rsplit(".", 1)[0])
    base = re.sub(r"\s+", " ", re.sub(r"[^\w\- ]", "", base)).strip()[:100] or "archivo"
    return f"{base}.{extension}"


def _id_del_registro(
    sesion: Session, entidad: EntidadAdjunto, entidad_id: uuid.UUID | None
) -> uuid.UUID:
    if entidad in (*LOGOS, EntidadAdjunto.RESPALDO):
        empresa_id: uuid.UUID | None = sesion.scalar(select(Empresa.id))
        if empresa_id is None:
            raise NoEncontrado("La empresa aún no está configurada")
        return empresa_id
    modelo = Compra if entidad is EntidadAdjunto.COMPRA else Gasto
    if entidad_id is None or sesion.get(modelo, entidad_id) is None:
        raise NoEncontrado(f"No existe {'la compra' if modelo is Compra else 'el gasto'}")
    return entidad_id


def _activos(sesion: Session, entidad: EntidadAdjunto, entidad_id: uuid.UUID) -> list[Adjunto]:
    return list(
        sesion.scalars(
            select(Adjunto)
            .where(Adjunto.entidad == entidad, Adjunto.entidad_id == entidad_id, Adjunto.activo)
            .order_by(Adjunto.creado_en)
        )
    )


def _auditar(sesion: Session, adjunto: Adjunto, accion: str, actor: UsuarioActual) -> None:
    auditoria.registrar(
        sesion,
        entidad="Adjunto",
        entidad_id=adjunto.id,
        accion=accion,
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={
            "entidad": adjunto.entidad.value,
            "entidad_id": str(adjunto.entidad_id),
            "nombre": adjunto.nombre,
            "sha256": adjunto.sha256,
        },
    )


def subir(
    sesion: Session,
    entidad: EntidadAdjunto,
    entidad_id: uuid.UUID | None,
    nombre: str | None,
    datos: bytes,
    actor: UsuarioActual,
) -> Adjunto:
    if entidad is EntidadAdjunto.RESPALDO:
        raise ErrorDeNegocio("Los respaldos solo los crea el sistema al reiniciar")
    exigir(actor, REGLAS[entidad].gestionar)
    registro_id = _id_del_registro(sesion, entidad, entidad_id)
    es_logo = entidad in LOGOS
    anteriores = _activos(sesion, entidad, registro_id)
    if not es_logo and len(anteriores) >= MAX_POR_REGISTRO:
        raise ErrorDeNegocio(f"Cada registro admite máximo {MAX_POR_REGISTRO} adjuntos")
    archivo = limpiar(datos, es_logo=es_logo)

    adjunto_id = uuid.uuid4()
    adjunto = Adjunto(
        id=adjunto_id,
        entidad=entidad,
        entidad_id=registro_id,
        nombre=_nombre_seguro(nombre, archivo.extension),
        tipo=archivo.tipo,
        tamano=len(archivo.contenido),
        sha256=hashlib.sha256(archivo.contenido).hexdigest(),
        clave=f"{entidad.value.lower()}/{registro_id}/{adjunto_id}.{archivo.extension}",
        creado_por=actor.id,
    )
    if es_logo:
        # Un logo nuevo reemplaza al anterior, que queda inactivo por si hay que volver
        for viejo in anteriores:
            viejo.activo = False
    sesion.add(adjunto)
    _auditar(sesion, adjunto, "SUBIR", actor)
    sesion.flush()

    almacen = obtener_almacen()
    almacen.guardar(adjunto.clave, archivo.contenido, archivo.tipo)
    try:
        sesion.commit()
    except Exception:
        # Si la base no guardó, el archivo no puede quedar huérfano en el almacén
        almacen.borrar(adjunto.clave)
        raise
    return adjunto


def listar(
    sesion: Session, entidad: EntidadAdjunto, entidad_id: uuid.UUID, actor: UsuarioActual
) -> list[Adjunto]:
    exigir(actor, REGLAS[entidad].ver)
    return _activos(sesion, entidad, entidad_id)


def obtener(sesion: Session, adjunto_id: uuid.UUID) -> Adjunto:
    adjunto = sesion.get(Adjunto, adjunto_id)
    if adjunto is None:
        raise NoEncontrado("No existe el adjunto")
    return adjunto


def descargar(
    sesion: Session, adjunto_id: uuid.UUID, actor: UsuarioActual
) -> tuple[Adjunto, bytes]:
    adjunto = obtener(sesion, adjunto_id)
    exigir(actor, REGLAS[adjunto.entidad].ver)
    contenido = obtener_almacen().leer(adjunto.clave)
    if hashlib.sha256(contenido).hexdigest() != adjunto.sha256:
        raise ErrorDeNegocio(
            "El archivo guardado no coincide con el original. Verifique el archivo"
        )
    return adjunto, contenido


def logo(sesion: Session, version: EntidadAdjunto = EntidadAdjunto.EMPRESA) -> Adjunto | None:
    return sesion.scalars(select(Adjunto).where(Adjunto.entidad == version, Adjunto.activo)).first()


def logo_en_bytes(
    sesion: Session, version: EntidadAdjunto = EntidadAdjunto.EMPRESA
) -> bytes | None:
    """Para los PDF y la pantalla de ingreso: si el logo falta o no se puede leer, se sigue
    sin él. Los PDF son papel blanco: usan siempre la versión para fondos claros."""
    actual = logo(sesion, version)
    if actual is None:
        return None
    try:
        contenido = obtener_almacen().leer(actual.clave)
    except ArchivoNoEncontrado:
        registro.warning("El logo %s no está en el almacén", actual.clave)
        return None
    if hashlib.sha256(contenido).hexdigest() != actual.sha256:
        registro.warning("El logo %s no coincide con su huella", actual.clave)
        return None
    return contenido


def _cambiar_estado(
    sesion: Session, adjunto_id: uuid.UUID, activo: bool, actor: UsuarioActual
) -> Adjunto:
    adjunto = obtener(sesion, adjunto_id)
    exigir(actor, REGLAS[adjunto.entidad].gestionar)
    if adjunto.activo == activo:
        return adjunto
    if activo:
        if adjunto.entidad in LOGOS:
            for otro in _activos(sesion, adjunto.entidad, adjunto.entidad_id):
                otro.activo = False
        elif adjunto.entidad is not EntidadAdjunto.RESPALDO:
            cuantos = sesion.scalar(
                select(func.count()).where(
                    Adjunto.entidad == adjunto.entidad,
                    Adjunto.entidad_id == adjunto.entidad_id,
                    Adjunto.activo,
                )
            )
            if (cuantos or 0) >= MAX_POR_REGISTRO:
                raise ErrorDeNegocio(f"Cada registro admite máximo {MAX_POR_REGISTRO} adjuntos")
    adjunto.activo = activo
    _auditar(sesion, adjunto, "RESTAURAR" if activo else "ELIMINAR", actor)
    sesion.commit()
    return adjunto


def eliminar(sesion: Session, adjunto_id: uuid.UUID, actor: UsuarioActual) -> Adjunto:
    return _cambiar_estado(sesion, adjunto_id, False, actor)


def restaurar(sesion: Session, adjunto_id: uuid.UUID, actor: UsuarioActual) -> Adjunto:
    return _cambiar_estado(sesion, adjunto_id, True, actor)
