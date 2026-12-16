"""Documentos en PDF y mensajes de WhatsApp.

`/api/documentos/{token}` es la única ruta de la API sin sesión: es el enlace que recibe la
clienta. El token sirve para un solo documento y vence en 30 días.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from everest_api.core.seguridad import TokenInvalido, leer_enlace_documento
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.documentos import servicio
from everest_api.modulos.documentos.esquemas import MensajeWhatsApp

router = APIRouter(tags=["documentos"])

PuedeVerVentas = Annotated[UsuarioActual, Depends(requiere_permiso("ventas.ver"))]
PuedeVerCartera = Annotated[UsuarioActual, Depends(requiere_permiso("cartera.ver"))]


def _pdf(contenido: bytes, archivo: str) -> Response:
    return Response(
        contenido,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{archivo}"',
            # Un comprobante tiene datos personales: que ningún intermediario lo guarde
            "Cache-Control": "private, no-store",
        },
    )


def _base(request: Request) -> str:
    return str(request.base_url).rstrip("/")


@router.get("/api/documentos/{token}", response_class=Response)
def abrir_por_enlace(token: str, sesion: SesionBD) -> Response:
    try:
        tipo, documento_id = leer_enlace_documento(token)
    except TokenInvalido:
        # La misma respuesta para un enlace vencido, alterado o inventado
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El enlace no existe o ya venció") from None
    return _pdf(*servicio.por_enlace(sesion, tipo, documento_id))


@router.get("/api/ventas/{venta_id}/comprobante.pdf", response_class=Response)
def comprobante(venta_id: uuid.UUID, sesion: SesionBD, _: PuedeVerVentas) -> Response:
    return _pdf(*servicio.comprobante_venta(sesion, venta_id))


@router.get("/api/ventas/{venta_id}/whatsapp")
def whatsapp_venta(
    venta_id: uuid.UUID, sesion: SesionBD, request: Request, _: PuedeVerVentas
) -> MensajeWhatsApp:
    return servicio.whatsapp_venta(sesion, venta_id, _base(request))


@router.get("/api/cartera/recibos/{recibo_id}/recibo.pdf", response_class=Response)
def recibo(recibo_id: uuid.UUID, sesion: SesionBD, _: PuedeVerCartera) -> Response:
    return _pdf(*servicio.recibo_de_abono(sesion, recibo_id))


@router.get("/api/cartera/recibos/{recibo_id}/whatsapp")
def whatsapp_recibo(
    recibo_id: uuid.UUID, sesion: SesionBD, request: Request, _: PuedeVerCartera
) -> MensajeWhatsApp:
    return servicio.whatsapp_recibo(sesion, recibo_id, _base(request))


@router.get("/api/cartera/clientes/{cliente_id}/whatsapp-cobro")
def whatsapp_cobro(cliente_id: uuid.UUID, sesion: SesionBD, _: PuedeVerCartera) -> MensajeWhatsApp:
    return servicio.whatsapp_cobro(sesion, cliente_id)
