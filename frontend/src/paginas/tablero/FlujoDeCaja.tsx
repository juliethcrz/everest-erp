import { useMemo } from "react";

import type { IndicadorCaja } from "@/api/generado/modelos";
import { useTableroFlujoDeCaja } from "@/api/generado/tablero/tablero";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { aNumero, mesCorto, pesos, pesosCortos } from "@/lib/formato";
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

/** Entradas contra salidas de los últimos seis meses; los meses en rojo quedan marcados. */
export function FlujoDeCaja({
  caja,
  className,
}: {
  caja: IndicadorCaja | undefined;
  className?: string;
}) {
  const { data, error, isPending } = useTableroFlujoDeCaja({ meses: 6 });
  const p = paleta(useTema());

  const opciones = useMemo<OpcionesGrafica | null>(() => {
    if (!data?.length) return null;
    const ejes = { color: p.texto, fontSize: 11, fontFamily: "Inter Variable, sans-serif" };
    const barra = { barWidth: 18, barGap: "20%" };
    return {
      grid: { left: 44, right: 4, top: 28, bottom: 24 },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: number) => pesos(v),
      },
      xAxis: {
        type: "category",
        data: data.map((m) => mesCorto(m.mes)),
        axisLine: { lineStyle: { color: p.reticula } },
        axisTick: { show: false },
        axisLabel: ejes,
      },
      yAxis: {
        type: "value",
        splitNumber: 3,
        axisLabel: { ...ejes, formatter: pesosCortos },
        splitLine: { lineStyle: { color: p.reticula } },
      },
      series: [
        {
          name: "Entró",
          type: "bar",
          ...barra,
          data: data.map((m) => aNumero(m.entro)),
          itemStyle: { color: p.verde, borderRadius: [6, 6, 0, 0] },
        },
        {
          name: "Salió",
          type: "bar",
          ...barra,
          itemStyle: { color: p.rojo, borderRadius: [6, 6, 0, 0] },
          data: data.map((m) => ({
            value: aNumero(m.salio),
            label: {
              show: aNumero(m.neto) < 0,
              position: "top",
              formatter: "en rojo",
              color: "#c23030",
              backgroundColor: "#fdecec",
              borderRadius: 10,
              padding: [3, 7],
              fontSize: 10,
              fontWeight: 600,
            },
          })),
        },
      ],
    };
  }, [data, p]);

  const neto = aNumero(caja?.neto);
  return (
    <Tarjeta
      titulo="Flujo de caja"
      subtitulo="Lo que entra contra lo que sale"
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : !opciones ? (
        <SinDatos>Aún no hay movimientos de caja.</SinDatos>
      ) : (
        <Cuerpo>
          <Leyenda
            items={[
              { color: p.verde, texto: "Ingresos" },
              { color: p.rojo, texto: "Egresos" },
            ]}
          />
          <Grafica
            opciones={opciones}
            etiqueta="Ingresos y egresos de los últimos seis meses"
            className="min-h-56 flex-1"
          />
          {caja && (
            <Mosaicos
              items={[
                {
                  titulo: "Entró",
                  valor: pesos(caja.entro),
                  valorCorto: pesosCortos(caja.entro),
                  tono: "bueno",
                },
                {
                  titulo: "Salió",
                  valor: pesos(caja.salio),
                  valorCorto: pesosCortos(caja.salio),
                  tono: "malo",
                },
                {
                  titulo: "Neto",
                  valor: pesos(caja.neto),
                  valorCorto: pesosCortos(caja.neto),
                  valorTono: neto < 0 ? "malo" : undefined,
                },
              ]}
            />
          )}
        </Cuerpo>
      )}
    </Tarjeta>
  );
}
