import { ChevronDown, Search } from "lucide-react";
import { Fragment, useState } from "react";

import type { ClienteListado, SegmentoRFM } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { iniciales } from "@/lib/texto";
import { cn } from "@/lib/utils";

import { Ficha } from "./Ficha";
import { CHIP_SEGMENTO, SEGMENTOS, nombreDelSegmento, ultimaVez } from "./segmentos";

export interface Filtros {
  buscar: string;
  segmento: SegmentoRFM | "";
  pagina: number;
}

interface Props {
  filtros: Filtros;
  alCambiar: (c: Partial<Filtros>) => void;
  datos: { elementos: ClienteListado[]; total: number } | undefined;
  conteos: Partial<Record<SegmentoRFM, number>> | undefined;
  totalActivos: number;
  porPagina: number;
  cargando: boolean;
  error: unknown;
  puedeEditar: boolean;
  puedeCupo: boolean;
}

function Fidelidad({ puntaje }: { puntaje: number | null }) {
  if (puntaje === null) return <span className="text-xs text-muted-foreground">—</span>;
  const color = puntaje >= 70 ? "bg-[#3dbe8b]" : puntaje >= 40 ? "bg-[#f2b544]" : "bg-[#e0524f]";
  return (
    <span className="inline-flex items-center gap-2" title={`Fidelidad ${String(puntaje)} de 100`}>
      <span aria-hidden="true" className="h-1.5 w-14 overflow-hidden rounded-full bg-muted">
        <span
          className={cn("block h-full rounded-full", color)}
          style={{ width: `${String(puntaje)}%` }}
        />
      </span>
      <span className="text-xs">{puntaje}</span>
    </span>
  );
}

/** El directorio: buscar, filtrar por segmento y abrir la ficha de cada cliente. */
export function Directorio(p: Props) {
  const { filtros, alCambiar, datos, porPagina } = p;
  const [abierto, setAbierto] = useState<string | null>(null);
  const alternar = (id: string) => {
    setAbierto((a) => (a === id ? null : id));
  };
  const total = datos?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / porPagina));
  const pestanas = [
    { clave: "" as const, nombre: "Todos", n: p.totalActivos },
    ...SEGMENTOS.map((s) => ({ clave: s.clave, nombre: s.nombre, n: p.conteos?.[s.clave] ?? 0 })),
  ];

  return (
    <Tarjeta titulo="Directorio" subtitulo="Ordenado por valor acumulado de compras">
      <label className="mt-4 flex h-10 items-center gap-2 rounded-full border bg-card px-3.5 text-[13px] focus-within:border-primary">
        <Search className="size-4 text-muted-foreground" aria-hidden="true" />
        <span className="sr-only">Buscar clientes</span>
        <input
          type="search"
          value={filtros.buscar}
          placeholder="Nombre, documento o celular…"
          onChange={(e) => {
            alCambiar({ buscar: e.target.value, pagina: 0 });
          }}
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
        />
      </label>
      <div
        role="group"
        aria-label="Segmento"
        className="mt-3 flex max-w-full gap-0.5 self-start overflow-x-auto rounded-full bg-muted p-1"
      >
        {pestanas.map((t) => {
          const activa = filtros.segmento === t.clave;
          return (
            <button
              key={t.nombre}
              type="button"
              aria-pressed={activa}
              onClick={() => {
                alCambiar({ segmento: t.clave, pagina: 0 });
              }}
              className={cn(
                "flex h-9 shrink-0 items-center gap-1.5 rounded-full px-3.5 text-[13px] whitespace-nowrap text-muted-foreground",
                activa && "bg-card font-medium text-foreground shadow-1",
              )}
            >
              {t.nombre}
              <span
                className={cn(
                  "rounded-full px-1.5 text-[11px]",
                  activa ? "bg-foreground text-background" : "bg-border text-foreground/70",
                )}
              >
                {t.n}
              </span>
            </button>
          );
        })}
      </div>

      {p.cargando ? (
        <Cargando />
      ) : p.error ? (
        <ErrorDeCarga error={p.error} />
      ) : !datos?.elementos.length ? (
        <SinDatos>
          {filtros.buscar || filtros.segmento
            ? "Ningún cliente coincide con la búsqueda."
            : "Sin clientes registrados."}
        </SinDatos>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Cliente</th>
                  <th scope="col">Segmento</th>
                  <th scope="col" className="text-right">
                    Compras
                  </th>
                  <th scope="col" className="text-right">
                    Ha comprado
                  </th>
                  <th scope="col">Última compra</th>
                  <th scope="col" className="hidden xl:table-cell">
                    Fidelidad
                  </th>
                  <th scope="col">
                    <span className="sr-only">Ficha</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:align-middle">
                {datos.elementos.map((c) => {
                  const abre = abierto === c.id;
                  return (
                    <Fragment key={c.id}>
                      <tr className={cn(abre && "bg-[#f7f9fe] dark:bg-white/[0.03]")}>
                        <td>
                          <button
                            type="button"
                            aria-expanded={abre}
                            onClick={() => {
                              alternar(c.id);
                            }}
                            className="flex items-center gap-3 text-left"
                          >
                            <span
                              aria-hidden="true"
                              className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#13254a] text-xs font-semibold text-white"
                            >
                              {iniciales(c.nombre)}
                            </span>
                            <span>
                              <span className="block text-sm font-medium hover:underline">
                                {c.nombre}
                              </span>
                              <span className="block text-xs text-muted-foreground">
                                {[c.celular, c.ubicacion?.municipio].filter(Boolean).join(" · ")}
                              </span>
                            </span>
                          </button>
                        </td>
                        <td>
                          <span
                            className={cn(
                              "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
                              CHIP_SEGMENTO[c.segmento],
                            )}
                          >
                            {nombreDelSegmento(c.segmento)}
                          </span>
                        </td>
                        <td className="text-right">{c.numero_compras}</td>
                        <td className="text-right text-sm whitespace-nowrap">
                          {pesos(c.total_comprado)}
                        </td>
                        <td className="whitespace-nowrap text-muted-foreground">
                          {ultimaVez(c.ultima_compra)}
                        </td>
                        <td className="hidden xl:table-cell">
                          <Fidelidad puntaje={c.puntaje_fidelidad} />
                        </td>
                        <td className="text-right">
                          <button
                            type="button"
                            aria-label={`${abre ? "Cerrar" : "Ver"} la ficha de ${c.nombre}`}
                            aria-expanded={abre}
                            onClick={() => {
                              alternar(c.id);
                            }}
                            className="inline-flex size-8 items-center justify-center rounded-full bg-muted hover:bg-secondary"
                          >
                            <ChevronDown
                              className={cn("size-4 transition-transform", abre && "rotate-180")}
                              aria-hidden="true"
                            />
                          </button>
                        </td>
                      </tr>
                      {abre && (
                        <tr>
                          <td colSpan={7} className="bg-[#f7f9fe] dark:bg-white/[0.03]">
                            <Ficha
                              clienteId={c.id}
                              puedeEditar={p.puedeEditar}
                              puedeCupo={p.puedeCupo}
                            />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>

          <ul className="mt-3 md:hidden">
            {datos.elementos.map((c) => {
              const abre = abierto === c.id;
              return (
                <li key={c.id} className="border-t py-3.5">
                  <button
                    type="button"
                    aria-expanded={abre}
                    onClick={() => {
                      alternar(c.id);
                    }}
                    className="flex w-full items-center gap-3 text-left"
                  >
                    <span
                      aria-hidden="true"
                      className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#13254a] text-xs font-semibold text-white"
                    >
                      {iniciales(c.nombre)}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{c.nombre}</span>
                      <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                        {ultimaVez(c.ultima_compra)}
                        {c.numero_compras > 0 && ` · ${String(c.numero_compras)} compras`}
                      </span>
                    </span>
                    <span className="shrink-0 text-right">
                      <span className="block text-[15px]">{pesos(c.total_comprado)}</span>
                      <span
                        className={cn(
                          "mt-1 inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium",
                          CHIP_SEGMENTO[c.segmento],
                        )}
                      >
                        {nombreDelSegmento(c.segmento)}
                      </span>
                    </span>
                  </button>
                  {abre && (
                    <div className="mt-3 rounded-[14px] bg-[#f7f9fe] p-3 dark:bg-white/[0.03]">
                      <Ficha clienteId={c.id} puedeEditar={p.puedeEditar} puedeCupo={p.puedeCupo} />
                    </div>
                  )}
                </li>
              );
            })}
          </ul>

          <nav
            aria-label="Páginas"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 text-[13px] text-muted-foreground"
          >
            <span>
              Mostrando {filtros.pagina * porPagina + 1}–
              {Math.min((filtros.pagina + 1) * porPagina, total)} de {total} clientes
            </span>
            <div className="flex gap-1.5">
              <button
                type="button"
                disabled={filtros.pagina === 0}
                onClick={() => {
                  alCambiar({ pagina: filtros.pagina - 1 });
                }}
                className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
              >
                Anterior
              </button>
              <span className="flex h-9 items-center px-2">
                {filtros.pagina + 1} de {paginas}
              </span>
              <button
                type="button"
                disabled={filtros.pagina + 1 >= paginas}
                onClick={() => {
                  alCambiar({ pagina: filtros.pagina + 1 });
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
