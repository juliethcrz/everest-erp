import { type KeyboardEvent, useState } from "react";

/**
 * Flechas para moverse por una lista de sugerencias, Enter para elegir y Escape para
 * cerrarla: el patrón combobox de ARIA, sin librería.
 */
export function useListaConTeclado(
  total: number,
  alElegir: (indice: number) => void,
  alCerrar: () => void,
) {
  const [activo, setActivo] = useState(0);
  const indice = total ? Math.min(activo, total - 1) : -1;
  const alTeclear = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown" && total) {
      e.preventDefault();
      setActivo((indice + 1) % total);
    } else if (e.key === "ArrowUp" && total) {
      e.preventDefault();
      setActivo((indice - 1 + total) % total);
    } else if (e.key === "Enter" && indice >= 0) {
      e.preventDefault();
      alElegir(indice);
      setActivo(0);
    } else if (e.key === "Escape") {
      alCerrar();
    }
  };
  return { activo: indice, setActivo, alTeclear };
}
