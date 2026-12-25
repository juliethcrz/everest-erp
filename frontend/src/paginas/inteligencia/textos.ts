import type { EfectoPrecio, PerfilDeRiesgo, Prioridad, Veredicto } from "@/api/generado/modelos";

const VERDE = "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]";
const AMBAR = "bg-[#fdf3e1] text-[#a25e0b] dark:bg-[#a25e0b]/25 dark:text-[#f4c983]";
const ROJO = "bg-[#fdecec] text-[#c23030] dark:bg-[#c23030]/25 dark:text-[#f19a9a]";
const AZUL = "bg-[#e8effd] text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]";
const GRIS = "bg-muted text-muted-foreground";

export const VEREDICTO: Record<Veredicto, { nombre: string; chip: string }> = {
  VIABLE: { nombre: "Viable", chip: VERDE },
  NO_VIABLE: { nombre: "No viable", chip: ROJO },
  ALCANZABLE: { nombre: "Alcanzable", chip: VERDE },
  EXIGENTE: { nombre: "Exigente", chip: AMBAR },
  FUERA_DE_ALCANCE: { nombre: "Fuera de alcance", chip: ROJO },
};

export const PRIORIDAD: Record<Prioridad, { nombre: string; chip: string; barra: string }> = {
  ALTA: { nombre: "Prioridad alta", chip: ROJO, barra: "bg-[#e0524f]" },
  MEDIA: { nombre: "Prioridad media", chip: AMBAR, barra: "bg-[#f2b544]" },
  BAJA: { nombre: "Prioridad baja", chip: AZUL, barra: "bg-[#2e7cf6]" },
};

export const EFECTO: Record<EfectoPrecio, { nombre: string; chip: string }> = {
  MARGEN_SIN_APROVECHAR: { nombre: "Aumento con margen sin aprovechar", chip: AZUL },
  SIN_EFECTO: { nombre: "Sin efecto relevante", chip: GRIS },
  CAIDA_DE_VOLUMEN: { nombre: "Caída de volumen por el aumento", chip: ROJO },
  REDUCCION_EFECTIVA: { nombre: "Reducción efectiva", chip: VERDE },
  REDUCCION_SIN_EFECTO: { nombre: "Reducción sin efecto", chip: AMBAR },
};

export const PERFIL: { perfil: PerfilDeRiesgo; nombre: string; detalle: string }[] = [
  { perfil: "CONSERVADOR", nombre: "Conservador", detalle: "60 % del cupo base" },
  { perfil: "MODERADO", nombre: "Moderado", detalle: "cupo base" },
  { perfil: "FLEXIBLE", nombre: "Flexible", detalle: "140 % del cupo base" },
];

export type ClaveSimulador =
  | "meta"
  | "reactivacion"
  | "proveedor"
  | "quiebre"
  | "cupos"
  | "retiro"
  | "costos"
  | "financiacion";

export const SIMULADORES: { clave: ClaveSimulador; nombre: string; detalle: string }[] = [
  {
    clave: "meta",
    nombre: "Clientes requeridos para la meta de ventas",
    detalle: "Ventas y clientes necesarios para una meta mensual",
  },
  {
    clave: "reactivacion",
    nombre: "Reactivación de clientes inactivos",
    detalle: "Ingresos recuperables e inversión máxima en la campaña",
  },
  {
    clave: "proveedor",
    nombre: "Evaluación de proveedor alternativo",
    detalle: "Costo real con flete, plazo de entrega e inventario de seguridad",
  },
  {
    clave: "quiebre",
    nombre: "Costo del quiebre de inventario",
    detalle: "Ventas no realizadas por productos agotados",
  },
  {
    clave: "cupos",
    nombre: "Política de cupos de crédito",
    detalle: "Cupo sugerido por cliente según su comportamiento de pago",
  },
  {
    clave: "retiro",
    nombre: "Capacidad de retiro del propietario",
    detalle: "Retiro mensual sostenible frente a la utilidad y la caja",
  },
  {
    clave: "costos",
    nombre: "Sensibilidad del margen a los costos",
    detalle: "Efecto de un aumento de costos y ajuste de precio requerido",
  },
  {
    clave: "financiacion",
    nombre: "Escenarios de financiación",
    detalle: "Cuota, intereses y resultado neto de un crédito para inventario",
  },
];

/** Probabilidad de pago (0 a 1) a porcentaje entero para mostrar. */
export const probabilidad = (p: string | number) => Math.round(Number(p) * 100);
