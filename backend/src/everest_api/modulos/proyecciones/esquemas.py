from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Supuestos(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    crecimiento_conservador_pct: Decimal
    crecimiento_base_pct: Decimal
    crecimiento_optimista_pct: Decimal
    retiro_mensual: Decimal
    reinversion_mensual: Decimal
    gastos_fijos_adicionales: Decimal
    caja_contada: Decimal | None
    caja_contada_el: date | None


class SupuestosActualizar(BaseModel):
    crecimiento_conservador_pct: Decimal | None = Field(default=None, ge=-10, le=10)
    crecimiento_base_pct: Decimal | None = Field(default=None, ge=-10, le=10)
    crecimiento_optimista_pct: Decimal | None = Field(default=None, ge=-10, le=10)
    retiro_mensual: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    reinversion_mensual: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    gastos_fijos_adicionales: Decimal | None = Field(
        default=None, ge=0, max_digits=14, decimal_places=2
    )
    caja_contada: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


class FuenteIndices(StrEnum):
    PROPIOS = "PROPIOS"
    TEXTIL_PRECARGADO = "TEXTIL_PRECARGADO"


class MesDelModelo(BaseModel):
    mes: str
    ventas: Decimal
    numero_ventas: int
    margen_bruto_pct: Decimal
    indice: Decimal
    usado: bool
    motivo: str | None = Field(description="Por qué no se usa, si no se usa")


class Base(BaseModel):
    """De dónde salen los números: lo que viene del ERP y no se edita aquí."""

    base_mensual: Decimal = Field(description="Lo que vendería un mes sin temporada")
    meses_usados: int
    margen_bruto_pct: Decimal
    proporcion_sin_iva: Decimal
    descuentos_pct: Decimal = Field(description="Puntos de margen que se van en descuentos")
    ticket_promedio: Decimal
    ventas_por_mes: Decimal
    clientas_por_mes: Decimal
    dias_con_ventas_por_mes: Decimal
    gastos_fijos: Decimal
    gastos_fijos_adicionales: Decimal
    para_no_perder: Decimal | None
    para_vivir: Decimal | None
    caja_hoy: Decimal | None = Field(description="Nula hasta que se cuente la caja una vez")
    indices: list[Decimal] = Field(description="12 índices, de enero a diciembre")
    fuente_indices: FuenteIndices
    meses: list[MesDelModelo]
    suficiente: bool = Field(description="Con menos de 3 meses usables la proyección no es fiable")


class Escenario(StrEnum):
    CONSERVADOR = "CONSERVADOR"
    BASE = "BASE"
    OPTIMISTA = "OPTIMISTA"


class MesProyectado(BaseModel):
    mes: str
    indice: Decimal
    vendido: Decimal
    costo: Decimal
    ganancia_bruta: Decimal
    gastos: Decimal
    ganancia_operativa: Decimal
    cubre_vivir_pct: Decimal | None
    caja_al_cierre: Decimal | None
