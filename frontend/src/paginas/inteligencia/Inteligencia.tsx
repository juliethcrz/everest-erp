import { useState } from "react";

import { entre, useParametro } from "@/lib/parametros";
import { cn } from "@/lib/utils";

import { CambiosPrecio } from "./CambiosPrecio";
import { Cobro } from "./Cobro";
import { Inactivos } from "./Inactivos";
import { Recomendaciones } from "./Recomendaciones";
import { Simuladores } from "./Simuladores";
import { type ClaveSimulador, SIMULADORES } from "./textos";

type Seccion = "plan" | "escenarios";

/** Pantalla 11: plan de acción semanal y simulación de escenarios. Nada aquí cambia datos. */
export function Inteligencia() {
  const simulador = useParametro("simulador");
  const seccionUrl = useParametro("seccion");
  const claves = SIMULADORES.map((s) => s.clave);
  const inicialSimulador = entre<ClaveSimulador>(simulador, claves, "meta");
  const [seccion, setSeccion] = useState<Seccion>(simulador ? "escenarios" : "plan");

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Inteligencia de negocio
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            Plan de acción y simulación de escenarios sobre las cifras reales. Ningún cálculo
            modifica los datos.
          </p>
        </div>
        <div
          role="tablist"
          aria-label="Secciones"
          className="flex gap-0.5 self-start rounded-full bg-muted p-1 md:self-auto"
        >
          {(
            [
              ["plan", "Plan de acción"],
              ["escenarios", "Simulación de escenarios"],
            ] as const
          ).map(([clave, texto]) => (
            <button
              key={clave}
              type="button"
              role="tab"
              aria-selected={seccion === clave}
              onClick={() => {
                setSeccion(clave);
              }}
              className={cn(
                "h-9 rounded-full px-4 text-[13px] whitespace-nowrap text-muted-foreground",
                seccion === clave && "bg-card font-medium text-foreground shadow-1",
              )}
            >
              {texto}
            </button>
          ))}
        </div>
      </div>

      <div role="tabpanel" className="flex flex-col gap-4">
        {seccion === "plan" ? (
          <>
            <Recomendaciones />
            <div
              className={cn(
                "grid grid-cols-1 gap-3 md:gap-3.5 xl:grid-cols-2 xl:gap-4",
                seccionUrl === "inactivos" && "[&>*:last-child]:order-first",
              )}
            >
              <Cobro />
              <Inactivos />
            </div>
            <CambiosPrecio />
          </>
        ) : (
          <Simuladores inicial={inicialSimulador} />
        )}
      </div>
    </div>
  );
}
