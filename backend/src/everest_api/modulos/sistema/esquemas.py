from pydantic import BaseModel, Field

from everest_api.modulos.adjuntos.esquemas import AdjuntoSalida
from everest_api.modulos.sistema.modelos import CodigoModulo


class ModuloSalida(BaseModel):
    codigo: CodigoModulo
    nombre: str
    descripcion: str
    activo: bool


class ModuloCambio(BaseModel):
    activo: bool


class Reinicio(BaseModel):
    confirmacion: str = Field(max_length=20)
    contrasena: str = Field(min_length=1, max_length=200)
    conservar_maestros: bool = Field(
        description="Conservar catálogo de productos, clientes y proveedores"
    )


class ReinicioSalida(BaseModel):
    respaldo: AdjuntoSalida
    borrados: dict[str, int]
