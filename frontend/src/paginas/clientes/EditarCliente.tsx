import { useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useClientesActualizarCliente } from "@/api/generado/clientes/clientes";
import type { ClienteSalida } from "@/api/generado/modelos";
import { aNumero } from "@/lib/formato";

const CAMPO =
  "h-11 w-full rounded-xl border bg-background px-3.5 text-sm font-normal outline-none focus:border-primary focus:ring-4 focus:ring-primary/15";

/** Datos de contacto y condiciones de crédito. El cupo solo lo cambia quien tiene permiso. */
export function EditarCliente({
  cliente,
  puedeCupo,
  alCerrar,
}: {
  cliente: ClienteSalida;
  puedeCupo: boolean;
  alCerrar: () => void;
}) {
  const [nombre, setNombre] = useState(cliente.nombre);
  const [celular, setCelular] = useState(cliente.celular ?? "");
  const [correo, setCorreo] = useState(cliente.correo ?? "");
  const [direccion, setDireccion] = useState(cliente.direccion ?? "");
  const [cupo, setCupo] = useState(
    cliente.cupo_credito === null ? 0 : Math.round(aNumero(cliente.cupo_credito)),
  );
  const [dias, setDias] = useState(cliente.dias_credito);
  const [autoriza, setAutoriza] = useState(cliente.autoriza_tratamiento_datos);
  const consultas = useQueryClient();
  const guardar = useClientesActualizarCliente();
  const valido = nombre.trim().length >= 2 && /^3\d{9}$/.test(celular) && dias >= 0 && dias <= 180;

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92dvh] w-[min(92vw,520px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">Editar a {cliente.nombre}</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Cada cambio queda registrado en la bitácora con el usuario.
          </Dialog.Description>
          <form
            className="mt-5 grid gap-3.5"
            onSubmit={(e) => {
              e.preventDefault();
              if (!valido) return;
              guardar.mutate(
                {
                  clienteId: cliente.id,
                  data: {
                    nombre: nombre.trim(),
                    celular,
                    correo: correo.trim() || null,
                    direccion: direccion.trim() || null,
                    autoriza_tratamiento_datos: autoriza,
                    ...(puedeCupo && { cupo_credito: cupo || null, dias_credito: dias }),
                  },
                },
                {
                  onSuccess: () => {
                    toast.success("Cliente actualizado");
                    void consultas.invalidateQueries();
                    alCerrar();
                  },
                  onError: (er) => {
                    toast.error(er instanceof ErrorApi ? er.message : "No fue posible guardar");
                  },
                },
              );
            }}
          >
            <label className="grid gap-1.5 text-sm font-medium">
              Nombre
              <input
                value={nombre}
                maxLength={150}
                onChange={(e) => {
                  setNombre(e.target.value);
                }}
                className={CAMPO}
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1.5 text-sm font-medium">
                Celular
                <input
                  inputMode="numeric"
                  value={celular}
                  onChange={(e) => {
                    setCelular(e.target.value.replace(/\D/g, "").slice(0, 10));
                  }}
                  className={CAMPO}
                />
              </label>
              <label className="grid gap-1.5 text-sm font-medium">
                Correo
                <input
                  type="email"
                  value={correo}
                  onChange={(e) => {
                    setCorreo(e.target.value);
                  }}
                  className={CAMPO}
                />
              </label>
            </div>
            <label className="grid gap-1.5 text-sm font-medium">
              Dirección
              <input
                value={direccion}
                maxLength={200}
                onChange={(e) => {
                  setDireccion(e.target.value);
                }}
                className={CAMPO}
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1.5 text-sm font-medium">
                Cupo de crédito
                <input
                  inputMode="numeric"
                  disabled={!puedeCupo}
                  value={cupo ? cupo.toLocaleString("es-CO") : ""}
                  placeholder="Sin cupo: solo ventas de contado"
                  onChange={(e) => {
                    setCupo(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
                  }}
                  className={`${CAMPO} disabled:bg-muted disabled:text-muted-foreground`}
                />
              </label>
              <label className="grid gap-1.5 text-sm font-medium">
                Plazo de pago (días)
                <input
                  inputMode="numeric"
                  disabled={!puedeCupo}
                  value={dias}
                  onChange={(e) => {
                    setDias(Number(e.target.value.replace(/\D/g, "").slice(0, 3)));
                  }}
                  className={`${CAMPO} disabled:bg-muted disabled:text-muted-foreground`}
                />
              </label>
            </div>
            {!puedeCupo && (
              <p className="-mt-1.5 text-xs text-muted-foreground">
                El cupo y el plazo los asigna un administrador.
              </p>
            )}
            <label className="flex items-start gap-2.5 text-sm">
              <input
                type="checkbox"
                checked={autoriza}
                onChange={(e) => {
                  setAutoriza(e.target.checked);
                }}
                className="mt-1"
              />
              <span>
                Autoriza el tratamiento de sus datos para recibir mensajes{" "}
                <span className="block text-xs text-muted-foreground">Ley 1581 de 2012.</span>
              </span>
            </label>
            <div className="mt-2 flex justify-end gap-2">
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={!valido || guardar.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {guardar.isPending ? "Guardando…" : "Guardar cambios"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
