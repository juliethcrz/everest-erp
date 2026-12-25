from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.reportes.catalogo import Formato


class InformeDisponible(BaseModel):
    codigo: str
    nombre: str
    descripcion: str
    formatos: list[Formato]
    formato_del_paquete: Formato
    en_el_paquete: bool


class PaquetePedido(BaseModel):
    mes: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    informes: list[str] = Field(min_length=1, max_length=11)


class ReporteGeneradoSalida(EsquemaSalida):
    informe: str
    periodo: str
    formato: str
    archivos: int
    detalle: str | None
    generado_por_correo: str
    generado_en: datetime
    enviado_a: str | None


class ResumenDelMes(BaseModel):
    mes: str
    etiqueta: str
    vendido: Decimal
    numero_ventas: int
    clientes: int
    contra_mes_anterior_pct: Decimal | None
    costo_de_mercancia: Decimal
    costo_sobre_ventas_pct: Decimal
    flete_del_mes: Decimal
    ganancia_bruta: Decimal
    margen_bruto_pct: Decimal
    despues_de_gastos: Decimal
    entro_a_caja: Decimal = Field(description="Lo que de verdad quedó en caja: entró menos salió")
    vendido_a_credito: Decimal
