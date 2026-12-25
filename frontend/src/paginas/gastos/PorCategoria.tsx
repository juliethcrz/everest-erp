import { SlidersHorizontal } from "lucide-react";

import type { CategoriaDelMes } from "@/api/generado/modelos";
import { SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { usoDelPresupuesto } from "./textos";

const BARRA = { verde: "bg-[#3dbe8b]", ambar: "bg-[#f2b544]", rojo: "bg-[#e0524f]" } as const;

/** Lo gastado por categoría contra lo presupuestado (RF-081). */
export function PorCategoria({
  filas,
  alPresupuestar,
  className,
}: {
  filas: CategoriaDelMes[];
  alPresupuestar?: () => void;
  className?: string;
}) {
  const mayor = Math.max(1, ...filas.map((f) => aNumero(f.real)));
  return (
    <Tarjeta
      titulo="En qué se va la plata"
      subtitulo="Lo gastado por categoría contra el presupuesto del mes"
      className={className}
      accion={
        alPresupuestar && (
          <button
            type="button"
            onClick={alPresupuestar}
            className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
          >
            <SlidersHorizontal className="size-3.5" aria-hidden="true" />
            Presupuesto
          </button>
        )
      }
    >
      {filas.length === 0 ? (
        <SinDatos>Todavía no hay gastos ni presupuesto en este mes.</SinDatos>
      ) : (
        <ul className="mt-3 flex flex-1 flex-col">
          {filas.map((f) => {
            const real = aNumero(f.real);
            const plan = f.presupuesto === null ? null : aNumero(f.presupuesto);
            const uso = usoDelPresupuesto(real, plan);
            return (
              <li key={f.categoria_id} className="border-t py-2.5">
                <div className="flex items-baseline gap-3 text-[13px]">
                  <span className="min-w-0 flex-1 truncate font-medium">{f.categoria}</span>
                  <span className="text-xs text-muted-foreground">
                    {porcentaje(f.participacion_pct, 0)}
                  </span>
                  <span className="w-24 text-right whitespace-nowrap">{pesos(real)}</span>
                </div>
                <div className="mt-1.5 flex items-center gap-3">
                  <span
                    aria-hidden="true"
                    className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
                  >
                    <span
                      className={cn(
                        "absolute inset-y-0 left-0 rounded-full",
                        uso ? BARRA[uso.tono] : "bg-[#2e7cf6]",
                      )}
                      style={{
                        width: `${String(uso ? Math.min(100, uso.pct) : (real / mayor) * 100)}%`,
                      }}
                    />
                  </span>
                  <span
                    className={cn(
                      "w-36 text-right text-[11px] whitespace-nowrap text-muted-foreground",
                      uso?.tono === "rojo" && "font-medium text-[#c23030] dark:text-[#f19a9a]",
                    )}
                  >
                    {plan === null
                      ? "sin presupuesto"
                      : uso && uso.tono === "rojo"
                        ? `se pasó ${pesos(real - plan)}`
                        : `${porcentaje(uso?.pct ?? 0, 0)} de ${pesos(plan)}`}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Tarjeta>
  );
}
