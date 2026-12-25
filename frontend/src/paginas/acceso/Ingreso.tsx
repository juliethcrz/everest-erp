import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { ArrowRight, Loader2, LockKeyhole, Mail } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";

import { ErrorApi } from "@/api/errores";
import { BotonAcceso, Campo } from "@/paginas/acceso/Campo";
import { esquemaIngreso } from "@/paginas/acceso/esquemas";
import { Mensaje } from "@/paginas/acceso/Mensaje";
import { PantallaDeAcceso } from "@/paginas/acceso/PantallaDeAcceso";
import { Proveedores } from "@/paginas/acceso/Proveedores";
import { destinoSeguro, ingresar } from "@/sesion/acciones";

const AVISOS: Record<string, string> = {
  "contrasena-cambiada": "Contraseña actualizada. Ingrese con la nueva contraseña.",
  "contrasena-restablecida": "Contraseña restablecida. Ingrese con la nueva contraseña.",
  "sesion-vencida": "La sesión finalizó. Ingrese de nuevo para continuar.",
};

export function Ingreso() {
  const navegar = useNavigate();
  const { redirigir, aviso } = useSearch({ from: "/ingresar" });
  const [error, setError] = useState<string | null>(null);
  const formulario = useForm<z.infer<typeof esquemaIngreso>>({
    resolver: zodResolver(esquemaIngreso),
    defaultValues: { correo: "", contrasena: "", recordarme: false },
  });
  const { errors, isSubmitting } = formulario.formState;

  const enviar = formulario.handleSubmit(async ({ correo, contrasena, recordarme }) => {
    setError(null);
    try {
      const usuario = await ingresar(correo, contrasena, recordarme);
      await navegar({
        to: usuario.debe_cambiar_contrasena ? "/cambiar-contrasena" : destinoSeguro(redirigir),
      });
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : "No hay conexión con el servidor.");
    }
  });

  const textoAviso = aviso ? AVISOS[aviso] : undefined;

  return (
    <PantallaDeAcceso titulo="Bienvenido de nuevo" descripcion="Inicie sesión para continuar">
      <form noValidate onSubmit={(e) => void enviar(e)} className="grid grid-cols-1 gap-[15px]">
        {textoAviso && !error && <Mensaje tipo="exito">{textoAviso}</Mensaje>}
        {error && <Mensaje tipo="error">{error}</Mensaje>}
        <Campo
          etiqueta="Correo electrónico"
          icono={Mail}
          type="email"
          autoComplete="username"
          autoFocus
          error={errors.correo?.message}
          {...formulario.register("correo")}
        />
        <Campo
          etiqueta="Contraseña"
          icono={LockKeyhole}
          type="password"
          autoComplete="current-password"
          error={errors.contrasena?.message}
          {...formulario.register("contrasena")}
        />
        <div className="-mt-1 flex flex-wrap items-center justify-between gap-x-4 text-[15px]">
          <label className="flex min-h-11 cursor-pointer items-center gap-2.5 font-medium">
            <input
              type="checkbox"
              className="size-[19px] accent-marca-boton"
              {...formulario.register("recordarme")}
            />
            Recordarme
          </label>
          <Link to="/recuperar" className="text-enlace hover:underline">
            ¿Olvidó su contraseña?
          </Link>
        </div>
        <BotonAcceso type="submit" disabled={isSubmitting}>
          {isSubmitting ? <Loader2 className="size-5 animate-spin" /> : null}
          Ingresar
          {!isSubmitting && <ArrowRight className="size-[22px]" aria-hidden="true" />}
        </BotonAcceso>
      </form>
      <div className="mt-6">
        <Proveedores />
      </div>
    </PantallaDeAcceso>
  );
}
