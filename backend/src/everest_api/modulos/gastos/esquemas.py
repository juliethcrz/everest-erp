import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.gastos.modelos import EstadoGasto, GrupoGasto
from everest_api.modulos.ventas.modelos import MedioPago


class CategoriaGastoSalida(EsquemaSalida):
    id: uuid.UUID
    nombre: str
    grupo: GrupoGasto


class CategoriaGastoCrear(BaseModel):
    nombre: str = Field(min_length=3, max_length=60)
    grupo: GrupoGasto


class GastoCrear(BaseModel):
    fecha: date
    categoria_id: uuid.UUID
    sede_id: uuid.UUID
    descripcion: str = Field(min_length=3, max_length=200)
    beneficiario: str | None = Field(default=None, max_length=120, description="A quién se le pagó")
    medio_pago: MedioPago
    valor: Precio = Field(gt=0)
    gasto_fijo_id: uuid.UUID | None = None


class GastoSalida(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: date
    categoria_id: uuid.UUID
    categoria: str
    descripcion: str
    beneficiario: str | None
    medio_pago: MedioPago
    valor: Decimal
    es_fijo: bool
    estado: EstadoGasto
    motivo_anulacion: str | None
    registrado_por: uuid.UUID | None
    creado_en: datetime


class GastoFijoCrear(BaseModel):
    descripcion: str = Field(min_length=3, max_length=150)
    categoria_id: uuid.UUID
    beneficiario: str | None = Field(default=None, max_length=120)
    valor: Precio = Field(gt=0)
    dia_del_mes: int = Field(ge=1, le=28)
    medio_pago: MedioPago


class GastoFijoActualizar(BaseModel):
    valor: Precio | None = Field(default=None, gt=0)
    dia_del_mes: int | None = Field(default=None, ge=1, le=28)
    beneficiario: str | None = Field(default=None, max_length=120)
    medio_pago: MedioPago | None = None
    activo: bool | None = None


class GastoFijoSalida(BaseModel):
    id: uuid.UUID
    descripcion: str
    categoria: str
    beneficiario: str | None
    valor: Decimal
    dia_del_mes: int
    medio_pago: MedioPago
    activo: bool
    registrado_en_el_mes: bool
    pendiente: bool = Field(description="Ya pasó su día del mes y no se ha registrado")


class LineaPresupuesto(BaseModel):
    categoria_id: uuid.UUID
    valor: Precio


class PresupuestoMes(BaseModel):
    lineas: list[LineaPresupuesto] = Field(max_length=50)


class CategoriaDelMes(BaseModel):
    categoria_id: uuid.UUID
    categoria: str
    real: Decimal
    participacion_pct: Decimal
    presupuesto: Decimal | None
    diferencia: Decimal | None
    diferencia_pct: Decimal | None


class Cascada(BaseModel):
    """De la venta al bolsillo: ventas − costo PEPS = bruta − gastos = te quedó."""

    ventas: Decimal
    numero_ventas: int
    clientes: int
    costo_mercancia: Decimal
    iva: Decimal
    ganancia_bruta: Decimal
    margen_bruto_pct: Decimal
    gastos: Decimal
    utilidad: Decimal
    margen_neto_pct: Decimal
    credito_pendiente: Decimal = Field(description="Está en la utilidad pero todavía no en la caja")


class ResumenGastos(BaseModel):
    mes: str
    total: Decimal
    movimientos: int
    variacion_pct: Decimal | None = Field(description="Contra el mes anterior")
    fijos: Decimal
    fijos_pct: Decimal
    gasto_sobre_ventas_pct: Decimal
    punto_de_equilibrio: Decimal | None
    fijos_pendientes: list[str]
    presupuesto_total: Decimal | None
    cascada: Cascada
    por_categoria: list[CategoriaDelMes]


class MesHistorico(BaseModel):
    mes: str
    presupuesto: Decimal | None
    gastado: Decimal
    ventas: Decimal
    gasto_sobre_ventas_pct: Decimal
    utilidad: Decimal
