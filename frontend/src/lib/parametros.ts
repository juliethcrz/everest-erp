import { useLocation } from "@tanstack/react-router";

/**
 * Lee un parámetro de la dirección (`/compras?vista=pedir`) para abrir una pantalla en la
 * sección o el filtro al que apunta una alerta o una recomendación. Solo se usa para el
 * estado inicial: después la pantalla maneja su propio estado.
 */
export function useParametro(nombre: string): string | null {
  const busqueda = useLocation({ select: (l) => l.searchStr });
  return new URLSearchParams(busqueda).get(nombre);
}

/** El valor si es una de las opciones válidas; si no, la opción por defecto. */
export function entre<T extends string>(
  valor: string | null,
  opciones: readonly T[],
  porDefecto: T,
): T {
  return opciones.find((o) => o === valor) ?? porDefecto;
}
