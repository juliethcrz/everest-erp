import { useMatches } from "@tanstack/react-router";
import { Hammer } from "lucide-react";

import { Card, CardDescription, CardHeader, CardTitle } from "@/componentes/ui/card";

export function EnConstruccion() {
  const titulo = useMatches().at(-1)?.staticData.titulo ?? "Pantalla";
  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">{titulo}</h1>
      <Card className="mt-8">
        <CardHeader>
          <div className="mb-2 flex size-10 items-center justify-center rounded-lg bg-alerta-suave text-alerta">
            <Hammer className="size-5" />
          </div>
          <CardTitle>Pantalla en construcción</CardTitle>
          <CardDescription>
            La API de {titulo.toLowerCase()} ya funciona; esta pantalla llega en los próximos pasos.
          </CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}
