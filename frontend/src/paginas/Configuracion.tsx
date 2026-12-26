import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImageUp, Loader2 } from "lucide-react";
import { useRef, useState } from "react";
import type * as React from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useAdjuntosSubir } from "@/api/generado/adjuntos/adjuntos";
import {
  configuracionActualizar,
  getConfiguracionMarcaQueryKey,
  getConfiguracionObtenerQueryKey,
  useConfiguracionObtener,
} from "@/api/generado/configuracion/configuracion";
import type { EntidadAdjunto } from "@/api/generado/modelos";
import { MontanaEverest } from "@/componentes/marca/LogoEmpresa";
import { type Fondo, useMarca } from "@/componentes/marca/useMarca";
import { Button } from "@/componentes/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/componentes/ui/card";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

const PATRON_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

const TIPOS = "image/png,image/jpeg,image/webp";

const VERSIONES: {
  fondo: Fondo;
  entidad: EntidadAdjunto;
  titulo: string;
  ayuda: string;
}[] = [
  {
    fondo: "claro",
    entidad: "EMPRESA",
    titulo: "Para fondos claros",
    ayuda: "Se muestra en el ingreso, en Configuración y en los comprobantes y recibos en PDF.",
  },
  {
    fondo: "oscuro",
    entidad: "LOGO_OSCURO",
    titulo: "Para fondos oscuros",
    ayuda:
      "Se muestra en el menú lateral y en el modo oscuro. Si el logo tiene letras negras, cargue aquí una versión con letras blancas o sin texto.",
  },
];

function SubirLogo({ fondo, entidad, titulo, ayuda }: (typeof VERSIONES)[number]) {
  const archivo = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { [fondo]: actual, nombre } = useMarca();
  const subir = useAdjuntosSubir({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey: getConfiguracionMarcaQueryKey() });
        toast.success("Logo actualizado.");
      },
      onError: (error) => {
        toast.error(error instanceof ErrorApi ? error.message : "No fue posible cargar el logo.");
      },
    },
  });

  const elegir = (evento: React.ChangeEvent<HTMLInputElement>) => {
    const elegido = evento.target.files?.[0];
    evento.target.value = "";
    if (elegido) subir.mutate({ data: { entidad, archivo: elegido } });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{titulo}</CardTitle>
        <CardDescription>{ayuda}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-5">
        {/* La vista previa va sobre el mismo fondo donde se usará el logo */}
        <div
          className={cn(
            "flex h-44 items-center justify-center rounded-xl p-6",
            fondo === "oscuro" ? "bg-barra" : "border bg-white",
          )}
        >
          {actual ? (
            <img src={actual} alt={nombre} className="max-h-full max-w-full object-contain" />
          ) : (
            <div
              className={cn(
                "flex flex-col items-center gap-2 text-sm",
                fondo === "oscuro" ? "text-barra-texto" : "text-muted-foreground",
              )}
            >
              <MontanaEverest className="h-8 w-16 opacity-40" />
              Sin logo
            </div>
          )}
        </div>
        <input
          ref={archivo}
          type="file"
          accept={TIPOS}
          className="hidden"
          onChange={elegir}
          aria-label={`Archivo del logo ${titulo.toLowerCase()}`}
        />
        <Button
          onClick={() => archivo.current?.click()}
          disabled={subir.isPending}
          variant="oscuro"
          className="justify-self-start"
        >
          {subir.isPending ? <Loader2 className="animate-spin" /> : <ImageUp />}
          {actual ? "Cambiar logo" : "Cargar logo"}
        </Button>
      </CardContent>
    </Card>
  );
}

/** El correo al que Reportes envía el paquete contable de cada mes. */
function CorreoDelContador() {
  const { usuario } = useSesion();
  const puede = tienePermiso(usuario, "configuracion.gestionar");
  const empresa = useConfiguracionObtener();
  const actual = empresa.data?.correo_contador ?? "";
  const [valor, setValor] = useState<string | null>(null);
  const correo = valor ?? actual;
  const queryClient = useQueryClient();
  const guardar = useMutation({
    mutationFn: () => configuracionActualizar({ correo_contador: correo.trim() || null }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: getConfiguracionObtenerQueryKey() });
      setValor(null);
      toast.success("Correo del contador guardado.");
    },
    onError: (error) => {
      toast.error(error instanceof ErrorApi ? error.message : "No fue posible guardar el correo.");
    },
  });
  const valido = correo.trim() === "" || PATRON_CORREO.test(correo.trim());

  return (
    <Card>
      <CardHeader>
        <CardTitle>Correo del contador</CardTitle>
        <CardDescription>
          Destino predeterminado del paquete contable que se envía desde Reportes.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-3 sm:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            guardar.mutate();
          }}
        >
          <input
            type="email"
            aria-label="Correo del contador"
            placeholder="contador@estudio.co"
            disabled={!puede}
            value={correo}
            onChange={(e) => {
              setValor(e.target.value);
            }}
            className="h-10 min-w-0 flex-1 rounded-lg border bg-background px-3 text-sm outline-none focus:border-primary disabled:opacity-60"
          />
          {puede && (
            <Button
              type="submit"
              variant="oscuro"
              disabled={!valido || correo.trim() === actual || guardar.isPending}
            >
              {guardar.isPending && <Loader2 className="animate-spin" />}
              Guardar
            </Button>
          )}
        </form>
        {!valido && (
          <p className="mt-2 text-xs text-destructive">Verifique el formato del correo.</p>
        )}
      </CardContent>
    </Card>
  );
}

/** Configuración de la empresa: el logo y el correo del contador. */
export function Configuracion() {
  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="font-titulo text-2xl font-semibold tracking-tight md:text-3xl">
        Configuración
      </h1>
      <h2 className="mt-8 text-lg font-semibold">Logo de la empresa</h2>
      <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
        PNG con fondo transparente se ve mejor. El sistema recorta solo el espacio vacío que rodea
        el dibujo, para que el logo se vea grande.
      </p>
      <div className="mt-5 grid gap-6 md:grid-cols-2">
        {VERSIONES.map((version) => (
          <SubirLogo key={version.fondo} {...version} />
        ))}
      </div>
      <h2 className="mt-10 text-lg font-semibold">Contabilidad</h2>
      <div className="mt-5 grid gap-6 md:grid-cols-2">
        <CorreoDelContador />
      </div>
    </div>
  );
}
