from pydantic import BaseModel, ConfigDict


class EsquemaSalida(BaseModel):
    """Base de las respuestas: se construyen directo desde los modelos de SQLAlchemy."""

    model_config = ConfigDict(from_attributes=True)


class Pagina[T](BaseModel):
    elementos: list[T]
    total: int


# Suficiente para atajar errores de digitación; la entrega real la confirma el servidor de correo
PATRON_CORREO = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
