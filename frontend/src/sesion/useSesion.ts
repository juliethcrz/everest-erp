import { useSyncExternalStore } from "react";

import { obtenerSesion, suscribirse, type EstadoSesion } from "@/sesion/almacen";

/** La sesión actual; el componente se vuelve a pintar cuando cambia. */
export function useSesion(): EstadoSesion {
  return useSyncExternalStore(suscribirse, obtenerSesion);
}
