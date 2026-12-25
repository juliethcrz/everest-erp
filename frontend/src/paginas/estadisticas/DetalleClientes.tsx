import { useState } from "react";

import { useEstadisticasDetalleClientas } from "@/api/generado/estadisticas/estadisticas";
import type { OrdenClientas } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { CHIP_SEGMENTO, nombreDelSegmento } from "../clientes/segmentos";
import { cadaDias } from "./textos";

const ORDENES: { orden: OrdenClientas; nombre: string }[] = [
  { orden: "GANANCIA", nombre: "Ganancia" },
  { orden: "COMPRAS", nombre: "Compras" },
  { orden: "MARGEN", nombre: "Margen" },
  { orden: "DIAS_DE_PAGO", nombre: "Cómo pagan" },
];
const POR_PAGINA = 10;

/** El detalle de cada cliente en toda la historia, para ordenar y comparar. */
export function DetalleClientes() {
  const [orden, setOrden] = useState<OrdenClientas>("GANANCIA");
  const [pagina, setPagina] = useState(0);
  const consulta = useEstadisticasDetalleClientas(
    { orden, limite: POR_PAGINA, desplazamiento: pagina * POR_PAGINA },
    { query: { placeholderData: (p) => p } },
  );
  const d = consulta.data;
  const paginas = Math.max(1, Math.ceil((d?.total ?? 0) / POR_PAGINA));
  return (
    <Tarjeta
      titulo="Cliente por cliente"
      subtitulo="Toda la historia: lo que compra, lo que deja y cómo paga"
      accion={
        <div
          role="group"
          aria-label="Ordenar por"
          className="flex shrink-0 gap-0.5 overflow-x-auto rounded-full bg-muted p-1"
        >
          {ORDENES.map((o) => (
            <button
              key={o.orden}
              type="button"
              aria-pressed={orden === o.orden}
              onClick={() => {
                setOrden(o.orden);
                setPagina(0);
              }}
              className={cn(
                "h-8 shrink-0 rounded-full px-3 text-xs whitespace-nowrap text-muted-foreground",
                orden === o.orden && "bg-card font-medium text-foreground shadow-1",
              )}
            >
              {o.nombre}
            </button>
          ))}
        </div>
      }
    >
      {consulta.isPending ? (
        <Cargando />
      ) : !d ? (
        <ErrorDeCarga error={consulta.error} />
      ) : d.elementos.length === 0 ? (
        <SinDatos>Todavía no hay clientes con compras.</SinDatos>
      ) : (
        <>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[720px] border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Cliente</th>
                  <th scope="col">Grupo</th>
                  <th scope="col" className="text-right">
                    Ha comprado
                  </th>
                  <th scope="col" className="text-right">
                    Ganancia
                  </th>
                  <th scope="col" className="text-right">
                    Margen
                  </th>
                  <th scope="col" className="text-right">
                    Compras
                  </th>
                  <th scope="col">Vuelve</th>
                  <th scope="col">Paga en</th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5">
                {d.elementos.map((c) => (
                  <tr key={c.cliente_id}>
                    <td>
                      <span className="block">{c.nombre}</span>
                      {c.municipio && (
                        <span className="block text-xs text-muted-foreground">{c.municipio}</span>
                      )}
                    </td>
                    <td>
                      <span
                        className={cn(
                          "rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
                          CHIP_SEGMENTO[c.segmento],
                        )}
                      >
                        {nombreDelSegmento(c.segmento)}
                      </span>
                    </td>
                    <td className="text-right whitespace-nowrap">{pesos(c.ha_comprado)}</td>
                    <td className="text-right whitespace-nowrap">{pesos(c.ganancia)}</td>
                    <td className="text-right">{porcentaje(c.margen_pct, 0)}</td>
                    <td className="text-right">{c.compras}</td>
                    <td className="whitespace-nowrap text-muted-foreground">
                      {cadaDias(c.vuelve_cada_dias)}
                    </td>
                    <td className="whitespace-nowrap text-muted-foreground">
                      {c.paga_en_dias === null ? "De contado" : `${String(c.paga_en_dias)} días`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav
            aria-label="Páginas"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 text-[13px] text-muted-foreground"
          >
            <span>{d.total} clientes</span>
            <div className="flex gap-1.5">
              <button
                type="button"
                disabled={pagina === 0}
                onClick={() => {
                  setPagina((n) => n - 1);
                }}
                className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
              >
                Anterior
              </button>
              <span className="flex h-9 items-center px-2">
                {pagina + 1} de {paginas}
              </span>
              <button
                type="button"
                disabled={pagina + 1 >= paginas}
                onClick={() => {
                  setPagina((n) => n + 1);
                }}
                className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
              >
                Siguiente
              </button>
            </div>
          </nav>
        </>
      )}
    </Tarjeta>
  );
}
