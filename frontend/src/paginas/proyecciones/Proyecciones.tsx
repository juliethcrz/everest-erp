import { useState } from "react";

import {
  useProyeccionesBase,
  useProyeccionesPrecision,
  useProyeccionesProyeccion,
  useProyeccionesPuntoDeEquilibrio,
  useProyeccionesSupuestos,
} from "@/api/generado/proyecciones/proyecciones";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { entre, useParametro } from "@/lib/parametros";
import { cn } from "@/lib/utils";

import { Escenarios } from "./Escenarios";
import { FlujoDeEfectivo } from "./FlujoDeEfectivo";
import { Historico } from "./Historico";
import { Impulsores } from "./Impulsores";
import { IndicadoresProyeccion } from "./IndicadoresProyeccion";
import { Precision } from "./Precision";
import { PuntoDeEquilibrio } from "./PuntoDeEquilibrio";
import { SituacionFinanciera } from "./SituacionFinanciera";

const SECCIONES = [
  ["proyeccion", "Proyección"],
  ["historico", "Histórico"],
  ["equilibrio", "Punto de equilibrio"],
  ["situacion", "Situación financiera"],
  ["flujo", "Flujo de efectivo"],
  ["precision", "Precisión del modelo"],
] as const;
type Seccion = (typeof SECCIONES)[number][0];

/** Pantalla 10: modelo de proyección por impulsores y estados financieros. */
export function Proyecciones() {
  const inicial = entre<Seccion>(
    useParametro("seccion"),
    SECCIONES.map(([c]) => c),
    "proyeccion",
  );
  const [seccion, setSeccion] = useState<Seccion>(inicial);
  const base = useProyeccionesBase();
  const proyeccion = useProyeccionesProyeccion();
  const precision = useProyeccionesPrecision();
  const punto = useProyeccionesPuntoDeEquilibrio();
  const supuestos = useProyeccionesSupuestos();
  const b = base.data;

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div>
        <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
          Proyecciones
        </h1>
        <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
          Modelo de proyección
          {b &&
            ` · ${String(b.meses_usados)} ${b.meses_usados === 1 ? "mes" : "meses"} de historia`}
        </p>
      </div>

      {b && !b.suficiente && (
        <p
          role="status"
          className="rounded-[16px] border border-[#f5dca8] bg-[#fdf3e1] px-4 py-3 text-[13px] text-[#7a4a0a] dark:border-[#a25e0b]/50 dark:bg-[#a25e0b]/15 dark:text-[#f4c983]"
        >
          Historia insuficiente: el modelo requiere al menos 3 meses cerrados y representativos.
          Hasta entonces la tendencia es cero y no hay rango de escenarios.
        </p>
      )}

      {b && proyeccion.data && supuestos.data ? (
        <IndicadoresProyeccion
          base={b}
          proyeccion={proyeccion.data}
          precision={precision.data}
          punto={punto.data}
          supuestos={supuestos.data}
        />
      ) : base.error ? (
        <Tarjeta>
          <ErrorDeCarga error={base.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      {b && supuestos.data && <Impulsores base={b} supuestos={supuestos.data} />}

      <div
        role="tablist"
        aria-label="Secciones de proyecciones"
        className="flex gap-0.5 self-start overflow-x-auto rounded-full bg-muted p-1 max-md:max-w-full"
      >
        {SECCIONES.map(([clave, texto]) => (
          <button
            key={clave}
            type="button"
            role="tab"
            aria-selected={seccion === clave}
            onClick={() => {
              setSeccion(clave);
            }}
            className={cn(
              "h-9 shrink-0 rounded-full px-4 text-[13px] whitespace-nowrap text-muted-foreground",
              seccion === clave && "bg-card font-medium text-foreground shadow-1",
            )}
          >
            {texto}
          </button>
        ))}
      </div>

      <div role="tabpanel" className="flex flex-col gap-4">
        {seccion === "proyeccion" && <Escenarios consulta={proyeccion} base={b} />}
        {seccion === "historico" && <Historico />}
        {seccion === "equilibrio" && <PuntoDeEquilibrio consulta={punto} />}
        {seccion === "situacion" && <SituacionFinanciera />}
        {seccion === "flujo" && <FlujoDeEfectivo />}
        {seccion === "precision" && <Precision consulta={precision} />}
      </div>
    </div>
  );
}
