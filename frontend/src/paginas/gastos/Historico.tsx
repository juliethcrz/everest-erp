import { useMemo } from "react";

import { useGastosHistorico } from "@/api/generado/gastos/gastos";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

/** El año mes a mes: lo gastado contra el presupuesto y qué parte de las ventas se llevó. */
export function Historico({ anio, className }: { anio: number; className?: string }) {
  const historico = useGastosHistorico({ anio });
  const p = paleta(useTema());
  const meses = historico.data;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const filas = meses ?? [];
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 48, right: 36, top: 30, bottom: 22 },
      legend: {
        top: 0,
        right: 0,
        icon: "roundRect",
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: p.texto, fontSize: 11 },
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: (puntos: { dataIndex: number }[]) => {
          const m = filas[puntos[0]?.dataIndex ?? 0];
          if (!m) return "";
          const plan = m.presupuesto === null ? "sin presupuesto" : pesos(m.presupuesto);
          return [
            `<b>${mesCorto(m.mes)} ${m.mes.slice(0, 4)}</b>`,
            `Ejecutado: ${pesos(m.gastado)}`,
            `Presupuesto: ${plan}`,
            `Sobre ventas: ${porcentaje(m.gasto_sobre_ventas_pct, 1)}`,
            `Utilidad operacional: ${pesos(m.utilidad)}`,
          ].join("<br/>");
        },
      },
      xAxis: {
        type: "category",
        data: filas.map((m) => mesCorto(m.mes)),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: p.reticula } },
        axisLabel: ejes,
      },
      yAxis: [
        {
          type: "value",
          splitNumber: 3,
          axisLabel: { ...ejes, formatter: pesosCortos },
          splitLine: { lineStyle: { color: p.reticula } },
        },
        {
          type: "value",
          splitNumber: 3,
          axisLabel: { ...ejes, formatter: (v: number) => `${String(v)} %` },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: "Ejecutado",
          type: "bar",
          barMaxWidth: 18,
          itemStyle: { color: p.azul, borderRadius: [4, 4, 0, 0] },
          data: filas.map((m) => aNumero(m.gastado)),
        },
        {
          name: "Presupuesto",
          type: "line",
          symbol: "none",
          connectNulls: false,
          lineStyle: { color: p.marino, type: "dashed", width: 1.5 },
          itemStyle: { color: p.marino },
          data: filas.map((m) => (m.presupuesto === null ? null : aNumero(m.presupuesto))),
        },
        {
          name: "% de las ventas",
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 5,
          lineStyle: { color: p.ambar, width: 2 },
          itemStyle: { color: p.ambar },
          data: filas.map((m) => aNumero(m.gasto_sobre_ventas_pct)),
        },
      ],
    };
  }, [meses, p]);

  return (
    <Tarjeta
      titulo={`Gastos de ${String(anio)}`}
      subtitulo="Ejecución mensual frente al presupuesto y participación sobre las ventas"
      className={className}
    >
      {historico.isPending ? (
        <Cargando />
      ) : historico.error ? (
        <ErrorDeCarga error={historico.error} />
      ) : !meses?.some((m) => aNumero(m.gastado) > 0) ? (
        <SinDatos>Todavía no hay gastos en {anio}.</SinDatos>
      ) : (
        <Grafica
          opciones={opciones}
          etiqueta={`Gastos de cada mes de ${String(anio)} contra el presupuesto`}
          className="mt-3 h-64"
        />
      )}
    </Tarjeta>
  );
}
