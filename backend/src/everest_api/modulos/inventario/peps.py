"""PEPS (primero en entrar, primero en salir) como cálculo puro.

No toca la base de datos: recibe los lotes y la cantidad, y responde de qué lote sale
cada unidad y a qué costo. Así la regla contable se prueba sola, con casos exactos, y
la venta solo tiene que bloquear los lotes, pedir el reparto y aplicarlo.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LoteDisponible:
    id: uuid.UUID
    cantidad_disponible: int
    costo_unitario: Decimal


@dataclass(frozen=True)
class Consumo:
    lote_id: uuid.UUID
    cantidad: int
    costo_unitario: Decimal

    @property
    def costo_total(self) -> Decimal:
        return self.costo_unitario * self.cantidad


class StockInsuficiente(Exception):
    def __init__(self, solicitado: int, disponible: int) -> None:
        super().__init__(f"Se pidieron {solicitado} unidades y hay {disponible}")
        self.solicitado = solicitado
        self.disponible = disponible


def asignar_peps(lotes: Sequence[LoteDisponible], cantidad: int) -> list[Consumo]:
    """Reparte `cantidad` entre los lotes en el orden recibido, del más antiguo al más nuevo.

    Ordenar es responsabilidad de quien llama (por fecha de entrada), porque es quien
    consulta y bloquea los lotes. Si no alcanza, no reparte nada: una venta nunca sale
    a medias.
    """
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero")

    disponible = sum(lote.cantidad_disponible for lote in lotes)
    if disponible < cantidad:
        raise StockInsuficiente(cantidad, disponible)

    consumos: list[Consumo] = []
    pendiente = cantidad
    for lote in lotes:
        if pendiente == 0:
            break
        tomar = min(lote.cantidad_disponible, pendiente)
        if tomar:
            consumos.append(Consumo(lote.id, tomar, lote.costo_unitario))
            pendiente -= tomar
    return consumos
