import type { GastoFijoSalida, GrupoGasto } from "@/api/generado/modelos";

export const GRUPO: Record<GrupoGasto, string> = {
  OPERATIVO: "Operativos",
  ADMINISTRATIVO: "Administrativos",
  MARKETING: "Publicidad y ventas",
  FINANCIERO: "Financieros",
  EXTRAORDINARIO: "Extraordinarios",
};

export const CAMPO =
  "h-11 w-full rounded-xl border bg-background px-3.5 text-sm outline-none focus:border-primary";

/** «2026-12» y −1 → «2026-11»; cruza el año en los dos sentidos. */
export function moverMes(mes: string, pasos: number): string {
  const [anio = 0, numero = 1] = mes.split("-").map(Number);
  const total = anio * 12 + (numero - 1) + pasos;
  return `${String(Math.floor(total / 12))}-${String((total % 12) + 1).padStart(2, "0")}`;
}

/** Cuánto del presupuesto se ha usado y de qué color pintarlo: verde, ámbar al 85 %, rojo al pasarse. */
export function usoDelPresupuesto(
  real: number,
  plan: number | null,
): { pct: number; tono: "verde" | "ambar" | "rojo" } | null {
  if (!plan) return null;
  const pct = (real / plan) * 100;
  return { pct, tono: pct > 100 ? "rojo" : pct >= 85 ? "ambar" : "verde" };
}

export type EstadoFijo = "registrado" | "pendiente" | "proximo" | "inactivo";

export function estadoDelFijo(f: GastoFijoSalida): EstadoFijo {
  if (!f.activo) return "inactivo";
  if (f.registrado_en_el_mes) return "registrado";
  return f.pendiente ? "pendiente" : "proximo";
}

export const CHIP_FIJO: Record<EstadoFijo, { nombre: string; chip: string }> = {
  registrado: {
    nombre: "Registrado",
    chip: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]",
  },
  pendiente: {
    nombre: "Sin registrar",
    chip: "bg-[#fdecec] text-[#c23030] dark:bg-[#c23030]/25 dark:text-[#f19a9a]",
  },
  proximo: {
    nombre: "Próximo",
    chip: "bg-[#e8effd] text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]",
  },
  inactivo: { nombre: "Pausado", chip: "bg-muted text-muted-foreground" },
};

/** La fecha de hoy en el equipo, «2026-12-24», para el campo de fecha del formulario. */
export function hoyISO(hoy: Date = new Date()): string {
  const d = (n: number) => String(n).padStart(2, "0");
  return `${String(hoy.getFullYear())}-${d(hoy.getMonth() + 1)}-${d(hoy.getDate())}`;
}
