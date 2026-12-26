from decimal import Decimal

from pydantic import BaseModel, Field

from everest_api.core.esquemas import PATRON_CORREO, EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.ventas.esquemas import Porcentaje


class EmpresaSalida(EsquemaSalida):
    nombre: str
    nit: str | None
    direccion: str | None
    ciudad: str | None
    telefono: str | None
    correo: str | None
    correo_contador: str | None
    moneda: str
    zona_horaria: str
    meta_ventas_mensual: Decimal
    margen_objetivo_pct: Decimal
    ticket_objetivo: Decimal | None
    descuento_maximo_pct: Decimal


class Marca(BaseModel):
    """Lo que muestra la pantalla de ingreso antes de iniciar sesión: nada privado."""

    nombre: str
    # Cambia con cada logo nuevo: el navegador no se queda con el viejo en caché
    logo_version: str | None
    # La versión para fondos oscuros: el menú lateral y el modo oscuro
    logo_oscuro_version: str | None
    # Para «¿Necesitas ayuda?»: el contacto que la empresa publicó en su configuración
    correo: str | None
    telefono: str | None


class EmpresaActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    nit: str | None = Field(default=None, max_length=20)
    direccion: str | None = Field(default=None, max_length=200)
    ciudad: str | None = Field(default=None, max_length=80)
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=120)
    correo_contador: str | None = Field(default=None, max_length=120, pattern=PATRON_CORREO)
    meta_ventas_mensual: Precio | None = None
    margen_objetivo_pct: Porcentaje | None = None
    ticket_objetivo: Precio | None = None
    descuento_maximo_pct: Porcentaje | None = None
