import type { UseQueryResult } from "@tanstack/react-query";
import { useMemo } from "react";

import type { PuntoDeEquilibrio as Datos } from "@/api/generado/modelos";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import {
  Cargando,
  ErrorDeCarga,
  Leyenda,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import { mesYAnio } from "./textos";

/** Punto de equilibrio y ventas objetivo de cada uno de los próximos 12 meses. */
export function PuntoDeEquilibrio({ consulta }: { consulta: UseQueryResult<Datos, unknown> }) {
  const p = paleta(useTema());
  const d = consulta.data;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const meses = d?.proximos_12 ?? [];
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 52, right: 8, top: 12, bottom: 22 },
      tooltip: { trigger: "axis", valueFormatter: (v: number) => pesos(v) },
      xAxis: {
        type: "category",
        data: meses.map((m) => mesCorto(m.mes)),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: p.reticula } },
        axisLabel: ejes,
      },
      yAxis: {
        type: "value",
        splitNumber: 4,
        axisLabel: { ...ejes, formatter: pesosCortos },
        splitLine: { lineStyle: { color: p.reticula } },
      },
      series: [
        {
          name: "Punto de equilibrio",
          type: "bar",
          barMaxWidth: 20,
          itemStyle: { color: p.azul, borderRadius: [4, 4, 0, 0] },
          data: meses.map((m) => aNumero(m.punto_de_equilibrio)),
        },
        {
          name: "Ventas objetivo",
          type: "line",
          symbolSize: 5,
          lineStyle: { color: p.marino, width: 2 },
          itemStyle: { color: p.marino },
          data: meses.map((m) => aNumero(m.ventas_objetivo)),
        },
        {
          name: "Con margen de seguridad del 10 %",
          type: "line",
          symbol: "none",
          lineStyle: { color: p.ambar, width: 1.5, type: "dashed" },
          itemStyle: { color: p.ambar },
          data: meses.map((m) => aNumero(m.con_margen_de_seguridad)),
        },
      ],
    };
  }, [d, p]);

  if (consulta.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!d)
    return (
      <Tarjeta>
        <ErrorDeCarga error={consulta.error} />
      </Tarjeta>
    );
  if (d.punto_de_equilibrio === null)
    return (
      <Tarjeta titulo="Punto de equilibrio">
        <SinDatos>Requiere gastos fijos registrados y un margen bruto positivo.</SinDatos>
      </Tarjeta>
    );

  return (
    <div className="grid grid-cols-1 gap-3 xl:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] xl:gap-4">
      <Tarjeta
        titulo="Punto de equilibrio de un mes normal"
        subtitulo="Ventas con IVA que cubren los gastos con el margen bruto vigente"
      >
        <p className="mt-4 text-[34px] leading-tight font-light tracking-tight">
          {pesos(d.punto_de_equilibrio)}
        </p>
        <dl className="mt-4 flex flex-col text-[13px] [&>div]:flex [&>div]:justify-between [&>div]:border-t [&>div]:py-2.5">
          <div>
            <dt className="text-muted-foreground">Gastos del negocio</dt>
            <dd>{pesos(d.gastos_del_negocio)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Margen bruto</dt>
            <dd>{porcentaje(d.margen_bruto_pct)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Retiro y reinversión</dt>
            <dd>{pesos(d.retiro_y_reinversion)}</dd>
          </div>
          <div>
            <dt className="font-medium">Ventas objetivo</dt>
            <dd className="font-medium">
              {d.ventas_objetivo === null ? "—" : pesos(d.ventas_objetivo)}
            </dd>
          </div>
          {d.ultimo_mes && d.ventas_ultimo_mes !== null && (
            <div>
              <dt className="text-muted-foreground">Ventas de {mesYAnio(d.ultimo_mes)}</dt>
              <dd>{pesos(d.ventas_ultimo_mes)}</dd>
            </div>
          )}
          <div>
            <dt className="text-muted-foreground">Margen de seguridad</dt>
            <dd>
              {d.margen_de_seguridad_pct === null ? "—" : porcentaje(d.margen_de_seguridad_pct)}
            </dd>
          </div>
        </dl>
        <Mosaicos
          items={[
            {
              titulo: "Meses sobre el equilibrio",
              valor: `${String(d.meses_sobre_equilibrio)} de ${String(d.meses_revisados)}`,
            },
            {
              titulo: "Meses sobre el objetivo",
              valor: `${String(d.meses_sobre_objetivo)} de ${String(d.meses_revisados)}`,
            },
          ]}
        />
      </Tarjeta>
      <Tarjeta
        titulo="Próximos 12 meses por temporada"
        subtitulo="El año suma lo mismo que 12 meses normales: enero exige menos y diciembre más"
      >
        <div className="mt-3">
          <Leyenda
            items={[
              { color: p.azul, texto: "Punto de equilibrio" },
              { color: p.marino, texto: "Ventas objetivo" },
              { color: p.ambar, texto: "Con margen de seguridad del 10 %", forma: "raya" },
            ]}
          />
        </div>
        <Grafica
          opciones={opciones}
          etiqueta="Punto de equilibrio y ventas objetivo de los próximos 12 meses"
          className="mt-2 h-72"
        />
      </Tarjeta>
    </div>
  );
}
