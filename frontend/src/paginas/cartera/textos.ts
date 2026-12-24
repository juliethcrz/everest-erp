import type { EstadoDeudor, TramoDeMora } from "@/api/generado/modelos";

export const ESTADO: Record<EstadoDeudor, { nombre: string; pestana: string; chip: string }> = {
  MORA: {
    nombre: "En mora",
    pestana: "En mora",
    chip: "bg-[#fdecec] text-[#c23030] dark:bg-destructive/15 dark:text-destructive",
  },
  POR_VENCER: {
    nombre: "Vence pronto",
    pestana: "Por vencer",
    chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
  },
  AL_DIA: {
    nombre: "Al día",
    pestana: "Al día",
    chip: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
  },
};

export const PESTANAS: EstadoDeudor[] = ["MORA", "POR_VENCER", "AL_DIA"];

export const TRAMOS: Record<TramoDeMora, { nombre: string; color: string }> = {
  AL_DIA: { nombre: "Al día", color: "#3dbe8b" },
  HASTA_30: { nombre: "1 a 30 días", color: "#f2b544" },
  HASTA_60: { nombre: "31 a 60 días", color: "#e8893a" },
  HASTA_90: { nombre: "61 a 90 días", color: "#e0524f" },
  MAS_DE_90: { nombre: "Más de 90 días", color: "#a12828" },
};

/** «20 dic»: la fecha corta de un vencimiento (llega como AAAA-MM-DD, sin hora). */
export function fechaCorta(dia: string): string {
  return new Date(`${dia.slice(0, 10)}T12:00:00`).toLocaleDateString("es-CO", {
    day: "numeric",
    month: "short",
  });
}

/** Cuánto falta o cuánto lleva vencida una cuenta, en palabras. */
export function plazo(dia: string, hoy: Date = new Date()): string {
  const vence = new Date(`${dia.slice(0, 10)}T12:00:00`);
  const base = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate(), 12);
  const dias = Math.round((vence.getTime() - base.getTime()) / 86_400_000);
  if (dias === 0) return "vence hoy";
  if (dias === 1) return "vence mañana";
  if (dias > 1) return `vence en ${String(dias)} días`;
  if (dias === -1) return "venció ayer";
  return `vencida hace ${String(-dias)} días`;
}
