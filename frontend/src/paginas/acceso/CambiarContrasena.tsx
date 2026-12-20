import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "@tanstack/react-router";
import { KeyRound, Loader2, LockKeyhole } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";

import { ErrorApi } from "@/api/errores";
import { authCambiarContrasena } from "@/api/generado/autenticacion/autenticacion";
import { BotonAcceso, Campo } from "@/paginas/acceso/Campo";
import { MINIMO_CONTRASENA, esquemaCambioContrasena } from "@/paginas/acceso/esquemas";
import { Mensaje } from "@/paginas/acceso/Mensaje";
import { PantallaDeAcceso } from "@/paginas/acceso/PantallaDeAcceso";
import { limpiarSesion } from "@/sesion/almacen";
import { useSesion } from "@/sesion/useSesion";

/** Obligatoria con la contraseña temporal que entrega la administradora (RF-010). */
export function CambiarContrasena() {
  const navegar = useNavigate();
  const { usuario } = useSesion();
  const [error, setError] = useState<string | null>(null);
  const formulario = useForm<z.infer<typeof esquemaCambioContrasena>>({
    resolver: zodResolver(esquemaCambioContrasena),
    defaultValues: { actual: "", nueva: "", confirmacion: "" },
  });
  const { errors, isSubmitting } = formulario.formState;

  const enviar = formulario.handleSubmit(async ({ actual, nueva }) => {
    setError(null);
    try {
      await authCambiarContrasena({ actual, nueva });
      // La API cierra todas las sesiones al cambiar la contraseña, también esta
      limpiarSesion();
      await navegar({ to: "/ingresar", search: { aviso: "contrasena-cambiada" } });
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : "No hay conexión con el servidor.");
    }
  });

  const temporal = usuario?.debe_cambiar_contrasena ?? false;

  return (
    <PantallaDeAcceso
      titulo={temporal ? "Crea tu contraseña" : "Cambia tu contraseña"}
      descripcion={
        temporal
          ? `Elige una propia de mínimo ${MINIMO_CONTRASENA} caracteres`
          : "Al guardarla se cierran tus sesiones abiertas"
      }
    >
      <form noValidate onSubmit={(e) => void enviar(e)} className="grid grid-cols-1 gap-[15px]">
        {error && <Mensaje tipo="error">{error}</Mensaje>}
        <Campo
          etiqueta={temporal ? "Contraseña temporal" : "Contraseña actual"}
          icono={KeyRound}
          type="password"
          autoComplete="current-password"
          autoFocus
          error={errors.actual?.message}
          {...formulario.register("actual")}
        />
        <Campo
          etiqueta="Contraseña nueva"
          icono={LockKeyhole}
          type="password"
          autoComplete="new-password"
          error={errors.nueva?.message}
          {...formulario.register("nueva")}
        />
        <Campo
          etiqueta="Repite la contraseña"
          icono={LockKeyhole}
          type="password"
          autoComplete="new-password"
          error={errors.confirmacion?.message}
          {...formulario.register("confirmacion")}
        />
        <BotonAcceso type="submit" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="size-5 animate-spin" />}
          Guardar la contraseña
        </BotonAcceso>
      </form>
    </PantallaDeAcceso>
  );
}
