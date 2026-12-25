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
    clientes_por_mes: Decimal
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


# --- Proyecciones: los tres escenarios -------------------------------------------


class Proyeccion(BaseModel):
    escenario: Escenario
    crecimiento_mensual_pct: Decimal
    meses: list[MesProyectado]
    vendido_total: Decimal
    ganancia_operativa_total: Decimal
    margen_operativo_pct: Decimal
    mes_pico: str
    vendido_pico: Decimal
    pico_sobre_normal_pct: Decimal = Field(description="Cuánto más que un mes normal vende el pico")
    meses_que_cubren_vivir: int


# --- Estado de resultados ---------------------------------------------------------


class GastoPorCategoria(BaseModel):
    categoria: str
    valor: Decimal


class EstadoDeResultados(BaseModel):
    """La versión formal, la que pide un banco o un contador. Todo sin IVA."""

    mes: str
    en_curso: bool
    numero_ventas: int
    clientes: int
    ventas_brutas: Decimal = Field(description="A precio de lista")
    descuentos: Decimal
    devoluciones: Decimal
    ventas_netas: Decimal
    costo_de_ventas: Decimal
    utilidad_bruta: Decimal
    margen_bruto_pct: Decimal
    gastos: Decimal
    utilidad_operacional: Decimal
    margen_operacional_pct: Decimal
    por_cobrar_al_cierre: Decimal
    por_pagar_al_cierre: Decimal
    gastos_por_categoria: list[GastoPorCategoria]


class EstadosDeResultados(BaseModel):
    meses: list[EstadoDeResultados]
    acumulado_del_anio: EstadoDeResultados


# --- Punto de equilibrio ----------------------------------------------------------


class MetaDelMes(BaseModel):
    mes: str
    indice: Decimal
    minimo: Decimal = Field(description="Para no perder ese mes, según su temporada")
    meta: Decimal = Field(description="Para vivir de esto ese mes")
    con_colchon: Decimal


class PuntoDeEquilibrio(BaseModel):
    para_no_perder: Decimal | None = Field(description="Un mes normal: solo los gastos")
    para_vivir: Decimal | None = Field(description="Un mes normal: gastos, retiro y reinversión")
    gastos_del_negocio: Decimal
    retiro_y_reinversion: Decimal
    margen_bruto_pct: Decimal
    ultimo_mes: str | None
    vendido_ultimo_mes: Decimal | None
    meses_sobre_no_perder: int
    meses_sobre_vivir: int
    meses_revisados: int
    proximos_12: list[MetaDelMes]


# --- Balance ----------------------------------------------------------------------


class Partida(BaseModel):
    nombre: str
    valor: Decimal
    participacion_pct: Decimal


class Balance(BaseModel):
    fecha: date
    caja_contada: bool = Field(description="Sin contar la caja, el activo queda incompleto")
    activos: list[Partida]
    total_activos: Decimal
    pasivos: list[Partida]
    total_pasivos: Decimal
    patrimonio: Decimal
    activos_por_cada_peso_de_deuda: Decimal | None
    no_disponible_pct: Decimal = Field(description="Parte del activo que no es plata hoy")


# --- Flujo de caja ----------------------------------------------------------------


class MesDeCaja(BaseModel):
    mes: str
    proyectado: bool
    cobrado_de_ventas: Decimal
    abonos_de_cartera: Decimal
    pagos_a_proveedores: Decimal
    gastos: Decimal
    otros: Decimal = Field(description="Reembolsos: + de proveedores, − a clientes")
    flujo_del_mes: Decimal
    caja_al_cerrar: Decimal | None


class FlujoDeCajaMensual(BaseModel):
    meses: list[MesDeCaja]
    cartera_esperada: Decimal = Field(
        description="De la cartera de hoy, lo que se espera cobrar en los meses proyectados"
    )
    cartera_lenta: Decimal = Field(
        description="Lo que se espera más allá, de las que tardan en pagar"
    )
