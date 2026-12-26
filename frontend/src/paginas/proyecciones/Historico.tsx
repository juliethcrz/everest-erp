import { ChevronRight } from "lucide-react";
import { useState } from "react";

import type { EstadoDeResultados } from "@/api/generado/modelos";
import { useProyeccionesEstadoDeResultados } from "@/api/generado/proyecciones/proyecciones";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { EstadoDelMes } from "./EstadoDelMes";
import { contable, mesYAnio } from "./textos";

const MESES = 12;

const etiqueta = (e: EstadoDeResultados) =>
  e.mes.length === 4 ? `Año ${e.mes} a la fecha` : mesYAnio(e.mes);

/** Los estados de resultados de los últimos 12 meses: cada fila abre el estado completo. */
export function Historico() {
  const consulta = useProyeccionesEstadoDeResultados({ meses: MESES });
  const [abierto, setAbierto] = useState<EstadoDeResultados | null>(null);
  const d = consulta.data;
  const meses = d ? [...d.meses].reverse() : [];
  const rojo = (v: string) => aNumero(v) < 0 && "text-[#c23030] dark:text-destructive";

  return (
    <Tarjeta
      titulo="Estados de resultados por mes"
      subtitulo="Cifras reales sin IVA, presentación por función. Seleccione un mes para ver el estado completo."
    >
      {consulta.isPending ? (
        <Cargando />
      ) : !d ? (
        <ErrorDeCarga error={consulta.error} />
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-right text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:first-child]:text-left [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Mes</th>
                  <th scope="col">Ingresos netos</th>
                  <th scope="col">Costo de ventas</th>
                  <th scope="col">Utilidad bruta</th>
                  <th scope="col">Margen bruto</th>
                  <th scope="col">Gastos operacionales</th>
                  <th scope="col">Utilidad operacional</th>
                  <th scope="col">Antes de impuestos</th>
                  <th scope="col">
                    <span className="sr-only">Ver</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:text-right [&_td]:whitespace-nowrap [&_td:first-child]:text-left">
                {[...meses, d.acumulado_del_anio].map((e) => {
                  const total = e === d.acumulado_del_anio;
                  const gastos = aNumero(e.gastos_de_administracion) + aNumero(e.gastos_de_ventas);
                  return (
                    <tr
                      key={e.mes}
                      tabIndex={0}
                      onClick={() => {
                        setAbierto(e);
                      }}
                      onKeyDown={(ev) => {
                        if (ev.key === "Enter") setAbierto(e);
                      }}
                      className={cn(
                        "cursor-pointer hover:bg-muted/60 focus-visible:bg-muted/60 focus-visible:outline-none",
                        total && "font-medium [&_td]:border-t-2 [&_td]:border-b-0",
                      )}
                    >
                      <td>
                        {etiqueta(e)}
                        <span className="block text-[11px] font-normal text-muted-foreground">
                          {e.en_curso && !total ? "En curso · " : ""}
                          {e.numero_ventas} ventas
                        </span>
                      </td>
                      <td>{pesos(e.ingresos_netos)}</td>
                      <td className="text-muted-foreground">{contable(e.costo_de_ventas, true)}</td>
                      <td>{pesos(e.utilidad_bruta)}</td>
                      <td>{porcentaje(e.margen_bruto_pct)}</td>
                      <td className="text-muted-foreground">{contable(gastos, true)}</td>
                      <td className={cn(rojo(e.utilidad_operacional))}>
                        {contable(e.utilidad_operacional)}
                      </td>
                      <td className={cn("font-medium", rojo(e.utilidad_antes_de_impuestos))}>
                        {contable(e.utilidad_antes_de_impuestos)}
                      </td>
                      <td>
                        <ChevronRight
                          className="ml-auto size-4 text-muted-foreground"
                          aria-hidden="true"
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <ul className="mt-3 md:hidden">
            {[...meses, d.acumulado_del_anio].map((e) => (
              <li key={e.mes} className="border-t">
                <button
                  type="button"
                  onClick={() => {
                    setAbierto(e);
                  }}
                  className="flex w-full items-center gap-3 py-3 text-left text-[13px]"
                >
                  <span className="min-w-0 flex-1">
                    <span className="font-medium">{etiqueta(e)}</span>
                    <span className="block text-[11px] text-muted-foreground">
                      Ingresos netos {pesos(e.ingresos_netos)} · margen{" "}
                      {porcentaje(e.margen_bruto_pct)}
                    </span>
                  </span>
                  <span className={cn("font-medium", rojo(e.utilidad_antes_de_impuestos))}>
                    {contable(e.utilidad_antes_de_impuestos)}
                  </span>
                  <ChevronRight className="size-4 text-muted-foreground" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      {abierto && (
        <EstadoDelMes
          estado={abierto}
          alCerrar={() => {
            setAbierto(null);
          }}
        />
      )}
    </Tarjeta>
  );
}
