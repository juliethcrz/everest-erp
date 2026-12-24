import type { SegmentoRFM } from "@/api/generado/modelos";

import { SEGMENTOS } from "../tablero/calculos";

export { SEGMENTOS };

/** Colores de cada segmento: los mismos tonos de la dona del tablero. */
export const CHIP_SEGMENTO: Record<SegmentoRFM, string> = {
  CAMPEONES: "bg-[#e4e9f4] text-[#13254a] dark:bg-white/10 dark:text-white",
  LEALES: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
  POTENCIALES: "bg-[#e8effd] text-[#2563d9] dark:bg-primary/15 dark:text-[#8db6fa]",
  EN_RIESGO: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
  PERDIDOS: "bg-[#fdecec] text-[#c23030] dark:bg-destructive/15 dark:text-destructive",
  SIN_COMPRAS: "bg-muted text-muted-foreground",
};

export function nombreDelSegmento(s: SegmentoRFM): string {
  return SEGMENTOS.find((x) => x.clave === s)?.nombre ?? s;
}

/** «hace 3 días», «hace 2 meses»: cuándo compró por última vez. */
export function ultimaVez(fecha: string | null, hoy: Date = new Date()): string {
  if (!fecha) return "Nunca ha comprado";
  const dias = Math.max(0, Math.floor((hoy.getTime() - new Date(fecha).getTime()) / 86_400_000));
  if (dias === 0) return "Compró hoy";
  if (dias === 1) return "Compró ayer";
  if (dias < 30) return `Hace ${String(dias)} días`;
  const meses = Math.floor(dias / 30);
  if (meses < 12) return `Hace ${meses === 1 ? "1 mes" : `${String(meses)} meses`}`;
  return "Hace más de un año";
}
