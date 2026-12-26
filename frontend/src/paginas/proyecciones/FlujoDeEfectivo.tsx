import { useState } from "react";

import type { MesDeCaja } from "@/api/generado/modelos";
import { useProyeccionesFlujoDeCaja } from "@/api/generado/proyecciones/proyecciones";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { contable, mesYAnio } from "./textos";

type Clave = keyof MesDeCaja;
type Renglon =
  | { tipo: "seccion"; texto: string }
  | { tipo: "fila" | "subtotal" | "total"; texto: string; clave: Clave; restar?: boolean };

const RENGLONES: Renglon[] = [
  { tipo: "fila", texto: "Efectivo al inicio del período", clave: "efectivo_al_inicio" },
  { tipo: "seccion", texto: "Actividades de operación" },
  { tipo: "fila", texto: "Cobros por ventas de contado", clave: "cobros_de_contado" },
  { tipo: "fila", texto: "Cobros de cartera", clave: "cobros_de_cartera" },
  { tipo: "fila", texto: "Pagos a proveedores", clave: "pagos_a_proveedores", restar: true },
  { tipo: "fila", texto: "Pagos de gastos operacionales", clave: "pagos_de_gastos", restar: true },
  { tipo: "fila", texto: "Reembolsos netos", clave: "reembolsos_netos" },
  { tipo: "subtotal", texto: "Flujo de actividades de operación", clave: "flujo_de_operacion" },
  { tipo: "seccion", texto: "Actividades de inversión" },
  { tipo: "subtotal", texto: "Reinversión en el negocio", clave: "flujo_de_inversion" },
  { tipo: "seccion", texto: "Actividades de financiación" },
  { tipo: "subtotal", texto: "Retiros del propietario", clave: "flujo_de_financiacion" },
  { tipo: "subtotal", texto: "Variación neta del efectivo", clave: "flujo_neto" },
  { tipo: "total", texto: "Efectivo al cierre del período", clave: "efectivo_al_cierre" },
];

const valor = (m: MesDeCaja, r: Renglon) => {
  if (r.tipo === "seccion") return "";
  const v = m[r.clave];
  if (v === null) return "—";
  if (typeof v !== "string") return "";
  return contable(v, r.restar);
};

/** Estado de flujos de efectivo por el método directo: meses reales y dos proyectados. */
export function FlujoDeEfectivo() {
  const consulta = useProyeccionesFlujoDeCaja({ meses: 5 });
  const d = consulta.data;
  const [elegido, setElegido] = useState<number | null>(null);
  if (consulta.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!d)
    return (
      <Tarjeta>
        <ErrorDeCarga error={consulta.error} />
      </Tarjeta>
    );
  const actual = elegido ?? d.meses.findIndex((m) => m.proyectado) - 1;

  const tabla = (meses: MesDeCaja[], className?: string) => (
    <table className={cn("w-full border-separate border-spacing-0 text-[13px]", className)}>
      <thead>
        <tr className="text-right text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:first-child]:text-left [&>th:last-child]:rounded-r-xl">
          <th scope="col">Concepto</th>
          {meses.map((m) => (
            <th
              key={m.mes}
              scope="col"
              className={cn(m.proyectado && "text-[#2563d9]! dark:text-[#9bb8f0]!")}
            >
              {mesYAnio(m.mes)}
              {m.proyectado && <span className="block text-[10px] font-normal">proyectado</span>}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="[&_td]:px-3 [&_td]:py-2 [&_td]:text-right [&_td]:whitespace-nowrap [&_td:first-child]:text-left [&_td:first-child]:whitespace-normal">
        {RENGLONES.map((r) =>
          r.tipo === "seccion" ? (
            <tr key={r.texto}>
              <td
                colSpan={meses.length + 1}
                className="pt-4! text-[11px] font-medium tracking-wide text-[#2563d9] uppercase dark:text-[#9bb8f0]"
              >
                {r.texto}
              </td>
            </tr>
          ) : (
            <tr
              key={r.texto}
              className={cn(
                r.tipo === "subtotal" && "font-medium [&_td]:border-t",
                r.tipo === "total" &&
                  "font-medium [&_td]:bg-[#0f2347] [&_td]:text-white [&_td:first-child]:rounded-l-xl [&_td:last-child]:rounded-r-xl",
                r.tipo === "fila" &&
                  r.clave !== "efectivo_al_inicio" &&
                  "[&_td:first-child]:pl-6 [&_td:first-child]:text-muted-foreground",
              )}
            >
              <td>{r.texto}</td>
              {meses.map((m) => (
                <td
                  key={m.mes}
                  className={cn(
                    r.tipo !== "total" &&
                      aNumero(m[r.clave] as string) < 0 &&
                      r.tipo !== "fila" &&
                      "text-[#c23030] dark:text-destructive",
                  )}
                >
                  {valor(m, r)}
                </td>
              ))}
            </tr>
          ),
        )}
      </tbody>
    </table>
  );

  return (
    <Tarjeta
      titulo="Estado de flujos de efectivo"
      subtitulo="Método directo según la NIIF para las Pymes (sección 7). Los meses proyectados usan el escenario base y la cartera esperada según el plazo de pago de cada cliente."
    >
      <div className="mt-4 hidden overflow-x-auto md:block">{tabla(d.meses)}</div>
      <div className="mt-4 md:hidden">
        <div className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-2">
          {d.meses.map((m, i) => (
            <button
              key={m.mes}
              type="button"
              onClick={() => {
                setElegido(i);
              }}
              className={cn(
                "h-8 shrink-0 rounded-full border px-3 text-xs",
                i === actual &&
                  "border-transparent bg-[#0e0f11] text-white dark:bg-white dark:text-[#0e0f11]",
              )}
            >
              {mesYAnio(m.mes)}
              {m.proyectado && " · proy."}
            </button>
          ))}
        </div>
        {d.meses[actual] && tabla([d.meses[actual]])}
      </div>
      <p className="mt-3 text-[11px] text-muted-foreground">
        Cartera esperada en los meses proyectados: {pesos(d.cartera_esperada)}. Cartera de cobro
        lento, posterior: {pesos(d.cartera_lenta)}.
      </p>
    </Tarjeta>
  );
}
