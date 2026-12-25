import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  gastosCrearCategoria,
  getGastosListarCategoriasQueryKey,
  gastosRegistrarGasto,
  useGastosListarCategorias,
} from "@/api/generado/gastos/gastos";
import type { GastoFijoSalida, GrupoGasto, MedioPago } from "@/api/generado/modelos";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";
import { CAMPO, GRUPO, hoyISO } from "./textos";

const MEDIOS: MedioPago[] = ["EFECTIVO", "NEQUI", "DAVIPLATA", "TRANSFERENCIA", "TARJETA"];
const NUEVA = "__nueva__";

export function MediosDePago({
  valor,
  alCambiar,
}: {
  valor: MedioPago;
  alCambiar: (m: MedioPago) => void;
}) {
  return (
    <div role="group" aria-label="Medio de pago" className="flex flex-wrap gap-2">
      {MEDIOS.map((m) => (
        <button
          key={m}
          type="button"
          aria-pressed={valor === m}
          onClick={() => {
            alCambiar(m);
          }}
          className={cn(
            "h-9 rounded-full px-3.5 text-[13px]",
            valor === m
              ? "bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
              : "border bg-card hover:bg-muted",
          )}
        >
          {nombreDelMedio(m)}
        </button>
      ))}
    </div>
  );
}

/** Registrar un gasto suelto o el de un gasto fijo del mes (que llega ya lleno). */
export function RegistrarGasto({
  sedeId,
  fijo,
  alCerrar,
}: {
  sedeId: string;
  fijo?: GastoFijoSalida;
  alCerrar: () => void;
}) {
  const categorias = useGastosListarCategorias();
  const hoy = hoyISO();
  const [fecha, setFecha] = useState(hoy);
  const [categoriaId, setCategoriaId] = useState("");
  const [nueva, setNueva] = useState<{ nombre: string; grupo: GrupoGasto }>({
    nombre: "",
    grupo: "OPERATIVO",
  });
  const [descripcion, setDescripcion] = useState(fijo?.descripcion ?? "");
  const [beneficiario, setBeneficiario] = useState(fijo?.beneficiario ?? "");
  const [medio, setMedio] = useState<MedioPago>(fijo?.medio_pago ?? "EFECTIVO");
  const [valor, setValor] = useState(fijo ? Math.round(aNumero(fijo.valor)) : 0);
  const consultas = useQueryClient();
  // El fijo trae el nombre de su categoría, no el id: se busca en la lista
  const categoriaDelFijo = categorias.data?.find((c) => c.nombre === fijo?.categoria)?.id;
  const categoria = categoriaId || categoriaDelFijo || "";

  const registrar = useMutation({
    mutationFn: async () => {
      let id = categoria;
      if (id === NUEVA) {
        id = (await gastosCrearCategoria({ nombre: nueva.nombre.trim(), grupo: nueva.grupo })).id;
        // Si el gasto falla después, el reintento usa la categoría ya creada
        setCategoriaId(id);
        void consultas.invalidateQueries({ queryKey: getGastosListarCategoriasQueryKey() });
      }
      return gastosRegistrarGasto({
        fecha,
        categoria_id: id,
        sede_id: sedeId,
        descripcion: descripcion.trim(),
        medio_pago: medio,
        valor: String(valor),
        ...(beneficiario.trim() && { beneficiario: beneficiario.trim() }),
        ...(fijo && { gasto_fijo_id: fijo.id }),
      });
    },
    onSuccess: (g) => {
      toast.success(`Gasto ${g.numero} por ${pesos(g.valor)} registrado`);
      void consultas.invalidateQueries();
      alCerrar();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No se pudo registrar el gasto");
    },
  });
  const valido =
    valor > 0 &&
    descripcion.trim().length >= 3 &&
    fecha <= hoy &&
    (categoria === NUEVA ? nueva.nombre.trim().length >= 3 : categoria !== "");
  const grupos = new Map<GrupoGasto, { id: string; nombre: string }[]>();
  for (const c of categorias.data ?? []) grupos.set(c.grupo, [...(grupos.get(c.grupo) ?? []), c]);

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92vh] w-[min(94vw,500px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">
            {fijo ? `Registrar ${fijo.descripcion}` : "Registrar gasto"}
          </Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            {fijo
              ? `Gasto fijo del día ${String(fijo.dia_del_mes)}. Ajusta el valor si este mes cambió.`
              : "Queda en el mes de la fecha que elijas y en la bitácora con tu nombre."}
          </Dialog.Description>
          <form
            className="mt-5 grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (valido) registrar.mutate();
            }}
          >
            <label className="grid gap-1.5 text-sm font-medium">
              Valor
              <input
                inputMode="numeric"
                autoFocus
                value={valor ? valor.toLocaleString("es-CO") : ""}
                placeholder="$ 0"
                onChange={(e) => {
                  setValor(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
                }}
                className="h-[50px] rounded-[14px] border bg-background px-4 text-lg outline-none focus:border-primary"
              />
            </label>
            <label className="grid gap-1.5 text-sm font-medium">
              Descripción
              <input
                value={descripcion}
                maxLength={200}
                placeholder="Ej.: recibo de la luz de noviembre"
                onChange={(e) => {
                  setDescripcion(e.target.value);
                }}
                className={CAMPO}
              />
            </label>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="grid gap-1.5 text-sm font-medium">
                Categoría
                <select
                  value={categoria}
                  onChange={(e) => {
                    setCategoriaId(e.target.value);
                  }}
                  className={CAMPO}
                >
                  <option value="" disabled>
                    Elige una
                  </option>
                  {[...grupos].map(([grupo, lista]) => (
                    <optgroup key={grupo} label={GRUPO[grupo]}>
                      {lista.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.nombre}
                        </option>
                      ))}
                    </optgroup>
                  ))}
                  <option value={NUEVA}>+ Nueva categoría…</option>
                </select>
              </label>
              <label className="grid gap-1.5 text-sm font-medium">
                Fecha
                <input
                  type="date"
                  value={fecha}
                  max={hoy}
                  onChange={(e) => {
                    setFecha(e.target.value);
                  }}
                  className={CAMPO}
                />
              </label>
            </div>
            {categoria === NUEVA && (
              <div className="grid gap-3 rounded-[14px] bg-muted p-3.5 sm:grid-cols-2">
                <label className="grid gap-1.5 text-[13px] font-medium">
                  Nombre de la categoría
                  <input
                    value={nueva.nombre}
                    maxLength={60}
                    onChange={(e) => {
                      setNueva((n) => ({ ...n, nombre: e.target.value }));
                    }}
                    className={CAMPO}
                  />
                </label>
                <label className="grid gap-1.5 text-[13px] font-medium">
                  Tipo de gasto
                  <select
                    value={nueva.grupo}
                    onChange={(e) => {
                      setNueva((n) => ({ ...n, grupo: e.target.value as GrupoGasto }));
                    }}
                    className={CAMPO}
                  >
                    {Object.entries(GRUPO).map(([clave, nombre]) => (
                      <option key={clave} value={clave}>
                        {nombre}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            )}
            <label className="grid gap-1.5 text-sm font-medium">
              <span>
                A quién se le pagó{" "}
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
            <div className="flex justify-end gap-2">
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={!valido || registrar.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {registrar.isPending ? "Registrando…" : `Registrar ${valor ? pesos(valor) : ""}`}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
