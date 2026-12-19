from pydantic import BaseModel, ConfigDict


class EsquemaSalida(BaseModel):
    """Base de las respuestas: se construyen directo desde los modelos de SQLAlchemy."""

    model_config = ConfigDict(from_attributes=True)


class Pagina[T](BaseModel):
    elementos: list[T]
    total: int
