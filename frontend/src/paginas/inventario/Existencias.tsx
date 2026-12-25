import { ChevronDown, Search } from "lucide-react";
import { Fragment, useState } from "react";

import type {
  FiltroExistencias,
  PaginaExistencias,
  ProductoEnBodega,
} from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { DetalleProducto } from "./DetalleProducto";
import { ESTADO, PESTANAS, haceCuanto, nivelDeStock } from "./textos";

export interface Filtros {
  buscar: string;
  categoria: string;
  filtro: FiltroExistencias | "";
  pagina: number;
}

interface Props {
  sedeId: string;
  filtros: Filtros;
  alCambiar: (cambios: Partial<Filtros>) => void;
  categorias: { id: string; nombre: string }[];
  datos: PaginaExistencias | undefined;
  porPagina: number;
  cargando: boolean;
  error: unknown;
  alAjustar?: (p: ProductoEnBodega) => void;
}

const CAMPO =
  "h-10 rounded-full border bg-card px-3.5 text-[13px] outline-none focus-visible:border-primary";

function Chip({ p }: { p: ProductoEnBodega }) {
  return (
    <span className="inline-flex flex-wrap gap-1">
      <span
        className={cn(
          "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
          ESTADO[p.estado].chip,
        )}
      >
        {ESTADO[p.estado].nombre}
      </span>
      {p.sin_ventas && (
        <span className="inline-flex rounded-full bg-[#f1ecfe] px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-[#6b4fd8] dark:bg-[#8b7cf6]/15 dark:text-[#b7abfa]">
          Sin ventas
        </span>
      )}
    </span>
  );
}

function Stock({ p }: { p: ProductoEnBodega }) {
  const nivel = nivelDeStock(p.cantidad, p.stock_minimo);
  const color =
    p.estado === "AGOTADO" ? "bg-[#e0524f]" : p.estado === "BAJO" ? "bg-[#f2b544]" : "bg-[#3dbe8b]";
  return (
    <span className="inline-flex w-full max-w-[120px] flex-col gap-1">
      <span className="text-sm whitespace-nowrap">
        {p.cantidad} <span className="text-xs text-muted-foreground">/ mín. {p.stock_minimo}</span>
      </span>
      <span aria-hidden="true" className="h-1.5 overflow-hidden rounded-full bg-muted">
        <span
          className={cn("block h-full rounded-full", color)}
          style={{ width: `${String(nivel)}%` }}
        />
      </span>
    </span>
  );
}

const nombreDe = (p: ProductoEnBodega) => [p.nombre, p.detalle].filter(Boolean).join(" · ");

/** La tarjeta de existencias: buscador, categoría, pestañas por estado, tabla (o lista) y páginas. */
export function Existencias(p: Props) {
  const { filtros, alCambiar, datos, porPagina } = p;
  const [abierta, setAbierta] = useState<string | null>(null);
  const alternar = (id: string) => {
    setAbierta((a) => (a === id ? null : id));
  };
  const elementos = datos?.elementos;
  const veCostos = elementos?.some((e) => e.valor !== null) ?? false;
  const total = datos?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / porPagina));
  const hayFiltros = filtros.buscar !== "" || filtros.categoria !== "" || filtros.filtro !== "";
  const columnas = veCostos ? 9 : 7;

  return (
    <Tarjeta
      titulo="Existencias"
      subtitulo="Existencias de la sede y su estado frente al stock mínimo"
    >
      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        <label className={cn(CAMPO, "flex min-w-[200px] flex-1 items-center gap-2")}>
          <Search className="size-4 text-muted-foreground" aria-hidden="true" />
          <span className="sr-only">Buscar productos</span>
          <input
            type="search"
            value={filtros.buscar}
            placeholder="Producto, código o SKU…"
            onChange={(e) => {
              alCambiar({ buscar: e.target.value, pagina: 0 });
            }}
            className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
          />
        </label>
        {p.categorias.length > 0 && (
          <label className="contents">
            <span className="sr-only">Categoría</span>
            <select
              value={filtros.categoria}
              onChange={(e) => {
                alCambiar({ categoria: e.target.value, pagina: 0 });
              }}
              className={CAMPO}
            >
              <option value="">Todas las categorías</option>
              {p.categorias.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
          </label>
        )}
        {hayFiltros && (
          <button
            type="button"
            onClick={() => {
              alCambiar({ buscar: "", categoria: "", filtro: "", pagina: 0 });
            }}
            className="px-1.5 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
          >
            Limpiar
          </button>
        )}
      </div>

      <div
        role="group"
        aria-label="Estado del stock"
        className="mt-3.5 flex max-w-full gap-0.5 self-start overflow-x-auto rounded-full bg-muted p-1"
      >
        {[
          { filtro: "" as const, nombre: "Todos", n: datos?.todos ?? 0 },
          ...PESTANAS.map((t) => ({ ...t, n: datos?.conteos[t.filtro] ?? 0 })),
        ].map((t) => {
          const activa = filtros.filtro === t.filtro;
          return (
            <button
              key={t.nombre}
              type="button"
              aria-pressed={activa}
              onClick={() => {
                alCambiar({ filtro: t.filtro, pagina: 0 });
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
      ) : !elementos?.length ? (
        <SinDatos>
          {hayFiltros
            ? "Ningún producto coincide con los filtros."
            : "Sin productos en el catálogo."}
        </SinDatos>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Producto</th>
                  <th scope="col" className="hidden xl:table-cell">
                    Categoría
                  </th>
                  <th scope="col">Stock</th>
                  <th scope="col" className="text-right">
                    Precio
                  </th>
                  {veCostos && (
                    <th scope="col" className="hidden text-right xl:table-cell">
                      Costo prom.
                    </th>
                  )}
                  {veCostos && (
                    <th scope="col" className="text-right">
                      Valor
                    </th>
                  )}
                  <th scope="col" className="hidden text-right lg:table-cell">
                    Vendidas 30 d
                  </th>
                  <th scope="col">Estado</th>
                  <th scope="col">
                    <span className="sr-only">Detalle</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:align-middle">
                {elementos.map((e) => {
                  const abre = abierta === e.variante_id;
                  return (
                    <Fragment key={e.variante_id}>
                      <tr className={cn(abre && "bg-[#f7f9fe] dark:bg-white/[0.03]")}>
                        <td>
                          <button
                            type="button"
                            aria-expanded={abre}
                            onClick={() => {
                              alternar(e.variante_id);
                            }}
                            className="text-left"
                          >
                            <span className="block text-sm font-medium hover:underline">
                              {nombreDe(e)}
                            </span>
                            <span className="block text-xs text-muted-foreground">{e.sku}</span>
                          </button>
                        </td>
                        <td className="hidden text-muted-foreground xl:table-cell">
                          {e.categoria}
                        </td>
                        <td>
                          <Stock p={e} />
                        </td>
                        <td className="text-right whitespace-nowrap">{pesos(e.precio)}</td>
                        {veCostos && (
                          <td className="hidden text-right whitespace-nowrap xl:table-cell">
                            {e.costo_promedio === null ? "—" : pesos(e.costo_promedio)}
                          </td>
                        )}
                        {veCostos && (
                          <td className="text-right whitespace-nowrap">
                            {e.valor === null ? "—" : pesos(e.valor)}
                          </td>
                        )}
                        <td className="hidden text-right lg:table-cell">{e.vendidas_30_dias}</td>
                        <td>
                          <Chip p={e} />
                        </td>
                        <td className="text-right">
                          <button
                            type="button"
                            aria-label={`${abre ? "Cerrar" : "Ver"} el detalle de ${nombreDe(e)}`}
                            aria-expanded={abre}
                            onClick={() => {
                              alternar(e.variante_id);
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
                          <td colSpan={columnas} className="bg-[#f7f9fe] dark:bg-white/[0.03]">
                            <DetalleProducto
                              producto={e}
                              sedeId={p.sedeId}
                              alAjustar={p.alAjustar}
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
            {elementos.map((e) => {
              const abre = abierta === e.variante_id;
              return (
                <li key={e.variante_id} className="border-t py-3.5">
                  <button
                    type="button"
                    aria-expanded={abre}
                    onClick={() => {
                      alternar(e.variante_id);
                    }}
                    className="flex w-full items-start justify-between gap-3 text-left"
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{nombreDe(e)}</span>
                      <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                        {pesos(e.precio)} · {haceCuanto(e.ultima_venta)}
                      </span>
                      <span className="mt-1.5 block">
                        <Chip p={e} />
                      </span>
                    </span>
                    <span className="shrink-0 text-right">
                      <span className="block text-[17px]">{e.cantidad}</span>
                      <span className="block text-[11px] text-muted-foreground">
                        mín. {e.stock_minimo}
                      </span>
                    </span>
                  </button>
                  {abre && (
                    <div className="mt-3 rounded-[14px] bg-[#f7f9fe] p-3 dark:bg-white/[0.03]">
                      <DetalleProducto producto={e} sedeId={p.sedeId} alAjustar={p.alAjustar} />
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
              {Math.min((filtros.pagina + 1) * porPagina, total)} de {total} productos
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
