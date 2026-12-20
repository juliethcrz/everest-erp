import { useQueryClient } from "@tanstack/react-query";
import { ImageUp, Loader2 } from "lucide-react";
import { useRef } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useAdjuntosSubir } from "@/api/generado/adjuntos/adjuntos";
import { getConfiguracionMarcaQueryKey } from "@/api/generado/configuracion/configuracion";
import { LogoCuadro } from "@/componentes/marca/LogoEmpresa";
import { Button } from "@/componentes/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/componentes/ui/card";

const TIPOS = "image/png,image/jpeg,image/webp";

/** Configuración de la empresa. Por ahora, el logo; el resto de parámetros llega con P12. */
export function Configuracion() {
  const archivo = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const subir = useAdjuntosSubir({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey: getConfiguracionMarcaQueryKey() });
        toast.success("Logo actualizado. Ya se ve en el ingreso, el menú y los PDF.");
      },
      onError: (error) => {
        toast.error(error instanceof ErrorApi ? error.message : "No se pudo subir el logo.");
      },
    },
  });

  const elegir = (evento: React.ChangeEvent<HTMLInputElement>) => {
    const elegido = evento.target.files?.[0];
    evento.target.value = "";
    if (elegido) subir.mutate({ data: { entidad: "EMPRESA", archivo: elegido } });
  };

  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="font-titulo text-2xl font-semibold tracking-tight md:text-3xl">
        Configuración
      </h1>
      <Card className="mt-8">
        <CardHeader>
          <CardTitle>Logo de la empresa</CardTitle>
          <CardDescription>
            Aparece en la pantalla de ingreso, en el menú y en las facturas y recibos en PDF. PNG,
            JPG o WEBP de hasta 5 MB; si tiene fondo transparente, súbelo en PNG.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-6">
          <LogoCuadro className="h-24 w-28" />
          <input
            ref={archivo}
            type="file"
            accept={TIPOS}
            className="hidden"
            onChange={elegir}
            aria-label="Archivo del logo"
          />
          <Button
            onClick={() => archivo.current?.click()}
            disabled={subir.isPending}
            variant="oscuro"
          >
            {subir.isPending ? <Loader2 className="animate-spin" /> : <ImageUp />}
            Subir logo
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
