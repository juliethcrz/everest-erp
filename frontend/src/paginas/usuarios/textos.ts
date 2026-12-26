/** Contraseña temporal: 12 caracteres sin los que se confunden (0, O, l, 1). */
export function contrasenaTemporal(largo = 12): string {
  const letras = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
  const simbolos = "#$%*+-?";
  const azar = new Uint32Array(largo);
  crypto.getRandomValues(azar);
  const cuerpo = Array.from(azar.slice(0, largo - 2), (n) => letras[n % letras.length]).join("");
  const simbolo = simbolos[(azar[largo - 2] ?? 0) % simbolos.length] ?? "#";
  const digito = "23456789"[(azar[largo - 1] ?? 0) % 8] ?? "7";
  return `${cuerpo}${simbolo}${digito}`;
}

/** El módulo de un permiso: «ventas.anular» → «ventas». */
export function moduloDe(codigo: string): string {
  return codigo.split(".")[0] ?? codigo;
}

export const MODULO: Record<string, string> = {
  dashboard: "Tablero",
  ventas: "Ventas",
  inventario: "Inventario",
  terceros: "Clientes y proveedores",
  cartera: "Cartera",
  compras: "Compras",
  gastos: "Gastos",
  costos: "Costos y márgenes",
  estadisticas: "Estadísticas",
  inteligencia: "Inteligencia",
  proyecciones: "Proyecciones",
  reportes: "Reportes",
  configuracion: "Configuración",
  usuarios: "Usuarios",
  bitacora: "Bitácora",
  sistema: "Sistema",
  catalogo: "Catálogo",
  importacion: "Importación",
};

/** «hace 3 días», «hoy», o «Nunca» si no ha ingresado. */
export function ultimoAcceso(fecha: string | null, ahora = new Date()): string {
  if (!fecha) return "Nunca";
  const dias = Math.floor((ahora.getTime() - new Date(fecha).getTime()) / 86_400_000);
  if (dias <= 0) return "Hoy";
  if (dias === 1) return "Ayer";
  if (dias < 30) return `Hace ${String(dias)} días`;
  return new Date(fecha).toLocaleDateString("es-CO", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}
