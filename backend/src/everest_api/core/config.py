from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    """Valores que cambian entre ambientes. Se leen de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    database_url_pruebas: str | None = None
    entorno: str = "desarrollo"

    # HS256 exige una clave de al menos 32 bytes (RFC 7518)
    jwt_secreto: str = Field(min_length=32)
    minutos_token_acceso: int = 15
    dias_token_refresco: int = 7
    # En producción la cookie solo viaja por HTTPS; las pruebas locales usan HTTP
    cookie_segura: bool = True
    max_intentos_ingreso: int = 5
    minutos_bloqueo: int = 15
    # Descuento máximo por ítem sin el permiso ventas.descuento_sin_tope
    descuento_maximo_pct: int = Field(default=20, ge=0, le=100)

    @property
    def url_sqlalchemy(self) -> str:
        # Neon entrega postgresql://; SQLAlchemy necesita saber que el driver es psycopg 3
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()  # type: ignore[call-arg]
