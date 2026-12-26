"""Errores del negocio. Los servicios los lanzan sin saber de HTTP; main.py los traduce."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class ErrorDeNegocio(Exception):
    codigo_http = status.HTTP_422_UNPROCESSABLE_CONTENT

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje


class NoEncontrado(ErrorDeNegocio):
    codigo_http = status.HTTP_404_NOT_FOUND


class Conflicto(ErrorDeNegocio):
    """Choca con algo que ya existe o con el estado actual, como un código repetido."""

    codigo_http = status.HTTP_409_CONFLICT


class ServicioExterno(ErrorDeNegocio):
    """Falló un servicio de afuera, como el correo: el pedido estaba bien, se puede reintentar."""

    codigo_http = status.HTTP_502_BAD_GATEWAY


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorDeNegocio)
    def manejar(_: Request, error: ErrorDeNegocio) -> JSONResponse:
        return JSONResponse(status_code=error.codigo_http, content={"detail": error.mensaje})
