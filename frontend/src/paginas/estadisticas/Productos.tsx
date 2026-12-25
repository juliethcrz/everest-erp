import { useState } from "react";

import { useEstadisticasProductosDelPeriodo } from "@/api/generado/estadisticas/estadisticas";
import type { OrdenProductos, Vista } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { puntos } from "./textos";

const ORDENES: { orden: OrdenProductos; nombre: string }[] = [
  { orden: "GANANCIA", nombre: "Utilidad" },
  { orden: "VENTAS", nombre: "Ventas" },
  { orden: "UNIDADES", nombre: "Unidades" },
  { orden: "MARGEN", nombre: "Margen" },
];

/** Bloques 5 y 8: qué productos y categorías dejan plata y cuánto se va en descuentos. */
export function Productos({ vista, mes }: { vista: Vista; mes: string }) {
  const [orden, setOrden] = useState<OrdenProductos>("GANANCIA");
  const consulta = useEstadisticasProductosDelPeriodo(
    { vista, mes, orden, limite: 10 },
    { query: { placeholderData: (p) => p } },
  );
  const d = consulta.data;
  if (consulta.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!d)
    return (
      <Tarjeta>
        <ErrorDeCarga error={consulta.error} />
      </Tarjeta>
    );

  const mayor = Math.max(1, ...d.categorias.map((c) => aNumero(c.participacion_ventas_pct)));
  const m = d.margen;
  const diferencia = aNumero(m.diferencia_puntos);

  return (
    <>
      <Tarjeta
        titulo="Ranking de productos"
        subtitulo="Top 10 del período según el criterio seleccionado"
        accion={
          <div
            role="group"
            aria-label="Ordenar por"
            className="flex shrink-0 gap-0.5 rounded-full bg-muted p-1"
          >
            {ORDENES.map((o) => (
              <button
                key={o.orden}
                type="button"
                aria-pressed={orden === o.orden}
                onClick={() => {
                  setOrden(o.orden);
                }}
                className={cn(
                  "h-8 rounded-full px-3 text-xs text-muted-foreground",
                  orden === o.orden && "bg-card font-medium text-foreground shadow-1",
                )}
              >
                {o.nombre}
              </button>
            ))}
          </div>
        }
      >
        {d.productos.length === 0 ? (
          <SinDatos>Sin ventas en el período seleccionado.</SinDatos>
        ) : (
          <>
            <div className="mt-4 hidden overflow-x-auto md:block">
              <table className="w-full border-separate border-spacing-0 text-[13px]">
                <thead>
                  <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                    <th scope="col">Producto</th>
                    <th scope="col" className="text-right">
                      Unidades
                    </th>
                    <th scope="col" className="text-right">
                      Ventas
                    </th>
                    <th scope="col" className="text-right">
                      Ganancia
                    </th>
                    <th scope="col" className="text-right">
                      Margen
                    </th>
                    <th scope="col" className="w-[22%]">
                      Participación en la utilidad
                    </th>
                  </tr>
                </thead>
                <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5">
                  {d.productos.map((p, i) => (
                    <tr key={p.producto_id}>
                      <td>
                        <span className="flex items-center gap-3">
                          <span className="w-4 text-right text-xs text-muted-foreground">
                            {i + 1}
                          </span>
                          <span>
                            <span className="block text-sm">{p.nombre}</span>
                            <span className="block text-xs text-muted-foreground">
                              {p.codigo} · {p.categoria}
                            </span>
                          </span>
                        </span>
                      </td>
                      <td className="text-right">{p.unidades}</td>
                      <td className="text-right whitespace-nowrap">{pesos(p.ventas)}</td>
                      <td className="text-right whitespace-nowrap">{pesos(p.ganancia)}</td>
                      <td className="text-right">{porcentaje(p.margen_pct, 1)}</td>
                      <td>
                        <span className="flex items-center gap-2">
                          <span
                            aria-hidden="true"
                            className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
                          >
                            <span
                              className="block h-full rounded-full bg-[#3dbe8b]"
                              style={{
                                width: `${String(Math.min(100, aNumero(p.participacion_ganancia_pct)))}%`,
                              }}
                            />
                          </span>
                          <span className="w-10 text-right text-xs">
                            {porcentaje(p.participacion_ganancia_pct, 0)}
                          </span>
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="mt-3 md:hidden">
              {d.productos.map((p, i) => (
                <li key={p.producto_id} className="flex items-center gap-3 border-t py-3">
                  <span className="w-4 text-right text-xs text-muted-foreground">{i + 1}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm">{p.nombre}</span>
                    <span className="block text-xs text-muted-foreground">
                      {p.unidades} u. · margen {porcentaje(p.margen_pct, 0)}
                    </span>
                  </span>
                  <span className="text-right">
                    <span className="block text-sm">{pesos(p.ganancia)}</span>
                    <span className="block text-[11px] text-muted-foreground">
                      de {pesos(p.ventas)}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Tarjeta>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
        <Tarjeta titulo="Por categoría" subtitulo="Participación en ventas y margen por categoría">
          {d.categorias.length === 0 ? (
            <SinDatos>Sin ventas en el período seleccionado.</SinDatos>
          ) : (
            <ul className="mt-3 flex flex-1 flex-col">
              {d.categorias.map((c) => (
                <li key={c.categoria} className="border-t py-2.5">
                  <div className="flex items-baseline gap-3 text-[13px]">
                    <span className="min-w-0 flex-1 truncate font-medium">{c.categoria}</span>
                    <span className="text-xs text-muted-foreground">
                      margen {porcentaje(c.margen_pct, 0)}
                    </span>
                    <span className="w-24 text-right whitespace-nowrap">{pesos(c.ventas)}</span>
                  </div>
                  <div className="mt-1.5 flex items-center gap-3">
                    <span
                      aria-hidden="true"
                      className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
                    >
                      <span
                        className="block h-full rounded-full bg-[#2e7cf6]"
                        style={{
                          width: `${String((aNumero(c.participacion_ventas_pct) / mayor) * 100)}%`,
                        }}
                      />
                    </span>
                    <span className="w-10 text-right text-[11px] text-muted-foreground">
                      {porcentaje(c.participacion_ventas_pct, 0)}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Tarjeta>

        <Tarjeta
          titulo="Impacto de los descuentos"
          subtitulo="Margen real frente al margen con precios de catálogo"
        >
          <div className="mt-4 grid grid-cols-2 gap-2.5">
            <div className="rounded-[14px] bg-muted px-3.5 py-3">
              <p className="text-[11px] text-muted-foreground">Con precios de catálogo</p>
              <p className="mt-1 text-2xl font-light">{porcentaje(m.margen_catalogo_pct, 1)}</p>
            </div>
            <div className="rounded-[14px] bg-muted px-3.5 py-3">
              <p className="text-[11px] text-muted-foreground">Margen real</p>
              <p className="mt-1 text-2xl font-light">{porcentaje(m.margen_real_pct, 1)}</p>
            </div>
          </div>
          <p className="mt-3 text-[13px]">
            Descuentos otorgados: <span className="font-medium">{pesos(m.descuentos)}</span>
            {diferencia !== 0 && (
              <>
                , con una reducción de{" "}
                <span className="font-medium text-[#c23030] dark:text-[#f19a9a]">
                  {puntos(String(Math.abs(diferencia)))?.replace("+", "")}
                </span>{" "}
                en el margen
              </>
            )}
            .
          </p>
          {m.por_categoria.length > 0 && (
            <ul className="mt-3 flex flex-col text-[13px]">
              {m.por_categoria.map((c) => (
                <li key={c.categoria} className="flex justify-between gap-3 border-t py-2">
                  <span>{c.categoria}</span>
                  <span className="whitespace-nowrap">{pesos(c.descuentos)}</span>
                </li>
              ))}
            </ul>
          )}
        </Tarjeta>
      </div>
    </>
  );
}
