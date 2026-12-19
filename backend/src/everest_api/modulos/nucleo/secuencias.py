from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.nucleo.modelos import Secuencia


def siguiente_numero(sesion: Session, codigo: str) -> str:
    """Entrega el consecutivo del documento (CMP-000001, VTA-000001...).

    Bloquea la fila de la secuencia hasta el commit: dos compras simultáneas nunca
    reciben el mismo número y, si la transacción falla, el número no se pierde.
    """
    secuencia = sesion.scalars(
        select(Secuencia).where(Secuencia.codigo == codigo).with_for_update()
    ).one_or_none()
    if secuencia is None:
        raise ErrorDeNegocio(f"No está configurada la secuencia {codigo}")
    numero = f"{secuencia.prefijo}-{secuencia.siguiente:06d}"
    secuencia.siguiente += 1
    return numero
