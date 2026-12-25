import { ChevronDown, FileText, HandCoins, MessageCircle, Search } from "lucide-react";
import { Fragment, useState } from "react";
import { toast } from "sonner";

import { useCarteraEstadoDeCuenta, useCarteraListarRecibos } from "@/api/generado/cartera/cartera";
import {
  getDocumentosReciboUrl,
  useDocumentosWhatsappCobro,
} from "@/api/generado/documentos/documentos";
import type { DeudorCartera, EstadoDeudor, PaginaDeudores } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { abrirArchivo } from "@/lib/archivos";
import { aNumero, pesos } from "@/lib/formato";
import { iniciales } from "@/lib/texto";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";
import { ESTADO, PESTANAS, fechaCorta, plazo } from "./textos";

export interface Filtros {
  buscar: string;
  filtro: EstadoDeudor | "";
  pagina: number;
}

interface Props {
  filtros: Filtros;
  alCambiar: (c: Partial<Filtros>) => void;
  datos: PaginaDeudores | undefined;
  porPagina: number;
  cargando: boolean;
  error: unknown;
  alAbonar?: (d: DeudorCartera) => void;
}

function Chip({ estado }: { estado: EstadoDeudor }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        ESTADO[estado].chip,
      )}
    >
      {ESTADO[estado].nombre}
    </span>
  );
}

const ultimoAbono = (d: DeudorCartera) =>
  d.ultimo_abono
    ? new Date(d.ultimo_abono).toLocaleDateString("es-CO", { day: "numeric", month: "short" })
    : "Nunca";

/** Cobrar por WhatsApp con el mensaje y el estado de cuenta que arma el servidor. */
function Cobrar({ deudor, compacto }: { deudor: DeudorCartera; compacto?: boolean }) {
  const [pedir, setPedir] = useState(false);
  const { data } = useDocumentosWhatsappCobro(deudor.cliente_id, { query: { enabled: pedir } });
  if (!deudor.autoriza_tratamiento_datos || !deudor.celular) return null;
  const clase = cn(
    "inline-flex h-9 items-center gap-2 rounded-full bg-[#e8effd] px-3.5 text-[13px] text-[#2563d9] hover:bg-[#d6e4fc] dark:bg-primary/15 dark:text-[#8db6fa]",
    compacto && "px-2.5",
  );
  if (!data) {
    return (
      <button
        type="button"
        onClick={() => {
          setPedir(true);
        }}
        className={clase}
        aria-label={`Cobrar por WhatsApp a ${deudor.nombre}`}
      >
        <MessageCircle className="size-4" aria-hidden="true" />
        {!compacto && (pedir ? "Preparando…" : "Cobrar")}
      </button>
    );
  }
  return (
    <a
      href={data.url_whatsapp}
      target="_blank"
      rel="noopener noreferrer"
      className={clase}
      aria-label={`Abrir WhatsApp para cobrarle a ${deudor.nombre}`}
    >
      <MessageCircle className="size-4" aria-hidden="true" />
      {!compacto && "Abrir WhatsApp"}
    </a>
  );
}

function Detalle({ deudor }: { deudor: DeudorCartera }) {
  const cuenta = useCarteraEstadoDeCuenta(deudor.cliente_id);
  const recibos = useCarteraListarRecibos({ cliente_id: deudor.cliente_id, limite: 5 });
  if (cuenta.isPending)
    return <div className="h-28 animate-pulse rounded-[14px] bg-muted" aria-busy="true" />;
  return (
    <div className="grid gap-3 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
      <section className="rounded-[14px] border bg-card p-4">
        <h3 className="text-sm font-medium">
          Cuentas pendientes, de la más antigua a la más reciente
        </h3>
        <table className="mt-2 w-full text-[13px]">
          <thead>
            <tr className="text-left text-xs text-muted-foreground">
              <th scope="col" className="py-1.5 font-medium">
                Venta
              </th>
              <th scope="col" className="py-1.5 text-right font-medium">
                Valor
              </th>
              <th scope="col" className="py-1.5 text-right font-medium">
                Debe
              </th>
              <th scope="col" className="py-1.5 pl-3 font-medium">
                Vencimiento
              </th>
            </tr>
          </thead>
          <tbody>
            {cuenta.data?.cuentas.map((c) => {
              const vencida = /^venc(ida|ió)/.test(plazo(c.vence));
              return (
                <tr key={c.venta_id} className="border-t">
                  <td className="py-2">
                    <span className="block">{c.venta_numero}</span>
                    <span className="block text-xs text-muted-foreground">
                      {new Date(c.fecha).toLocaleDateString("es-CO", {
                        day: "numeric",
                        month: "short",
                        year: "numeric",
                      })}
                    </span>
                  </td>
                  <td className="py-2 text-right text-muted-foreground">
                    {pesos(c.valor_inicial)}
                  </td>
                  <td className="py-2 text-right">{pesos(c.saldo)}</td>
                  <td
                    className={cn(
                      "py-2 pl-3 text-xs",
                      vencida ? "text-[#c23030] dark:text-destructive" : "text-muted-foreground",
                    )}
                  >
                    {fechaCorta(c.vence)} · {plazo(c.vence)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {aNumero(cuenta.data?.saldo_a_favor) > 0 && (
          <p className="mt-2 text-xs text-[#1f7a45] dark:text-exito">
            Saldo a favor: {pesos(cuenta.data?.saldo_a_favor)}.
          </p>
        )}
      </section>
      <section className="rounded-[14px] border bg-card p-4">
        <h3 className="text-sm font-medium">Últimos abonos</h3>
        {recibos.data?.elementos.length ? (
          <ul className="mt-2">
            {recibos.data.elementos.map((r) => (
              <li
                key={r.id}
                className="flex items-center gap-3 border-t py-2 text-[13px] first:border-t-0"
              >
                <span className="min-w-0 flex-1">
                  <span className="block">
                    {pesos(r.valor)} · {nombreDelMedio(r.medio_pago)}
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    {r.numero} ·{" "}
                    {new Date(r.fecha).toLocaleDateString("es-CO", {
                      day: "numeric",
                      month: "short",
                    })}
                  </span>
                </span>
                <button
                  type="button"
                  aria-label={`Abrir el recibo ${r.numero}`}
                  onClick={() => {
                    abrirArchivo(getDocumentosReciboUrl(r.id)).catch(() => {
                      toast.error("No fue posible abrir el recibo");
                    });
                  }}
                  className="inline-flex size-8 items-center justify-center rounded-full bg-muted hover:bg-secondary"
                >
                  <FileText className="size-4" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-[13px] text-muted-foreground">Sin abonos registrados.</p>
        )}
      </section>
    </div>
  );
}

/** Quién debe: buscador, pestañas por estado, tabla (o lista en celular) y páginas. */
export function Deudores(p: Props) {
  const { filtros, alCambiar, datos, porPagina } = p;
  const [abierto, setAbierto] = useState<string | null>(null);
  const alternar = (id: string) => {
    setAbierto((a) => (a === id ? null : id));
  };
  const elementos = datos?.elementos;
  const total = datos?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / porPagina));

  return (
    <Tarjeta titulo="Deudores" subtitulo="Ordenado por días de mora">
      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        <label className="flex h-10 min-w-[200px] flex-1 items-center gap-2 rounded-full border bg-card px-3.5 text-[13px] focus-within:border-primary">
          <Search className="size-4 text-muted-foreground" aria-hidden="true" />
          <span className="sr-only">Buscar clientes</span>
          <input
            type="search"
            value={filtros.buscar}
            placeholder="Nombre o celular…"
            onChange={(e) => {
              alCambiar({ buscar: e.target.value, pagina: 0 });
            }}
            className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
          />
        </label>
        <div
          role="group"
          aria-label="Estado de la deuda"
          className="flex max-w-full gap-0.5 overflow-x-auto rounded-full bg-muted p-1"
        >
          {[
            { filtro: "" as const, nombre: "Todos", n: datos?.todos ?? 0 },
            ...PESTANAS.map((e) => ({
              filtro: e,
              nombre: ESTADO[e].pestana,
              n: datos?.conteos[e] ?? 0,
            })),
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
                  "flex h-8 shrink-0 items-center gap-1.5 rounded-full px-3 text-[13px] whitespace-nowrap text-muted-foreground",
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
      </div>

      {p.cargando ? (
        <Cargando />
      ) : p.error ? (
        <ErrorDeCarga error={p.error} />
      ) : !elementos?.length ? (
        <SinDatos>
          {filtros.buscar || filtros.filtro
            ? "Ningún cliente coincide con los filtros."
            : "Sin cuentas por cobrar pendientes."}
        </SinDatos>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Cliente</th>
                  <th scope="col" className="text-right">
                    Debe
                  </th>
                  <th scope="col" className="text-right">
                    Vencido
                  </th>
                  <th scope="col">Vencimiento</th>
                  <th scope="col" className="hidden xl:table-cell">
                    Último abono
                  </th>
                  <th scope="col">Estado</th>
                  <th scope="col">
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:align-middle">
                {elementos.map((d) => {
                  const abre = abierto === d.cliente_id;
                  return (
                    <Fragment key={d.cliente_id}>
                      <tr className={cn(abre && "bg-[#f7f9fe] dark:bg-white/[0.03]")}>
                        <td>
                          <button
                            type="button"
                            aria-expanded={abre}
                            onClick={() => {
                              alternar(d.cliente_id);
                            }}
                            className="flex items-center gap-3 text-left"
                          >
                            <span
                              aria-hidden="true"
                              className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#13254a] text-xs font-semibold text-white"
                            >
                              {iniciales(d.nombre)}
                            </span>
                            <span>
                              <span className="block text-sm font-medium hover:underline">
                                {d.nombre}
                              </span>
                              <span className="block text-xs text-muted-foreground">
                                {d.celular ?? "Sin celular"} ·{" "}
                                {d.cuentas === 1 ? "1 compra" : `${String(d.cuentas)} compras`}
                              </span>
                            </span>
                          </button>
                        </td>
                        <td className="text-right text-sm whitespace-nowrap">{pesos(d.deuda)}</td>
                        <td
                          className={cn(
                            "text-right whitespace-nowrap",
                            aNumero(d.vencido) > 0
                              ? "text-[#c23030] dark:text-destructive"
                              : "text-muted-foreground",
                          )}
                        >
                          {aNumero(d.vencido) > 0 ? pesos(d.vencido) : "—"}
                        </td>
                        <td className="whitespace-nowrap">
                          <span className="block">{fechaCorta(d.proximo_vencimiento)}</span>
                          <span
                            className={cn(
                              "block text-xs",
                              d.dias_mora > 0
                                ? "text-[#c23030] dark:text-destructive"
                                : "text-muted-foreground",
                            )}
                          >
                            {plazo(d.proximo_vencimiento)}
                          </span>
                        </td>
                        <td className="hidden text-muted-foreground xl:table-cell">
                          {ultimoAbono(d)}
                        </td>
                        <td>
                          <Chip estado={d.estado} />
                        </td>
                        <td>
                          <div className="flex items-center justify-end gap-1.5">
                            <Cobrar deudor={d} compacto />
                            {p.alAbonar && (
                              <button
                                type="button"
                                onClick={() => {
                                  p.alAbonar?.(d);
                                }}
                                className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0e0f11] px-3.5 text-[13px] text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
                              >
                                <HandCoins className="size-4" aria-hidden="true" />
                                Abonar
                              </button>
                            )}
                            <button
                              type="button"
                              aria-label={`${abre ? "Cerrar" : "Ver"} el estado de cuenta de ${d.nombre}`}
                              aria-expanded={abre}
                              onClick={() => {
                                alternar(d.cliente_id);
                              }}
                              className="inline-flex size-8 items-center justify-center rounded-full bg-muted hover:bg-secondary"
                            >
                              <ChevronDown
                                className={cn("size-4 transition-transform", abre && "rotate-180")}
                                aria-hidden="true"
                              />
                            </button>
                          </div>
                        </td>
                      </tr>
                      {abre && (
                        <tr>
                          <td colSpan={7} className="bg-[#f7f9fe] dark:bg-white/[0.03]">
                            <Detalle deudor={d} />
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
            {elementos.map((d) => {
              const abre = abierto === d.cliente_id;
              return (
                <li key={d.cliente_id} className="border-t py-3.5">
                  <button
                    type="button"
                    aria-expanded={abre}
                    onClick={() => {
                      alternar(d.cliente_id);
                    }}
                    className="flex w-full items-start justify-between gap-3 text-left"
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{d.nombre}</span>
                      <span
                        className={cn(
                          "mt-0.5 block text-xs",
                          d.dias_mora > 0
                            ? "text-[#c23030] dark:text-destructive"
                            : "text-muted-foreground",
                        )}
                      >
                        {plazo(d.proximo_vencimiento)}
                      </span>
                      <span className="mt-1.5 block">
                        <Chip estado={d.estado} />
                      </span>
                    </span>
                    <span className="shrink-0 text-right">
                      <span className="block text-[17px]">{pesos(d.deuda)}</span>
                      {aNumero(d.vencido) > 0 && (
                        <span className="block text-xs text-[#c23030] dark:text-destructive">
                          {pesos(d.vencido)} vencidos
                        </span>
                      )}
                    </span>
                  </button>
                  <div className="mt-2.5 flex gap-2">
                    {p.alAbonar && (
                      <button
                        type="button"
                        onClick={() => {
                          p.alAbonar?.(d);
                        }}
                        className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0e0f11] px-3.5 text-[13px] text-white dark:bg-white dark:text-[#0e0f11]"
                      >
                        <HandCoins className="size-4" aria-hidden="true" />
                        Abonar
                      </button>
                    )}
                    <Cobrar deudor={d} />
                  </div>
                  {abre && (
                    <div className="mt-3 rounded-[14px] bg-[#f7f9fe] p-3 dark:bg-white/[0.03]">
                      <Detalle deudor={d} />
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
