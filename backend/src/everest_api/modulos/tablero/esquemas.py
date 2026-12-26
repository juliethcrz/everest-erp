import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from everest_api.modulos.clientes.esquemas import SegmentoRFM


class TipoPeriodo(StrEnum):
    HOY = "HOY"
    SEMANA = "SEMANA"
    MES = "MES"
    ANIO = "ANIO"


class PuntoSerie(BaseModel):
    etiqueta: str
    valor: Decimal


class IndicadorVentas(BaseModel):
    total: Decimal
    numero_ventas: int
    variacion_pct: Decimal | None
    serie: list[PuntoSerie]


class IndicadorCaja(BaseModel):
    entro: Decimal
    salio: Decimal
    neto: Decimal


class IndicadorMargen(BaseModel):
    margen_pct: Decimal
    objetivo_pct: Decimal
    diferencia_pts: Decimal


class IndicadorCartera(BaseModel):
    pendiente: Decimal
    cuentas_activas: int
    cuentas_vencidas: int
    en_mora: Decimal


class AvanceEquilibrio(BaseModel):
    punto_de_equilibrio: Decimal | None
    ventas: Decimal
    cubierto_pct: Decimal | None
    falta: Decimal | None
    ventas_que_faltan: int | None = Field(description="Al ticket promedio del mes")


class MetaDelMes(BaseModel):
    meta: Decimal
    vendido: Decimal
    avance_pct: Decimal
    falta: Decimal
    dias_restantes: int
    ritmo_necesario_diario: Decimal | None
    ritmo_actual_diario: Decimal
    ventas_que_faltan: int | None


class Resumen(BaseModel):
    periodo: TipoPeriodo
    desde: date
    hasta: date
    ventas: IndicadorVentas
    caja: IndicadorCaja
    # Lo que depende del costo solo llega con el permiso costos.ver
    margen: IndicadorMargen | None
    cartera: IndicadorCartera
    equilibrio: AvanceEquilibrio | None
    meta: MetaDelMes


class MesVentas(BaseModel):
    mes: str
    ventas: Decimal
    margen_pct: Decimal | None
    meta: Decimal


class ParticipacionCategoria(BaseModel):
    categoria: str
    ventas: Decimal
    participacion_pct: Decimal


class MesCaja(BaseModel):
    mes: str
    entro: Decimal
    salio: Decimal
    neto: Decimal


class VentasDepartamento(BaseModel):
    codigo: str
    nombre: str
    ventas: Decimal
    clientes: int


class VentasMunicipio(BaseModel):
    codigo: str
    nombre: str
    departamento_codigo: str
    departamento: str
    latitud: Decimal
    longitud: Decimal
    ventas: Decimal
    clientes: int
    primera_venta: datetime = Field(description="El hito de haber llegado a ese municipio")


class Territorio(BaseModel):
    departamentos_con_ventas: int
    total_departamentos: int
    municipios_con_ventas: int
    total_municipios: int
    clientes_sin_municipio: int = Field(description="No aparecen en el mapa: hay que completarlos")
    por_departamento: list[VentasDepartamento]
    por_municipio: list[VentasMunicipio]


class ProductoQueMueve(BaseModel):
    variante_id: uuid.UUID
    sku: str
    descripcion: str
    unidades: int
    ventas: Decimal
    participacion_pct: Decimal
    stock: int
    estado_stock: str


class Segmentacion(BaseModel):
    total_clientes: int
    por_segmento: dict[SegmentoRFM, int]


class Severidad(StrEnum):
    CRITICA = "CRITICA"
    ATENCION = "ATENCION"
    OPORTUNIDAD = "OPORTUNIDAD"


class Alerta(BaseModel):
    tipo: str
    severidad: Severidad
    titulo: str
    detalle: str
    accion: str = Field(description="Lo que hay que hacer: cobrar, pedir, escribir, analizar")
    enlace: str = Field(description="Ruta de la pantalla donde se resuelve")


class Actividad(BaseModel):
    tipo: str
    fecha: datetime
    descripcion: str
    valor: Decimal
    documento: str
