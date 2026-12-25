import { useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import type { FormaReintegro, VentaResumen } from "@/api/generado/modelos";
import { useVentasAnular } from "@/api/generado/ventas/ventas";
import { pesos } from "@/lib/formato";

interface Props {
  venta: VentaResumen;
  abierto: boolean;
  alCambiar: (abierto: boolean) => void;
}

/**
 * Anular devuelve todo al inventario. Si la venta ya estaba pagada (toda o una parte), hay
 * que decir qué pasa con esa plata: queda como saldo a favor o se le devuelve.
 */
export function AnularVenta({ venta, abierto, alCambiar }: Props) {
  const [motivo, setMotivo] = useState("");
  const [forma, setForma] = useState<FormaReintegro>("SALDO_A_FAVOR");
  const consultas = useQueryClient();
  const anular = useVentasAnular();
  const pagado = Number(venta.total) - Number(venta.saldo);
  const valido = motivo.trim().length >= 5;

  const confirmar = () => {
    anular.mutate(
      {
        ventaId: venta.id,
        data: { motivo: motivo.trim(), ...(pagado > 0 && { forma_reintegro: forma }) },
      },
      {
        onSuccess: () => {
          toast.success(`La venta ${venta.numero} quedó anulada`);
          void consultas.invalidateQueries();
          alCambiar(false);
          setMotivo("");
        },
        onError: (error) => {
          toast.error(error instanceof ErrorApi ? error.message : "No fue posible anular la venta");
        },
      },
    );
  };

  return (
    <Dialog.Root open={abierto} onOpenChange={alCambiar}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(92vw,460px)] -translate-x-1/2 -translate-y-1/2 rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">
            Anular la venta {venta.numero}
          </Dialog.Title>
          <Dialog.Description className="mt-1.5 text-sm text-muted-foreground">
            {venta.cliente_nombre} · {pesos(venta.total)}. Los productos regresan al inventario y la
            venta se excluye de los informes. Esta acción no se puede deshacer.
          </Dialog.Description>
          <label className="mt-5 block text-sm font-medium" htmlFor="motivo-anulacion">
            Motivo de la anulación
          </label>
          <textarea
            id="motivo-anulacion"
            value={motivo}
            onChange={(e) => {
              setMotivo(e.target.value);
            }}
            maxLength={300}
            rows={3}
            placeholder="Ejemplo: el cliente desistió de la compra antes de la entrega"
            className="mt-2 w-full rounded-xl border bg-background px-3 py-2 text-sm outline-none focus:border-primary"
          />
          {pagado > 0 && (
            <fieldset className="mt-4">
              <legend className="text-sm font-medium">
                Valor pagado: {pesos(pagado)}. Tratamiento del pago recibido
              </legend>
              <div className="mt-2 grid gap-2">
                {(
                  [
                    ["SALDO_A_FAVOR", "Registrar como saldo a favor del cliente"],
                    ["REEMBOLSO", "Reembolsar al cliente"],
                  ] as const
                ).map(([valor, texto]) => (
                  <label key={valor} className="flex items-center gap-2.5 text-sm">
                    <input
                      type="radio"
                      name="forma-reintegro"
                      checked={forma === valor}
                      onChange={() => {
                        setForma(valor);
                      }}
                    />
                    {texto}
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          <div className="mt-6 flex justify-end gap-2">
            <Dialog.Close className="h-10 rounded-full border px-4 text-sm">Cancelar</Dialog.Close>
            <button
              type="button"
              disabled={!valido || anular.isPending}
              onClick={confirmar}
              className="h-10 rounded-full bg-destructive px-4 text-sm font-medium text-white disabled:opacity-50"
            >
              {anular.isPending ? "Anulando…" : "Anular venta"}
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
