import { Dialog } from "radix-ui";
import { useState } from "react";

interface Props {
  titulo: string;
  detalle: string;
  accion: string;
  peligro?: boolean;
  enviando: boolean;
  alConfirmar: (motivo: string) => void;
  alCerrar: () => void;
}

/** Confirmación con motivo obligatorio: cerrar o cancelar una orden, anular una compra o un pago. */
export function Motivo({
  titulo,
  detalle,
  accion,
  peligro,
  enviando,
  alConfirmar,
  alCerrar,
}: Props) {
  const [motivo, setMotivo] = useState("");
  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(92vw,440px)] -translate-x-1/2 -translate-y-1/2 rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">{titulo}</Dialog.Title>
          <Dialog.Description className="mt-1.5 text-sm text-muted-foreground">
            {detalle}
          </Dialog.Description>
          <label htmlFor="motivo-compras" className="mt-5 block text-sm font-medium">
            Motivo
          </label>
          <textarea
            id="motivo-compras"
            rows={3}
            maxLength={300}
            value={motivo}
            onChange={(e) => {
              setMotivo(e.target.value);
            }}
            className="mt-2 w-full rounded-xl border bg-background px-3 py-2 text-sm outline-none focus:border-primary"
          />
          <div className="mt-6 flex justify-end gap-2">
            <Dialog.Close className="h-10 rounded-full border px-4 text-sm">Volver</Dialog.Close>
            <button
              type="button"
              disabled={motivo.trim().length < 5 || enviando}
              onClick={() => {
                alConfirmar(motivo.trim());
              }}
              className={
                peligro
                  ? "h-10 rounded-full bg-destructive px-4 text-sm font-medium text-white disabled:opacity-50"
                  : "h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              }
            >
              {enviando ? "Guardando…" : accion}
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
