import { useMemo } from "react";

import { porcentaje } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";

/**
 * Los supuestos, pero solo cuando dejan de moverse: así arrastrar la barra no pide un
 * cálculo al API por cada píxel. Se compara por contenido, no por referencia.
 */
export function useSupuestos<T extends object>(supuestos: T): T {
  const clave = useDemorado(JSON.stringify(supuestos), 250);
  return useMemo(() => JSON.parse(clave) as T, [clave]);
}

export const pct = (v: number) => porcentaje(v, 1);
export const dias = (v: number) => `${String(v)} ${v === 1 ? "día" : "días"}`;
export const veces = (v: number) => `${String(v)} ${v === 1 ? "vez" : "veces"}`;
