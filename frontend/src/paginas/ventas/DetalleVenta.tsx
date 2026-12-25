import { Ban, FileText, MessageCircle } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import type { VentaResumen } from "@/api/generado/modelos";
import { useDocumentosWhatsappVenta } from "@/api/generado/documentos/documentos";
import { useVentasObtenerVenta } from "@/api/generado/ventas/ventas";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { abrirComprobante } from "./acciones";
import { AnularVenta } from "./AnularVenta";

const BOTON =
  "inline-flex h-9 items-center gap-2 rounded-full px-3.5 text-[13px] transition-colors";

/** Lo que se ve al desplegar una venta: sus productos y lo que se puede hacer con ella. */
export function DetalleVenta({ venta, compacto }: { venta: VentaResumen; compacto?: boolean }) {
  const { usuario } = useSesion();
  const { data, isPending } = useVentasObtenerVenta(venta.id);
  const whatsapp = useDocumentosWhatsappVenta(venta.id, { query: { staleTime: 5 * 60_000 } });
  const [anulando, setAnulando] = useState(false);
  const anulada = venta.situacion === "ANULADA";
  const puedeAnular = tienePermiso(usuario, "ventas.anular") && !anulada;

  return (
    <div className="space-y-3">
      <div className="overflow-hidden rounded-[14px] border bg-card">
        {isPending || !data ? (
          <div className="h-20 animate-pulse bg-muted" aria-busy="true" />
        ) : (
          <table className="w-full text-[13px]">
            <thead>
              <tr className="text-left text-[11px] text-muted-foreground">
                <th scope="col" className="px-3 py-2 font-medium">
                  Producto
                </th>
                <th scope="col" className="px-3 py-2 text-right font-medium">
                  Cant.
                </th>
                {!compacto && (
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Precio unit.
                  </th>
                )}
                <th scope="col" className="px-3 py-2 text-right font-medium">
                  Total
                </th>
                {!compacto && data.costo_total !== null && (
                  <>
                    <th
                      scope="col"
                      className="hidden px-3 py-2 text-right font-medium xl:table-cell"
                    >
                      Margen
                    </th>
                    <th
                      scope="col"
                      className="hidden px-3 py-2 text-right font-medium xl:table-cell"
                    >
                      Ganancia
                    </th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => {
                const base = aNumero(item.total) - aNumero(item.iva_valor);
                const ganancia =
                  item.costo_total === null ? null : base - aNumero(item.costo_total);
                return (
                  <tr key={item.variante_id} className="border-t">
                    <td className="px-3 py-2">{item.descripcion}</td>
                    <td className="px-3 py-2 text-right">{item.cantidad}</td>
                    {!compacto && (
                      <td className="px-3 py-2 text-right">{pesos(item.precio_unitario)}</td>
                    )}
                    <td className="px-3 py-2 text-right">{pesos(item.total)}</td>
                    {!compacto && ganancia !== null && (
                      <>
                        <td className="hidden px-3 py-2 text-right xl:table-cell">
                          {base ? porcentaje((ganancia / base) * 100) : "—"}
                        </td>
                        <td className="hidden px-3 py-2 text-right text-[#1f7a45] xl:table-cell dark:text-exito">
                          {pesos(ganancia)}
                        </td>
                      </>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className={cn(BOTON, "border bg-card hover:bg-muted")}
          onClick={() => {
            abrirComprobante(venta.id).catch(() => {
              toast.error("No fue posible abrir el comprobante");
            });
          }}
        >
          <FileText className="size-4" aria-hidden="true" />
          Comprobante PDF
        </button>
        {whatsapp.data && !anulada && (
          <a
            href={whatsapp.data.url_whatsapp}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(
              BOTON,
              "bg-[#e8effd] text-[#2563d9] hover:bg-[#d6e4fc] dark:bg-primary/15 dark:text-[#8db6fa]",
            )}
          >
            <MessageCircle className="size-4" aria-hidden="true" />
            Enviar por WhatsApp
          </a>
        )}
        {puedeAnular && (
          <button
            type="button"
            className={cn(
              BOTON,
              "bg-[#fdecec] text-[#c23030] hover:bg-[#fbdada] dark:bg-destructive/15 dark:text-destructive",
            )}
            onClick={() => {
              setAnulando(true);
            }}
          >
            <Ban className="size-4" aria-hidden="true" />
            Anular venta
          </button>
        )}
        <span className="ml-auto text-xs text-muted-foreground">
          {venta.forma_pago === "CREDITO"
            ? venta.vence
              ? `A crédito · vence el ${venta.vence.slice(8, 10)}/${venta.vence.slice(5, 7)}`
              : "A crédito"
            : "De contado"}
        </span>
      </div>
      {whatsapp.data && !whatsapp.data.autoriza_tratamiento_datos && !anulada && (
        <p className="text-xs text-[#a25e0b] dark:text-alerta">
          El cliente no ha autorizado el tratamiento de sus datos. Enviar el mensaje solo si lo
          solicitó.
        </p>
      )}
      {puedeAnular && <AnularVenta venta={venta} abierto={anulando} alCambiar={setAnulando} />}
    </div>
  );
}
