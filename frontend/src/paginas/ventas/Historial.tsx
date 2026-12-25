import { CalendarDays, ChevronDown, Search } from "lucide-react";
import { Fragment, useState } from "react";

import type {
  MedioPago,
  PanoramaVentas,
  SituacionVenta,
  VentaResumen,
} from "@/api/generado/modelos";
import {
  Mosaicos,
  SinDatos,
  Tarjeta,
  ErrorDeCarga,
  Cargando,
} from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { DetalleVenta } from "./DetalleVenta";
import { PESTANAS, SITUACION, diaCorto, nombreDelMedio } from "./textos";

export interface Filtros {
  mes: string;
  buscar: string;
  medio: MedioPago | "";
  pestana: SituacionVenta | "";
  pagina: number;
}

interface Props {
  filtros: Filtros;
  alCambiar: (cambios: Partial<Filtros>) => void;
  panorama: PanoramaVentas | undefined;
  ventas: VentaResumen[] | undefined;
  total: number;
  porPagina: number;
  cargando: boolean;
  error: unknown;
  veCostos: boolean;
  className?: string;
}

const MEDIOS: MedioPago[] = ["EFECTIVO", "NEQUI", "DAVIPLATA", "TRANSFERENCIA", "TARJETA"];
const CAMPO =
  "h-10 rounded-full border bg-card px-3.5 text-[13px] outline-none focus-visible:border-primary";

function Chip({ situacion }: { situacion: SituacionVenta }) {
  const s = SITUACION[situacion];
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        s.chip,
      )}
    >
      {s.nombre}
    </span>
  );
}

function Productos({
  venta,
  abierta,
  alAlternar,
}: {
  venta: VentaResumen;
  abierta: boolean;
  alAlternar: () => void;
}) {
  return (
    <button
      type="button"
      aria-expanded={abierta}
      onClick={alAlternar}
      className="inline-flex max-w-full items-center gap-1.5 text-left font-medium text-[#2563d9] hover:underline dark:text-[#8db6fa]"
    >
      <ChevronDown
        className={cn("size-3.5 shrink-0 transition-transform", abierta && "rotate-180")}
        aria-hidden="true"
      />
      <span className="truncate">
        {venta.lineas > 1 ? `${String(venta.lineas)} productos` : venta.producto}
      </span>
    </button>
  );
}

/** La tarjeta del historial: filtros, pestañas, totales, la tabla (o la lista en celular) y páginas. */
export function Historial(p: Props) {
  const { filtros, alCambiar, panorama, ventas, total, porPagina } = p;
  const [abierta, setAbierta] = useState<string | null>(null);
  const alternar = (id: string) => {
    setAbierta((a) => (a === id ? null : id));
  };
  const paginas = Math.max(1, Math.ceil(total / porPagina));
  const conteo = (s: SituacionVenta) => panorama?.conteos[s] ?? 0;
  const todas = PESTANAS.reduce((suma, s) => suma + conteo(s), 0);
  const hayFiltros = filtros.buscar !== "" || filtros.medio !== "" || filtros.pestana !== "";
  const columnas = p.veCostos ? 11 : 9;

  return (
    <Tarjeta
      titulo="Historial de ventas"
      subtitulo="Ordenado de la más reciente a la más antigua"
      className={p.className}
    >
      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        <label className={cn(CAMPO, "flex items-center gap-2")}>
          <CalendarDays className="size-4 text-muted-foreground" aria-hidden="true" />
          <span className="sr-only">Mes</span>
          <input
            type="month"
            value={filtros.mes}
            onChange={(e) => {
              alCambiar({ mes: e.target.value, pagina: 0 });
            }}
            className="bg-transparent outline-none"
          />
        </label>
        <label className={cn(CAMPO, "flex min-w-[200px] flex-1 items-center gap-2")}>
          <Search className="size-4 text-muted-foreground" aria-hidden="true" />
          <span className="sr-only">Buscar ventas</span>
          <input
            type="search"
            value={filtros.buscar}
            placeholder="Cliente, producto o número…"
            onChange={(e) => {
              alCambiar({ buscar: e.target.value, pagina: 0 });
            }}
            className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
          />
        </label>
        <label className="contents">
          <span className="sr-only">Medio de pago</span>
          <select
            value={filtros.medio}
            onChange={(e) => {
              alCambiar({ medio: e.target.value as MedioPago | "", pagina: 0 });
            }}
            className={CAMPO}
          >
            <option value="">Todos los medios</option>
            {MEDIOS.map((m) => (
              <option key={m} value={m}>
                {nombreDelMedio(m)}
              </option>
            ))}
          </select>
        </label>
        {hayFiltros && (
          <button
            type="button"
            onClick={() => {
              alCambiar({ buscar: "", medio: "", pestana: "", pagina: 0 });
            }}
            className="px-1.5 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
          >
            Limpiar
          </button>
        )}
      </div>

      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Situación del cobro"
          className="flex max-w-full gap-0.5 overflow-x-auto rounded-full bg-muted p-1"
        >
          {(
            [
              ["", "Todas", todas],
              ...PESTANAS.map((s) => [s, SITUACION[s].pestana, conteo(s)]),
            ] as [SituacionVenta | "", string, number][]
          ).map(([valor, texto, n]) => {
            const activa = filtros.pestana === valor;
            return (
              <button
                key={texto}
                type="button"
                aria-pressed={activa}
                onClick={() => {
                  alCambiar({ pestana: valor, pagina: 0 });
                }}
                className={cn(
                  "flex h-9 shrink-0 items-center gap-1.5 rounded-full px-3.5 text-[13px] whitespace-nowrap text-muted-foreground",
                  activa && "bg-card font-medium text-foreground shadow-1",
                )}
              >
                {texto}
                <span
                  className={cn(
                    "rounded-full px-1.5 text-[11px]",
                    activa ? "bg-foreground text-background" : "bg-border text-foreground/70",
                  )}
                >
                  {n}
                </span>
              </button>
            );
          })}
        </div>
        {panorama && (
          <div className="w-full lg:w-[440px]">
            <Mosaicos
              items={[
                {
                  titulo: "Total",
                  valor: pesos(panorama.totales.total),
                  valorCorto: pesosCortos(panorama.totales.total),
                },
                {
                  titulo: "Cobrado",
                  valor: pesos(panorama.totales.cobrado),
                  valorCorto: pesosCortos(panorama.totales.cobrado),
                  tono: "bueno",
                },
                {
                  titulo: "Pendiente",
                  valor: pesos(panorama.totales.pendiente),
                  valorCorto: pesosCortos(panorama.totales.pendiente),
                },
              ]}
            />
          </div>
        )}
      </div>

      {p.cargando ? (
        <Cargando />
      ) : p.error ? (
        <ErrorDeCarga error={p.error} />
      ) : !ventas?.length ? (
        <SinDatos>
          {hayFiltros
            ? "Ninguna venta coincide con los filtros aplicados."
            : "Sin ventas en el mes seleccionado."}
        </SinDatos>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 overflow-clip rounded-xl text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium">
                  <th scope="col" className="w-[8%]">
                    Fecha
                  </th>
                  <th scope="col" className="hidden w-[10%] xl:table-cell">
                    Número
                  </th>
                  <th scope="col" className="w-[18%]">
                    Cliente
                  </th>
                  <th scope="col" className="w-[18%]">
                    Productos
                  </th>
                  <th scope="col" className="hidden w-[5%] text-right xl:table-cell">
                    Cant.
                  </th>
                  <th scope="col" className="w-[10%] text-right">
                    Total
                  </th>
                  <th scope="col" className="w-[10%] text-right">
                    Saldo
                  </th>
                  {p.veCostos && (
                    <>
                      <th scope="col" className="hidden w-[7%] text-right xl:table-cell">
                        Margen
                      </th>
                      <th scope="col" className="hidden w-[9%] text-right xl:table-cell">
                        Ganancia
                      </th>
                    </>
                  )}
                  <th scope="col" className="w-[9%]">
                    Estado
                  </th>
                  <th scope="col" className="w-[4%]">
                    <span className="sr-only">Detalle</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3">
                {ventas.map((v) => {
                  const abre = abierta === v.id;
                  const anulada = v.situacion === "ANULADA";
                  const tachado = anulada && "text-muted-foreground line-through";
                  return (
                    <Fragment key={v.id}>
                      <tr className={cn(abre && "bg-[#f7f9fe] dark:bg-white/[0.03]")}>
                        <td>{diaCorto(v.fecha)}</td>
                        <td className="hidden whitespace-nowrap text-muted-foreground xl:table-cell">
                          {v.numero}
                        </td>
                        <td className="font-medium whitespace-nowrap">{v.cliente_nombre}</td>
                        <td>
                          <Productos
                            venta={v}
                            abierta={abre}
                            alAlternar={() => {
                              alternar(v.id);
                            }}
                          />
                        </td>
                        <td className="hidden text-right xl:table-cell">{v.unidades}</td>
                        <td className={cn("text-right", tachado)}>{pesos(v.total)}</td>
                        <td
                          className={cn(
                            "text-right",
                            aNumero(v.saldo) > 0 && "text-[#a25e0b] dark:text-alerta",
                          )}
                        >
                          {aNumero(v.saldo) > 0 ? pesos(v.saldo) : "—"}
                        </td>
                        {p.veCostos && (
                          <>
                            <td className="hidden text-right xl:table-cell">
                              {v.margen_pct === null ? "—" : porcentaje(v.margen_pct)}
                            </td>
                            <td className="hidden text-right xl:table-cell">
                              {v.ganancia === null ? "—" : pesos(v.ganancia)}
                            </td>
                          </>
                        )}
                        <td>
                          <Chip situacion={v.situacion} />
                        </td>
                        <td className="text-right">
                          <button
                            type="button"
                            aria-label={`${abre ? "Cerrar" : "Ver"} el detalle de la venta ${v.numero}`}
                            aria-expanded={abre}
                            onClick={() => {
                              alternar(v.id);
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
                          <td
                            colSpan={columnas}
                            className="bg-[#f7f9fe] pl-10 dark:bg-white/[0.03]"
                          >
                            <DetalleVenta venta={v} />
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
            {ventas.map((v) => {
              const abre = abierta === v.id;
              return (
                <li key={v.id} className="border-t py-3.5">
                  <button
                    type="button"
                    aria-expanded={abre}
                    onClick={() => {
                      alternar(v.id);
                    }}
                    className="flex w-full items-start justify-between gap-3 text-left"
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{v.cliente_nombre}</span>
                      <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                        {diaCorto(v.fecha)} ·{" "}
                        {v.lineas > 1 ? `${String(v.lineas)} productos` : v.producto}
                      </span>
                    </span>
                    <span className="shrink-0 text-right">
                      <span
                        className={cn(
                          "block text-[15px]",
                          v.situacion === "ANULADA" && "text-muted-foreground line-through",
                        )}
                      >
                        {pesos(v.total)}
                      </span>
                      <span className="mt-1 block">
                        <Chip situacion={v.situacion} />
                      </span>
                    </span>
                  </button>
                  {abre && (
                    <div className="mt-3 rounded-[14px] bg-[#f7f9fe] p-3 dark:bg-white/[0.03]">
                      <DetalleVenta venta={v} compacto />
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
              {Math.min((filtros.pagina + 1) * porPagina, total)} de {total} ventas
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
