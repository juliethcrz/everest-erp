from enum import StrEnum

from pydantic import BaseModel, Field


class TipoImportacion(StrEnum):
    PRODUCTOS = "productos"
    CLIENTES = "clientes"
    VENTAS = "ventas"


class ErrorDeFila(BaseModel):
    fila: int = Field(description="Número de fila como se ve en Excel")
    columna: str | None
    mensaje: str


class VistaPrevia(BaseModel):
    """Qué pasaría si se confirma (RF-064). Nada de esto se ha guardado."""

    tipo: TipoImportacion
    hoja: str
    fila_encabezado: int
    columnas_reconocidas: dict[str, str] = Field(
        description="Campo del sistema → columna del archivo"
    )
    columnas_ignoradas: list[str]
    filas_leidas: int
    filas_validas: int
    filas_con_error: int
    registros: int = Field(description="Lo que se crearía: productos, clientes o ventas")
    resumen: dict[str, str]
    errores: list[ErrorDeFila] = Field(description="Los primeros 200")
    errores_totales: int
    muestra: list[dict[str, str]] = Field(description="Las primeras filas ya interpretadas")


class ResultadoImportacion(BaseModel):
    tipo: TipoImportacion
    creados: int
    filas_omitidas: int
    resumen: dict[str, str]
