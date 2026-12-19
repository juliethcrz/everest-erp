from fastapi import Request

from everest_api.core.config import obtener_configuracion


def ip_del_cliente(request: Request) -> str | None:
    """La IP de quien hace la petición, para la auditoría y los límites por dirección.

    Detrás de Cloud Run la conexión llega desde el balanceador de Google, que agrega la IP
    real al final de X-Forwarded-For. Se toma la entrada que puso el último proxy de
    confianza, nunca la primera, que el cliente puede escribir a su antojo.
    """
    saltos = obtener_configuracion().saltos_proxy
    if saltos > 0:
        cadena = [ip.strip() for ip in request.headers.get("x-forwarded-for", "").split(",")]
        cadena = [ip for ip in cadena if ip]
        if len(cadena) >= saltos:
            return cadena[-saltos][:45]
    return request.client.host if request.client else None
