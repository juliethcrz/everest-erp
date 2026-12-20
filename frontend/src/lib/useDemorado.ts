import { useEffect, useState } from "react";

/** El valor, pero solo cuando deja de cambiar: la búsqueda no pide a la API por cada letra. */
export function useDemorado<T>(valor: T, ms = 300): T {
  const [demorado, setDemorado] = useState(valor);
  useEffect(() => {
    const espera = setTimeout(() => {
      setDemorado(valor);
    }, ms);
    return () => {
      clearTimeout(espera);
    };
  }, [valor, ms]);
  return demorado;
}
