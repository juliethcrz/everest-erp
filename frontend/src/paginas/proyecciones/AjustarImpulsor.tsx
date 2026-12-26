import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import type { Impulsor } from "@/api/generado/modelos";
import { proyeccionesAjustarImpulsor } from "@/api/generado/proyecciones/proyecciones";
import { aNumero } from "@/lib/formato";

import { IMPULSOR } from "./textos";

const MINIMO_JUSTIFICACION = 10;

/** Fija un impulsor a mano. Muestra la evidencia y exige una justificación. */
export function AjustarImpulsor({
  impulsor,
  meses,
  alCerrar,
}: {
  impulsor: Impulsor;
  meses: number;
  alCerrar: () => void;
}) {
  const d = IMPULSOR[impulsor.clave];
  const [texto, setTexto] = useState(String(aNumero(impulsor.vigente)).replace(".", ","));
  const [justificacion, setJustificacion] = useState("");
  const valor = Number(texto.replace(/\./g, "").replace(",", "."));
  const valido = texto.trim() !== "" && Number.isFinite(valor);
  const minimo = impulsor.minimo === null ? null : aNumero(impulsor.minimo);
  const maximo = impulsor.maximo === null ? null : aNumero(impulsor.maximo);
  const fuera = valido && minimo !== null && maximo !== null && (valor < minimo || valor > maximo);
  const consultas = useQueryClient();
  const guardar = useMutation({
    mutationFn: () =>
      proyeccionesAjustarImpulsor(impulsor.clave, {
        valor: String(valor),
        justificacion: justificacion.trim(),
      }),
    onSuccess: () => {
      toast.success(`${d.nombre} ajustado`);
      void consultas.invalidateQueries();
      alCerrar();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible guardar el ajuste");
    },
  });
  const listo = valido && justificacion.trim().length >= MINIMO_JUSTIFICACION;

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[90vh] w-[min(94vw,480px)] -translate-x-1/2 -translate-y-1/2 flex-col overflow-y-auto rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">
            Ajustar {d.nombre.toLowerCase()}
          </Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            {d.descripcion}.
          </Dialog.Description>

          <dl className="mt-4 grid grid-cols-2 gap-2 text-[13px]">
            {[
              ["Calculado", d.formato(impulsor.calculado)],
              ["Meses de historia", String(meses)],
              [
                impulsor.clave === "TENDENCIA" ? "Límite inferior (80 %)" : "Mínimo observado",
                minimo === null ? "—" : d.formato(minimo),
              ],
              [
                impulsor.clave === "TENDENCIA" ? "Límite superior (80 %)" : "Máximo observado",
                maximo === null ? "—" : d.formato(maximo),
              ],
            ].map(([t, v]) => (
              <div key={t} className="rounded-[12px] bg-muted px-3 py-2">
                <dt className="text-[11px] text-muted-foreground">{t}</dt>
                <dd className="mt-0.5 font-medium">{v}</dd>
              </div>
            ))}
          </dl>

          <form
            className="mt-4 flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (listo) guardar.mutate();
            }}
          >
            <label className="grid gap-1.5 text-[13px] font-medium">
              Valor del supuesto
              <input
                inputMode="decimal"
                value={texto}
                onChange={(e) => {
                  setTexto(e.target.value.replace(/[^\d.,-]/g, ""));
                }}
                className="h-10 rounded-lg border bg-background px-3 text-right text-sm font-normal outline-none focus:border-primary"
              />
            </label>
            {fuera && (
              <p className="flex gap-2 rounded-[12px] bg-[#fdf3e1] px-3 py-2 text-xs text-[#7a4a0a] dark:bg-[#a25e0b]/15 dark:text-[#f4c983]">
                <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                Supuesto fuera del rango observado. La justificación debe explicar qué cambia frente
                a la historia.
              </p>
            )}
            <label className="grid gap-1.5 text-[13px] font-medium">
              Justificación
              <textarea
                value={justificacion}
                maxLength={300}
                rows={3}
                placeholder="Ejemplo: nueva línea de duvets premium desde enero"
                onChange={(e) => {
                  setJustificacion(e.target.value);
                }}
                className="resize-none rounded-lg border bg-background px-3 py-2 text-sm font-normal outline-none focus:border-primary"
              />
              <span className="text-[11px] font-normal text-muted-foreground">
                Mínimo {MINIMO_JUSTIFICACION} caracteres. Queda registrada con usuario y fecha.
              </span>
            </label>
            <div className="mt-2 flex justify-end gap-2 border-t pt-4">
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={!listo || guardar.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-40 dark:bg-white dark:text-[#0e0f11]"
              >
                Guardar ajuste
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
