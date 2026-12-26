import { useMemo, useState } from "react";

import { useTableroHistorial } from "@/api/generado/tablero/tablero";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { aNumero, mesCorto, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import {
  Cargando,
  Cuerpo,
  ErrorDeCarga,
  Leyenda,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";

/** Ventas por mes en área, margen como puntos negros, meta punteada y el mejor mes señalado. */
export function Historial({ className }: { className?: string }) {
  const [meses, setMeses] = useState(6);
  const { data, error, isPending } = useTableroHistorial({ meses });
  const p = paleta(useTema());

  const opciones = useMemo<OpcionesGrafica | null>(() => {
    if (!data?.length) return null;
    const ventas = data.map((m) => aNumero(m.ventas));
    const mejor = ventas.indexOf(Math.max(...ventas));
    // En los extremos la etiqueta se corre hacia adentro para no salirse de la gráfica
    const corrimiento = mejor === 0 ? 40 : mejor === ventas.length - 1 ? -40 : 0;
    const ejes = { color: p.texto, fontSize: 11, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 44, right: 8, top: 34, bottom: 24 },
      tooltip: { trigger: "axis" },
      xAxis: {
        type: "category",
        data: data.map((m) => mesCorto(m.mes)),
        boundaryGap: false,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: ejes,
      },
      yAxis: [
        {
          type: "value",
          splitNumber: 3,
          axisLabel: { ...ejes, formatter: pesosCortos },
          splitLine: { lineStyle: { color: p.reticula } },
        },
        { type: "value", show: false, min: 0, max: 100 },
      ],
      series: [
        {
          name: "Ventas",
          type: "line",
          smooth: true,
          data: ventas,
          symbol: "none",
          lineStyle: { color: p.azul, width: 2 },
          areaStyle: { color: p.azulSuave, opacity: 1 },
          markPoint: {
            symbol: "roundRect",
            symbolSize: [96, 24],
            symbolOffset: [corrimiento, -22],
            itemStyle: { color: p.azul },
            label: { color: "#fff", fontSize: 11, formatter: "Mejor mes" },
            data: [{ coord: [mejor, ventas[mejor]] }],
          },
          tooltip: { valueFormatter: (v: number) => pesosCortos(v) },
        },
        {
          name: "Meta",
          type: "line",
          data: data.map((m) => aNumero(m.meta)),
          symbol: "none",
          lineStyle: { color: p.gris, type: "dashed", width: 1.5 },
          tooltip: { valueFormatter: (v: number) => pesosCortos(v) },
        },
        {
          name: "Margen",
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          data: data.map((m) => (m.margen_pct === null ? null : aNumero(m.margen_pct))),
          symbol: "circle",
          symbolSize: 8,
          itemStyle: { color: p.tinta },
          lineStyle: { color: p.gris, width: 1.5 },
          tooltip: { valueFormatter: (v: number) => porcentaje(v) },
        },
      ],
    };
  }, [data, p]);

  const ventas = data?.map((m) => aNumero(m.ventas)) ?? [];
  const margenes =
    data?.flatMap((m) => (m.margen_pct === null ? [] : [aNumero(m.margen_pct)])) ?? [];
  const mejor = data?.[ventas.indexOf(Math.max(...ventas))];

  return (
    <Tarjeta
      titulo="Historial de ventas"
      subtitulo="Ventas mensuales y margen"
      className={className}
      accion={
        <label className="shrink-0">
          <span className="sr-only">Meses a mostrar</span>
          <select
            value={meses}
            onChange={(e) => {
              setMeses(Number(e.target.value));
            }}
            className="h-8 rounded-full border bg-card px-3 text-xs"
          >
            <option value={6}>6 meses</option>
            <option value={12}>12 meses</option>
          </select>
        </label>
      }
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : !opciones || !mejor ? (
        <SinDatos>Sin ventas registradas.</SinDatos>
      ) : (
        <Cuerpo>
          <Leyenda
            items={[
              { color: p.azul, texto: "Ventas" },
              { color: p.tinta, texto: "Margen %", forma: "punto" },
              { color: p.gris, texto: "Meta", forma: "raya" },
            ]}
          />
          <Grafica
            opciones={opciones}
            etiqueta={`Ventas de los últimos ${String(meses)} meses`}
            className="min-h-56 flex-1"
          />
          <Mosaicos
            items={[
              {
                titulo: "Promedio",
                valor: pesosCortos(ventas.reduce((a, b) => a + b, 0) / ventas.length),
              },
              {
                titulo: `Mejor mes · ${mesCorto(mejor.mes)}`,
                valor: pesosCortos(mejor.ventas),
              },
              {
                titulo: "Margen",
                valor: margenes.length
                  ? porcentaje(margenes.reduce((a, b) => a + b, 0) / margenes.length)
                  : "—",
              },
            ]}
          />
        </Cuerpo>
      )}
    </Tarjeta>
  );
}
