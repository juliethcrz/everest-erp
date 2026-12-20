import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Sparkline } from "@/componentes/graficas/Sparkline";
import { pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

/** Tarjeta de indicador del tablero y de las demás pantallas: cifra grande, cambio, línea y avance. */
const TONOS = {
  azul: {
    icono: "bg-[#e8effd] text-[#2e7cf6]",
    barra: "bg-[#2e7cf6]",
    linea: "#2e7cf6",
  },
  rojo: {
    icono: "bg-[#fdecec] text-[#d93a3a]",
    barra: "bg-[#e0524f]",
    linea: "#e0524f",
  },
  verde: {
    icono: "bg-[#e6f5ec] text-[#1f9d55]",
    barra: "bg-[#3dbe8b]",
    linea: "#3dbe8b",
  },
  ambar: {
    icono: "bg-[#fdf3e1] text-[#b7791f]",
    barra: "bg-[#f2b544]",
    linea: "#f2b544",
  },
  turquesa: {
    icono: "bg-[#e3f4f3] text-[#1f8a84]",
    barra: "bg-[#2ba8a0]",
    linea: "#2ba8a0",
  },
  violeta: {
    icono: "bg-[#f1ecfe] text-[#7c5cf0]",
    barra: "bg-[#8b7cf6]",
    linea: "#8b7cf6",
  },
} as const;

const CHIP = {
  bueno: "bg-[#e6f5ec] text-[#1f7a45]",
  malo: "bg-[#fdecec] text-[#c23030]",
  neutro: "bg-muted text-foreground",
} as const;

export interface PropsIndicador {
  titulo: string;
  Icono: LucideIcon;
  tono: keyof typeof TONOS;
  valor: ReactNode;
  valorMalo?: boolean;
  chip?: { texto: string; tipo: keyof typeof CHIP };
  nota?: string;
  serie?: number[];
  centro?: ReactNode;
  pie: { izquierda: string; derecha?: string; derechaMala?: boolean };
  avance: number;
}

export function Indicador({
  titulo,
  Icono,
  tono,
  valor,
  valorMalo,
  chip,
  nota,
  serie,
  centro,
  pie,
  avance,
}: PropsIndicador) {
  const t = TONOS[tono];
  return (
    <section className="flex min-w-0 flex-col rounded-[20px] tarjeta bg-card p-3.5 md:p-3.5 xl:p-[18px]">
      <div className="flex min-h-[30px] items-center justify-between gap-1.5">
        <h2 className="text-[13px] leading-tight font-medium md:text-xs xl:text-[13px]">
          {titulo}
        </h2>
        <span
          aria-hidden="true"
          className={cn(
            "flex size-[30px] shrink-0 items-center justify-center rounded-[10px] md:hidden xl:flex",
            t.icono,
          )}
        >
          <Icono className="size-4" />
        </span>
      </div>
      <p
        className={cn(
          "mt-1.5 text-[22px] leading-tight font-light tracking-tight whitespace-nowrap xl:text-[30px]",
          valorMalo && "text-[#c23030] dark:text-destructive",
        )}
      >
        {valor}
      </p>
      <p className="mt-2 truncate text-[11px] text-muted-foreground">
        {chip && (
          <span className={cn("rounded-full px-[7px] py-0.5 font-medium", CHIP[chip.tipo])}>
            {chip.texto}
          </span>
        )}
        {nota && <>&nbsp; {nota}</>}
      </p>
      <div className="mt-3 flex flex-1 items-end">
        {centro ??
          (serie && serie.length > 1 ? (
            <Sparkline valores={serie} color={t.linea} className="xl:h-11" />
          ) : null)}
      </div>
      <div className="mt-2.5 flex justify-between gap-1.5 text-[11px] whitespace-nowrap text-muted-foreground">
        <span className="truncate">{pie.izquierda}</span>
        {pie.derecha && (
          <span
            className={cn(
              "font-medium text-foreground",
              pie.derechaMala && "text-[#c23030] dark:text-destructive",
            )}
          >
            {pie.derecha}
          </span>
        )}
      </div>
      <div className="mt-1.5 h-1.5 rounded-full bg-muted" aria-hidden="true">
        <div
          className={cn("h-1.5 rounded-full", t.barra)}
          style={{ width: `${String(Math.min(100, Math.max(0, avance)))}%` }}
        />
      </div>
    </section>
  );
}

export function Cifra({ valor }: { valor: string | number }) {
  // El signo pesos más pequeño y gris, como en el diseño
  const texto = pesos(valor);
  const negativo = texto.startsWith("−");
  return (
    <>
      <span className="text-[0.6em] opacity-70">{negativo ? "−$" : "$"}</span>
      {texto.replace(/^−?\$/, "")}
    </>
  );
}
