import { useSyncExternalStore } from "react";

export type Tema = "claro" | "oscuro";

const CLAVE = "everest-tema";
const oyentes = new Set<() => void>();

function guardado(): Tema | null {
  try {
    const valor = localStorage.getItem(CLAVE);
    return valor === "claro" || valor === "oscuro" ? valor : null;
  } catch {
    // Navegación privada o almacenamiento bloqueado: se usa la preferencia del sistema
    return null;
  }
}

export function temaActual(): Tema {
  const sistemaOscuro =
    typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches;
  return guardado() ?? (sistemaOscuro ? "oscuro" : "claro");
}

export function aplicarTema(tema: Tema = temaActual()): void {
  document.documentElement.classList.toggle("dark", tema === "oscuro");
  document.documentElement.style.colorScheme = tema === "oscuro" ? "dark" : "light";
}

export function cambiarTema(tema: Tema): void {
  try {
    localStorage.setItem(CLAVE, tema);
  } catch {
    // Sin almacenamiento el cambio dura hasta recargar
  }
  aplicarTema(tema);
  oyentes.forEach((avisar) => {
    avisar();
  });
}

function suscribirse(oyente: () => void) {
  oyentes.add(oyente);
  return () => oyentes.delete(oyente);
}

export function useTema(): Tema {
  return useSyncExternalStore(suscribirse, temaActual);
}
