import type { EstadoOrden, EstadoSugerencia } from "@/api/generado/modelos";

export const ORDEN: Record<EstadoOrden, { nombre: string; chip: string }> = {
  POR_LLEGAR: {
    nombre: "Por llegar",
    chip: "bg-[#e8effd] text-[#2563d9] dark:bg-primary/15 dark:text-[#8db6fa]",
  },
  RECIBIDA_A_MEDIAS: {
    nombre: "Recibida parcialmente",
    chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
  },
  CERRADA: {
    nombre: "Cerrada",
    chip: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
  },
  CANCELADA: { nombre: "Cancelada", chip: "bg-muted text-muted-foreground" },
};

export const SUGERENCIA: Record<EstadoSugerencia, { nombre: string; chip: string }> = {
  AGOTADO: {
    nombre: "Agotado",
    chip: "bg-[#fdecec] text-[#c23030] dark:bg-destructive/15 dark:text-destructive",
  },
  POR_AGOTARSE: {
    nombre: "Por agotarse",
    chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
  },
  BAJO_MINIMO: {
    nombre: "Bajo mínimo",
    chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
  },
  ESTANCADO: { nombre: "Baja rotación", chip: "bg-muted text-muted-foreground" },
};

export const fecha = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("es-CO", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

/** «vence en 5 días», «vencida hace 3 días»: para las cuentas por pagar. */
export function plazoDePago(dias: number): string {
  if (dias === 0) return "vence hoy";
  if (dias === 1) return "vence mañana";
  if (dias > 1) return `vence en ${String(dias)} días`;
  if (dias === -1) return "venció ayer";
  return `vencida hace ${String(-dias)} días`;
}
