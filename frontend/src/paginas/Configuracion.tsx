import { useQueryClient } from "@tanstack/react-query";
import { ImageUp, Loader2 } from "lucide-react";
import { useRef } from "react";
import type * as React from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useAdjuntosSubir } from "@/api/generado/adjuntos/adjuntos";
import { getConfiguracionMarcaQueryKey } from "@/api/generado/configuracion/configuracion";
import type { EntidadAdjunto } from "@/api/generado/modelos";
import { MontanaEverest } from "@/componentes/marca/LogoEmpresa";
import { type Fondo, useMarca } from "@/componentes/marca/useMarca";
import { Button } from "@/componentes/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/componentes/ui/card";
import { cn } from "@/lib/utils";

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

/** Configuración de la empresa. Por ahora, el logo; el resto de parámetros llega con P12. */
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
    </div>
  );
}
