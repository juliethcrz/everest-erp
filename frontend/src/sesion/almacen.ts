import type { UsuarioActual } from "@/api/generado/modelos";

/**
 * Estado de la sesión en memoria.
 *
 * El token de acceso vive solo aquí, nunca en localStorage: un script inyectado no lo
 * puede leer de disco, y al cerrar la pestaña desaparece. Lo que mantiene la sesión entre
 * recargas es la cookie HttpOnly de renovación, que JavaScript no puede tocar (ADR 007).
 */
export interface EstadoSesion {
  token: string | null;
  usuario: UsuarioActual | null;
}

type Oyente = () => void;

let estado: EstadoSesion = { token: null, usuario: null };
const oyentes = new Set<Oyente>();

export function obtenerSesion(): EstadoSesion {
  return estado;
}

export function guardarSesion(token: string, usuario: UsuarioActual): void {
  estado = { token, usuario };
  oyentes.forEach((avisar) => {
    avisar();
  });
}

export function limpiarSesion(): void {
  estado = { token: null, usuario: null };
  oyentes.forEach((avisar) => {
    avisar();
  });
}

export function suscribirse(oyente: Oyente): () => void {
  oyentes.add(oyente);
  return () => oyentes.delete(oyente);
}
