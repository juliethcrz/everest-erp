import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.terceros.modelos import TipoDocumento
from everest_api.modulos.ventas.modelos import EstadoVenta, FormaPago


class SegmentoRFM(StrEnum):
    CAMPEONES = "CAMPEONES"
    LEALES = "LEALES"
    POTENCIALES = "POTENCIALES"
    EN_RIESGO = "EN_RIESGO"
    PERDIDOS = "PERDIDOS"
    SIN_COMPRAS = "SIN_COMPRAS"


class _DatosCliente(BaseModel):
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=200)
    ciudad: str | None = Field(default=None, max_length=80)
    canal_origen: str | None = Field(default=None, max_length=40)
    notas: str | None = Field(default=None, max_length=1000)
    cupo_credito: Precio | None = None


class ClienteCrear(_DatosCliente):
    nombre: str = Field(min_length=2, max_length=150)
    tipo_documento: TipoDocumento = TipoDocumento.CC
    numero_documento: str | None = Field(default=None, pattern=r"^[0-9A-Za-z-]{3,20}$")
    dias_credito: int = Field(default=30, ge=0, le=180)
    autoriza_tratamiento_datos: bool = False

    @model_validator(mode="after")
    def _documento_coherente(self) -> Self:
        sin_numero = self.numero_documento is None
        if sin_numero != (self.tipo_documento == TipoDocumento.SIN_IDENTIFICAR):
            raise ValueError("El número de documento va solo si el tipo no es SIN_IDENTIFICAR")
        return self


class ClienteActualizar(_DatosCliente):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    dias_credito: int | None = Field(default=None, ge=0, le=180)
    autoriza_tratamiento_datos: bool | None = None


class ClienteSalida(EsquemaSalida):
    id: uuid.UUID
    nombre: str
    tipo_documento: TipoDocumento
    numero_documento: str | None
    telefono: str | None
    correo: str | None
    direccion: str | None
    ciudad: str | None
    canal_origen: str | None
    notas: str | None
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
    ciudad: str | None
    telefono: str | None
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
