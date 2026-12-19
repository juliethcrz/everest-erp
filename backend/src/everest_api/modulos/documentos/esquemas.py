from pydantic import BaseModel, Field


class MensajeWhatsApp(BaseModel):
    """Todo lo que la pantalla necesita para enviar en una sola acción (RF-100).

    En el celular, la pantalla comparte el PDF directo a WhatsApp con el mensaje. En el
    computador abre `url_whatsapp`, y el mensaje ya trae el enlace al PDF.
    """

    celular: str = Field(examples=["573104567890"])
    mensaje: str
    url_whatsapp: str
    enlace_pdf: str | None
    nombre_archivo: str | None
    autoriza_tratamiento_datos: bool = Field(
        description="Si es falso, la pantalla advierte antes de enviar (Ley 1581 de 2012)"
    )
