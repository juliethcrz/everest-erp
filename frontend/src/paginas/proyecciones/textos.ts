import type { ClaveImpulsor, Escenario, SeccionGasto } from "@/api/generado/modelos";
import { aNumero, mesCorto, pesos } from "@/lib/formato";

const DECIMAL = (decimales: number) =>
  new Intl.NumberFormat("es-CO", { minimumFractionDigits: 0, maximumFractionDigits: decimales });

export interface DefinicionImpulsor {
  nombre: string;
  descripcion: string;
  /** Cómo se escribe la cifra: «12,4», «$124.615», «41,2 %», «+1,5 % mensual». */
  formato: (valor: string | number) => string;
  /** Paso del campo numérico al ajustarlo. */
  paso: number;
}

export const IMPULSOR: Record<ClaveImpulsor, DefinicionImpulsor> = {
  CLIENTES: {
    nombre: "Clientes compradores por mes",
    descripcion: "Clientes distintos que compran en un mes normal, sin el efecto de la temporada",
    formato: (v) => DECIMAL(1).format(aNumero(v)),
    paso: 0.1,
  },
  FRECUENCIA: {
    nombre: "Compras por cliente",
    descripcion: "Número de ventas por cliente comprador en el mes",
    formato: (v) => DECIMAL(2).format(aNumero(v)),
    paso: 0.01,
  },
  TICKET: {
    nombre: "Ticket promedio",
    descripcion: "Valor promedio de cada venta, con IVA",
    formato: (v) => pesos(v),
    paso: 1000,
  },
  MARGEN: {
    nombre: "Margen bruto",
    descripcion: "Utilidad bruta sobre los ingresos netos, sin IVA",
    formato: (v) => `${DECIMAL(1).format(aNumero(v))} %`,
    paso: 0.1,
  },
  TENDENCIA: {
    nombre: "Tendencia mensual",
    descripcion: "Variación mensual de la venta sin temporada, por mínimos cuadrados",
    formato: (v) => {
      const n = aNumero(v);
      return `${n > 0 ? "+" : n < 0 ? "−" : ""}${DECIMAL(2).format(Math.abs(n))} %`;
    },
    paso: 0.01,
  },
};

export const GRUPOS_DE_IMPULSORES: { titulo: string; claves: ClaveImpulsor[] }[] = [
  { titulo: "A · Demanda", claves: ["CLIENTES", "FRECUENCIA"] },
  { titulo: "B · Precio y margen", claves: ["TICKET", "MARGEN"] },
  { titulo: "C · Tendencia y temporada", claves: ["TENDENCIA"] },
];

export const ESCENARIO: Record<Escenario, { nombre: string; detalle: string }> = {
  CONSERVADOR: { nombre: "Conservador", detalle: "Percentil 10: se supera 9 de cada 10 veces" },
  BASE: { nombre: "Base", detalle: "Impulsores vigentes y tendencia estimada" },
  OPTIMISTA: { nombre: "Optimista", detalle: "Percentil 90: se alcanza 1 de cada 10 veces" },
};

export const SECCION: Record<SeccionGasto, string> = {
  ADMINISTRACION: "Gastos de administración",
  VENTAS: "Gastos de ventas",
  FINANCIEROS: "Gastos financieros",
  OTROS: "Otros gastos",
};

/** «2026-10» → «Oct 2026». */
export function mesYAnio(mes: string): string {
  return `${mesCorto(mes)} ${mes.slice(0, 4)}`;
}

/** «−$340.000» entre paréntesis, como en un estado financiero: «($340.000)». */
export function contable(valor: string | number, restar = false): string {
  const n = aNumero(valor);
  if (restar && n !== 0) return `(${pesos(Math.abs(n))})`;
  return n < 0 ? `(${pesos(Math.abs(n))})` : pesos(n);
}

/** Meses que el efectivo de hoy cubre los egresos fijos del mes. */
export function mesesDeCobertura(caja: number, egresosMensuales: number): number | null {
  if (egresosMensuales <= 0) return null;
  return Math.round((caja / egresosMensuales) * 10) / 10;
}
