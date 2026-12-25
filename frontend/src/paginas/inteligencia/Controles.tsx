import type { ReactNode } from "react";

import type { Veredicto as TipoVeredicto } from "@/api/generado/modelos";
import { cn } from "@/lib/utils";

import { VEREDICTO } from "./textos";

interface PropsDeslizador {
  id: string;
  etiqueta: string;
  valor: number;
  min: number;
  max: number;
  paso?: number;
  /** Cómo se muestra la cifra al lado de la etiqueta: «$5.000.000», «2,0 %». */
  formato: (v: number) => string;
  alCambiar: (v: number) => void;
  ayuda?: string;
}

/** Barra para mover un supuesto, con la cifra escrita al lado y un campo para teclearla. */
export function Deslizador({
  id,
  etiqueta,
  valor,
  min,
  max,
  paso = 1,
  formato,
  alCambiar,
  ayuda,
}: PropsDeslizador) {
  const limitar = (v: number) => Math.min(max, Math.max(min, v));
  return (
    <div className="grid gap-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className="min-w-0 text-[13px] font-medium">
          {etiqueta}
        </label>
        <input
          aria-label={`${etiqueta} (valor exacto)`}
          inputMode="decimal"
          value={formato(valor)}
          onChange={(e) => {
            const limpio = e.target.value.replace(/[^\d,-]/g, "").replace(",", ".");
            const n = Number(limpio);
            if (!Number.isNaN(n)) alCambiar(limitar(n));
          }}
          className="w-32 rounded-lg border bg-background px-2.5 py-1 text-right text-sm outline-none focus:border-primary"
        />
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={paso}
        value={valor}
        onChange={(e) => {
          alCambiar(Number(e.target.value));
        }}
        className="h-2 w-full cursor-pointer accent-[#2e7cf6]"
      />
      <div className="flex justify-between text-[11px] text-muted-foreground">
        <span>{formato(min)}</span>
        {ayuda && <span className="text-center">{ayuda}</span>}
        <span>{formato(max)}</span>
      </div>
    </div>
  );
}

export interface Cifra {
  titulo: string;
  valor: string;
  nota?: string;
  tono?: "bueno" | "malo";
}

/** Cuadrícula de cifras de resultado de un escenario. */
export function Cifras({ items, columnas = 3 }: { items: Cifra[]; columnas?: 2 | 3 | 4 }) {
  return (
    <dl
      className={cn(
        "grid grid-cols-2 gap-2.5",
        columnas === 3 && "xl:grid-cols-3",
        columnas === 4 && "md:grid-cols-4",
      )}
    >
      {items.map((c) => (
        <div key={c.titulo} className="min-w-0 rounded-[14px] bg-muted px-3.5 py-3">
          <dt className="text-[10px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
            {c.titulo}
          </dt>
          <dd
            className={cn(
              "mt-1 truncate text-xl font-light",
              c.tono === "bueno" && "text-[#1f7a45] dark:text-[#7fd6a4]",
              c.tono === "malo" && "text-[#c23030] dark:text-[#f19a9a]",
            )}
          >
            {c.valor}
          </dd>
          {c.nota && (
            <dd className="mt-0.5 truncate text-[11px] text-muted-foreground">{c.nota}</dd>
          )}
        </div>
      ))}
    </dl>
  );
}

/** El veredicto del escenario con su explicación. */
export function Veredicto({
  veredicto,
  children,
}: {
  veredicto: TipoVeredicto;
  children?: ReactNode;
}) {
  const v = VEREDICTO[veredicto];
  return (
    <div className="flex flex-wrap items-start gap-3 rounded-[14px] border p-3.5">
      <span className={cn("rounded-full px-2.5 py-1 text-xs font-semibold", v.chip)}>
        {v.nombre}
      </span>
      {children && <p className="min-w-0 flex-1 text-[13px] leading-snug">{children}</p>}
    </div>
  );
}

/** Columna de supuestos a la izquierda y resultados a la derecha. */
export function Escenario({
  supuestos,
  resultado,
}: {
  supuestos: ReactNode;
  resultado: ReactNode;
}) {
  return (
    <div className="mt-4 flex flex-col gap-4">
      <section aria-label="Supuestos" className="rounded-[16px] border p-4">
        <p className="text-[11px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
          Supuestos
        </p>
        <div className="mt-3 grid gap-x-6 gap-y-4 md:grid-cols-2">{supuestos}</div>
      </section>
      <section aria-label="Resultado" aria-live="polite" className="flex min-w-0 flex-col gap-3">
        {resultado}
      </section>
    </div>
  );
}
