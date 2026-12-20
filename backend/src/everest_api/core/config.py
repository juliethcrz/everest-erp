from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    """Valores que cambian entre ambientes. Se leen de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    database_url_pruebas: str | None = None
    entorno: str = "desarrollo"

    # HS256 exige una clave de al menos 32 bytes (RFC 7518)
    # SecretStr: si la configuración termina en un log o un error, la clave sale como ******
    jwt_secreto: SecretStr = Field(min_length=32)
    minutos_token_acceso: int = 15
    dias_token_refresco: int = 7
    # Sin «Recordarme» la cookie muere al cerrar el navegador y el servidor la acepta menos
    horas_sesion_sin_recordar: int = 12
    # En producción la cookie solo viaja por HTTPS; las pruebas locales usan HTTP
    cookie_segura: bool = True
    max_intentos_ingreso: int = 5
    minutos_bloqueo: int = 15
    # Contra quien prueba contraseñas en muchas cuentas desde la misma dirección
    max_fallos_por_ip: int = 20
    minutos_ventana_ip: int = 15
    max_recuperaciones_por_ip: int = 10

    # Cuántos proxies de confianza hay delante (Cloud Run = 1). Con 0 se usa la conexión
    # directa. Solo se cree a los proxies propios: lo demás de X-Forwarded-For lo puede
    # inventar cualquiera
    saltos_proxy: int = 0
    # Carpeta con el frontend compilado. En la imagen de Docker existe y la API sirve las
    # pantallas desde el mismo dominio (ADR 004); en desarrollo las sirve Vite
    carpeta_frontend: str | None = None
    # Límite de cada petición: los adjuntos y las importaciones son de máximo 5 MB
    max_bytes_peticion: int = 6 * 1024 * 1024

    # Recuperación de contraseña (RF-007): el enlace sirve una vez y vence pronto
    minutos_enlace_recuperacion: int = 15
    max_recuperaciones_por_hora: int = 3
    # Dónde vive la pantalla que abre el enlace del correo
    url_frontend: str = "http://localhost:5173"

    # Adjuntos: en desarrollo van a una carpeta local; en la nube, a Google Cloud Storage
    almacen_modo: Literal["local", "gcs"] = "local"
    carpeta_archivos: str = ".archivos"
    gcs_bucket: str | None = None

    # Correo: en desarrollo y pruebas solo se registra; en la nube sale por Brevo (SMTP)
    correo_modo: Literal["registro", "smtp"] = "registro"
    smtp_servidor: str = "smtp-relay.brevo.com"
    smtp_puerto: int = 587
    smtp_usuario: str | None = None
    smtp_clave: SecretStr | None = None
    correo_remitente: str = "no-responder@everest.local"
    nombre_remitente: str = "Everest ERP"

    @property
    def url_sqlalchemy(self) -> str:
        # Neon entrega postgresql://; SQLAlchemy necesita saber que el driver es psycopg 3
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()  # type: ignore[call-arg]
