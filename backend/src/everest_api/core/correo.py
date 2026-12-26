"""Enviar correos: por Brevo en la nube, solo registrados en desarrollo y pruebas.

Un correo que falla no debe tumbar la operación que lo pidió (ni revelar nada a quien lo
pidió): el error se registra en el log y la petición sigue.
"""

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr

from everest_api.core.config import obtener_configuracion

registro = logging.getLogger("everest_api.correo")
SEGUNDOS_DE_ESPERA = 15


@dataclass(frozen=True)
class Adjunto:
    nombre: str
    contenido: bytes
    tipo: str  # MIME, como «application/zip»


@dataclass(frozen=True)
class Correo:
    para: str
    asunto: str
    texto: str
    html: str
    adjuntos: tuple[Adjunto, ...] = ()


# En modo «registro» los correos quedan aquí: así las pruebas pueden leer el enlace
BANDEJA_DE_PRUEBA: list[Correo] = []


def enviar(correo: Correo) -> bool:
    config = obtener_configuracion()
    if config.correo_modo == "registro":
        BANDEJA_DE_PRUEBA.append(correo)
        registro.info(
            "Correo a %s (no se envía en %s): %s", correo.para, config.entorno, correo.asunto
        )
        return True

    mensaje = EmailMessage()
    mensaje["From"] = formataddr((config.nombre_remitente, config.correo_remitente))
    mensaje["To"] = correo.para
    mensaje["Subject"] = correo.asunto
    mensaje.set_content(correo.texto)
    mensaje.add_alternative(correo.html, subtype="html")
    for adjunto in correo.adjuntos:
        principal, secundario = adjunto.tipo.split("/", 1)
        mensaje.add_attachment(
            adjunto.contenido, maintype=principal, subtype=secundario, filename=adjunto.nombre
        )
    try:
        with smtplib.SMTP(
            config.smtp_servidor, config.smtp_puerto, timeout=SEGUNDOS_DE_ESPERA
        ) as smtp:
            # STARTTLS con verificación del certificado: la clave y el enlace viajan cifrados
            smtp.starttls(context=ssl.create_default_context())
            if config.smtp_usuario and config.smtp_clave:
                smtp.login(config.smtp_usuario, config.smtp_clave.get_secret_value())
            smtp.send_message(mensaje)
    except smtplib.SMTPException, OSError:
        registro.exception("No se pudo enviar el correo a %s", correo.para)
        return False
    return True
