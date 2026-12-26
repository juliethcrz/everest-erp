import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import type { Supuestos } from "@/api/generado/modelos";
import { proyeccionesGuardarSupuestos } from "@/api/generado/proyecciones/proyecciones";
import { aNumero } from "@/lib/formato";

type Campo = "retiro_mensual" | "reinversion_mensual" | "gastos_fijos_adicionales" | "caja_contada";

const CAMPOS: { campo: Campo; etiqueta: string; ayuda?: string }[] = [
  { campo: "retiro_mensual", etiqueta: "Retiro mensual del propietario" },
  { campo: "reinversion_mensual", etiqueta: "Reinversión mensual" },
  {
    campo: "gastos_fijos_adicionales",
    etiqueta: "Gastos fijos adicionales",
    ayuda: "Gastos aún no registrados, como el arriendo de una nueva sede",
  },
  { campo: "caja_contada", etiqueta: "Efectivo contado hoy" },
];

const miles = (n: number) => (n ? n.toLocaleString("es-CO") : "");

/** Lo que no se estima con datos: lo decide la administración. */
export function Decisiones({ supuestos }: { supuestos: Supuestos }) {
  const original = (c: Campo) => Math.round(aNumero(supuestos[c]));
  const [valores, setValores] = useState<Record<Campo, number>>(() => ({
    retiro_mensual: original("retiro_mensual"),
    reinversion_mensual: original("reinversion_mensual"),
    gastos_fijos_adicionales: original("gastos_fijos_adicionales"),
    caja_contada: original("caja_contada"),
  }));
  const cambiados = CAMPOS.filter(
    ({ campo }) =>
      valores[campo] !== original(campo) &&
      !(campo === "caja_contada" && supuestos.caja_contada === null && valores[campo] === 0),
  );
  const consultas = useQueryClient();
  const guardar = useMutation({
    mutationFn: () =>
      proyeccionesGuardarSupuestos(
        Object.fromEntries(cambiados.map(({ campo }) => [campo, String(valores[campo])])),
      ),
    onSuccess: () => {
      toast.success("Decisiones guardadas: el modelo se recalculó");
      void consultas.invalidateQueries();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible guardar las decisiones");
    },
  });

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        guardar.mutate();
      }}
    >
      {CAMPOS.map(({ campo, etiqueta, ayuda }) => (
        <label key={campo} className="grid min-w-0 gap-1 text-[13px] font-medium">
          {etiqueta}
          <input
            inputMode="numeric"
            placeholder="$0"
            value={miles(valores[campo])}
            onChange={(e) => {
              const v = Number(e.target.value.replace(/\D/g, "").slice(0, 12));
              setValores((x) => ({ ...x, [campo]: v }));
            }}
            className="h-9 w-full min-w-0 rounded-lg border bg-background px-3 text-right text-sm font-normal outline-none focus:border-primary"
          />
          {campo === "caja_contada" && supuestos.caja_contada_el && (
            <span className="text-[11px] font-normal text-muted-foreground">
              Último conteo:{" "}
              {new Date(`${supuestos.caja_contada_el}T12:00:00`).toLocaleDateString("es-CO")}. El
              ERP lo actualiza con cada movimiento.
            </span>
          )}
          {ayuda && <span className="text-[11px] font-normal text-muted-foreground">{ayuda}</span>}
        </label>
      ))}
      <button
        type="submit"
        disabled={cambiados.length === 0 || guardar.isPending}
        className="h-9 rounded-full bg-[#0e0f11] px-4 text-[13px] font-medium text-white hover:opacity-90 disabled:opacity-40 dark:bg-white dark:text-[#0e0f11]"
      >
        Guardar decisiones
      </button>
    </form>
  );
}
