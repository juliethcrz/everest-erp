import { useMemo } from "react";

import { useEstadisticasRecaudoYRiesgo } from "@/api/generado/estadisticas/estadisticas";
import type { Vista } from "@/api/generado/modelos";
import { Dona } from "@/componentes/graficas/Dona";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import {
  Cargando,
  ErrorDeCarga,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { coloresDeSerie, paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import { nombreDelMedio } from "../ventas/textos";

/** Bloque 13: cómo entra la plata, cuánto se fía y qué tan rápido se cobra. */
export function Recaudo({ vista, mes }: { vista: Vista; mes: string }) {
  const consulta = useEstadisticasRecaudoYRiesgo(
    { vista, mes },
    { query: { placeholderData: (p) => p } },
  );
  const p = paleta(useTema());
  const d = consulta.data;
  const serie = d?.cartera_sobre_ventas;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const filas = serie ?? [];
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 36, right: 8, top: 12, bottom: 22 },
      tooltip: {
        trigger: "axis",
        formatter: (puntos: { dataIndex: number }[]) => {
          const m = filas[puntos[0]?.dataIndex ?? 0];
          return m
            ? `<b>${mesCorto(m.mes)} ${m.mes.slice(0, 4)}</b><br/>Cartera al cierre: ${pesos(m.cartera_al_cierre)}<br/>Ventas: ${pesos(m.ventas)}<br/>Cartera sobre ventas: ${porcentaje(m.cartera_sobre_ventas_pct, 0)}`
            : "";
        },
      },
      xAxis: {
        type: "category",
        data: filas.map((m) => mesCorto(m.mes)),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: p.reticula } },
        axisLabel: ejes,
      },
      yAxis: {
        type: "value",
        splitNumber: 3,
        axisLabel: { ...ejes, formatter: (v: number) => `${String(v)}%` },
        splitLine: { lineStyle: { color: p.reticula } },
      },
      series: [
        {
          type: "line",
          smooth: true,
          symbolSize: 6,
          lineStyle: { color: p.rojo, width: 2 },
          itemStyle: { color: p.rojo },
          areaStyle: { color: p.rojo, opacity: 0.08 },
          data: filas.map((m) => aNumero(m.cartera_sobre_ventas_pct)),
        },
      ],
    };
  }, [serie, p]);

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
  const colores = coloresDeSerie(p);
  const partes = d.por_medio.map((m, i) => ({
    nombre: nombreDelMedio(m.medio),
    valor: aNumero(m.valor),
    color: colores[i % colores.length] ?? p.gris,
  }));
  const v = d.clientes_por_velocidad;
  const totalVelocidad = v.menos_de_15_dias + v.de_15_a_45_dias + v.mas_de_45_dias;
  const velocidad = [
    { nombre: "Menos de 15 días", n: v.menos_de_15_dias, color: "bg-[#3dbe8b]" },
    { nombre: "De 15 a 45 días", n: v.de_15_a_45_dias, color: "bg-[#f2b544]" },
    { nombre: "Más de 45 días", n: v.mas_de_45_dias, color: "bg-[#e0524f]" },
  ];

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
      <Tarjeta
        titulo="Recaudo por medio de pago"
        subtitulo="Ventas del período por medio de pago y participación a crédito"
      >
        <div className="mt-4">
          <Mosaicos
            items={[
              { titulo: "Ventas", valor: pesos(d.vendido), valorCorto: pesosCortos(d.vendido) },
              {
                titulo: "A crédito",
                valor: pesos(d.vendido_a_credito),
                valorCorto: pesosCortos(d.vendido_a_credito),
              },
              {
                titulo: "% a crédito",
                valor: porcentaje(d.credito_pct, 0),
                tono: aNumero(d.credito_pct) >= 50 ? "malo" : "neutro",
              },
            ]}
          />
        </div>
        {partes.length === 0 ? (
          <SinDatos>Sin pagos en el período.</SinDatos>
        ) : (
          <div className="mt-4 flex flex-1 flex-wrap items-center justify-center gap-6">
            <Dona
              partes={partes}
              centro={pesosCortos(d.vendido)}
              debajo="vendido"
              etiqueta={partes.map((x) => `${x.nombre} ${pesos(x.valor)}`).join(", ")}
              tamano={150}
            />
            <ul className="min-w-[200px] flex-1 text-[13px]">
              {d.por_medio.map((m, i) => (
                <li key={m.medio} className="flex items-center gap-2.5 border-t py-2">
                  <span
                    aria-hidden="true"
                    className="size-2.5 shrink-0 rounded-[3px]"
                    style={{ background: partes[i]?.color }}
                  />
                  <span className="min-w-0 flex-1">{nombreDelMedio(m.medio)}</span>
                  <span className="text-xs text-muted-foreground">
                    {porcentaje(m.participacion_pct, 0)}
                  </span>
                  <span className="w-24 text-right whitespace-nowrap">{pesos(m.valor)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Tarjeta>
      <Tarjeta titulo="Días de cobro" subtitulo="Plazo promedio de pago de las ventas a crédito">
        <p className="mt-4 text-[30px] leading-none font-light">
          {d.dias_promedio_cobro === null ? "—" : `${String(d.dias_promedio_cobro)} días`}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          en promedio, según los abonos de los últimos 12 meses
        </p>
        {totalVelocidad > 0 && (
          <ul className="mt-4 flex flex-col text-[13px]">
            {velocidad.map((x) => (
              <li key={x.nombre} className="border-t py-2.5">
                <p className="flex justify-between gap-3">
                  <span>{x.nombre}</span>
                  <span className="font-medium">
                    {x.n} {x.n === 1 ? "cliente" : "clientes"}
                  </span>
                </p>
                <span
                  aria-hidden="true"
                  className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-muted"
                >
                  <span
                    className={`block h-full rounded-full ${x.color}`}
                    style={{ width: `${String((x.n / totalVelocidad) * 100)}%` }}
                  />
                </span>
              </li>
            ))}
          </ul>
        )}
        {(serie?.length ?? 0) > 1 && (
          <>
            <p className="mt-4 text-xs font-medium">
              Cartera al cierre de cada mes como porcentaje de sus ventas
            </p>
            <Grafica
              opciones={opciones}
              etiqueta="Cartera al cierre de cada mes sobre sus ventas"
              className="mt-1 h-40"
            />
          </>
        )}
      </Tarjeta>
    </div>
  );
}
