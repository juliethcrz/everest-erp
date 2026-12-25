import type { EstadoRotacion, TramoAntiguedad, Vista } from "@/api/generado/modelos";
import { aNumero, porcentaje } from "@/lib/formato";

export const VISTAS: { vista: Vista; nombre: string }[] = [
  { vista: "MES", nombre: "Mes" },
  { vista: "TRIMESTRE", nombre: "Trimestre" },
  { vista: "ANIO", nombre: "Año" },
  { vista: "TODO", nombre: "Todo" },
];

export const MESES_CORTOS = [
  "Ene",
  "Feb",
  "Mar",
  "Abr",
  "May",
  "Jun",
  "Jul",
  "Ago",
  "Sep",
  "Oct",
  "Nov",
  "Dic",
];

export type TipoChip = "bueno" | "malo" | "neutro";

/** «↑ 12%» o «↓ 4%» contra el período anterior; nada si no hay con qué comparar. */
export function cambio(
  variacion: string | null | undefined,
  alReves = false,
): { texto: string; tipo: TipoChip } | undefined {
  if (variacion === null || variacion === undefined) return undefined;
  const v = aNumero(variacion);
  if (v === 0) return { texto: "= 0%", tipo: "neutro" };
  const sube = v > 0;
  return {
    texto: `${sube ? "↑" : "↓"} ${porcentaje(Math.abs(v), 0)}`,
    tipo: sube !== alReves ? "bueno" : "malo",
  };
}

/** Diferencia de un margen en puntos: «+2,1 pts», «−0,8 pts». */
export function puntos(diferencia: string | null | undefined): string | null {
  if (diferencia === null || diferencia === undefined) return null;
  const v = aNumero(diferencia);
  const texto = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 }).format(Math.abs(v));
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${texto} pts`;
}

/**
 * Fondo de una celda del mapa de calor (0 a 100). Azul con opacidad según el valor, para
 * que funcione en los dos temas sin un degradado de colores distintos.
 */
export function calor(valor: number | null): string {
  if (valor === null) return "transparent";
  const a = Math.max(0.06, Math.min(1, valor / 100));
  return `rgb(46 124 246 / ${a.toFixed(2)})`;
}

/** El texto de la celda pasa a blanco cuando el fondo ya es oscuro. */
export const textoSobreCalor = (valor: number | null) =>
  valor !== null && valor >= 55 ? "text-white" : "text-foreground";

export const ROTACION: Record<EstadoRotacion, { nombre: string; chip: string }> = {
  ALTA: {
    nombre: "Alta",
    chip: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]",
  },
  MEDIA: {
    nombre: "Media",
    chip: "bg-[#e8effd] text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]",
  },
  BAJA: {
    nombre: "Baja",
    chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-[#a25e0b]/25 dark:text-[#f4c983]",
  },
  SIN_ROTACION: {
    nombre: "Sin rotación",
    chip: "bg-[#fdecec] text-[#c23030] dark:bg-[#c23030]/25 dark:text-[#f19a9a]",
  },
};

export const TRAMO: Record<TramoAntiguedad, string> = {
  MENOS_DE_30: "Menos de 30 días",
  DE_30_A_90: "De 30 a 90 días",
  MAS_DE_90: "Más de 90 días",
};

/** «cada 23 días», o un guion si no hay dato. */
export const cadaDias = (dias: number | null | undefined) =>
  dias === null || dias === undefined ? "—" : `cada ${String(dias)} días`;

/** La clave que agrupa un mes según la vista: el año, el trimestre o el mes mismo. */
export function claveDelPeriodo(mes: string, vista: Vista): string {
  if (vista === "ANIO") return mes.slice(0, 4);
  if (vista === "TRIMESTRE")
    return `${mes.slice(0, 4)}-T${String(Math.ceil(Number(mes.slice(5, 7)) / 3))}`;
  return mes;
}

/** Un mes por período para el selector: el más reciente de cada año o trimestre. */
export function opcionesDelSelector(
  meses: string[],
  vista: Vista,
): { mes: string; texto: string }[] {
  const vistos = new Set<string>();
  const salida: { mes: string; texto: string }[] = [];
  for (const mes of meses) {
    const clave = claveDelPeriodo(mes, vista);
    if (vistos.has(clave)) continue;
    vistos.add(clave);
    const anio = mes.slice(0, 4);
    const texto =
      vista === "ANIO"
        ? anio
        : vista === "TRIMESTRE"
          ? `Trimestre ${clave.slice(-1)} de ${anio}`
          : `${MESES_CORTOS[Number(mes.slice(5, 7)) - 1] ?? ""} ${anio}`;
    salida.push({ mes, texto });
  }
  return salida;
}
