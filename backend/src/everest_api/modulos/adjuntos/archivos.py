"""Revisar y limpiar un archivo antes de guardarlo.

No se confía en la extensión ni en el tipo que dice el navegador: se mira el contenido. Las
fotos se vuelven a guardar desde cero, lo que las achica, las endereza y les quita los datos
ocultos (la ubicación GPS del celular, el modelo del teléfono) y cualquier cosa escondida.
"""

import io
import re
import warnings
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from everest_api.core.errores import ErrorDeNegocio

MAX_BYTES = 5 * 1024 * 1024
# Una imagen pequeña en disco puede ocupar gigas al abrirla: se rechaza antes de abrirla
MAX_PIXELES = 40_000_000
LADO_COMPROBANTE = 2000
LADO_LOGO = 800
# Lo que se deja alrededor del dibujo al recortar el espacio vacío del logo
MARGEN_LOGO = 0.02

FIRMAS_IMAGEN = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")
FORMATOS_IMAGEN = ("JPEG", "PNG", "WEBP")
# Partes de un PDF que ejecutan código o abren otros archivos: un comprobante no las necesita
PDF_PELIGROSO = re.compile(rb"/(JavaScript|JS|Launch|EmbeddedFile|OpenAction|AA|RichMedia)\b")


@dataclass(frozen=True)
class ArchivoLimpio:
    contenido: bytes
    tipo: str
    extension: str


def _es_webp(datos: bytes) -> bool:
    return datos[:4] == b"RIFF" and datos[8:12] == b"WEBP"


def _abrir_imagen(datos: bytes) -> Image.Image:
    Image.MAX_IMAGE_PIXELS = MAX_PIXELES
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            # Solo los formatos que se aceptan: Pillow no prueba otros decodificadores (TIFF,
            # PSD…) aunque alguien cambie la revisión de la firma del archivo
            imagen = Image.open(io.BytesIO(datos), formats=FORMATOS_IMAGEN)
            imagen.load()
    except UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning:
        raise ErrorDeNegocio("La imagen está dañada o es demasiado grande") from None
    except OSError:
        raise ErrorDeNegocio("La imagen está dañada o es demasiado grande") from None
    return ImageOps.exif_transpose(imagen)


def _limpiar_comprobante(datos: bytes) -> ArchivoLimpio:
    imagen = _abrir_imagen(datos)
    imagen.thumbnail((LADO_COMPROBANTE, LADO_COMPROBANTE))
    salida = io.BytesIO()
    imagen.convert("RGB").save(salida, "JPEG", quality=85)
    return ArchivoLimpio(salida.getvalue(), "image/jpeg", "jpg")


# Por debajo de esta opacidad un píxel es sombra o resplandor, no parte del dibujo
ALFA_MINIMO = 96


def _recortar_vacio(imagen: Image.Image) -> Image.Image:
    """Quita las sombras suaves y el espacio transparente alrededor del dibujo.

    Una sombra pensada para fondo blanco se ve como una mancha gris sobre el menú azul, y el
    espacio vacío hace que el logo se vea pequeño dentro de un cuadro.
    """
    alfa = imagen.getchannel("A").point(lambda v: v if v >= ALFA_MINIMO else 0)
    imagen.putalpha(alfa)
    caja = alfa.getbbox()
    if caja is None:
        return imagen
    margen = round(max(caja[2] - caja[0], caja[3] - caja[1]) * MARGEN_LOGO)
    return imagen.crop(
        (
            max(caja[0] - margen, 0),
            max(caja[1] - margen, 0),
            min(caja[2] + margen, imagen.width),
            min(caja[3] + margen, imagen.height),
        )
    )


def _limpiar_logo(datos: bytes) -> ArchivoLimpio:
    imagen = _abrir_imagen(datos)
    # PNG conserva el fondo transparente del logo
    transparente = "A" in imagen.getbands() or "transparency" in imagen.info
    imagen = imagen.convert("RGBA" if transparente else "RGB")
    if transparente:
        imagen = _recortar_vacio(imagen)
    imagen.thumbnail((LADO_LOGO, LADO_LOGO))
    salida = io.BytesIO()
    imagen.save(salida, "PNG")
    return ArchivoLimpio(salida.getvalue(), "image/png", "png")


def _revisar_pdf(datos: bytes) -> ArchivoLimpio:
    if PDF_PELIGROSO.search(datos):
        raise ErrorDeNegocio(
            "El PDF contiene elementos activos (scripts o archivos incrustados). "
            "Guárdelo de nuevo como PDF o adjúntelo como imagen."
        )
    return ArchivoLimpio(datos, "application/pdf", "pdf")


def limpiar(datos: bytes, *, es_logo: bool) -> ArchivoLimpio:
    if not datos:
        raise ErrorDeNegocio("El archivo está vacío")
    if len(datos) > MAX_BYTES:
        raise ErrorDeNegocio("El archivo supera el tamaño máximo de 5 MB")
    es_imagen = datos.startswith(FIRMAS_IMAGEN) or _es_webp(datos)
    if es_logo:
        if not es_imagen:
            raise ErrorDeNegocio("El logo debe ser una imagen JPG, PNG o WEBP")
        return _limpiar_logo(datos)
    if es_imagen:
        return _limpiar_comprobante(datos)
    if datos.startswith(b"%PDF-"):
        return _revisar_pdf(datos)
    raise ErrorDeNegocio("Formatos admitidos: JPG, PNG, WEBP o PDF")
