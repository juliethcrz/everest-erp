import type { EstadoStock, FiltroExistencias, TipoMovimiento } from "@/api/generado/modelos";

export const ESTADO: Record<EstadoStock, { nombre: string; chip: string }> = {
  DISPONIBLE: {
    nombre: "Disponible",
    chip: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
  },
  BAJO: {
    nombre: "Bajo mínimo",
    chip: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta",
  },
  AGOTADO: {
    nombre: "Agotado",
    chip: "bg-[#fdecec] text-[#c23030] dark:bg-destructive/15 dark:text-destructive",
  },
};

export const PESTANAS: { filtro: FiltroExistencias; nombre: string }[] = [
  { filtro: "DISPONIBLE", nombre: "Disponibles" },
  { filtro: "BAJO", nombre: "Bajo mínimo" },
  { filtro: "AGOTADO", nombre: "Agotados" },
  { filtro: "SIN_VENTAS", nombre: "Sin ventas" },
];

const MOVIMIENTOS: Record<TipoMovimiento, string> = {
  ENTRADA_COMPRA: "Compra",
  ENTRADA_AJUSTE: "Ajuste de entrada",
  ENTRADA_SALDO_INICIAL: "Saldo inicial",
  ENTRADA_ANULACION_VENTA: "Venta anulada",
  ENTRADA_DEVOLUCION_VENTA: "Devolución de cliente",
  SALIDA_VENTA: "Venta",
  SALIDA_AJUSTE: "Ajuste de salida",
  SALIDA_ANULACION_COMPRA: "Compra anulada",
  SALIDA_DEVOLUCION_PROVEEDOR: "Devolución a proveedor",
};

export function nombreDelMovimiento(tipo: TipoMovimiento): string {
  return MOVIMIENTOS[tipo];
}

const ORIGENES: Record<string, string> = {
  COMPRA: "Compra",
  AJUSTE: "Ajuste",
  SALDO_INICIAL: "Saldo inicial",
  DEVOLUCION_VENTA: "Devolución",
  ANULACION_VENTA: "Venta anulada",
};

/** De dónde salió un lote: la compra, un ajuste, el saldo con que arrancó el sistema… */
export function nombreDelOrigen(origen: string): string {
  return ORIGENES[origen] ?? origen.charAt(0) + origen.slice(1).toLowerCase().replaceAll("_", " ");
}

/** Qué tan lleno está el stock frente al mínimo, de 0 a 100: el doble del mínimo es lleno. */
export function nivelDeStock(cantidad: number, minimo: number): number {
  if (cantidad <= 0) return 0;
  if (minimo <= 0) return 100;
  return Math.min(100, Math.round((cantidad / (minimo * 2)) * 100));
}

/** «hace 3 días», «hace 2 meses»: cuándo fue la última venta. */
export function haceCuanto(fecha: string | null, hoy: Date = new Date()): string {
  if (!fecha) return "Sin ventas en 90 días";
  const dias = Math.max(0, Math.floor((hoy.getTime() - new Date(fecha).getTime()) / 86_400_000));
  if (dias === 0) return "Vendido hoy";
  if (dias === 1) return "Vendido ayer";
  if (dias < 30) return `Vendido hace ${String(dias)} días`;
  const meses = Math.floor(dias / 30);
  return `Vendido hace ${meses === 1 ? "1 mes" : `${String(meses)} meses`}`;
}
