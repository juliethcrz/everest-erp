import type { Tema } from "@/lib/tema";

/**
 * Colores de las gráficas. ECharts pinta en SVG y no lee las variables de CSS, así que
 * los colores se eligen aquí según el tema. Todos son planos: el diseño no usa degradados.
 */
export function paleta(tema: Tema) {
  const oscuro = tema === "oscuro";
  return {
    azul: "#2e7cf6",
    azulSuave: oscuro ? "#1f3561" : "#dce7fc",
    marino: oscuro ? "#9bb8f0" : "#13254a",
    verde: "#3dbe8b",
    rojo: "#e0524f",
    ambar: "#f2b544",
    turquesa: "#2ba8a0",
    violeta: "#8b7cf6",
    gris: oscuro ? "#3a4a6b" : "#d5d9e0",
    tinta: oscuro ? "#eef2f9" : "#111214",
    texto: oscuro ? "#a9b6cc" : "#6b6e76",
    reticula: oscuro ? "#26365a" : "#f0f0f2",
  };
}

export type Paleta = ReturnType<typeof paleta>;

/** Colores en orden para series por categoría; el último gris queda para «Otros». */
export function coloresDeSerie(p: Paleta): string[] {
  return [p.marino, p.azul, p.turquesa, p.ambar, p.rojo, p.violeta, p.verde];
}
