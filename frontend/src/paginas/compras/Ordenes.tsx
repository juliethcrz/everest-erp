import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, PackageCheck } from "lucide-react";
import { Fragment, useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  useComprasCancelarOrden,
  useComprasCerrarOrden,
  useComprasListarOrdenes,
} from "@/api/generado/compras/compras";
import type { OrdenSalida } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { Motivo } from "./Motivo";
import { ORDEN, fecha } from "./textos";

interface Props {
  alRecibir?: (o: OrdenSalida) => void;
  puedeGestionar: boolean;
}

/** Órdenes de compra con cuánto ha llegado; de aquí se registra cada llegada. */
export function Ordenes({ alRecibir, puedeGestionar }: Props) {
  const [abiertas, setAbiertas] = useState(true);
  const [abierta, setAbierta] = useState<string | null>(null);
  const [motivo, setMotivo] = useState<{
    orden: OrdenSalida;
    accion: "cerrar" | "cancelar";
  } | null>(null);
  const { data, isPending, error } = useComprasListarOrdenes({
    solo_abiertas: abiertas,
    limite: 25,
  });
  const consultas = useQueryClient();
  const cerrar = useComprasCerrarOrden();
  const cancelar = useComprasCancelarOrden();

  const confirmar = (texto: string) => {
    if (!motivo) return;
    const { orden, accion } = motivo;
    (accion === "cerrar" ? cerrar : cancelar).mutate(
      { ordenId: orden.id, data: { motivo: texto } },
      {
        onSuccess: () => {
          toast.success(
            accion === "cerrar"
              ? `La orden ${orden.numero} quedó cerrada`
              : `La orden ${orden.numero} quedó cancelada`,
          );
          void consultas.invalidateQueries();
          setMotivo(null);
        },
        onError: (e) => {
          toast.error(e instanceof ErrorApi ? e.message : "No se pudo cambiar la orden");
        },
      },
    );
  };

  return (
    <div className="mt-4">
      <label className="flex items-center gap-2 text-[13px] text-muted-foreground">
        <input
          type="checkbox"
          checked={abiertas}
          onChange={(e) => {
            setAbiertas(e.target.checked);
          }}
          className="size-4 accent-[#2563d9]"
        />
        Solo las que falta recibir
      </label>
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : !data.elementos.length ? (
        <SinDatos>
          {abiertas ? "No hay órdenes esperando llegada." : "Todavía no hay órdenes de compra."}
        </SinDatos>
      ) : (
        <ul className="mt-3 grid gap-2.5">
          {data.elementos.map((o) => {
            const abre = abierta === o.id;
            const avance = o.unidades ? Math.round((o.recibidas / o.unidades) * 100) : 0;
            const pendiente = o.estado === "POR_LLEGAR" || o.estado === "RECIBIDA_A_MEDIAS";
            return (
              <li
                key={o.id}
                className={cn("rounded-2xl border", abre && "bg-[#f7f9fe] dark:bg-white/[0.03]")}
              >
                <div className="flex flex-wrap items-center gap-x-5 gap-y-3 px-4 py-3.5">
                  <button
                    type="button"
                    aria-expanded={abre}
                    onClick={() => {
                      setAbierta(abre ? null : o.id);
                    }}
                    className="min-w-[180px] flex-1 text-left"
                  >
                    <span className="block text-sm font-medium">{o.proveedor}</span>
                    <span className="block text-xs text-muted-foreground">
                      {o.numero} · pedida el {fecha(o.fecha)}
                      {o.llegada_esperada && ` · llega ${fecha(o.llegada_esperada)}`}
                    </span>
                  </button>
                  <div className="w-full max-w-[220px] min-w-[150px] flex-1">
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>
                        {o.recibidas} de {o.unidades} unidades
                      </span>
                      <span>{avance}%</span>
                    </div>
                    <div
                      aria-hidden="true"
                      className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted"
                    >
                      <span
                        className={cn(
                          "block h-full rounded-full",
                          avance >= 100 ? "bg-[#3dbe8b]" : "bg-[#2563d9]",
                        )}
                        style={{ width: `${String(avance)}%` }}
                      />
                    </div>
                  </div>
                  <span className="w-24 text-right text-sm">{pesos(o.valor)}</span>
                  <span
                    className={cn(
                      "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
                      ORDEN[o.estado].chip,
                    )}
                  >
                    {ORDEN[o.estado].nombre}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {pendiente && alRecibir && (
                      <button
                        type="button"
                        onClick={() => {
                          alRecibir(o);
                        }}
                        className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0e0f11] px-3.5 text-[13px] text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
                      >
                        <PackageCheck className="size-4" aria-hidden="true" />
                        Llegó
                      </button>
                    )}
                    <button
                      type="button"
                      aria-label={`${abre ? "Cerrar" : "Ver"} el detalle de la orden ${o.numero}`}
                      aria-expanded={abre}
                      onClick={() => {
                        setAbierta(abre ? null : o.id);
                      }}
                      className="inline-flex size-8 items-center justify-center rounded-full bg-muted hover:bg-secondary"
                    >
                      <ChevronDown
                        className={cn("size-4 transition-transform", abre && "rotate-180")}
                        aria-hidden="true"
                      />
                    </button>
                  </div>
                </div>
                {abre && (
                  <div className="border-t px-4 py-3">
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[480px] text-[13px]">
                        <thead>
                          <tr className="text-left text-xs text-muted-foreground [&>th]:py-1.5 [&>th]:font-medium">
                            <th scope="col">Producto</th>
                            <th scope="col" className="text-right">
                              Pedidas
                            </th>
                            <th scope="col" className="text-right">
                              Llegaron
                            </th>
                            <th scope="col" className="text-right">
                              Faltan
                            </th>
                            <th scope="col" className="text-right">
                              Costo acordado
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {o.items.map((i) => (
                            <Fragment key={i.variante_id}>
                              <tr className="border-t">
                                <td className="py-2">
                                  <span className="block">{i.descripcion}</span>
                                  <span className="block text-xs text-muted-foreground">
                                    {i.sku}
                                  </span>
                                </td>
                                <td className="py-2 text-right">{i.cantidad}</td>
                                <td className="py-2 text-right">{i.cantidad_recibida}</td>
                                <td
                                  className={cn(
                                    "py-2 text-right",
                                    i.pendiente > 0 &&
                                      "font-medium text-[#a25e0b] dark:text-alerta",
                                  )}
                                >
                                  {i.pendiente || "—"}
                                </td>
                                <td className="py-2 text-right">{pesos(i.costo_acordado)}</td>
                              </tr>
                            </Fragment>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {o.observaciones && (
                      <p className="mt-2 text-xs text-muted-foreground">{o.observaciones}</p>
                    )}
                    {puedeGestionar && pendiente && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {o.estado === "RECIBIDA_A_MEDIAS" ? (
                          <button
                            type="button"
                            onClick={() => {
                              setMotivo({ orden: o, accion: "cerrar" });
                            }}
                            className="h-9 rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
                          >
                            Cerrar: lo que falta ya no llega
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => {
                              setMotivo({ orden: o, accion: "cancelar" });
                            }}
                            className="h-9 rounded-full border bg-card px-3.5 text-[13px] text-[#c23030] hover:bg-muted dark:text-destructive"
                          >
                            Cancelar la orden
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {motivo && (
        <Motivo
          titulo={
            motivo.accion === "cerrar"
              ? `Cerrar la orden ${motivo.orden.numero}`
              : `Cancelar la orden ${motivo.orden.numero}`
          }
          detalle={
            motivo.accion === "cerrar"
              ? "Lo que ya llegó se conserva; lo pendiente deja de esperarse."
              : "No llegó nada: la orden queda cancelada y deja de contar como pendiente."
          }
          accion={motivo.accion === "cerrar" ? "Cerrar orden" : "Cancelar orden"}
          peligro={motivo.accion === "cancelar"}
          enviando={cerrar.isPending || cancelar.isPending}
          alConfirmar={confirmar}
          alCerrar={() => {
            setMotivo(null);
          }}
        />
      )}
    </div>
  );
}
