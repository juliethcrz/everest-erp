"""Respuestas de Estadísticas: qué viene pasando, mirado con calma una vez al mes.

Todo el dinero va en pesos con IVA incluido, como se cobra. Los márgenes se calculan sin
IVA, porque el IVA no es plata del negocio.
"""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from everest_api.modulos.clientes.esquemas import SegmentoRFM
from everest_api.modulos.estadisticas.periodo import Vista


class PeriodoMirado(BaseModel):
    vista: Vista
    etiqueta: str = Field(examples=["Diciembre de 2026 (en curso)"])
    desde: date
    hasta: date
    en_curso: bool
    compara_desde: date | None
    compara_hasta: date | None


# --- Pulso del período (bloque 1) ----------------------------------------------------


class Cifra(BaseModel):
    actual: Decimal
    anterior: Decimal | None
    variacion_pct: Decimal | None = Field(description="Nulo si no hay con qué comparar")


class Porcentaje(BaseModel):
    actual: Decimal
    anterior: Decimal | None
    diferencia_puntos: Decimal | None


class Pulso(BaseModel):
    periodo: PeriodoMirado
    ventas: Cifra
    ganancia_bruta: Cifra
    margen_bruto_pct: Porcentaje
    ticket_promedio: Cifra
    numero_ventas: Cifra
    clientes: Cifra
    clientes_registradas: int
    unidades: int
    unidades_por_venta: Decimal | None
    gastos: Decimal
    resultado: Decimal = Field(description="Ganancia bruta menos gastos del período")


# --- Evolución, comparación y cierre del año (bloques 2 y 3) ------------------------


class MesEvolucion(BaseModel):
    mes: str = Field(examples=["2026-10"])
    en_curso: bool
    ventas: Decimal
    ganancia_bruta: Decimal
    margen_bruto_pct: Decimal
    meta: Decimal
    cumplimiento_pct: Decimal
    contra_mes_anterior_pct: Decimal | None
    contra_promedio_3_pct: Decimal | None = Field(
        description="Contra el promedio de los tres meses anteriores"
    )


class CierreDelAnio(BaseModel):
    anio: int
    acumulado: Decimal
    dias_corridos: int
    a_este_ritmo: Decimal = Field(description="Si el resto del año se vende al ritmo diario actual")
    con_temporada: Decimal | None = Field(
        description="Si el resto del año pesa lo mismo que pesó el año pasado. Nulo sin un "
        "año anterior con ventas"
    )
    peso_diciembre_pct: Decimal | None = Field(description="Lo que pesó diciembre el año pasado")
    meses_sobre_meta: int


class Evolucion(BaseModel):
    meses: list[MesEvolucion]
    cierre: CierreDelAnio


# --- Estacionalidad (bloque 4) -------------------------------------------------------


class EstacionalidadCategoria(BaseModel):
    categoria: str
    indices: list[int] = Field(
        description="12 valores, de enero a diciembre; 100 es el mejor mes de la categoría"
    )
    mes_pico: int = Field(ge=1, le=12)
    pedir_en: int = Field(ge=1, le=12, description="Dos meses antes del pico")


class Estacionalidad(BaseModel):
    meses_de_historia: int
    confiable: bool = Field(description="Con menos de 12 meses de historia es solo una pista")
    categorias: list[EstacionalidadCategoria]


# --- Productos y categorías (bloques 5 y 8) -----------------------------------------


class OrdenProductos(StrEnum):
    GANANCIA = "GANANCIA"
    VENTAS = "VENTAS"
    UNIDADES = "UNIDADES"
    MARGEN = "MARGEN"


class ProductoEstadistica(BaseModel):
    producto_id: uuid.UUID
    codigo: str
    nombre: str
    categoria: str
    unidades: int
    ventas: Decimal
    ganancia: Decimal
    margen_pct: Decimal
    participacion_ventas_pct: Decimal
    participacion_ganancia_pct: Decimal


class CategoriaEstadistica(BaseModel):
    categoria: str
    unidades: int
    ventas: Decimal
    ganancia: Decimal
    margen_pct: Decimal
    participacion_ventas_pct: Decimal


class DescuentoCategoria(BaseModel):
    categoria: str
    descuentos: Decimal


class MargenRealContraCatalogo(BaseModel):
    margen_catalogo_pct: Decimal = Field(description="El que habría quedado sin descuentos")
    margen_real_pct: Decimal
    diferencia_puntos: Decimal
    descuentos: Decimal
    por_categoria: list[DescuentoCategoria]


class Productos(BaseModel):
    periodo: PeriodoMirado
    productos: list[ProductoEstadistica]
    categorias: list[CategoriaEstadistica]
    margen: MargenRealContraCatalogo


# --- Rotación y plata quieta (bloque 6) ---------------------------------------------


class EstadoRotacion(StrEnum):
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"
    SIN_ROTACION = "SIN_ROTACION"


class TramoAntiguedad(StrEnum):
    MENOS_DE_30 = "MENOS_DE_30"
    DE_30_A_90 = "DE_30_A_90"
    MAS_DE_90 = "MAS_DE_90"


class ValorPorAntiguedad(BaseModel):
    tramo: TramoAntiguedad
    valor: Decimal
    participacion_pct: Decimal


class RotacionProducto(BaseModel):
    producto_id: uuid.UUID
    nombre: str
    categoria: str
    stock: int
    valor: Decimal = Field(description="Al costo real de los lotes")
    vendidas_90_dias: int
    rotacion_anual: Decimal | None = Field(description="Veces al año que se vende lo que hay")
    dias_de_inventario: int | None = Field(description="Nulo si no se vendió en 90 días")
    inventario_inmovilizado: Decimal = Field(description="Valor de los lotes con más de 90 días")
    estado: EstadoRotacion


class Inventario(BaseModel):
    valor_total: Decimal
    por_antiguedad: list[ValorPorAntiguedad]
    productos_que_no_rotan: int
    valor_que_no_rota: Decimal
    productos: list[RotacionProducto]


# --- Cómo compran (bloque 7) --------------------------------------------------------


class Acompanante(BaseModel):
    producto: str
    veces: int
    porcentaje: Decimal


class Canasta(BaseModel):
    producto: str
    ventas: int = Field(description="Ventas que lo incluyen")
    va_solo_pct: Decimal
    acompanantes: list[Acompanante]


class ProductoDeEntrada(BaseModel):
    producto: str
    clientes: int
    volvieron: int
    volvieron_pct: Decimal


class ComoCompran(BaseModel):
    periodo: PeriodoMirado
    ventas_analizadas: int
    canastas: list[Canasta]
    entrada: list[ProductoDeEntrada]


# --- Clientes (bloques 9, 10 y 11) --------------------------------------------------


class Movimiento(BaseModel):
    nuevos: int
    ventas_nuevos: Decimal
    recurrentes: int
    ventas_recurrentes: Decimal
    perdidos: int = Field(description="Cumplieron 90 días sin volver dentro del período")
    valor_historico_perdidos: Decimal
    balance: int = Field(description="Nuevas menos perdidos")


class GrupoRFM(BaseModel):
    segmento: SegmentoRFM
    clientes: int
    valor: Decimal = Field(description="Lo que han comprado en toda la historia")
    ganancia: Decimal
    vuelven_cada_dias: int | None
    accion: str


class Cohorte(BaseModel):
    mes: str
    nuevos: int
    retencion_pct: list[Decimal | None] = Field(
        description="Índice 0 es el mes de llegada (100 %); nulo si ese mes no ha pasado"
    )


class ValorDeVida(BaseModel):
    clientes_con_compras: int
    valor_promedio: Decimal
    ganancia_promedio: Decimal
    compras_promedio: Decimal
    dias_entre_compras: int | None
    dias_limite_regreso: int | None = Field(
        description="El 80 % de las que vuelven lo hacen antes de estos días: pasado ese "
        "plazo, conviene escribirle"
    )


class Concentracion(BaseModel):
    top_5_pct: Decimal
    top_20_pct: Decimal
    municipio_principal: str | None
    municipio_principal_pct: Decimal | None


class Clientes(BaseModel):
    periodo: PeriodoMirado
    movimiento: Movimiento
    grupos: list[GrupoRFM]
    cohortes: list[Cohorte]
    retencion_6_meses_pct: Decimal | None
    valor_de_vida: ValorDeVida
    concentracion: Concentracion


class OrdenClientes(StrEnum):
    GANANCIA = "GANANCIA"
    COMPRAS = "COMPRAS"
    MARGEN = "MARGEN"
    DIAS_DE_PAGO = "DIAS_DE_PAGO"


class ClienteDetalle(BaseModel):
    cliente_id: uuid.UUID
    nombre: str
    municipio: str | None
    ha_comprado: Decimal
    ganancia: Decimal
    margen_pct: Decimal
    compras: int
    paga_en_dias: int | None = Field(description="Promedio ponderado por valor; nulo sin crédito")
    vuelve_cada_dias: int | None
    segmento: SegmentoRFM


# --- Territorio (bloque 12) ---------------------------------------------------------


class MunicipioEstadistica(BaseModel):
    codigo: str
    nombre: str
    departamento_codigo: str
    departamento: str
    latitud: Decimal
    longitud: Decimal
    clientes: int
    numero_ventas: int
    ventas: Decimal
    participacion_pct: Decimal
    ticket_promedio: Decimal


class DepartamentoEstadistica(BaseModel):
    codigo: str
    nombre: str
    clientes: int
    numero_ventas: int
    ventas: Decimal
    participacion_pct: Decimal
    ticket_promedio: Decimal
    municipios_con_ventas: int
    total_municipios: int


class MunicipioSinTocar(BaseModel):
    codigo: str
    nombre: str
    departamento: str
    latitud: Decimal
    longitud: Decimal
    cerca_de: str
    distancia_km: Decimal


class TerritorioEstadistica(BaseModel):
    periodo: PeriodoMirado
    ventas: Decimal
    departamentos_con_ventas: int
    total_departamentos: int
    municipios_con_ventas: int
    total_municipios: int
    clientes_sin_municipio: int
    departamentos: list[DepartamentoEstadistica]
    municipios: list[MunicipioEstadistica]
    vecinos_sin_tocar: list[MunicipioSinTocar]


# --- Plata y riesgo (bloque 13) -----------------------------------------------------


class MedioDePago(BaseModel):
    medio: str
    valor: Decimal
    participacion_pct: Decimal


class VelocidadDePago(BaseModel):
    menos_de_15_dias: int
    de_15_a_45_dias: int
    mas_de_45_dias: int


class CarteraDelMes(BaseModel):
    mes: str
    cartera_al_cierre: Decimal
    ventas: Decimal
    cartera_sobre_ventas_pct: Decimal


class RecaudoYRiesgo(BaseModel):
    periodo: PeriodoMirado
    vendido: Decimal
    vendido_a_credito: Decimal
    credito_pct: Decimal
    por_medio: list[MedioDePago]
    dias_promedio_cobro: int | None = Field(description="De los abonos de los últimos 12 meses")
    clientes_por_velocidad: VelocidadDePago
    cartera_sobre_ventas: list[CarteraDelMes]
