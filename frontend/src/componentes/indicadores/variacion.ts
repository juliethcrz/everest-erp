import { aNumero, porcentaje } from "@/lib/formato";

import type { PropsIndicador } from "./Indicador";

/** «↑ 12%» en verde o «↓ 8%» en rojo; sin dato de comparación no hay chip. */
export function variacion(valor: string | null): PropsIndicador["chip"] {
  if (valor === null) return undefined;
  const n = aNumero(valor);
  return {
    texto: `${n >= 0 ? "↑" : "↓"} ${porcentaje(Math.abs(n), 0)}`,
    tipo: n >= 0 ? "bueno" : "malo",
  };
}
