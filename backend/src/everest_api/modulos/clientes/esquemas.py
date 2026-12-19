import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.terceros.esquemas import Celular, CodigoMunicipio, DocumentoCoherente
from everest_api.modulos.terceros.modelos import TipoDocumento
from everest_api.modulos.territorio.esquemas import Ubicacion
from everest_api.modulos.ventas.modelos import EstadoVenta, FormaPago


class SegmentoRFM(StrEnum):
    CAMPEONES = "CAMPEONES"
    LEALES = "LEALES"
    POTENCIALES = "POTENCIALES"
    EN_RIESGO = "EN_RIESGO"
    PERDIDOS = "PERDIDOS"
    SIN_COMPRAS = "SIN_COMPRAS"


class _DatosCliente(BaseModel):
    correo: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=200)
    canal_origen: str | None = Field(
        default=None, max_length=40, examples=["Instagram", "WhatsApp", "Referido", "Local"]
    )
    cupo_credito: Precio | None = None


class ClienteCrear(_DatosCliente, DocumentoCoherente):
    """Obligatorios sin excepción: nombre, celular con WhatsApp y municipio (RF-016)."""

    nombre: str = Field(min_length=2, max_length=150)
    celular: Celular
    municipio_codigo: CodigoMunicipio
    tipo_documento: TipoDocumento = TipoDocumento.CC
    dias_credito: int = Field(default=30, ge=0, le=180)
    autoriza_tratamiento_datos: bool = False


class ClienteActualizar(_DatosCliente):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    celular: Celular | None = None
    municipio_codigo: CodigoMunicipio | None = None
    dias_credito: int | None = Field(default=None, ge=0, le=180)
    autoriza_tratamiento_datos: bool | None = None


class ClienteSalida(BaseModel):
    id: uuid.UUID
    nombre: str
    tipo_documento: TipoDocumento
    numero_documento: str | None
    celular: str | None
    correo: str | None
    direccion: str | None
    ubicacion: Ubicacion | None
    canal_origen: str | None
    cupo_credito: Decimal | None
    dias_credito: int
    autoriza_tratamiento_datos: bool
    fecha_autorizacion: datetime | None
    activo: bool
    creado_en: datetime


class ClienteListado(BaseModel):
    """Fila del directorio: datos básicos y sus métricas principales."""

    id: uuid.UUID
    nombre: str
    celular: str | None
    ubicacion: Ubicacion | None
    total_comprado: Decimal
    numero_compras: int
    ultima_compra: datetime | None
    segmento: SegmentoRFM
    puntaje_fidelidad: int | None


class ResumenCompras(BaseModel):
    total_comprado: Decimal
    numero_compras: int
    ticket_promedio: Decimal | None
    primera_compra: datetime | None
    ultima_compra: datetime | None
    dias_desde_ultima: int | None
    cada_cuantos_dias: int | None = Field(description="Promedio de días entre compras")
    # Solo con el permiso costos.ver
    ganancia: Decimal | None
    margen_pct: Decimal | None


class EstadoCartera(BaseModel):
    deuda: Decimal
    saldo_a_favor: Decimal
    cupo_credito: Decimal | None
    cupo_disponible: Decimal | None
    cuentas_vencidas: int
    mayor_mora_dias: int
    puntualidad_pct: int | None = Field(description="Créditos pagados o al día a tiempo")


class MesFacturado(BaseModel):
    mes: str = Field(examples=["2026-12"])
    total: Decimal
    ganancia: Decimal | None


class ProductoFavorito(BaseModel):
    sku: str
    descripcion: str
    unidades: int
    total: Decimal


class FichaCliente(BaseModel):
    cliente: ClienteSalida
    segmento: SegmentoRFM
    puntaje_fidelidad: int | None
    compras: ResumenCompras
    cartera: EstadoCartera
    facturacion_mensual: list[MesFacturado]
    productos_favoritos: list[ProductoFavorito]


class CompraDelCliente(BaseModel):
    venta_id: uuid.UUID
    numero: str
    fecha: datetime
    forma_pago: FormaPago
    estado: EstadoVenta
    total: Decimal
    saldo_pendiente: Decimal
    vence: date | None


class ClienteDestacado(BaseModel):
    id: uuid.UUID
    nombre: str
    total_comprado: Decimal


class IndicadoresClientes(BaseModel):
    total_activos: int
    nuevos_del_mes: int
    valor_promedio: Decimal = Field(description="Lo que ha comprado en promedio cada cliente")
    en_riesgo: int = Field(description="Clientes con más de 60 días sin comprar")
    retencion_pct: int = Field(description="Clientes que han vuelto a comprar")
    top_10: list[ClienteDestacado]
    por_segmento: dict[SegmentoRFM, int]
