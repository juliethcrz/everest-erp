from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from everest_api.core.esquemas import PATRON_CORREO, EsquemaSalida
from everest_api.modulos.reportes.catalogo import Formato
from everest_api.modulos.reportes.informe import Tipo

MES = r"^\d{4}-(0[1-9]|1[0-2])$"


class GrupoInforme(StrEnum):
    FINANCIEROS = "FINANCIEROS"
    OPERACION = "OPERACION"
    INVENTARIO = "INVENTARIO"
    CLIENTES = "CLIENTES"
    CONTROL = "CONTROL"


class InformeDisponible(BaseModel):
    codigo: str
    nombre: str
    descripcion: str
    grupo: GrupoInforme
    formatos: list[Formato]
    formato_del_paquete: Formato
    en_el_paquete: bool


class PaquetePedido(BaseModel):
    mes: str | None = Field(default=None, pattern=MES)
    informes: list[str] = Field(min_length=1, max_length=11)


class EnvioPaquete(PaquetePedido):
    para: str = Field(max_length=120, pattern=PATRON_CORREO)
    mensaje: str | None = Field(default=None, max_length=500)


class ReporteGeneradoSalida(EsquemaSalida):
    informe: str
    periodo: str
    formato: str
    archivos: int
    detalle: str | None
    generado_por_correo: str
    generado_en: datetime
    enviado_a: str | None


# --- Vista previa -----------------------------------------------------------------


class LineaResumen(BaseModel):
    concepto: str
    valor: str | None
    tipo: Tipo


class ColumnaVista(BaseModel):
    nombre: str
    tipo: Tipo
    sumar: bool


class HojaVista(BaseModel):
    titulo: str
    columnas: list[ColumnaVista]
    filas: list[list[str | None]] = Field(description="Las primeras filas, como texto")
    total_filas: int
    totales: list[str | None] | None = Field(description="Suma de las columnas que se suman")


class VistaPrevia(BaseModel):
    codigo: str
    titulo: str
    periodo: str
    resumen: list[LineaResumen]
    hojas: list[HojaVista]
    nota: str | None


# --- Resumen del mes --------------------------------------------------------------


class MesResumido(BaseModel):
    mes: str
    ventas: Decimal
    utilidad_operacional: Decimal


class ResumenDelMes(BaseModel):
    mes: str
    etiqueta: str
    en_curso: bool
    ventas: Decimal
    numero_ventas: int
    clientes: int
    variacion_mes_anterior_pct: Decimal | None
    costo_de_ventas: Decimal
    costo_sobre_ventas_pct: Decimal
    flete_del_mes: Decimal
    utilidad_bruta: Decimal
    margen_bruto_pct: Decimal
    gastos: Decimal
    utilidad_operacional: Decimal
    flujo_neto_de_caja: Decimal = Field(description="Cobros menos pagos efectivos del mes")
    ventas_a_credito_pendientes: Decimal
    ultimos_meses: list[MesResumido] = Field(description="Los 6 meses hasta el elegido")
