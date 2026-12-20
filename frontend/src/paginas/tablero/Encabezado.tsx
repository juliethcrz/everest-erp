import { CalendarDays, Share } from "lucide-react";

import type { Resumen } from "@/api/generado/modelos";
import { TipoPeriodo } from "@/api/generado/modelos";
import { porcentaje, rangoDeFechas } from "@/lib/formato";
import { saludo } from "@/lib/texto";
import { cn } from "@/lib/utils";

const PERIODOS: { valor: TipoPeriodo; texto: string }[] = [
  { valor: TipoPeriodo.HOY, texto: "Hoy" },
  { valor: TipoPeriodo.SEMANA, texto: "Semana" },
  { valor: TipoPeriodo.MES, texto: "Mes" },
  { valor: TipoPeriodo.ANIO, texto: "Año" },
];

interface Props {
  nombre: string;
  periodo: TipoPeriodo;
  alCambiarPeriodo: (periodo: TipoPeriodo) => void;
  resumen: Resumen | undefined;
}

export function Encabezado({ nombre, periodo, alCambiarPeriodo, resumen }: Props) {
  const meta = resumen?.meta;
  return (
    <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
      <div>
        <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
          {saludo(new Date().getHours())}, {nombre}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
          {meta
            ? `Vas en el ${porcentaje(meta.avance_pct, 0)} de la meta y te quedan ${String(meta.dias_restantes)} días del mes.`
            : "Este es el resumen de tu negocio."}
        </p>
      </div>
      <div className="flex flex-col gap-2.5 md:flex-row md:items-center md:justify-between xl:justify-end">
        <div
          role="group"
          aria-label="Periodo"
          className="flex gap-0.5 rounded-full border border-white/70 bg-white/45 p-1 backdrop-blur-md dark:border-white/10 dark:bg-white/5 print:hidden"
        >
          {PERIODOS.map(({ valor, texto }) => (
            <button
              key={valor}
              type="button"
              aria-pressed={periodo === valor}
              onClick={() => {
                alCambiarPeriodo(valor);
              }}
              className={cn(
                "h-9 flex-1 rounded-full px-4 text-[13px] text-muted-foreground transition-colors md:flex-none",
                periodo === valor && "bg-card font-medium text-foreground shadow-1",
              )}
            >
              {texto}
            </button>
          ))}
        </div>
        <div className="flex gap-2.5">
          <p className="flex h-[42px] flex-1 items-center justify-center gap-2 rounded-full border bg-card px-4 text-[13px] whitespace-nowrap md:flex-none">
            <CalendarDays className="size-4" aria-hidden="true" />
            {resumen ? rangoDeFechas(resumen.desde, resumen.hasta) : "…"}
          </p>
          <button
            type="button"
            onClick={() => {
              window.print();
            }}
            className="flex h-[42px] flex-1 items-center justify-center gap-2.5 rounded-full bg-[#0e0f11] px-4 text-[13px] font-medium text-white transition-opacity hover:opacity-90 md:flex-none dark:bg-white dark:text-[#0e0f11] print:hidden"
          >
            Exportar PDF
            <Share className="size-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}
