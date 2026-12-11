import uuid
from typing import Any

from sqlalchemy.orm import Session

from everest_api.modulos.nucleo.modelos import RegistroAuditoria


def registrar(
    sesion: Session,
    *,
    entidad: str,
    entidad_id: uuid.UUID | str,
    accion: str,
    usuario_id: uuid.UUID | None = None,
    usuario_correo: str | None = None,
    ip: str | None = None,
    antes: dict[str, Any] | None = None,
    despues: dict[str, Any] | None = None,
) -> None:
    """Agrega el registro a la transacción en curso: se guarda o se descarta junto con el cambio."""
    sesion.add(
        RegistroAuditoria(
            entidad=entidad,
            entidad_id=str(entidad_id),
            accion=accion,
            usuario_id=usuario_id,
            usuario_correo=usuario_correo,
            ip=ip,
            antes=antes,
            despues=despues,
        )
    )
