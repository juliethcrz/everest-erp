import { useRouter } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";

import { useInteligenciaRecomendaciones } from "@/api/generado/inteligencia/inteligencia";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { PRIORIDAD } from "./textos";

/** Hallazgos del sistema ordenados por prioridad, cada uno con su acción. */
export function Recomendaciones() {
  const consulta = useInteligenciaRecomendaciones();
  const router = useRouter();
  const lista = consulta.data ?? [];
  return (
    <Tarjeta
      titulo="Recomendaciones priorizadas"
      subtitulo="Hallazgos de la semana con el dato que los sustenta"
    >
      {consulta.isPending ? (
        <Cargando />
      ) : consulta.error ? (
        <ErrorDeCarga error={consulta.error} />
      ) : lista.length === 0 ? (
        <SinDatos>Sin recomendaciones pendientes.</SinDatos>
      ) : (
        <ul className="mt-4 grid gap-2.5 md:grid-cols-2">
          {lista.map((r, i) => {
            const p = PRIORIDAD[r.prioridad];
            return (
              <li
                key={`${r.tipo}-${String(i)}`}
                className="relative flex overflow-hidden rounded-[16px] border"
              >
                <span aria-hidden="true" className={cn("w-1 shrink-0", p.barra)} />
                <div className="flex min-w-0 flex-1 flex-col gap-2 p-3.5">
                  <p className="flex flex-wrap items-center gap-2">
                    <span
                      className={cn("rounded-full px-2 py-0.5 text-[11px] font-medium", p.chip)}
                    >
                      {p.nombre}
                    </span>
                    {r.impacto !== null && (
                      <span className="text-[11px] text-muted-foreground">
                        Impacto estimado {pesos(r.impacto)}
                      </span>
                    )}
                  </p>
                  <p className="text-sm font-medium">{r.titulo}</p>
                  <p className="text-[13px] leading-snug text-muted-foreground">{r.dato}</p>
                  <button
                    type="button"
                    onClick={() => {
                      router.history.push(r.enlace);
                    }}
                    className="mt-auto inline-flex h-8 items-center gap-1.5 self-start rounded-full border bg-card px-3 text-xs font-medium hover:bg-muted"
                  >
                    {r.accion}
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Tarjeta>
  );
}
