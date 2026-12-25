import { Info } from "lucide-react";

import type { Estacionalidad as Datos } from "@/api/generado/modelos";
import { SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { cn } from "@/lib/utils";

import { calor, MESES_CORTOS, textoSobreCalor } from "./textos";

/** Bloque 4: en qué meses se vende cada categoría y cuándo conviene pedir. */
export function Estacionalidad({ d }: { d: Datos }) {
  return (
    <Tarjeta
      titulo="Temporadas"
      subtitulo="Índice de estacionalidad por categoría (100 = mes de mayor venta)"
    >
      {!d.confiable && (
        <p className="mt-3 flex items-start gap-2 rounded-xl bg-muted px-3.5 py-2.5 text-xs text-muted-foreground">
          <Info className="mt-px size-3.5 shrink-0" aria-hidden="true" />
          Con {d.meses_de_historia} {d.meses_de_historia === 1 ? "mes" : "meses"} de historia el
          índice es indicativo; requiere un año completo para ser concluyente.
        </p>
      )}
      {d.categorias.length === 0 ? (
        <SinDatos>Sin ventas suficientes para calcular la estacionalidad.</SinDatos>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[720px] border-separate border-spacing-1 text-center text-[11px]">
            <thead>
              <tr className="text-muted-foreground">
                <th scope="col" className="text-left font-medium">
                  Categoría
                </th>
                {MESES_CORTOS.map((m) => (
                  <th key={m} scope="col" className="font-medium">
                    {m}
                  </th>
                ))}
                <th scope="col" className="pl-2 text-left font-medium">
                  Reposición
                </th>
              </tr>
            </thead>
            <tbody>
              {d.categorias.map((c) => (
                <tr key={c.categoria}>
                  <th
                    scope="row"
                    className="pr-2 text-left text-[13px] font-normal whitespace-nowrap"
                  >
                    {c.categoria}
                  </th>
                  {c.indices.map((v, i) => {
                    const pico = i + 1 === c.mes_pico;
                    const pedir = i + 1 === c.pedir_en;
                    return (
                      <td
                        key={MESES_CORTOS[i]}
                        title={`${MESES_CORTOS[i] ?? ""}: ${String(v)}${pico ? " · mes pico" : ""}${pedir ? " · reposición" : ""}`}
                        style={{ background: calor(v) }}
                        className={cn(
                          "relative h-9 rounded-[8px] tabular-nums",
                          textoSobreCalor(v),
                          pico && "font-semibold ring-2 ring-[#13254a] dark:ring-white",
                        )}
                      >
                        {v}
                        {pedir && (
                          <span
                            aria-hidden="true"
                            className="absolute top-1 right-1 size-1.5 rounded-full bg-[#f2b544]"
                          />
                        )}
                      </td>
                    );
                  })}
                  <td className="pl-2 text-left text-[13px] whitespace-nowrap">
                    {MESES_CORTOS[c.pedir_en - 1]}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-[3px] ring-2 ring-[#13254a] dark:ring-white" />
              Mejor mes
            </span>
            <span className="flex items-center gap-1.5">
              <span className="size-1.5 rounded-full bg-[#f2b544]" />
              Reposición: dos meses antes del pico
            </span>
          </p>
        </div>
      )}
    </Tarjeta>
  );
}
