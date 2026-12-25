import { useState } from "react";

import { useEstadisticasInventario } from "@/api/generado/estadisticas/estadisticas";
import type { TramoAntiguedad } from "@/api/generado/modelos";
import {
  Cargando,
  ErrorDeCarga,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { ROTACION, TRAMO } from "./textos";

const COLOR_TRAMO: Record<TramoAntiguedad, string> = {
  MENOS_DE_30: "bg-[#3dbe8b]",
  DE_30_A_90: "bg-[#f2b544]",
  MAS_DE_90: "bg-[#e0524f]",
};
const VISIBLES = 8;

/** Bloque 6: qué tan rápido sale lo que hay en bodega y cuánta plata está quieta. */
export function Rotacion() {
  const consulta = useEstadisticasInventario();
  const [todos, setTodos] = useState(false);
  const d = consulta.data;
  return (
    <Tarjeta
      titulo="Rotación del inventario"
      subtitulo="Velocidad de salida del inventario, valorizado al costo real de cada lote"
    >
      {consulta.isPending ? (
        <Cargando />
      ) : !d ? (
        <ErrorDeCarga error={consulta.error} />
      ) : d.productos.length === 0 ? (
        <SinDatos>Sin inventario registrado.</SinDatos>
      ) : (
        <>
          <div className="mt-4">
            <Mosaicos
              items={[
                {
                  titulo: "Valor en bodega",
                  valor: pesos(d.valor_total),
                  valorCorto: pesosCortos(d.valor_total),
                },
                {
                  titulo: "Sin rotación",
                  valor: `${String(d.productos_que_no_rotan)} productos`,
                  valorCorto: String(d.productos_que_no_rotan),
                  tono: d.productos_que_no_rotan ? "malo" : "neutro",
                },
                {
                  titulo: "Inventario inmovilizado",
                  valor: pesos(d.valor_que_no_rota),
                  valorCorto: pesosCortos(d.valor_que_no_rota),
                  tono: aNumero(d.valor_que_no_rota) ? "malo" : "neutro",
                },
              ]}
            />
          </div>
          <p className="mt-4 text-xs font-medium">Antigüedad del inventario</p>
          <div
            role="img"
            aria-label={d.por_antiguedad
              .map((t) => `${TRAMO[t.tramo]}: ${porcentaje(t.participacion_pct, 0)}`)
              .join(", ")}
            className="mt-2 flex h-3 overflow-hidden rounded-full bg-muted"
          >
            {d.por_antiguedad.map((t) => (
              <span
                key={t.tramo}
                className={COLOR_TRAMO[t.tramo]}
                style={{ width: `${String(aNumero(t.participacion_pct))}%` }}
              />
            ))}
          </div>
          <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-muted-foreground">
            {d.por_antiguedad.map((t) => (
              <li key={t.tramo} className="flex items-center gap-1.5">
                <span className={cn("size-2.5 rounded-[3px]", COLOR_TRAMO[t.tramo])} />
                {TRAMO[t.tramo]} · {pesosCortos(t.valor)} ({porcentaje(t.participacion_pct, 0)})
              </li>
            ))}
          </ul>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[640px] border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Producto</th>
                  <th scope="col" className="text-right">
                    Existencias
                  </th>
                  <th scope="col" className="text-right">
                    Ventas 90 días
                  </th>
                  <th scope="col" className="text-right">
                    Cobertura
                  </th>
                  <th scope="col" className="text-right">
                    Inmovilizado
                  </th>
                  <th scope="col">Estado</th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5">
                {(todos ? d.productos : d.productos.slice(0, VISIBLES)).map((p) => (
                  <tr key={p.producto_id}>
                    <td>
                      <span className="block">{p.nombre}</span>
                      <span className="block text-xs text-muted-foreground">{p.categoria}</span>
                    </td>
                    <td className="text-right whitespace-nowrap">
                      {p.stock} u.
                      <span className="block text-xs text-muted-foreground">{pesos(p.valor)}</span>
                    </td>
                    <td className="text-right">{p.vendidas_90_dias}</td>
                    <td className="text-right whitespace-nowrap">
                      {p.dias_de_inventario === null ? "—" : `${String(p.dias_de_inventario)} días`}
                    </td>
                    <td
                      className={cn(
                        "text-right whitespace-nowrap",
                        aNumero(p.inventario_inmovilizado) > 0 &&
                          "text-[#c23030] dark:text-[#f19a9a]",
                      )}
                    >
                      {aNumero(p.inventario_inmovilizado) > 0
                        ? pesos(p.inventario_inmovilizado)
                        : "—"}
                    </td>
                    <td>
                      <span
                        className={cn(
                          "rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
                          ROTACION[p.estado].chip,
                        )}
                      >
                        {ROTACION[p.estado].nombre}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {d.productos.length > VISIBLES && (
            <button
              type="button"
              onClick={() => {
                setTodos((t) => !t);
              }}
              className="mt-3 h-9 self-start rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
            >
              {todos ? "Ver menos" : `Ver los ${String(d.productos.length)} productos`}
            </button>
          )}
        </>
      )}
    </Tarjeta>
  );
}
