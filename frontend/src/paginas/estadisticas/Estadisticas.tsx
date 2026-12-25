import { useState } from "react";

import {
  useEstadisticasEstacionalidad,
  useEstadisticasEvolucion,
  useEstadisticasMeses,
  useEstadisticasPulso,
} from "@/api/generado/estadisticas/estadisticas";
import type { Vista } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { rangoDeFechas } from "@/lib/formato";
import { entre, useParametro } from "@/lib/parametros";
import { cn } from "@/lib/utils";

import { mesDe } from "../ventas/textos";
import { Clientes } from "./Clientes";
import { ComoCompran } from "./ComoCompran";
import { DetalleClientes } from "./DetalleClientes";
import { Estacionalidad } from "./Estacionalidad";
import { Evolucion } from "./Evolucion";
import { Recaudo } from "./Recaudo";
import { Productos } from "./Productos";
import { Pulso } from "./Pulso";
import { Rotacion } from "./Rotacion";
import { Territorio } from "./Territorio";
import { claveDelPeriodo, opcionesDelSelector, VISTAS } from "./textos";

type Seccion = "ventas" | "productos" | "clientes" | "territorio";
const SECCIONES: { seccion: Seccion; nombre: string }[] = [
  { seccion: "ventas", nombre: "Ventas" },
  { seccion: "productos", nombre: "Productos" },
  { seccion: "clientes", nombre: "Clientes" },
  { seccion: "territorio", nombre: "Territorio y recaudo" },
];

const PILDORA =
  "h-9 shrink-0 rounded-full px-4 text-[13px] whitespace-nowrap text-muted-foreground";
const ACTIVA = "bg-card font-medium text-foreground shadow-1";

function Ventas({ mes }: { mes: string }) {
  const evolucion = useEstadisticasEvolucion({ mes }, { query: { placeholderData: (p) => p } });
  const estacionalidad = useEstadisticasEstacionalidad();
  return (
    <>
      {evolucion.data ? (
        <Evolucion d={evolucion.data} />
      ) : (
        <Tarjeta>
          {evolucion.error ? <ErrorDeCarga error={evolucion.error} /> : <Cargando />}
        </Tarjeta>
      )}
      {estacionalidad.data ? (
        <Estacionalidad d={estacionalidad.data} />
      ) : (
        <Tarjeta>
          {estacionalidad.error ? <ErrorDeCarga error={estacionalidad.error} /> : <Cargando />}
        </Tarjeta>
      )}
    </>
  );
}

/** Pantalla 9: qué viene pasando, mirado con calma. Cada sección carga sus bloques. */
export function Estadisticas() {
  const [vista, setVista] = useState<Vista>("MES");
  const [mes, setMes] = useState(() => mesDe(new Date()));
  const inicial = entre(
    useParametro("seccion"),
    ["ventas", "productos", "clientes", "territorio"] as const,
    "ventas",
  );
  const [seccion, setSeccion] = useState<Seccion>(inicial);
  const meses = useEstadisticasMeses();
  const pulso = useEstadisticasPulso({ vista, mes }, { query: { placeholderData: (p) => p } });
  const periodo = pulso.data?.periodo;
  const opciones = opcionesDelSelector(meses.data?.length ? meses.data : [mes], vista);
  const elegido =
    opciones.find((o) => claveDelPeriodo(o.mes, vista) === claveDelPeriodo(mes, vista))?.mes ??
    opciones[0]?.mes ??
    mes;

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Estadísticas
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {periodo
              ? `${periodo.etiqueta}${periodo.compara_desde && periodo.compara_hasta ? ` · contra ${rangoDeFechas(periodo.compara_desde, periodo.compara_hasta)}` : ""}`
              : "Análisis de ventas, productos y clientes."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Período" className="flex gap-0.5 rounded-full bg-muted p-1">
            {VISTAS.map((v) => (
              <button
                key={v.vista}
                type="button"
                aria-pressed={vista === v.vista}
                onClick={() => {
                  setVista(v.vista);
                }}
                className={cn(PILDORA, "px-3.5", vista === v.vista && ACTIVA)}
              >
                {v.nombre}
              </button>
            ))}
          </div>
          {vista !== "TODO" && (
            <label className="contents">
              <span className="sr-only">Mes</span>
              <select
                value={elegido}
                onChange={(e) => {
                  setMes(e.target.value);
                }}
                className="h-11 rounded-full border bg-card px-4 text-[13px] outline-none focus-visible:border-primary"
              >
                {opciones.map((o) => (
                  <option key={o.mes} value={o.mes}>
                    {o.texto}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>

      {pulso.data ? (
        <Pulso d={pulso.data} />
      ) : pulso.error ? (
        <Tarjeta>
          <ErrorDeCarga error={pulso.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      <div
        role="tablist"
        aria-label="Secciones de estadísticas"
        className="flex max-w-full gap-0.5 self-start overflow-x-auto rounded-full bg-muted p-1"
      >
        {SECCIONES.map((s) => (
          <button
            key={s.seccion}
            type="button"
            role="tab"
            aria-selected={seccion === s.seccion}
            onClick={() => {
              setSeccion(s.seccion);
            }}
            className={cn(PILDORA, seccion === s.seccion && ACTIVA)}
          >
            {s.nombre}
          </button>
        ))}
      </div>

      <div role="tabpanel" className="flex flex-col gap-4">
        {seccion === "ventas" && <Ventas mes={mes} />}
        {seccion === "productos" && (
          <>
            <Productos vista={vista} mes={mes} />
            <Rotacion />
            <ComoCompran vista={vista} mes={mes} />
          </>
        )}
        {seccion === "clientes" && (
          <>
            <Clientes vista={vista} mes={mes} />
            <DetalleClientes />
          </>
        )}
        {seccion === "territorio" && (
          <>
            <Territorio vista={vista} mes={mes} />
            <Recaudo vista={vista} mes={mes} />
          </>
        )}
      </div>
    </div>
  );
}
