import { Link } from "@tanstack/react-router";
import { CircleAlert, CircleCheck, TrendingUp, TriangleAlert } from "lucide-react";

import { useTableroListarAlertas } from "@/api/generado/tablero/tablero";
import type { Severidad } from "@/api/generado/modelos";
import { cn } from "@/lib/utils";

import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";

const ESTILO: Record<Severidad, { Icono: typeof CircleAlert; clase: string }> = {
  CRITICA: { Icono: CircleAlert, clase: "bg-[#fdecec] text-[#d93a3a]" },
  ATENCION: { Icono: TriangleAlert, clase: "bg-[#fdf3e1] text-[#b7791f]" },
  OPORTUNIDAD: { Icono: TrendingUp, clase: "bg-[#e6f5ec] text-[#1f9d55]" },
};

const ORDEN: Record<Severidad, number> = { CRITICA: 0, ATENCION: 1, OPORTUNIDAD: 2 };

export function Alertas({ className }: { className?: string }) {
  const { data, error, isPending } = useTableroListarAlertas();
  const alertas = [...(data ?? [])].sort((a, b) => ORDEN[a.severidad] - ORDEN[b.severidad]);
  return (
    <Tarjeta
      titulo="Alertas inteligentes"
      subtitulo="Asuntos que requieren acción"
      accion={
        alertas.length > 4 ? (
          <span className="shrink-0 rounded-full bg-muted px-3 py-1.5 text-xs">
            {alertas.length} en total
          </span>
        ) : undefined
      }
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : alertas.length === 0 ? (
        <SinDatos>
          <span className="flex flex-col items-center gap-2">
            <CircleCheck className="size-6 text-exito" aria-hidden="true" />
            Sin alertas pendientes.
          </span>
        </SinDatos>
      ) : (
        <ul className="mt-2.5 flex flex-1 flex-col justify-between">
          {alertas.slice(0, 4).map((a) => {
            const { Icono, clase } = ESTILO[a.severidad];
            return (
              <li key={`${a.tipo}-${a.titulo}`} className="flex items-start gap-3 border-t py-3">
                <span
                  aria-hidden="true"
                  className={cn(
                    "flex size-[34px] shrink-0 items-center justify-center rounded-[10px]",
                    clase,
                  )}
                >
                  <Icono className="size-4" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[13px] font-medium">{a.titulo}</span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">{a.detalle}</span>
                </span>
                <Link
                  to={a.enlace}
                  className="shrink-0 rounded-full bg-muted px-3 py-1.5 text-xs capitalize transition-colors hover:bg-secondary"
                >
                  {a.accion}
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Tarjeta>
  );
}
