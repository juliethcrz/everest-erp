import { zodResolver } from "@hookform/resolvers/zod";
import { Link } from "@tanstack/react-router";
import { ArrowLeft, Loader2, Mail } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";

import { ErrorApi } from "@/api/errores";
import { authRecuperar } from "@/api/generado/autenticacion/autenticacion";
import { BotonAcceso, Campo } from "@/paginas/acceso/Campo";
import { esquemaRecuperacion } from "@/paginas/acceso/esquemas";
import { Mensaje } from "@/paginas/acceso/Mensaje";
import { PantallaDeAcceso } from "@/paginas/acceso/PantallaDeAcceso";

export function Recuperar() {
  const [respuesta, setRespuesta] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const formulario = useForm<z.infer<typeof esquemaRecuperacion>>({
    resolver: zodResolver(esquemaRecuperacion),
    defaultValues: { correo: "" },
  });
  const { errors, isSubmitting } = formulario.formState;

  const enviar = formulario.handleSubmit(async ({ correo }) => {
    setError(null);
    try {
      // La API responde lo mismo exista o no la cuenta: no se puede usar para averiguarlo
      const { detail } = await authRecuperar({ correo });
      setRespuesta(detail ?? "Revisa tu correo.");
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : "No hay conexión con el servidor.");
    }
  });

  return (
    <PantallaDeAcceso
      titulo="Recupera tu acceso"
      descripcion="Te enviamos un enlace que vence en 15 minutos"
    >
      {respuesta ? (
        <Mensaje tipo="exito">{respuesta}</Mensaje>
      ) : (
        <form noValidate onSubmit={(e) => void enviar(e)} className="grid grid-cols-1 gap-[15px]">
          {error && <Mensaje tipo="error">{error}</Mensaje>}
          <Campo
            etiqueta="Correo electrónico"
            icono={Mail}
            type="email"
            autoComplete="email"
            autoFocus
            error={errors.correo?.message}
            {...formulario.register("correo")}
          />
          <BotonAcceso type="submit" disabled={isSubmitting}>
            {isSubmitting && <Loader2 className="size-5 animate-spin" />}
            Enviar el enlace
          </BotonAcceso>
        </form>
      )}
      <Link
        to="/ingresar"
        className="mx-auto mt-6 flex w-fit items-center gap-1.5 text-[15px] text-enlace hover:underline"
      >
        <ArrowLeft className="size-4" aria-hidden="true" /> Volver al ingreso
      </Link>
    </PantallaDeAcceso>
  );
}
