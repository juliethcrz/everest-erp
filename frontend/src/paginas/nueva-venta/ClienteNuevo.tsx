import { useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useClientesCrearCliente } from "@/api/generado/clientes/clientes";
import { useTerritorioListarMunicipios } from "@/api/generado/territorio/territorio";
import { useDemorado } from "@/lib/useDemorado";

interface Props {
  nombreInicial: string;
  celularInicial: string;
  alCerrar: () => void;
  alCrear: (id: string) => void;
}

const CAMPO =
  "h-11 w-full rounded-xl border bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-4 focus:ring-primary/15";

/** Lo mínimo para venderle a alguien nuevo: nombre, celular y municipio (RF-016). */
export function ClienteNuevo({ nombreInicial, celularInicial, alCerrar, alCrear }: Props) {
  const [nombre, setNombre] = useState(nombreInicial);
  const [celular, setCelular] = useState(celularInicial);
  const [municipio, setMunicipio] = useState("");
  const [lugar, setLugar] = useState("");
  const [autoriza, setAutoriza] = useState(false);
  const buscar = useDemorado(lugar.trim(), 250);
  const municipios = useTerritorioListarMunicipios(
    { buscar, limite: 8 },
    { query: { enabled: buscar.length >= 2 && !municipio } },
  );
  const consultas = useQueryClient();
  const crear = useClientesCrearCliente();
  const valido = nombre.trim().length >= 2 && /^3\d{9}$/.test(celular) && municipio !== "";

  const guardar = () => {
    crear.mutate(
      {
        data: {
          nombre: nombre.trim(),
          celular,
          municipio_codigo: municipio,
          autoriza_tratamiento_datos: autoriza,
        },
      },
      {
        onSuccess: (cliente) => {
          toast.success(`${cliente.nombre} quedó registrado`);
          void consultas.invalidateQueries({ queryKey: ["/api/clientes"] });
          alCrear(cliente.id);
        },
        onError: (error) => {
          toast.error(
            error instanceof ErrorApi ? error.message : "No fue posible crear el cliente",
          );
        },
      },
    );
  };

  return (
    <Dialog.Root
      open
      onOpenChange={(abierto) => {
        if (!abierto) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(92vw,460px)] -translate-x-1/2 -translate-y-1/2 rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">Cliente nuevo</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Los demás datos (documento, correo, cupo) se completan en Clientes.
          </Dialog.Description>
          <form
            className="mt-5 grid gap-3.5"
            onSubmit={(e) => {
              e.preventDefault();
              if (valido) guardar();
            }}
          >
            <label className="grid gap-1.5 text-sm font-medium">
              Nombre
              <input
                value={nombre}
                onChange={(e) => {
                  setNombre(e.target.value);
                }}
                className={CAMPO}
                autoComplete="off"
                required
                minLength={2}
                maxLength={150}
              />
            </label>
            <label className="grid gap-1.5 text-sm font-medium">
              Celular
              <input
                value={celular}
                onChange={(e) => {
                  setCelular(e.target.value.replace(/\D/g, "").slice(0, 10));
                }}
                inputMode="numeric"
                placeholder="3105551234"
                className={CAMPO}
                aria-describedby="celular-ayuda"
              />
              <span id="celular-ayuda" className="text-xs font-normal text-muted-foreground">
                10 dígitos. Canal para comprobantes y recordatorios de pago.
              </span>
            </label>
            <div className="relative grid gap-1.5 text-sm font-medium">
              <label htmlFor="municipio-nuevo">Municipio</label>
              <input
                id="municipio-nuevo"
                value={lugar}
                onChange={(e) => {
                  setLugar(e.target.value);
                  setMunicipio("");
                }}
                placeholder="Buscar municipio: Chiscas, Tunja…"
                className={CAMPO}
                autoComplete="off"
              />
              {!municipio && (municipios.data?.length ?? 0) > 0 && (
                <ul className="absolute inset-x-0 top-full z-10 mt-1 max-h-56 overflow-auto rounded-xl border bg-card p-1 shadow-3">
                  {municipios.data?.map((m) => (
                    <li key={m.codigo}>
                      <button
                        type="button"
                        onClick={() => {
                          setMunicipio(m.codigo);
                          setLugar(m.nombre);
                        }}
                        className="w-full rounded-lg px-3 py-2 text-left text-sm font-normal hover:bg-muted"
                      >
                        {m.nombre}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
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
                Autoriza el tratamiento de sus datos para recibir mensajes de Everest
                <span className="block text-xs text-muted-foreground">
                  Ley 1581 de 2012. Sin esta autorización no se envían mensajes por WhatsApp.
                </span>
              </span>
            </label>
            <div className="mt-2 flex justify-end gap-2">
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={!valido || crear.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {crear.isPending ? "Guardando…" : "Crear y seleccionar"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
