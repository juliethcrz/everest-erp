import { LayoutDashboard } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/componentes/ui/card";
import { saludo } from "@/lib/texto";
import { useSesion } from "@/sesion/useSesion";

export function Inicio() {
  const { usuario } = useSesion();
  const nombre = usuario?.nombre.split(" ")[0] ?? "";

  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">
        {saludo(new Date().getHours())}, {nombre}
      </h1>
      <p className="mt-1 text-muted-foreground">Este es el resumen de tu negocio.</p>
      <Card className="mt-8">
        <CardHeader>
          <div className="mb-2 flex size-10 items-center justify-center rounded-lg bg-secondary text-primary">
            <LayoutDashboard className="size-5" />
          </div>
          <CardTitle>El tablero llega en el siguiente paso</CardTitle>
          <CardDescription>
            Aquí van los indicadores del mes, la meta, el flujo de caja y las alertas del día.
          </CardDescription>
        </CardHeader>
        <CardContent />
      </Card>
    </div>
  );
}
