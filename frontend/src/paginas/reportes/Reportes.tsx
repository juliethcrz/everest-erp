import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

import type { InformeDisponible } from "@/api/generado/modelos";
import { useReportesDisponibles, useReportesResumen } from "@/api/generado/reportes/reportes";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { nombreDelMes } from "@/lib/formato";

import { moverMes } from "../gastos/textos";
import { mesDe } from "../ventas/textos";
import { Catalogo } from "./Catalogo";
import { Historial } from "./Historial";
import { IndicadoresReportes } from "./IndicadoresReportes";
import { Paquete } from "./Paquete";
import { VistaPrevia } from "./VistaPrevia";

/** Pantalla 12: informes del mes, paquete contable y rastro de cada descarga. */
export function Reportes() {
  const hoy = mesDe(new Date());
  const [mes, setMes] = useState(hoy);
  const [viendo, setViendo] = useState<InformeDisponible | null>(null);
  const disponibles = useReportesDisponibles();
  const resumen = useReportesResumen({ mes }, { query: { placeholderData: (p) => p } });
  const nombre = nombreDelMes(`${mes}-01`);

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Reportes
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            Informes financieros y operativos del período, paquete contable y registro de descargas.
          </p>
        </div>
        <div className="flex h-11 items-center self-start rounded-full border bg-card p-1 md:self-auto">
          <button
            type="button"
            aria-label="Mes anterior"
            onClick={() => {
              setMes((m) => moverMes(m, -1));
            }}
            className="inline-flex size-9 items-center justify-center rounded-full hover:bg-muted"
          >
            <ChevronLeft className="size-4" aria-hidden="true" />
          </button>
          <span className="w-32 text-center text-sm capitalize" aria-live="polite">
            {nombre} {mes.slice(0, 4)}
          </span>
          <button
            type="button"
            aria-label="Mes siguiente"
            disabled={mes >= hoy}
            onClick={() => {
              setMes((m) => moverMes(m, 1));
            }}
            className="inline-flex size-9 items-center justify-center rounded-full hover:bg-muted disabled:opacity-30"
          >
            <ChevronRight className="size-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      {resumen.data ? (
        <IndicadoresReportes r={resumen.data} />
      ) : resumen.error ? (
        <Tarjeta>
          <ErrorDeCarga error={resumen.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 md:gap-3.5 xl:grid-cols-[minmax(0,8fr)_minmax(0,4fr)] xl:gap-4">
        <Catalogo consulta={disponibles} mes={mes} alVer={setViendo} />
        {disponibles.data && <Paquete informes={disponibles.data} mes={mes} />}
      </div>

      <Historial informes={disponibles.data ?? []} />

      {viendo && (
        <VistaPrevia
          informe={viendo}
          mes={mes}
          alCerrar={() => {
            setViendo(null);
          }}
        />
      )}
    </div>
  );
}
