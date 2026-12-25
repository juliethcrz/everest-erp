import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  gastosActualizarFijo,
  gastosCrearFijo,
  useGastosListarCategorias,
} from "@/api/generado/gastos/gastos";
import type { GastoFijoSalida, MedioPago } from "@/api/generado/modelos";
import { aNumero } from "@/lib/formato";

import { MediosDePago } from "./RegistrarGasto";
import { CAMPO, GRUPO } from "./textos";

/** Crear un gasto fijo o cambiar su valor, día, beneficiario, medio o pausarlo. */
export function FormularioFijo({
  fijo,
  alCerrar,
}: {
  fijo?: GastoFijoSalida;
  alCerrar: () => void;
}) {
  const categorias = useGastosListarCategorias();
  const [descripcion, setDescripcion] = useState(fijo?.descripcion ?? "");
  const [categoriaId, setCategoriaId] = useState("");
  const [valor, setValor] = useState(fijo ? Math.round(aNumero(fijo.valor)) : 0);
  const [dia, setDia] = useState(fijo?.dia_del_mes ?? 1);
  const [beneficiario, setBeneficiario] = useState(fijo?.beneficiario ?? "");
  const [medio, setMedio] = useState<MedioPago>(fijo?.medio_pago ?? "TRANSFERENCIA");
  const [activo, setActivo] = useState(fijo?.activo ?? true);
  const consultas = useQueryClient();
  const guardar = useMutation({
    mutationFn: () => {
      const comunes = { valor: String(valor), dia_del_mes: dia, medio_pago: medio };
      const quien = beneficiario.trim() || null;
      return fijo
        ? gastosActualizarFijo(fijo.id, { ...comunes, beneficiario: quien, activo })
        : gastosCrearFijo({
            ...comunes,
            descripcion: descripcion.trim(),
            categoria_id: categoriaId,
            ...(quien && { beneficiario: quien }),
          });
    },
    onSuccess: (f) => {
      toast.success(
        fijo ? `${f.descripcion} actualizado` : `${f.descripcion} quedó como gasto fijo`,
      );
      void consultas.invalidateQueries();
      alCerrar();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No se pudo guardar el gasto fijo");
    },
  });
  const valido =
    valor > 0 && dia >= 1 && dia <= 28 && (fijo ?? (descripcion.trim().length >= 3 && categoriaId));

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92vh] w-[min(94vw,480px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">
            {fijo ? fijo.descripcion : "Nuevo gasto fijo"}
          </Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            {fijo
              ? `${fijo.categoria}. Los cambios aplican desde este mes.`
              : "Lo que se paga todos los meses. El sistema avisa si llega el día y no se ha registrado."}
          </Dialog.Description>
          <form
            className="mt-5 grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (valido) guardar.mutate();
            }}
          >
            {!fijo && (
              <>
                <label className="grid gap-1.5 text-sm font-medium">
                  Qué se paga
                  <input
                    value={descripcion}
                    maxLength={150}
                    placeholder="Ej.: arriendo del local"
                    onChange={(e) => {
                      setDescripcion(e.target.value);
                    }}
                    className={CAMPO}
                  />
                </label>
                <label className="grid gap-1.5 text-sm font-medium">
                  Categoría
                  <select
                    value={categoriaId}
                    onChange={(e) => {
                      setCategoriaId(e.target.value);
                    }}
                    className={CAMPO}
                  >
                    <option value="" disabled>
                      Elige una
                    </option>
                    {(categorias.data ?? []).map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.nombre} · {GRUPO[c.grupo].toLowerCase()}
                      </option>
                    ))}
                  </select>
                </label>
              </>
            )}
            <div className="grid grid-cols-[1fr_120px] gap-4">
              <label className="grid gap-1.5 text-sm font-medium">
                Valor mensual
                <input
                  inputMode="numeric"
                  value={valor ? valor.toLocaleString("es-CO") : ""}
                  placeholder="$ 0"
                  onChange={(e) => {
                    setValor(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
                  }}
                  className={CAMPO}
                />
              </label>
              <label className="grid gap-1.5 text-sm font-medium">
                Día del mes
                <input
                  inputMode="numeric"
                  value={dia || ""}
                  onChange={(e) => {
                    setDia(Math.min(28, Number(e.target.value.replace(/\D/g, "").slice(0, 2))));
                  }}
                  className={CAMPO}
                />
              </label>
            </div>
            <p className="-mt-2 text-xs text-muted-foreground">
              Hasta el día 28, para que exista en todos los meses.
            </p>
            <label className="grid gap-1.5 text-sm font-medium">
              <span>
                A quién se le paga{" "}
                <span className="font-normal text-muted-foreground">(opcional)</span>
              </span>
              <input
                value={beneficiario}
                maxLength={120}
                onChange={(e) => {
                  setBeneficiario(e.target.value);
                }}
                className={CAMPO}
              />
            </label>
            <MediosDePago valor={medio} alCambiar={setMedio} />
            {fijo && (
              <label className="flex items-start gap-2.5 text-sm">
                <input
                  type="checkbox"
                  checked={!activo}
                  onChange={(e) => {
                    setActivo(!e.target.checked);
                  }}
                  className="mt-0.5 size-4 accent-[#13254a]"
                />
                <span>
                  Pausarlo
                  <span className="block text-xs text-muted-foreground">
                    Deja de avisar y de contar en el punto de equilibrio.
                  </span>
                </span>
              </label>
            )}
            <div className="flex justify-end gap-2">
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={!valido || guardar.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {guardar.isPending ? "Guardando…" : "Guardar"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
