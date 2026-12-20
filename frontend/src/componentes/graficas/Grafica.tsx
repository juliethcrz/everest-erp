import { BarChart, LineChart, PieChart } from "echarts/charts";
import {
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
  TooltipComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

// Solo lo que usa la aplicación: el paquete completo de ECharts pesa cuatro veces más
echarts.use([
  BarChart,
  LineChart,
  PieChart,
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
  TooltipComponent,
  SVGRenderer,
]);

export type OpcionesGrafica = echarts.EChartsCoreOption;

interface Props {
  opciones: OpcionesGrafica;
  /** Lo que dice la gráfica, para quien usa lector de pantalla. */
  etiqueta: string;
  className?: string;
}

/** Envoltura de ECharts (ADR 015): crea la gráfica, la ajusta al tamaño y la libera. */
export function Grafica({ opciones, etiqueta, className }: Props) {
  const contenedor = useRef<HTMLDivElement>(null);
  const grafica = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const elemento = contenedor.current;
    if (!elemento) return;
    const instancia = echarts.init(elemento, null, { renderer: "svg" });
    grafica.current = instancia;
    const observador =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(() => {
            instancia.resize();
          });
    observador?.observe(elemento);
    return () => {
      observador?.disconnect();
      instancia.dispose();
      grafica.current = null;
    };
  }, []);

  useEffect(() => {
    grafica.current?.setOption({ animationDuration: 500, ...opciones }, true);
  }, [opciones]);

  return (
    <div ref={contenedor} role="img" aria-label={etiqueta} className={cn("w-full", className)} />
  );
}
