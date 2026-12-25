import { useQuery } from "@tanstack/react-query";
import { LinesChart } from "echarts/charts";
import { GeoComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useMemo, useState } from "react";

import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { ESCALA_MAPA as ESCALA, ESCALA_MAPA_OSCURA as ESCALA_OSCURA, nivel } from "./escala";
import { cargarGeometria, encuadre } from "./geometria";

echarts.use([GeoComponent, LinesChart, CanvasRenderer]);

const NOMBRE_MAPA = "colombia-municipios";

const COLORES = {
  claro: {
    fondo: "#eef0f4",
    borde: "#ffffff",
    departamento: "#9aa3b5",
    encima: "#dfe3ea",
    cercaFondo: "#d7f0ee",
    cerca: "#1f8a84",
    etiqueta: "#13254a",
    halo: "#ffffff",
  },
  oscuro: {
    fondo: "#1b2a48",
    borde: "#13203a",
    departamento: "#53648a",
    encima: "#24375e",
    cercaFondo: "#164846",
    cerca: "#4fc3bb",
    etiqueta: "#ffffff",
    halo: "#0f1b33",
  },
} as const;

export interface VentaEnMunicipio {
  codigo: string;
  valor: number;
  /** Líneas del recuadro al pasar el cursor: «$4.150.000», «24 clientes». */
  detalle: string[];
}

interface Props {
  ventas: VentaEnMunicipio[];
  /** Municipios para marcar aparte, como los pueblos cercanos que todavía no compran. */
  cercanos?: { codigo: string; detalle: string }[];
  etiqueta: string;
  className?: string;
  /** Más bajo y sin la ayuda de cómo moverlo, para el tablero. */
  compacto?: boolean;
}

/**
 * Mapa de Colombia por municipios con el MGN del DANE (ADR 015). Pinta cada municipio
 * según lo vendido y abre ampliado sobre la zona donde se vende; se puede ver el país
 * completo, arrastrar y acercar.
 */
export function MapaColombia({ ventas, cercanos = [], etiqueta, className, compacto }: Props) {
  const tema = useTema();
  const [pais, setPais] = useState(false);
  const geometria = useQuery({
    queryKey: ["mapa", NOMBRE_MAPA],
    queryFn: async () => {
      const g = await cargarGeometria();
      if (!echarts.getMap(NOMBRE_MAPA)) {
        echarts.registerMap(NOMBRE_MAPA, g.municipios as Parameters<typeof echarts.registerMap>[1]);
      }
      return g;
    },
    staleTime: Infinity,
    gcTime: Infinity,
    retry: 1,
  });
  const g = geometria.data;

  const opciones = useMemo<OpcionesGrafica | null>(() => {
    if (!g) return null;
    const c = tema === "oscuro" ? COLORES.oscuro : COLORES.claro;
    const escala = tema === "oscuro" ? ESCALA_OSCURA : ESCALA;
    const maximo = Math.max(0, ...ventas.map((v) => v.valor));
    const conVentas = new Set(ventas.filter((v) => v.valor > 0).map((v) => v.codigo));
    const detalle = new Map<string, string[]>();
    for (const v of ventas) detalle.set(v.codigo, v.detalle);
    for (const x of cercanos) if (!detalle.has(x.codigo)) detalle.set(x.codigo, [x.detalle]);
    const zona = pais ? null : encuadre(g, conVentas);
    // Los nombres solo caben al ampliar: en el país completo serían una mancha
    const conNombre = new Set(
      [...ventas]
        .sort((a, b) => b.valor - a.valor)
        .slice(0, 4)
        .map((v) => v.codigo),
    );

    return {
      animation: false,
      tooltip: {
        trigger: "item",
        confine: true,
        formatter: (p: { name: string }) => {
          const nombre = g.nombres.get(p.name) ?? "";
          const lineas = detalle.get(p.name);
          return `<b>${nombre}</b><br/>${lineas ? lineas.join("<br/>") : "Sin ventas"}`;
        },
      },
      geo: {
        map: NOMBRE_MAPA,
        nameProperty: "codigo",
        roam: true,
        scaleLimit: { min: 0.8, max: 80 },
        ...(zona ? { boundingCoords: zona } : { layoutCenter: ["50%", "50%"], layoutSize: "95%" }),
        tooltip: { show: true },
        selectedMode: false,
        itemStyle: { areaColor: c.fondo, borderColor: c.borde, borderWidth: 0.4 },
        emphasis: {
          itemStyle: { areaColor: c.encima },
          label: { show: false },
        },
        label: {
          show: false,
          color: c.etiqueta,
          fontSize: 11,
          fontFamily: "Inter Variable, sans-serif",
          textBorderColor: c.halo,
          textBorderWidth: 3,
          formatter: (p: { name: string }) => g.nombres.get(p.name) ?? "",
        },
        regions: [
          ...cercanos
            .filter((x) => !conVentas.has(x.codigo))
            .map((x) => ({
              name: x.codigo,
              itemStyle: { areaColor: c.cercaFondo, borderColor: c.cerca, borderWidth: 1.2 },
            })),
          ...ventas
            .filter((v) => v.valor > 0)
            .map((v) => ({
              name: v.codigo,
              itemStyle: { areaColor: escala[nivel(v.valor, maximo)] },
              emphasis: {
                itemStyle: {
                  areaColor: escala[nivel(v.valor, maximo)],
                  borderColor: c.etiqueta,
                  borderWidth: 1.5,
                },
              },
              label: { show: !pais && conNombre.has(v.codigo) },
            })),
        ],
      },
      series: [
        {
          type: "lines",
          coordinateSystem: "geo",
          polyline: true,
          silent: true,
          lineStyle: { color: c.departamento, width: 0.9, opacity: 1 },
          data: g.departamentos.map((coords) => ({ coords })),
        },
      ],
    };
  }, [g, ventas, cercanos, pais, tema]);

  const escala = tema === "oscuro" ? ESCALA_OSCURA : ESCALA;
  return (
    <div className={cn("flex min-w-0 flex-col", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          role="group"
          aria-label="Qué parte del mapa ver"
          className="flex gap-0.5 rounded-full bg-muted p-1"
        >
          {[
            { valor: false, texto: "Zona de ventas" },
            { valor: true, texto: "Toda Colombia" },
          ].map((o) => (
            <button
              key={o.texto}
              type="button"
              aria-pressed={pais === o.valor}
              onClick={() => {
                setPais(o.valor);
              }}
              className={cn(
                "h-8 rounded-full px-3 text-xs whitespace-nowrap text-muted-foreground",
                pais === o.valor && "bg-card font-medium text-foreground shadow-1",
              )}
            >
              {o.texto}
            </button>
          ))}
        </div>
        {!compacto && (
          <p className="text-[11px] text-muted-foreground">
            Arrastrar para desplazar; rueda o dos dedos para ampliar
          </p>
        )}
      </div>
      <div
        className={cn(
          "relative mt-2 overflow-hidden rounded-[16px] bg-muted/40",
          compacto ? "h-[280px]" : "h-[340px] md:h-[440px]",
        )}
      >
        {opciones ? (
          <Grafica opciones={opciones} etiqueta={etiqueta} lienzo className="h-full" />
        ) : geometria.isError ? (
          <p className="flex h-full items-center justify-center p-6 text-center text-[13px] text-muted-foreground">
            No fue posible cargar el mapa. Las cifras de esta sección están completas.
          </p>
        ) : (
          <div aria-busy="true" className="h-full animate-pulse bg-muted" />
        )}
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-x-5 gap-y-1.5 text-[11px] text-muted-foreground">
        <span className="flex items-center gap-2" aria-hidden="true">
          {compacto ? "Menos" : "Menor venta"}
          <span
            className={cn("flex gap-0.5 overflow-hidden rounded-full", compacto ? "w-16" : "w-28")}
          >
            {escala.map((color) => (
              <span key={color} className="h-2 flex-1" style={{ background: color }} />
            ))}
          </span>
          {compacto ? "Más" : "Mayor venta"}
        </span>
        {cercanos.length > 0 && (
          <span className="flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-[3px] border-[1.5px]"
              style={{
                background:
                  tema === "oscuro" ? COLORES.oscuro.cercaFondo : COLORES.claro.cercaFondo,
                borderColor: tema === "oscuro" ? COLORES.oscuro.cerca : COLORES.claro.cerca,
              }}
            />
            Municipios cercanos sin ventas
          </span>
        )}
        <span>
          {compacto
            ? "Fuente: DANE, MGN 2022"
            : "Límites: DANE, MGN 2022 · San Andrés y Providencia fuera de escala"}
        </span>
      </div>
    </div>
  );
}
