"""Los ocho simuladores de Inteligencia (pantalla 11, RF-118 y RF-119).

Nada de esto cambia datos: cada simulador toma los números reales de hoy, les aplica lo
que la dueña mueve en la pantalla y devuelve el resultado.
"""

import uuid
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class Veredicto(StrEnum):
    CONVIENE = "CONVIENE"
    NO_CONVIENE = "NO_CONVIENE"
    ALCANZABLE = "ALCANZABLE"
    EXIGENTE = "EXIGENTE"
    FUERA_DE_ALCANCE = "FUERA_DE_ALCANCE"


class ProveedorActual(BaseModel):
    proveedor_id: uuid.UUID | None
    nombre: str | None
    dias_entrega: int | None = Field(description="Promedio real entre la orden y la recepción")
    flete_pct: Decimal


class PuntoDePartida(BaseModel):
    """Los números de hoy con los que arranca cada barrita de la pantalla."""

    vendido_ultimo_mes: Decimal
    ultimo_mes: str
    margen_bruto_pct: Decimal
    ticket_promedio: Decimal
    caja_hoy: Decimal | None
    meta_mensual: Decimal
    dormidas: int
    proveedor: ProveedorActual
    retiro_mensual: Decimal
    suficiente: bool


# 1 -------------------------------------------------------------------------------
class ClientasNecesarias(BaseModel):
    meta: Decimal
    ventas_necesarias: int
    clientas_necesarias: int
    ventas_por_semana: Decimal
    ventas_por_dia: Decimal
    ticket_promedio: Decimal
    mejor_mes: Decimal
    veredicto: Veredicto
    explicacion: str


# 2 -------------------------------------------------------------------------------
class RecuperarDormidas(BaseModel):
    dormidas: int
    vuelven: int
    venden_al_mes: Decimal
    venden_al_anio: Decimal
    ganancia_al_anio: Decimal
    puedes_gastar_hasta: Decimal = Field(
        description="Lo máximo para recuperarlas quedándote con el 70 % de lo que dejan"
    )


# 3 -------------------------------------------------------------------------------
class OpcionProveedor(BaseModel):
    nombre: str
    costo_con_flete: Decimal
    dias_entrega: int
    stock_de_seguridad: Decimal = Field(
        description="Mercancía que hay que tener para no quedarse sin nada mientras llega el pedido"
    )
    costo_real: Decimal


class CompararProveedor(BaseModel):
    pedido_mensual_al_costo: Decimal
    actual: OpcionProveedor
    otro: OpcionProveedor
    ahorro_mensual: Decimal
    capital_extra: Decimal
    meses_para_recuperar: Decimal | None
    veredicto: Veredicto
    explicacion: str


# 4 -------------------------------------------------------------------------------
class ProductoAgotado(BaseModel):
    variante_id: uuid.UUID
    sku: str
    nombre: str
    dias_agotado: int
    unidades_perdidas: Decimal
    ventas_perdidas: Decimal


class CostoDeAgotarse(BaseModel):
    dias_agotado: int = Field(description="Suma de los días sin existencias de cada producto")
    unidades_perdidas: Decimal
    ventas_perdidas: Decimal
    ganancia_perdida: Decimal
    unidades_extra: int
    capital_extra: Decimal
    ganancia_recuperada: Decimal
    productos: list[ProductoAgotado]


# 5 -------------------------------------------------------------------------------
class Prudencia(StrEnum):
    PRUDENTE = "PRUDENTE"
    NORMAL = "NORMAL"
    FLEXIBLE = "FLEXIBLE"


class CupoSugerido(BaseModel):
    cliente_id: uuid.UUID
    nombre: str
    compra_mensual: Decimal
    paga_en_dias: int | None
    en_mora: bool
    saldo_actual: Decimal
    cupo_actual: Decimal
    cupo_sugerido: Decimal
    razon: str


# 6 -------------------------------------------------------------------------------
class MesDeRetiro(BaseModel):
    mes: str
    ganancia_operativa: Decimal
    alcanza: bool
    caja_al_cierre: Decimal | None


class CuantoPuedoSacar(BaseModel):
    retiro_mensual: Decimal
    para_vivir: Decimal | None
    meses_que_no_alcanzan: int
    caja_al_cerrar: Decimal | None
    primer_mes_sin_caja: str | None
    falta_contar_caja: bool
    meses: list[MesDeRetiro]


# 7 -------------------------------------------------------------------------------
class SubenLosCostos(BaseModel):
    aumento_pct: Decimal
    margen_actual_pct: Decimal
    margen_nuevo_pct: Decimal
    ganancia_mes_actual: Decimal
    ganancia_mes_nueva: Decimal
    pierdes_al_mes: Decimal
    subir_para_misma_ganancia_pct: Decimal
    subir_para_mismo_margen_pct: Decimal


# 8 -------------------------------------------------------------------------------
class PedirPrestado(BaseModel):
    monto: Decimal
    interes_mensual_pct: Decimal
    meses: int
    cuota: Decimal
    intereses: Decimal
    genera: Decimal = Field(description="Ganancia de vender esa mercancía")
    te_queda: Decimal
    interes_maximo_pct: Decimal | None = Field(
        description="Interés mensual con el que la ganancia apenas paga los intereses"
    )
    veredicto: Veredicto
