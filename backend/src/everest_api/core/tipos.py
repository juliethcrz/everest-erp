from enum import StrEnum

from sqlalchemy import Enum


def columna_enum(enumeracion: type[StrEnum], nombre: str) -> Enum:
    """Guarda el enum como texto con un CHECK: es más fácil de migrar que un tipo nativo."""
    return Enum(
        enumeracion,
        name=nombre,
        native_enum=False,
        create_constraint=True,
        length=30,
        values_callable=lambda e: [m.value for m in e],
    )


class MedioPago(StrEnum):
    """Por dónde entra o sale la plata: lo usan ventas, cartera y pagos a proveedores."""

    EFECTIVO = "EFECTIVO"
    NEQUI = "NEQUI"
    DAVIPLATA = "DAVIPLATA"
    TRANSFERENCIA = "TRANSFERENCIA"
    TARJETA = "TARJETA"
