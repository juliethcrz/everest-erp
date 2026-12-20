import type { SituacionVenta } from "@/api/generado/modelos";

/** Nombre y colores de cada situación de cobro (las pestañas y el chip de cada venta). */
export const SITUACION: Record<SituacionVenta, { nombre: string; pestana: string; chip: string }> =
  {
    COBRADA: {
      nombre: "Cobrada",
      pestana: "Cobradas",
      chip: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
    },
    PENDIENTE: {
      nombre: "Pendiente",
      pestana: "Pendientes",
      chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
    },
    CREDITO: {
      nombre: "Crédito",
      pestana: "Crédito",
      chip: "bg-[#e8effd] text-[#2563d9] dark:bg-primary/15 dark:text-[#8db6fa]",
    },
    ANULADA: { nombre: "Anulada", pestana: "Anuladas", chip: "bg-muted text-muted-foreground" },
  };

export const PESTANAS: SituacionVenta[] = ["COBRADA", "PENDIENTE", "CREDITO", "ANULADA"];

const MEDIOS: Record<string, string> = {
  EFECTIVO: "Efectivo",
  NEQUI: "Nequi",
  DAVIPLATA: "Daviplata",
  TRANSFERENCIA: "Transferencia",
  TARJETA: "Tarjeta",
  CREDITO: "Crédito",
};

export function nombreDelMedio(medio: string): string {
  return MEDIOS[medio] ?? medio;
}

/** «2026-10» → primer y último día del mes; sin mes, el mes en curso hasta hoy. */
export function rangoDelMes(mes: string, hoy: Date = new Date()): { desde: string; hasta: string } {
  const [anio, numero] = mes.split("-").map(Number);
  if (!anio || !numero) return rangoDelMes(mesDe(hoy), hoy);
  const ultimo = new Date(anio, numero, 0).getDate();
  const doble = (n: number) => String(n).padStart(2, "0");
  return { desde: `${mes}-01`, hasta: `${mes}-${doble(ultimo)}` };
}

export function mesDe(fecha: Date): string {
  return `${String(fecha.getFullYear())}-${String(fecha.getMonth() + 1).padStart(2, "0")}`;
}

/** «2026-10-20T15:04:00-05:00» → «20/10». La hora del servidor ya viene en Bogotá. */
export function diaCorto(fecha: string): string {
  return `${fecha.slice(8, 10)}/${fecha.slice(5, 7)}`;
}
