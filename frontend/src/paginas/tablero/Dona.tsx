import { useMemo } from "react";

import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

interface Props {
  partes: { nombre: string; valor: number; color: string }[];
  centro: string;
  debajo: string;
  etiqueta: string;
  tamano?: number;
}

/** Anillo con la cifra total en el centro; se usa en el mix de categorías y en clientes. */
export function Dona({ partes, centro, debajo, etiqueta, tamano = 160 }: Props) {
  const p = paleta(useTema());
  const opciones = useMemo<OpcionesGrafica>(
    () => ({
      tooltip: { trigger: "item", formatter: "{b}: {d}%" },
      series: [
        {
          type: "pie",
          radius: ["64%", "92%"],
          padAngle: 2,
          itemStyle: { borderRadius: 2 },
          label: { show: false },
          emphasis: { scale: false },
          data: partes.map((x) => ({
            name: x.nombre,
            value: x.valor,
            itemStyle: { color: x.color },
          })),
        },
      ],
    }),
    [partes],
  );
  return (
    <div className="relative mx-auto shrink-0" style={{ width: tamano, height: tamano }}>
      <Grafica opciones={opciones} etiqueta={etiqueta} className="h-full" />
      <div
        className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"
        aria-hidden="true"
      >
        <span className="text-2xl font-light tracking-tight" style={{ color: p.tinta }}>
          {centro}
        </span>
        <span className="text-[10px] text-muted-foreground">{debajo}</span>
      </div>
    </div>
  );
}
