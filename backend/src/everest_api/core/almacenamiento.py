"""Dónde viven los archivos adjuntos.

El resto del código solo conoce `obtener_almacen()`: en desarrollo y pruebas los archivos van a
una carpeta local, y en la nube a Google Cloud Storage. Las claves las arma siempre el sistema
(nunca el nombre que trae el archivo), así que nadie puede escribir fuera de su lugar.
"""

import contextlib
import re
from functools import cache
from pathlib import Path
from typing import Protocol

from everest_api.core.config import obtener_configuracion

CLAVE_VALIDA = re.compile(r"^[a-z_]+/[0-9a-f-]{36}/[0-9a-f-]{36}\.(jpg|png|pdf|zip)$")


class ArchivoNoEncontrado(Exception):
    pass


class Almacen(Protocol):
    def guardar(self, clave: str, contenido: bytes, tipo: str) -> None: ...
    def leer(self, clave: str) -> bytes: ...
    def borrar(self, clave: str) -> None: ...


def _validar(clave: str) -> str:
    if not CLAVE_VALIDA.fullmatch(clave):
        raise ValueError(f"Clave de archivo no válida: {clave!r}")
    return clave


class AlmacenLocal:
    def __init__(self, carpeta: str) -> None:
        self.raiz = Path(carpeta).resolve()

    def _ruta(self, clave: str) -> Path:
        ruta = (self.raiz / _validar(clave)).resolve()
        if not ruta.is_relative_to(self.raiz):
            raise ValueError("La ruta queda fuera de la carpeta de archivos")
        return ruta

    def guardar(self, clave: str, contenido: bytes, tipo: str) -> None:
        ruta = self._ruta(clave)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido)

    def leer(self, clave: str) -> bytes:
        try:
            return self._ruta(clave).read_bytes()
        except FileNotFoundError:
            raise ArchivoNoEncontrado(clave) from None

    def borrar(self, clave: str) -> None:
        self._ruta(clave).unlink(missing_ok=True)


class AlmacenGCS:
    """Usa la cuenta de servicio de Cloud Run: no hay llaves guardadas en ningún archivo."""

    def __init__(self, bucket: str) -> None:
        from google.cloud import storage

        self.bucket = storage.Client().bucket(bucket)

    def guardar(self, clave: str, contenido: bytes, tipo: str) -> None:
        # if_generation_match=0: nunca pisa un archivo que ya existe
        self.bucket.blob(_validar(clave)).upload_from_string(
            contenido, content_type=tipo, if_generation_match=0
        )

    def leer(self, clave: str) -> bytes:
        from google.api_core.exceptions import NotFound

        try:
            contenido: bytes = self.bucket.blob(_validar(clave)).download_as_bytes()
        except NotFound:
            raise ArchivoNoEncontrado(clave) from None
        return contenido

    def borrar(self, clave: str) -> None:
        from google.api_core.exceptions import NotFound

        with contextlib.suppress(NotFound):
            self.bucket.blob(_validar(clave)).delete()


@cache
def obtener_almacen() -> Almacen:
    config = obtener_configuracion()
    if config.almacen_modo == "gcs":
        if not config.gcs_bucket:
            raise RuntimeError("Falta GCS_BUCKET para guardar los adjuntos en la nube")
        return AlmacenGCS(config.gcs_bucket)
    return AlmacenLocal(config.carpeta_archivos)
