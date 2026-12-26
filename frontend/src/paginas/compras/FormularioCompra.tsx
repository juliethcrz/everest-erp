import { useQueryClient } from "@tanstack/react-query";
import { Search, Trash2 } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  comprasUltimosCostos,
  useComprasCrearOrden,
  useComprasRegistrarCompra,
  useComprasRegistrarLlegada,
} from "@/api/generado/compras/compras";
import { useInventarioProductosEnBodega } from "@/api/generado/inventario/inventario";
import type { MedioPago, OrdenSalida, RepartoFlete } from "@/api/generado/modelos";
import { useTercerosListarProveedores } from "@/api/generado/proveedores/proveedores";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";
import { costosConFlete, porcentajeFlete } from "./flete";

export type Modo = "orden" | "directa" | "recepcion";

export interface LineaCompra {
  varianteId: string;
  nombre: string;
  sku: string;
  cantidad: number;
  costo: number;
  /** En una recepción: lo que faltaba por llegar de la orden. */
  pedida?: number;
  /** De dónde salió el costo sugerido; se borra si se escribe a mano. */
  referencia?: string;
  manual?: boolean;
}

interface Props {
  modo: Modo;
  sedeId: string;
  orden?: OrdenSalida;
  inicial?: { proveedorId: string; lineas: LineaCompra[] };
  alCerrar: () => void;
}

const CAMPO =
  "h-11 w-full rounded-xl border bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-4 focus:ring-primary/15";
const MEDIOS: MedioPago[] = ["EFECTIVO", "NEQUI", "DAVIPLATA", "TRANSFERENCIA"];
const TITULO: Record<Modo, string> = {
  orden: "Nueva orden de compra",
  directa: "Registrar compra",
  recepcion: "Registrar recepción",
};
const AYUDA: Record<Modo, string> = {
  orden:
    "Productos solicitados al proveedor y su costo acordado. El inventario aumenta al recibirlos.",
  directa:
    "Mercancía recibida sin orden previa. Genera los lotes con su costo real, flete incluido.",
  recepcion:
    "Cantidades efectivamente recibidas. Si hay faltantes, la orden queda abierta por lo pendiente.",
};

const numero = (v: string) => Number(v.replace(/\D/g, "").slice(0, 10));

/** Un mismo formulario para pedir, recibir lo pedido o registrar una compra que ya llegó. */
export function FormularioCompra({ modo, sedeId, orden, inicial, alCerrar }: Props) {
  const recepcion = modo === "recepcion" && orden;
  const [proveedorId, setProveedorId] = useState(orden?.proveedor_id ?? inicial?.proveedorId ?? "");
  const [lineas, setLineas] = useState<LineaCompra[]>(() =>
    recepcion
      ? orden.items
          .filter((i) => i.pendiente > 0)
          .map((i) => ({
            varianteId: i.variante_id,
            nombre: i.descripcion,
            sku: i.sku,
            cantidad: i.pendiente,
            costo: Math.round(aNumero(i.costo_acordado)),
            pedida: i.pendiente,
          }))
      : (inicial?.lineas ?? []),
  );
  const [texto, setTexto] = useState("");
  const [transporte, setTransporte] = useState(0);
  const [reparto, setReparto] = useState<RepartoFlete>("POR_VALOR");
  const [factura, setFactura] = useState("");
  const [forma, setForma] = useState<"CONTADO" | "CREDITO">(orden?.forma_pago ?? "CREDITO");
  const [pagoInicial, setPagoInicial] = useState(0);
  const [medio, setMedio] = useState<MedioPago>("TRANSFERENCIA");
  const [llegada, setLlegada] = useState("");
  const [observaciones, setObservaciones] = useState("");

  const proveedores = useTercerosListarProveedores({ limite: 100 }, { query: { enabled: !orden } });
  const buscar = useDemorado(texto.trim(), 250);
  const productos = useInventarioProductosEnBodega(
    { sede_id: sedeId, buscar, limite: 6 },
    { query: { enabled: buscar.length >= 2 } },
  );
  const consultas = useQueryClient();
  const crearOrden = useComprasCrearOrden();
  const registrar = useComprasRegistrarCompra();
  const llegar = useComprasRegistrarLlegada();
  const enviando = crearOrden.isPending || registrar.isPending || llegar.isPending;

  const conFlete = modo !== "orden";
  const mercancia = lineas.reduce((s, l) => s + l.cantidad * l.costo, 0);
  const total = mercancia + (conFlete ? transporte : 0);
  const finales = costosConFlete(
    lineas.map((l) => ({ cantidad: l.cantidad, costo: l.costo })),
    conFlete ? transporte : 0,
    reparto,
  );
  const cambiar = (i: number, c: Partial<LineaCompra>) => {
    setLineas((ls) => ls.map((l, k) => (k === i ? { ...l, ...c } : l)));
  };

  // RF-107: el costo se llena con lo último que se le pagó a ese proveedor por el producto.
  // Lo escrito a mano y lo acordado en la orden no se tocan.
  const sugerirCostos = (proveedor: string, ids: string[]) => {
    if (!proveedor || ids.length === 0) return;
    const nombre = proveedores.data?.elementos.find((p) => p.id === proveedor)?.nombre;
    comprasUltimosCostos({ proveedor_id: proveedor, variante_id: ids })
      .then((ultimos) => {
        const porVariante = new Map(ultimos.map((u) => [u.variante_id, u]));
        setLineas((ls) =>
          ls.map((l) => {
            const u = porVariante.get(l.varianteId);
            if (!u || l.manual || l.pedida !== undefined) return l;
            const fecha = new Date(`${u.fecha}T12:00:00`).toLocaleDateString("es-CO");
            return {
              ...l,
              costo: Math.round(aNumero(u.costo_unitario)),
              referencia: `Último costo${nombre ? ` con ${nombre}` : ""} · ${fecha}`,
            };
          }),
        );
      })
      .catch(() => {
        // Sin la sugerencia queda el costo promedio: el formulario sigue funcionando
      });
  };

  const falta = !proveedorId
    ? "Seleccione el proveedor"
    : !lineas.length
      ? "Agregue al menos un producto"
      : lineas.some((l) => l.cantidad < 1)
        ? "Revise las cantidades"
        : modo === "directa" && forma === "CREDITO" && pagoInicial >= total && total > 0
          ? "Si el pago es total hoy, registre la compra de contado"
          : null;

  const listo = (mensaje: string) => {
    toast.success(mensaje);
    void consultas.invalidateQueries();
    alCerrar();
  };
  const fallo = (error: unknown) => {
    toast.error(error instanceof ErrorApi ? error.message : "No fue posible guardar");
  };

  const guardar = () => {
    if (falta) return;
    const items = lineas.map((l) => ({ variante_id: l.varianteId, cantidad: l.cantidad }));
    const comun = {
      ...(factura.trim() && { factura_proveedor: factura.trim() }),
      ...(observaciones.trim() && { observaciones: observaciones.trim() }),
    };
    if (modo === "orden") {
      crearOrden.mutate(
        {
          data: {
            proveedor_id: proveedorId,
            sede_id: sedeId,
            forma_pago: forma,
            desde_sugerencias: Boolean(inicial),
            ...(llegada && { llegada_esperada: llegada }),
            ...(observaciones.trim() && { observaciones: observaciones.trim() }),
            items: items.map((it, k) => ({ ...it, costo_acordado: lineas[k]?.costo ?? 0 })),
          },
        },
        {
          onSuccess: (o) => {
            listo(`Orden ${o.numero} creada`);
          },
          onError: fallo,
        },
      );
    } else if (recepcion) {
      llegar.mutate(
        {
          ordenId: orden.id,
          data: {
            ...comun,
            transporte,
            reparto_flete: reparto,
            items: items.map((it, k) => ({ ...it, costo_unitario: lineas[k]?.costo ?? 0 })),
          },
        },
        {
          onSuccess: (c) => {
            listo(`Recepción registrada en la compra ${c.numero}`);
          },
          onError: fallo,
        },
      );
    } else {
      registrar.mutate(
        {
          data: {
            ...comun,
            proveedor_id: proveedorId,
            sede_id: sedeId,
            forma_pago: forma,
            transporte,
            reparto_flete: reparto,
            items: items.map((it, k) => ({ ...it, costo_unitario: lineas[k]?.costo ?? 0 })),
            ...(forma === "CREDITO" &&
              pagoInicial > 0 && { pago_inicial: pagoInicial, medio_pago_inicial: medio }),
          },
        },
        {
          onSuccess: (c) => {
            listo(`Compra ${c.numero} registrada; inventario actualizado`);
          },
          onError: fallo,
        },
      );
    }
  };

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[94dvh] w-[min(94vw,820px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-[22px] bg-card p-5 shadow-3 md:p-7">
          <Dialog.Title className="text-xl font-normal">
            {TITULO[modo]}
            {orden && ` · ${orden.numero}`}
          </Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            {AYUDA[modo]}
          </Dialog.Description>

          <form
            className="mt-5 grid gap-5"
            onSubmit={(e) => {
              e.preventDefault();
              guardar();
            }}
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1.5 text-sm font-medium">
                Proveedor
                {orden ? (
                  <p className="flex h-11 items-center rounded-xl bg-muted px-3.5 font-normal">
                    {orden.proveedor}
                  </p>
                ) : (
                  <select
                    value={proveedorId}
                    onChange={(e) => {
                      setProveedorId(e.target.value);
                      setLineas((ls) =>
                        ls.map((l) =>
                          l.manual || l.pedida !== undefined
                            ? l
                            : { ...l, referencia: "Costo promedio del inventario" },
                        ),
                      );
                      sugerirCostos(
                        e.target.value,
                        lineas.filter((l) => !l.manual).map((l) => l.varianteId),
                      );
                    }}
                    className={CAMPO}
                  >
                    <option value="">Seleccione el proveedor…</option>
                    {proveedores.data?.elementos.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.nombre}
                      </option>
                    ))}
                  </select>
                )}
              </label>
              {modo === "orden" ? (
                <label className="grid gap-1.5 text-sm font-medium">
                  <span>
                    Fecha estimada de recepción{" "}
                    <span className="font-normal text-muted-foreground">(opcional)</span>
                  </span>
                  <input
                    type="date"
                    value={llegada}
                    onChange={(e) => {
                      setLlegada(e.target.value);
                    }}
                    className={CAMPO}
                  />
                </label>
              ) : (
                <label className="grid gap-1.5 text-sm font-medium">
                  <span>
                    Factura del proveedor{" "}
                    <span className="font-normal text-muted-foreground">(opcional)</span>
                  </span>
                  <input
                    value={factura}
                    maxLength={40}
                    onChange={(e) => {
                      setFactura(e.target.value);
                    }}
                    placeholder="Número de la factura"
                    className={CAMPO}
                  />
                </label>
              )}
            </div>

            <section>
              <div className="relative">
                <label className="flex h-11 items-center gap-2.5 rounded-full border bg-background px-4 text-sm focus-within:border-primary">
                  <Search className="size-4 text-muted-foreground" aria-hidden="true" />
                  <span className="sr-only">Agregar producto</span>
                  <input
                    value={texto}
                    onChange={(e) => {
                      setTexto(e.target.value);
                    }}
                    placeholder={
                      recepcion
                        ? "Agregar producto no incluido en la orden…"
                        : "Agregar producto por nombre o código…"
                    }
                    className="min-w-0 flex-1 bg-transparent outline-none"
                  />
                </label>
                {buscar.length >= 2 && (productos.data?.elementos.length ?? 0) > 0 && texto && (
                  <ul className="absolute inset-x-0 top-full z-10 mt-1 rounded-xl border bg-card p-1 shadow-3">
                    {productos.data?.elementos.map((p) => {
                      const ya = lineas.some((l) => l.varianteId === p.variante_id);
                      return (
                        <li key={p.variante_id}>
                          <button
                            type="button"
                            disabled={ya}
                            onClick={() => {
                              setLineas((ls) => [
                                ...ls,
                                {
                                  varianteId: p.variante_id,
                                  nombre: [p.nombre, p.detalle].filter(Boolean).join(" · "),
                                  sku: p.sku,
                                  cantidad: 1,
                                  costo: Math.round(aNumero(p.costo_promedio)),
                                  ...(p.costo_promedio && {
                                    referencia: "Costo promedio del inventario",
                                  }),
                                },
                              ]);
                              sugerirCostos(proveedorId, [p.variante_id]);
                              setTexto("");
                            }}
                            className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-muted disabled:opacity-50"
                          >
                            <span className="truncate">
                              {[p.nombre, p.detalle].filter(Boolean).join(" · ")}
                            </span>
                            <span className="shrink-0 text-xs text-muted-foreground">
                              {ya ? "ya está" : `hay ${String(p.cantidad)}`}
                            </span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>

              {lineas.length === 0 ? (
                <p className="mt-3 rounded-2xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
                  Agregue los productos con el buscador.
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full min-w-[560px] text-[13px]">
                    <thead>
                      <tr className="text-left text-xs text-muted-foreground [&>th]:pb-2 [&>th]:font-medium">
                        <th scope="col">Producto</th>
                        <th scope="col" className="w-24 text-right">
                          {recepcion ? "Recibido" : "Cantidad"}
                        </th>
                        <th scope="col" className="w-32 text-right">
                          {modo === "orden" ? "Costo acordado" : "Costo c/u"}
                        </th>
                        {conFlete && (
                          <th scope="col" className="w-28 text-right">
                            Con flete
                          </th>
                        )}
                        <th scope="col" className="w-28 text-right">
                          Total
                        </th>
                        <th scope="col" className="w-10">
                          <span className="sr-only">Quitar</span>
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {lineas.map((l, i) => (
                        <tr key={l.varianteId} className="border-t">
                          <td className="py-2.5 pr-2">
                            <span className="block font-medium">{l.nombre}</span>
                            <span className="block text-xs text-muted-foreground">
                              {l.sku}
                              {l.pedida !== undefined && ` · pendiente ${String(l.pedida)}`}
                              {recepcion && l.pedida === undefined && " · no incluido en la orden"}
                            </span>
                          </td>
                          <td className="py-2.5 text-right">
                            <input
                              aria-label={`Cantidad de ${l.nombre}`}
                              inputMode="numeric"
                              value={l.cantidad || ""}
                              onChange={(e) => {
                                cambiar(i, { cantidad: numero(e.target.value) });
                              }}
                              className="h-9 w-20 rounded-lg border bg-background px-2 text-right outline-none focus:border-primary"
                            />
                          </td>
                          <td className="py-2.5 text-right">
                            <input
                              aria-label={`Costo de ${l.nombre}`}
                              inputMode="numeric"
                              value={l.costo ? l.costo.toLocaleString("es-CO") : ""}
                              placeholder="0"
                              onChange={(e) => {
                                cambiar(i, {
                                  costo: numero(e.target.value),
                                  manual: true,
                                  referencia: undefined,
                                });
                              }}
                              className="h-9 w-28 rounded-lg border bg-background px-2 text-right outline-none focus:border-primary"
                            />
                            {l.referencia && (
                              <span className="mt-0.5 block text-[10px] whitespace-nowrap text-muted-foreground">
                                {l.referencia}
                              </span>
                            )}
                          </td>
                          {conFlete && (
                            <td className="py-2.5 text-right text-muted-foreground">
                              {pesos(finales[i])}
                            </td>
                          )}
                          <td className="py-2.5 text-right">{pesos(l.cantidad * l.costo)}</td>
                          <td className="py-2.5 text-right">
                            <button
                              type="button"
                              aria-label={`Quitar ${l.nombre}`}
                              onClick={() => {
                                setLineas((ls) => ls.filter((_, k) => k !== i));
                              }}
                              className="inline-flex size-8 items-center justify-center rounded-full bg-muted text-muted-foreground hover:text-destructive"
                            >
                              <Trash2 className="size-4" aria-hidden="true" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="grid content-start gap-4">
                {conFlete && (
                  <div className="grid gap-1.5">
                    <label htmlFor="flete" className="text-sm font-medium">
                      Flete o transporte
                    </label>
                    <input
                      id="flete"
                      inputMode="numeric"
                      value={transporte ? transporte.toLocaleString("es-CO") : ""}
                      placeholder="$ 0"
                      onChange={(e) => {
                        setTransporte(numero(e.target.value));
                      }}
                      className={CAMPO}
                    />
                    <div
                      role="group"
                      aria-label="Distribución del flete"
                      className="flex gap-0.5 rounded-full bg-muted p-1"
                    >
                      {(["POR_VALOR", "POR_UNIDADES"] as const).map((r) => (
                        <button
                          key={r}
                          type="button"
                          aria-pressed={reparto === r}
                          onClick={() => {
                            setReparto(r);
                          }}
                          className={cn(
                            "h-8 flex-1 rounded-full text-[13px]",
                            reparto === r
                              ? "bg-card font-medium shadow-1"
                              : "text-muted-foreground",
                          )}
                        >
                          {r === "POR_VALOR" ? "Por valor" : "Por unidades"}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {!recepcion && (
                  <div className="grid gap-1.5">
                    <p className="text-sm font-medium">Forma de pago</p>
                    <div
                      role="group"
                      aria-label="Forma de pago"
                      className="flex gap-0.5 rounded-full bg-muted p-1"
                    >
                      {(["CONTADO", "CREDITO"] as const).map((f) => (
                        <button
                          key={f}
                          type="button"
                          aria-pressed={forma === f}
                          onClick={() => {
                            setForma(f);
                          }}
                          className={cn(
                            "h-9 flex-1 rounded-full text-sm",
                            forma === f ? "bg-card font-medium shadow-1" : "text-muted-foreground",
                          )}
                        >
                          {f === "CONTADO" ? "Contado" : "Crédito"}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {modo === "directa" && forma === "CREDITO" && (
                  <div className="grid gap-1.5">
                    <label htmlFor="pago-inicial" className="text-sm font-medium">
                      Pago al recibir{" "}
                      <span className="font-normal text-muted-foreground">(opcional)</span>
                    </label>
                    <input
                      id="pago-inicial"
                      inputMode="numeric"
                      value={pagoInicial ? pagoInicial.toLocaleString("es-CO") : ""}
                      placeholder="$ 0"
                      onChange={(e) => {
                        setPagoInicial(numero(e.target.value));
                      }}
                      className={CAMPO}
                    />
                    {pagoInicial > 0 && (
                      <select
                        aria-label="Medio del pago inicial"
                        value={medio}
                        onChange={(e) => {
                          setMedio(e.target.value as MedioPago);
                        }}
                        className={CAMPO}
                      >
                        {MEDIOS.map((m) => (
                          <option key={m} value={m}>
                            {nombreDelMedio(m)}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                )}
                <label className="grid gap-1.5 text-sm font-medium">
                  <span>
                    Observaciones{" "}
                    <span className="font-normal text-muted-foreground">(opcional)</span>
                  </span>
                  <textarea
                    rows={2}
                    maxLength={500}
                    value={observaciones}
                    onChange={(e) => {
                      setObservaciones(e.target.value);
                    }}
                    className="resize-none rounded-xl border bg-background px-3.5 py-2.5 text-sm font-normal outline-none focus:border-primary"
                  />
                </label>
              </div>

              <dl className="h-fit rounded-2xl bg-muted px-5 py-4 text-sm">
                <div className="flex justify-between py-1.5 text-muted-foreground">
                  <dt>Mercancía · {lineas.reduce((s, l) => s + l.cantidad, 0)} unidades</dt>
                  <dd>{pesos(mercancia)}</dd>
                </div>
                {conFlete && (
                  <div className="flex justify-between py-1.5 text-muted-foreground">
                    <dt>
                      Flete
                      {transporte > 0 &&
                        ` · ${porcentaje(porcentajeFlete(transporte, mercancia))} de la mercancía`}
                    </dt>
                    <dd>{pesos(transporte)}</dd>
                  </div>
                )}
                <div className="mt-1.5 flex justify-between border-t pt-3 text-xl">
                  <dt>Total</dt>
                  <dd>{pesos(total)}</dd>
                </div>
                {modo === "directa" && forma === "CREDITO" && (
                  <div className="mt-2 flex justify-between border-t border-dashed pt-2 text-[13px] text-[#a25e0b] dark:text-alerta">
                    <dt>Saldo por pagar</dt>
                    <dd>{pesos(Math.max(0, total - pagoInicial))}</dd>
                  </div>
                )}
                {conFlete && transporte > 0 && (
                  <p className="mt-3 text-xs text-muted-foreground">
                    El flete se suma al costo de cada producto para calcular el margen real.
                  </p>
                )}
              </dl>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-2">
              {falta && <span className="mr-auto text-xs text-muted-foreground">{falta}</span>}
              <Dialog.Close type="button" className="h-11 rounded-full border px-5 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={Boolean(falta) || enviando}
                className="h-11 rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {enviando
                  ? "Guardando…"
                  : modo === "orden"
                    ? "Crear orden"
                    : modo === "recepcion"
                      ? "Registrar recepción"
                      : "Registrar compra"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
