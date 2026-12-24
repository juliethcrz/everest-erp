import type { RepartoFlete } from "@/api/generado/modelos";

export interface ItemConCosto {
  cantidad: number;
  costo: number;
}

/**
 * Vista previa del costo real de cada producto con el flete repartido, la misma regla que
 * aplica el servidor al guardar (RF-037). Lo que queda en los lotes lo calcula el servidor;
 * esto solo deja ver el efecto antes de confirmar.
 */
export function costosConFlete(
  items: ItemConCosto[],
  transporte: number,
  reparto: RepartoFlete,
): number[] {
  const porValor = items.map((i) => i.costo * i.cantidad);
  const pesos =
    reparto === "POR_UNIDADES" || !porValor.some((p) => p > 0)
      ? items.map((i) => i.cantidad)
      : porValor;
  const base = pesos.reduce((a, b) => a + b, 0);
  return items.map((i, k) => {
    if (!base || !i.cantidad) return i.costo;
    const final = i.costo + (transporte * (pesos[k] ?? 0)) / base / i.cantidad;
    return Math.round(final * 100) / 100;
  });
}

export function porcentajeFlete(transporte: number, mercancia: number): number {
  return mercancia ? Math.round((transporte / mercancia) * 1000) / 10 : 0;
}
