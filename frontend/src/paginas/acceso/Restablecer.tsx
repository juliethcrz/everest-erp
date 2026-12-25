import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { Loader2, LockKeyhole } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";

import { ErrorApi } from "@/api/errores";
import { authRestablecer } from "@/api/generado/autenticacion/autenticacion";
import { BotonAcceso, Campo } from "@/paginas/acceso/Campo";
import { MINIMO_CONTRASENA, esquemaNuevaContrasena } from "@/paginas/acceso/esquemas";
import { Mensaje } from "@/paginas/acceso/Mensaje";
import { PantallaDeAcceso } from "@/paginas/acceso/PantallaDeAcceso";

/** Pantalla que abre el enlace del correo de recuperación. */
export function Restablecer() {
  const navegar = useNavigate();
  const { token } = useSearch({ from: "/restablecer" });
  const [error, setError] = useState<string | null>(null);
  const formulario = useForm<z.infer<typeof esquemaNuevaContrasena>>({
    resolver: zodResolver(esquemaNuevaContrasena),
    defaultValues: { nueva: "", confirmacion: "" },
  });
  const { errors, isSubmitting } = formulario.formState;

  const enviar = formulario.handleSubmit(async ({ nueva }) => {
    setError(null);
    try {
      await authRestablecer({ token: token ?? "", nueva });
      await navegar({ to: "/ingresar", search: { aviso: "contrasena-restablecida" } });
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : "No hay conexión con el servidor.");
    }
  });

  return (
    <PantallaDeAcceso
      titulo="Nueva contraseña"
      descripcion={`Mínimo ${MINIMO_CONTRASENA} caracteres. Se recomienda una frase fácil de recordar`}
    >
      {!token ? (
        <Mensaje tipo="error">
          El enlace está incompleto. Ábrelo de nuevo desde el correo o{" "}
          <Link to="/recuperar" className="font-medium underline">
            pide uno nuevo
          </Link>
          .
        </Mensaje>
      ) : (
        <form noValidate onSubmit={(e) => void enviar(e)} className="grid grid-cols-1 gap-[15px]">
          {error && <Mensaje tipo="error">{error}</Mensaje>}
          <Campo
            etiqueta="Contraseña nueva"
            icono={LockKeyhole}
            type="password"
            autoComplete="new-password"
            autoFocus
            error={errors.nueva?.message}
            {...formulario.register("nueva")}
          />
          <Campo
            etiqueta="Confirmar contraseña"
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
      )}
    </PantallaDeAcceso>
  );
}
