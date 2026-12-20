import type { Sesion } from "@/api/generado/modelos";
import { ErrorApi, mensajeDeError } from "@/api/errores";
import { guardarSesion, limpiarSesion, obtenerSesion } from "@/sesion/almacen";

const RUTA_RENOVAR = "/api/auth/renovar";
// Estas rutas responden 401 por sí mismas (credenciales malas, sesión vencida): renovar
// ahí no tiene sentido y podría entrar en un ciclo
const SIN_RENOVACION = ["/api/auth/ingresar", RUTA_RENOVAR, "/api/auth/salir"];

let renovacionEnCurso: Promise<boolean> | null = null;

/**
 * Pide un token nuevo con la cookie de renovación.
 *
 * Si varias peticiones vencen a la vez, todas esperan la misma renovación: la API rota el
 * token en cada uso y detecta como robo que se reutilice uno viejo, así que dos
 * renovaciones simultáneas cerrarían la sesión.
 */
export function renovarSesion(): Promise<boolean> {
  renovacionEnCurso ??= (async () => {
    try {
      const respuesta = await fetch(RUTA_RENOVAR, { method: "POST", credentials: "same-origin" });
      if (!respuesta.ok) {
        limpiarSesion();
        return false;
      }
      const sesion = (await respuesta.json()) as Sesion;
      guardarSesion(sesion.token_acceso, sesion.usuario);
      return true;
    } catch {
      return false;
    } finally {
      renovacionEnCurso = null;
    }
  })();
  return renovacionEnCurso;
}

function conToken(opciones: RequestInit): RequestInit {
  const encabezados = new Headers(opciones.headers);
  const { token } = obtenerSesion();
  if (token) encabezados.set("Authorization", `Bearer ${token}`);
  if (opciones.body && !(opciones.body instanceof FormData) && !encabezados.has("Content-Type")) {
    encabezados.set("Content-Type", "application/json");
  }
  return { ...opciones, headers: encabezados, credentials: "same-origin" };
}

async function leerCuerpo(respuesta: Response): Promise<unknown> {
  if (respuesta.status === 204) return undefined;
  const tipo = respuesta.headers.get("Content-Type") ?? "";
  if (tipo.includes("application/json")) return respuesta.json();
  // Descargas (PDF, Excel, adjuntos): se entregan como archivo
  return respuesta.blob();
}

/** Hace las peticiones de todo el cliente generado (lo usa Orval como «mutator»). */
export async function pedir<T>(url: string, opciones: RequestInit = {}): Promise<T> {
  let respuesta = await fetch(url, conToken(opciones));

  const puedeRenovar = !SIN_RENOVACION.some((ruta) => url.startsWith(ruta));
  if (respuesta.status === 401 && puedeRenovar && (await renovarSesion())) {
    respuesta = await fetch(url, conToken(opciones));
  }

  const cuerpo = await leerCuerpo(respuesta);
  if (!respuesta.ok) {
    if (respuesta.status === 401 && puedeRenovar) limpiarSesion();
    throw new ErrorApi(respuesta.status, mensajeDeError(cuerpo, respuesta.status));
  }
  return cuerpo as T;
}
