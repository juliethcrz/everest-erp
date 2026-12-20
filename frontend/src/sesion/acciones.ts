import { renovarSesion } from "@/api/cliente";
import { authIngresar, authSalir } from "@/api/generado/autenticacion/autenticacion";
import type { UsuarioActual } from "@/api/generado/modelos";
import { guardarSesion, limpiarSesion, obtenerSesion } from "@/sesion/almacen";

export async function ingresar(
  correo: string,
  contrasena: string,
  recordarme = false,
): Promise<UsuarioActual> {
  const sesion = await authIngresar({ correo, contrasena, recordarme });
  guardarSesion(sesion.token_acceso, sesion.usuario);
  return sesion.usuario;
}

export async function salir(): Promise<void> {
  try {
    // Revoca la cookie de renovación en el servidor, no solo en este navegador
    await authSalir();
  } finally {
    limpiarSesion();
  }
}

/**
 * Al abrir la app o recargar no hay token en memoria: se intenta recuperar la sesión con
 * la cookie de renovación antes de mandar a la pantalla de ingreso.
 */
export async function asegurarSesion(): Promise<boolean> {
  if (obtenerSesion().token) return true;
  return renovarSesion();
}

export function tienePermiso(usuario: UsuarioActual | null, permiso: string | undefined): boolean {
  if (!permiso) return true;
  return usuario?.permisos.includes(permiso) ?? false;
}

/** Solo se vuelve a rutas internas: un enlace con `redirigir` externo sería una trampa. */
export function destinoSeguro(destino: string | undefined): string {
  return destino?.startsWith("/") && !destino.startsWith("//") ? destino : "/";
}
