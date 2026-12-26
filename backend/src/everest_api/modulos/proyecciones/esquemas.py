import math
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr


class Supuestos(BaseModel):
    """Decisiones de la administración: no se estiman con los datos, se deciden."""

    model_config = ConfigDict(from_attributes=True)

    retiro_mensual: Decimal
    reinversion_mensual: Decimal
    gastos_fijos_adicionales: Decimal
    caja_contada: Decimal | None
    caja_contada_el: date | None


class SupuestosActualizar(BaseModel):
    retiro_mensual: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    reinversion_mensual: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    gastos_fijos_adicionales: Decimal | None = Field(
        default=None, ge=0, max_digits=14, decimal_places=2
    )
    caja_contada: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


# --- Impulsores -------------------------------------------------------------------


class ClaveImpulsor(StrEnum):
    CLIENTES = "CLIENTES"
    FRECUENCIA = "FRECUENCIA"
    TICKET = "TICKET"
    MARGEN = "MARGEN"
    TENDENCIA = "TENDENCIA"


class FuenteIndices(StrEnum):
    PROPIOS = "PROPIOS"
    TEXTIL_PRECARGADO = "TEXTIL_PRECARGADO"


class AjusteVigente(BaseModel):
    valor: Decimal
    justificacion: str
    usuario: str
    fecha: datetime


class Impulsor(BaseModel):
    """Un factor de la venta proyectada, con la evidencia que lo respalda."""

    clave: ClaveImpulsor
    calculado: Decimal = Field(description="Mediana de los últimos 6 meses usados")
    vigente: Decimal = Field(description="El calculado o el ajuste de la administración")
    minimo: Decimal | None
    mediana: Decimal | None
    maximo: Decimal | None
    serie: list[Decimal] = Field(description="Un valor por mes usado, del más antiguo al último")
    ajuste: AjusteVigente | None
    fuera_de_rango: bool = Field(description="El ajuste está por fuera de lo observado")


class AjusteImpulsorCrear(BaseModel):
    valor: Decimal = Field(max_digits=14, decimal_places=4)
    justificacion: str = Field(min_length=10, max_length=300)


class AjusteImpulsorHistorial(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    impulsor: ClaveImpulsor
    valor: Decimal
    justificacion: str
    creado_por: str
    creado_en: datetime
    retirado_por: str | None
    retirado_en: datetime | None


class MesDelModelo(BaseModel):
    mes: str
    ventas: Decimal
    numero_ventas: int
    clientes: int
    margen_bruto_pct: Decimal
    indice: Decimal
    usado: bool
    motivo: str | None = Field(description="Por qué no se usa, si no se usa")


@dataclass(frozen=True)
class Regresion:
    """Recta de mínimos cuadrados sobre el logaritmo de la venta sin temporada.

    x es el número de mes contado desde `origen` (año × 12 + mes − 1).
    """

    n: int
    pendiente: float
    error_estandar: float
    x_media: float
    sxx: float
    origen: int
    t: float

    def x(self, mes: date) -> int:
        return mes.year * 12 + mes.month - 1 - self.origen

    def banda(self, mes: date) -> tuple[float, float]:
        """Factores del percentil 10 y 90 para un mes (intervalo de predicción)."""
        se = self.error_estandar * math.sqrt(
            1 + 1 / self.n + (self.x(mes) - self.x_media) ** 2 / self.sxx
        )
        return math.exp(-self.t * se), math.exp(self.t * se)

    def intervalo_de_pendiente(self) -> tuple[float, float]:
        """La tendencia mensual con 80 % de confianza, como factores (1,02 = +2 %)."""
        se = self.error_estandar / math.sqrt(self.sxx)
        return math.exp(self.pendiente - self.t * se), math.exp(self.pendiente + self.t * se)


class Base(BaseModel):
    """De dónde salen los números: la historia del ERP y los impulsores vigentes."""

    base_mensual: Decimal = Field(
        description="Clientes × frecuencia × ticket, un mes sin temporada"
    )
    meses_usados: int
    margen_bruto_pct: Decimal
    proporcion_sin_iva: Decimal
    descuentos_pct: Decimal = Field(description="Puntos de margen que se van en descuentos")
    ticket_promedio: Decimal
    ventas_por_mes: Decimal
    clientes_por_mes: Decimal
    dias_con_ventas_por_mes: Decimal
    tendencia_mensual_pct: Decimal
    error_estandar_pct: Decimal | None = Field(
        description="Desviación típica de la venta alrededor de su tendencia"
    )
    gastos_fijos: Decimal
    gastos_fijos_adicionales: Decimal
    punto_de_equilibrio: Decimal | None = Field(description="Ventas que cubren los gastos")
    ventas_objetivo: Decimal | None = Field(
        description="Ventas que cubren gastos, retiro y reinversión"
    )
    caja_hoy: Decimal | None = Field(description="Nula hasta que se cuente la caja una vez")
    indices: list[Decimal] = Field(description="12 índices, de enero a diciembre")
    fuente_indices: FuenteIndices
    impulsores: list[Impulsor]
    meses: list[MesDelModelo]
    suficiente: bool = Field(description="Con menos de 3 meses usables la proyección no es fiable")

    _regresion: Regresion | None = PrivateAttr(default=None)
    # Último mes usado y cuántos meses atrás queda el centro de la mediana reciente: la
    # tendencia se aplica desde ese centro, no desde el último mes
    _ultimo_usado: date | None = PrivateAttr(default=None)
    _desfase: float = PrivateAttr(default=0.0)


# --- Proyección -------------------------------------------------------------------


class Escenario(StrEnum):
    CONSERVADOR = "CONSERVADOR"
    BASE = "BASE"
    OPTIMISTA = "OPTIMISTA"


class MesProyectado(BaseModel):
    mes: str
    indice: Decimal
    ventas: Decimal = Field(description="Escenario base")
    ventas_conservador: Decimal = Field(description="Percentil 10")
    ventas_optimista: Decimal = Field(description="Percentil 90")
    costo: Decimal
    utilidad_bruta: Decimal
    gastos: Decimal
    utilidad_operacional: Decimal
    cobertura_objetivo_pct: Decimal | None
    caja_al_cierre: Decimal | None


class ResumenEscenario(BaseModel):
    escenario: Escenario
    ventas: Decimal
    utilidad_operacional: Decimal
    margen_operacional_pct: Decimal


class Proyeccion(BaseModel):
    meses: list[MesProyectado]
    escenarios: list[ResumenEscenario]
    tendencia_mensual_pct: Decimal
    mes_pico: str
    ventas_pico: Decimal
    pico_sobre_normal_pct: Decimal = Field(description="Cuánto más que un mes normal vende el pico")
    meses_que_cubren_objetivo: int
    suficiente: bool


# --- Precisión --------------------------------------------------------------------


class MesEvaluado(BaseModel):
    mes: str
    proyectado: Decimal
    conservador: Decimal
    optimista: Decimal
    real: Decimal | None
    error_pct: Decimal | None
    dentro_del_rango: bool | None
    con_ajustes: bool


class Precision(BaseModel):
    """Qué tan cerca estuvo el modelo de lo que pasó."""

    prueba_historica: list[MesEvaluado] = Field(
        description="Cada mes proyectado solo con los meses anteriores a él"
    )
    precision_historica_pct: Decimal | None
    cobertura_historica_pct: Decimal | None = Field(
        description="Meses que cayeron dentro del rango conservador-optimista"
    )
    registradas: list[MesEvaluado] = Field(description="Lo proyectado al inicio de cada mes")
    precision_registrada_pct: Decimal | None


# --- Estado de resultados ---------------------------------------------------------


class SeccionGasto(StrEnum):
    ADMINISTRACION = "ADMINISTRACION"
    VENTAS = "VENTAS"
    FINANCIEROS = "FINANCIEROS"
    OTROS = "OTROS"


class GastoPorCategoria(BaseModel):
    categoria: str
    seccion: SeccionGasto
    valor: Decimal


class EstadoDeResultados(BaseModel):
    """Estado de resultados por función, sin IVA."""

    mes: str
    en_curso: bool
    numero_ventas: int
    clientes: int
    ingresos_brutos: Decimal = Field(description="A precio de lista")
    ventas_de_contado: Decimal
    ventas_a_credito: Decimal
    devoluciones: Decimal
    descuentos: Decimal
    ingresos_netos: Decimal
    costo_de_ventas: Decimal
    utilidad_bruta: Decimal
    margen_bruto_pct: Decimal
    gastos_de_administracion: Decimal
    gastos_de_ventas: Decimal
    utilidad_operacional: Decimal
    margen_operacional_pct: Decimal
    gastos_financieros: Decimal
    otros_gastos: Decimal
    utilidad_antes_de_impuestos: Decimal
    margen_neto_pct: Decimal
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
    punto_de_equilibrio: Decimal = Field(description="Ventas que cubren los gastos ese mes")
    ventas_objetivo: Decimal = Field(description="Cubren gastos, retiro y reinversión")
    con_margen_de_seguridad: Decimal


class PuntoDeEquilibrio(BaseModel):
    punto_de_equilibrio: Decimal | None = Field(description="Un mes normal: solo los gastos")
    ventas_objetivo: Decimal | None = Field(
        description="Un mes normal: gastos, retiro y reinversión"
    )
    margen_de_seguridad_pct: Decimal | None = Field(
        description="Cuánto puede caer la venta base antes de llegar al punto de equilibrio"
    )
    gastos_del_negocio: Decimal
    retiro_y_reinversion: Decimal
    margen_bruto_pct: Decimal
    ultimo_mes: str | None
    ventas_ultimo_mes: Decimal | None
    meses_sobre_equilibrio: int
    meses_sobre_objetivo: int
    meses_revisados: int
    proximos_12: list[MetaDelMes]


# --- Estado de situación financiera -----------------------------------------------


class Subpartida(BaseModel):
    nombre: str
    valor: Decimal


class Partida(BaseModel):
    nombre: str
    valor: Decimal
    participacion_pct: Decimal = Field(description="Sobre el total de activos")
    detalle: list[Subpartida] = []


class Balance(BaseModel):
    """Estado de situación financiera a la fecha."""

    fecha: date
    caja_contada: bool = Field(description="Sin contar la caja, el efectivo queda en cero")
    activo_corriente: list[Partida]
    total_activo_corriente: Decimal
    activo_no_corriente: list[Partida]
    total_activo_no_corriente: Decimal
    total_activos: Decimal
    pasivo_corriente: list[Partida]
    total_pasivo_corriente: Decimal
    total_pasivos: Decimal
    patrimonio: list[Partida]
    total_patrimonio: Decimal
    capital_de_trabajo: Decimal
    razon_corriente: Decimal | None
    endeudamiento_pct: Decimal


# --- Estado de flujos de efectivo -------------------------------------------------


class MesDeCaja(BaseModel):
    """Método directo: operación, inversión y financiación."""

    mes: str
    proyectado: bool
    cobros_de_contado: Decimal
    cobros_de_cartera: Decimal
    pagos_a_proveedores: Decimal
    pagos_de_gastos: Decimal
    reembolsos_netos: Decimal = Field(description="+ de proveedores, − a clientes")
    flujo_de_operacion: Decimal
    flujo_de_inversion: Decimal = Field(description="Reinversión en el negocio")
    flujo_de_financiacion: Decimal = Field(description="Retiros del propietario")
    flujo_neto: Decimal
    efectivo_al_inicio: Decimal | None
    efectivo_al_cierre: Decimal | None


class FlujoDeCajaMensual(BaseModel):
    meses: list[MesDeCaja]
    cartera_esperada: Decimal = Field(
        description="De la cartera de hoy, lo que se espera cobrar en los meses proyectados"
    )
    cartera_lenta: Decimal = Field(
        description="Lo que se espera más allá, de los clientes que tardan en pagar"
    )
