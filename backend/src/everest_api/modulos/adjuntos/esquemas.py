import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from everest_api.modulos.adjuntos.modelos import EntidadAdjunto


class AdjuntoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entidad: EntidadAdjunto
    entidad_id: uuid.UUID
    nombre: str
    tipo: str
    tamano: int
    activo: bool
    creado_en: datetime
