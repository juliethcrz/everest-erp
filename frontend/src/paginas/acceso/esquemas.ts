import { z } from "zod";

import {
  authIngresarBodyContrasenaMax,
  authIngresarBodyCorreoMax,
} from "@/api/generado/autenticacion/autenticacion.zod";

// Los límites salen del contrato de la API (ADR 011); los mensajes, en español
export const esquemaIngreso = z.object({
  correo: z.email("Escribe un correo válido").max(authIngresarBodyCorreoMax),
  contrasena: z.string().min(1, "Escribe tu contraseña").max(authIngresarBodyContrasenaMax),
  recordarme: z.boolean(),
});

// Las reglas completas (contraseñas comunes, datos personales) las aplica el servidor
export const MINIMO_CONTRASENA = 10;

const nuevaContrasena = z
  .string()
  .min(MINIMO_CONTRASENA, `Debe tener al menos ${MINIMO_CONTRASENA} caracteres`)
  .max(authIngresarBodyContrasenaMax);

export const esquemaNuevaContrasena = z
  .object({ nueva: nuevaContrasena, confirmacion: z.string() })
  .refine((datos) => datos.nueva === datos.confirmacion, {
    error: "Las contraseñas no coinciden",
    path: ["confirmacion"],
  });

export const esquemaCambioContrasena = z
  .object({
    actual: z.string().min(1, "Escribe tu contraseña actual"),
    nueva: nuevaContrasena,
    confirmacion: z.string(),
  })
  .refine((datos) => datos.nueva === datos.confirmacion, {
    error: "Las contraseñas no coinciden",
    path: ["confirmacion"],
  });

export const esquemaRecuperacion = z.object({
  correo: z.email("Escribe un correo válido").max(authIngresarBodyCorreoMax),
});
