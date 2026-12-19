from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from everest_api.core.config import obtener_configuracion

motor = create_engine(
    obtener_configuracion().url_sqlalchemy,
    pool_pre_ping=True,  # Neon apaga la base cuando no se usa; así se descartan conexiones muertas
)

SesionLocal = sessionmaker(bind=motor, autoflush=False, expire_on_commit=False)


def obtener_sesion() -> Iterator[Session]:
    with SesionLocal() as sesion:
        yield sesion
