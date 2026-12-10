from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    """Valores que cambian entre ambientes. Se leen de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    entorno: str = "desarrollo"

    @property
    def url_sqlalchemy(self) -> str:
        # Neon entrega postgresql://; SQLAlchemy necesita saber que el driver es psycopg 3
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()  # type: ignore[call-arg]
