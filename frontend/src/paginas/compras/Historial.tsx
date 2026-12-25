import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { Fragment, useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  useComprasAnularCompra,
  useComprasListarCompras,
  useComprasObtenerCompra,
} from "@/api/generado/compras/compras";
import type { CompraResumen } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { Motivo } from "./Motivo";
import { fecha } from "./textos";

const POR_PAGINA = 10;

function Detalle({ compra, alAnular }: { compra: CompraResumen; alAnular?: () => void }) {
  const { data, isPending } = useComprasObtenerCompra(compra.id);
  if (isPending || !data)
    return <div className="h-24 animate-pulse rounded-[14px] bg-muted" aria-busy="true" />;
  return (
    <div className="rounded-[14px] border bg-card p-4">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[520px] text-[13px]">
          <thead>
            <tr className="text-left text-xs text-muted-foreground [&>th]:py-1.5 [&>th]:font-medium">
              <th scope="col">Producto</th>
              <th scope="col" className="text-right">
                Cantidad
              </th>
              <th scope="col" className="text-right">
                Costo
              </th>
              <th scope="col" className="text-right">
                Con flete
              </th>
              <th scope="col" className="text-right">
                Total
              </th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((i) => (
              <tr key={i.variante_id} className="border-t">
                <td className="py-2">
                  <span className="block">{i.descripcion}</span>
                  <span className="block text-xs text-muted-foreground">
                    {i.sku}
                    {i.es_adicional && " · no incluido en la orden"}
                  </span>
                </td>
                <td className="py-2 text-right">{i.cantidad}</td>
                <td className="py-2 text-right">{pesos(i.costo_unitario)}</td>
                <td className="py-2 text-right text-muted-foreground">
                  {pesos(i.costo_unitario_final)}
                </td>
                <td className="py-2 text-right">{pesos(i.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>
          Flete {pesos(data.transporte)} ({porcentaje(data.flete_pct)},{" "}
          {data.reparto_flete === "POR_VALOR" ? "repartido por valor" : "por unidades"})
          {data.transportadora && ` · ${data.transportadora}`}
          {aNumero(data.por_pagar) > 0 && ` · por pagar ${pesos(data.por_pagar)}`}
        </span>
        {alAnular && data.estado === "REGISTRADA" && (
          <button
            type="button"
            onClick={alAnular}
            className="h-8 rounded-full border bg-card px-3 text-xs text-[#c23030] hover:bg-muted dark:text-destructive"
          >
            Anular compra
          </button>
        )}
      </div>
    </div>
  );
}

/** Las compras que ya llegaron, con el costo real de cada producto. */
export function Historial({ puedeAnular }: { puedeAnular: boolean }) {
  const [pagina, setPagina] = useState(0);
  const [abierta, setAbierta] = useState<string | null>(null);
  const [anulando, setAnulando] = useState<CompraResumen | null>(null);
  const { data, isPending, error } = useComprasListarCompras(
    { limite: POR_PAGINA, desplazamiento: pagina * POR_PAGINA },
    { query: { placeholderData: (p) => p } },
  );
  const consultas = useQueryClient();
  const anular = useComprasAnularCompra();
  const total = data?.total ?? 0;

  if (isPending) return <Cargando />;
  if (error) return <ErrorDeCarga error={error} />;
  if (!data.elementos.length) return <SinDatos>Sin compras registradas.</SinDatos>;
  return (
    <>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[640px] border-separate border-spacing-0 text-[13px]">
          <thead>
            <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
              <th scope="col">Fecha</th>
              <th scope="col">Proveedor</th>
              <th scope="col">Factura</th>
              <th scope="col" className="text-right">
                Mercancía
              </th>
              <th scope="col" className="text-right">
                Flete
              </th>
              <th scope="col" className="text-right">
                Total
              </th>
              <th scope="col">Pago</th>
              <th scope="col">
                <span className="sr-only">Detalle</span>
              </th>
            </tr>
          </thead>
          <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:align-middle">
            {data.elementos.map((c) => {
              const abre = abierta === c.id;
              const anulada = c.estado === "ANULADA";
              return (
                <Fragment key={c.id}>
                  <tr className={cn(abre && "bg-[#f7f9fe] dark:bg-white/[0.03]")}>
                    <td className="whitespace-nowrap">
                      <span className="block">{fecha(c.fecha)}</span>
                      <span className="block text-xs text-muted-foreground">{c.numero}</span>
                    </td>
                    <td className="font-medium">{c.proveedor_nombre}</td>
                    <td className="text-muted-foreground">{c.factura_proveedor ?? "—"}</td>
                    <td className="text-right whitespace-nowrap">{pesos(c.subtotal)}</td>
                    <td className="text-right whitespace-nowrap text-muted-foreground">
                      {aNumero(c.transporte) ? pesos(c.transporte) : "—"}
                    </td>
                    <td
                      className={cn(
                        "text-right whitespace-nowrap",
                        anulada && "text-muted-foreground line-through",
                      )}
                    >
                      {pesos(c.total)}
                    </td>
                    <td>
                      <span
                        className={cn(
                          "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium",
                          anulada
                            ? "bg-muted text-muted-foreground"
                            : c.forma_pago === "CREDITO"
                              ? "bg-[#e8effd] text-[#2563d9] dark:bg-primary/15 dark:text-[#8db6fa]"
                              : "bg-[#e6f5ec] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
                        )}
                      >
                        {anulada ? "Anulada" : c.forma_pago === "CREDITO" ? "Crédito" : "Contado"}
                      </span>
                    </td>
                    <td className="text-right">
                      <button
                        type="button"
                        aria-label={`${abre ? "Cerrar" : "Ver"} el detalle de la compra ${c.numero}`}
                        aria-expanded={abre}
                        onClick={() => {
                          setAbierta(abre ? null : c.id);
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
                      <td colSpan={8} className="bg-[#f7f9fe] dark:bg-white/[0.03]">
                        <Detalle
                          compra={c}
                          alAnular={
                            puedeAnular
                              ? () => {
                                  setAnulando(c);
                                }
                              : undefined
                          }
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
      <nav
        aria-label="Páginas"
        className="mt-4 flex flex-wrap items-center justify-between gap-3 text-[13px] text-muted-foreground"
      >
        <span>
          Mostrando {pagina * POR_PAGINA + 1}–{Math.min((pagina + 1) * POR_PAGINA, total)} de{" "}
          {total} compras
        </span>
        <div className="flex gap-1.5">
          <button
            type="button"
            disabled={pagina === 0}
            onClick={() => {
              setPagina(pagina - 1);
            }}
            className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
          >
            Anterior
          </button>
          <button
            type="button"
            disabled={(pagina + 1) * POR_PAGINA >= total}
            onClick={() => {
              setPagina(pagina + 1);
            }}
            className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
          >
            Siguiente
          </button>
        </div>
      </nav>
      {anulando && (
        <Motivo
          titulo={`Anular la compra ${anulando.numero}`}
          detalle="Las unidades se retiran del inventario y la cuenta por pagar se cancela. Solo es posible si esas unidades no se han vendido."
          accion="Anular compra"
          peligro
          enviando={anular.isPending}
          alConfirmar={(motivo) => {
            anular.mutate(
              { compraId: anulando.id, data: { motivo } },
              {
                onSuccess: () => {
                  toast.success(`La compra ${anulando.numero} quedó anulada`);
                  void consultas.invalidateQueries();
                  setAnulando(null);
                },
                onError: (e) => {
                  toast.error(
                    e instanceof ErrorApi ? e.message : "No fue posible anular la compra",
                  );
                },
              },
            );
          }}
          alCerrar={() => {
            setAnulando(null);
          }}
        />
      )}
    </>
  );
}
