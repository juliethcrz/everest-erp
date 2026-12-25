import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Copy } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  gastosCopiarPresupuesto,
  gastosGuardarPresupuesto,
  useGastosListarCategorias,
} from "@/api/generado/gastos/gastos";
import type { CategoriaDelMes, GrupoGasto } from "@/api/generado/modelos";
import { aNumero, nombreDelMes, pesos } from "@/lib/formato";

import { GRUPO } from "./textos";

const error = (e: unknown, texto: string) => {
  toast.error(e instanceof ErrorApi ? e.message : texto);
};

/** El presupuesto del mes por categoría: se escribe o se copia del mes anterior. */
export function Presupuesto({
  mes,
  actual,
  alCerrar,
}: {
  mes: string;
  actual: CategoriaDelMes[];
  alCerrar: () => void;
}) {
  const categorias = useGastosListarCategorias();
  const [valores, setValores] = useState<Record<string, number>>(() =>
    Object.fromEntries(
      actual
        .filter((c) => c.presupuesto !== null)
        .map((c) => [c.categoria_id, Math.round(aNumero(c.presupuesto))]),
    ),
  );
  const consultas = useQueryClient();
  const listo = () => {
    void consultas.invalidateQueries();
    alCerrar();
  };
  const guardar = useMutation({
    mutationFn: () =>
      gastosGuardarPresupuesto(mes, {
        lineas: Object.entries(valores).map(([categoria_id, valor]) => ({
          categoria_id,
          valor: String(valor),
        })),
      }),
    onSuccess: () => {
      toast.success(`Presupuesto de ${nombreDelMes(`${mes}-01`)} guardado`);
      listo();
    },
    onError: (e) => {
      error(e, "No fue posible guardar el presupuesto");
    },
  });
  const copiar = useMutation({
    mutationFn: () => gastosCopiarPresupuesto(mes),
    onSuccess: () => {
      toast.success("Se copió el presupuesto del mes anterior");
      listo();
    },
    onError: (e) => {
      error(e, "No fue posible copiar el presupuesto");
    },
  });
  const total = Object.values(valores).reduce((a, v) => a + v, 0);
  const grupos = new Map<GrupoGasto, { id: string; nombre: string }[]>();
  for (const c of categorias.data ?? []) grupos.set(c.grupo, [...(grupos.get(c.grupo) ?? []), c]);
  const ocupado = guardar.isPending || copiar.isPending;

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[90vh] w-[min(94vw,520px)] -translate-x-1/2 -translate-y-1/2 flex-col rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">
            Presupuesto de <span className="capitalize">{nombreDelMes(`${mes}-01`)}</span>
          </Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Valor presupuestado por categoría. Las categorías sin valor quedan sin presupuesto.
          </Dialog.Description>
          <button
            type="button"
            disabled={ocupado}
            onClick={() => {
              copiar.mutate();
            }}
            className="mt-4 inline-flex h-9 items-center gap-1.5 self-start rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted disabled:opacity-50"
          >
            <Copy className="size-3.5" aria-hidden="true" />
            Copiar del mes anterior
          </button>
          <form
            className="mt-4 flex min-h-0 flex-1 flex-col"
            onSubmit={(e) => {
              e.preventDefault();
              guardar.mutate();
            }}
          >
            <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">
              {[...grupos].map(([grupo, lista]) => (
                <fieldset key={grupo} className="mb-3">
                  <legend className="mb-1.5 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
                    {GRUPO[grupo]}
                  </legend>
                  {lista.map((c) => (
                    <label key={c.id} className="flex items-center gap-3 border-t py-2 text-[13px]">
                      <span className="min-w-0 flex-1">{c.nombre}</span>
                      <input
                        inputMode="numeric"
                        aria-label={`Presupuesto de ${c.nombre}`}
                        placeholder="—"
                        value={valores[c.id] ? (valores[c.id] ?? 0).toLocaleString("es-CO") : ""}
                        onChange={(e) => {
                          const v = Number(e.target.value.replace(/\D/g, "").slice(0, 10));
                          setValores((x) => {
                            const resto = Object.fromEntries(
                              Object.entries(x).filter(([id]) => id !== c.id),
                            );
                            return v ? { ...resto, [c.id]: v } : resto;
                          });
                        }}
                        className="h-9 w-36 rounded-lg border bg-background px-3 text-right outline-none focus:border-primary"
                      />
                    </label>
                  ))}
                </fieldset>
              ))}
            </div>
            <div className="mt-3 flex items-center justify-between gap-3 border-t pt-4">
              <p className="text-sm">
                Total <span className="font-medium">{pesos(total)}</span>
              </p>
              <div className="flex gap-2">
                <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                  Cancelar
                </Dialog.Close>
                <button
                  type="submit"
                  disabled={ocupado}
                  className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
                >
                  {guardar.isPending ? "Guardando…" : "Guardar"}
                </button>
              </div>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
