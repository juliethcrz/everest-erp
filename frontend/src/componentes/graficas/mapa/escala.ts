/** Tonos del mapa de ventas, del que menos vende al que más; los usan el mapa y sus listas. */
export const ESCALA_MAPA = ["#cfe0fc", "#9dbff8", "#5f97f2", "#2e6fe0", "#13254a"];
// En modo oscuro el tono más alto se aclara para no perderse en el fondo
export const ESCALA_MAPA_OSCURA = ["#2a4170", "#3a5ea3", "#4f7fd6", "#7fa9f4", "#c9dafb"];

/**
 * En qué tono de la escala (0 a 4) va cada valor. Se usa la raíz cuadrada porque en un
 * negocio local un municipio suele llevarse casi todo: con una escala lineal los demás
 * quedarían todos en el tono más claro.
 */
export function nivel(valor: number, maximo: number, niveles = 5): number {
  if (maximo <= 0 || valor <= 0) return 0;
  return Math.min(niveles - 1, Math.floor(Math.sqrt(valor / maximo) * niveles));
}
