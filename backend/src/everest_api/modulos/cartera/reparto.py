"""Reparto de un pago entre las deudas del cliente, como cálculo puro."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Deuda:
    cuenta_id: uuid.UUID
    saldo: Decimal


@dataclass(frozen=True)
class Aplicacion:
    cuenta_id: uuid.UUID
    valor: Decimal


class PagoExcedeDeuda(Exception):
    def __init__(self, valor: Decimal, deuda: Decimal) -> None:
        super().__init__(f"El pago de {valor} supera la deuda de {deuda}")
        self.valor = valor
        self.deuda = deuda


def repartir_pago(deudas: Sequence[Deuda], valor: Decimal) -> list[Aplicacion]:
    """Aplica `valor` a las deudas en el orden recibido: de la más antigua a la más nueva.

    El pago nunca supera lo que el cliente debe en total; si lo supera, no se aplica nada.
    """
    if valor <= 0:
        raise ValueError("El pago debe ser mayor que cero")
    total = sum((d.saldo for d in deudas), Decimal(0))
    if valor > total:
        raise PagoExcedeDeuda(valor, total)

    aplicaciones = []
    pendiente = valor
    for deuda in deudas:
        if pendiente == 0:
            break
        parte = min(deuda.saldo, pendiente)
        if parte > 0:
            aplicaciones.append(Aplicacion(deuda.cuenta_id, parte))
            pendiente -= parte
    return aplicaciones
