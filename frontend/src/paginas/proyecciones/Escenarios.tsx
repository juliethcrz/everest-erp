import type { UseQueryResult } from "@tanstack/react-query";
import { useMemo } from "react";

import type { Base, Proyeccion } from "@/api/generado/modelos";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { Cargando, ErrorDeCarga, Leyenda, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { ESCENARIO, mesYAnio } from "./textos";

/** Los tres escenarios a 12 meses sobre la historia real, y el detalle del escenario base. */
export function Escenarios({
  consulta,
  base,
}: {
  consulta: UseQueryResult<Proyeccion, unknown>;
  base: Base | undefined;
}) {
  const p = paleta(useTema());
  const d = consulta.data;
  const historia = useMemo(() => (base?.meses ?? []).slice(-12), [base]);
  const opciones = useMemo<OpcionesGrafica>(() => {
    const meses = d?.meses ?? [];
    const etiquetas = [...historia.map((m) => m.mes), ...meses.map((m) => m.mes)];
    // La proyección arranca en el último mes real para que las líneas queden unidas
    const ultimo = historia.at(-1);
    const vacio: (number | null)[] = historia.map(() => null);
    if (ultimo) vacio[vacio.length - 1] = aNumero(ultimo.ventas);
    const sinBanda = vacio.map((v) => (v === null ? null : 0));
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    const linea = (color: string, ancho = 2, tipo: "solid" | "dashed" = "solid") => ({
      type: "line" as const,
      symbol: "none",
      lineStyle: { color, width: ancho, type: tipo },
      itemStyle: { color },
    });
    return {
      grid: { left: 52, right: 12, top: 12, bottom: 24 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (v: number | null) => (v === null ? "—" : pesos(v)),
      },
      xAxis: {
        type: "category",
        data: etiquetas.map((m) => `${mesCorto(m)} ${m.slice(2, 4)}`),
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
          ...linea("transparent", 0),
          name: "piso",
          stack: "banda",
          tooltip: { show: false },
          data: [...vacio, ...meses.map((m) => aNumero(m.ventas_conservador))],
        },
        {
          ...linea("transparent", 0),
          name: "Rango conservador–optimista",
          stack: "banda",
          areaStyle: { color: p.azulSuave, opacity: 0.8 },
          tooltip: { show: false },
          data: [
            ...sinBanda,
            ...meses.map((m) => aNumero(m.ventas_optimista) - aNumero(m.ventas_conservador)),
          ],
        },
        {
          ...linea(p.marino),
          name: "Real",
          symbol: "circle",
          symbolSize: 4,
          data: [...historia.map((m) => aNumero(m.ventas)), ...meses.map(() => null)],
        },
        {
          ...linea(p.rojo, 1.5, "dashed"),
          name: "Conservador",
          data: [...vacio, ...meses.map((m) => aNumero(m.ventas_conservador))],
        },
        {
          ...linea(p.azul, 2.5),
          name: "Base",
          data: [...vacio, ...meses.map((m) => aNumero(m.ventas))],
        },
        {
          ...linea(p.verde, 1.5, "dashed"),
          name: "Optimista",
          data: [...vacio, ...meses.map((m) => aNumero(m.ventas_optimista))],
        },
      ],
    };
  }, [d, historia, p]);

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

  return (
    <>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3 xl:gap-4">
        {d.escenarios.map((e) => (
          <section
            key={e.escenario}
            className={cn(
              "rounded-[20px] tarjeta bg-card p-5",
              e.escenario === "BASE" && "ring-2 ring-[#2e7cf6]/40",
            )}
          >
            <p className="text-[13px] font-medium">
              Escenario {ESCENARIO[e.escenario].nombre.toLowerCase()}
            </p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">
              {ESCENARIO[e.escenario].detalle}
            </p>
            <p className="mt-3 text-[26px] leading-tight font-light tracking-tight">
              {pesos(e.ventas)}
            </p>
            <p className="text-[11px] text-muted-foreground">ventas de los próximos 12 meses</p>
            <div className="mt-3 flex justify-between border-t pt-2.5 text-[12px]">
              <span className="text-muted-foreground">Utilidad operacional</span>
              <span
                className={cn(
                  "font-medium",
                  aNumero(e.utilidad_operacional) < 0 && "text-[#c23030] dark:text-destructive",
                )}
              >
                {pesos(e.utilidad_operacional)} · {porcentaje(e.margen_operacional_pct)}
              </span>
            </div>
          </section>
        ))}
      </div>

      <Tarjeta
        titulo="Proyección de ventas a 12 meses"
        subtitulo={`Últimos meses reales y tres escenarios. Pico en ${mesYAnio(d.mes_pico)}: ${porcentaje(d.pico_sobre_normal_pct, 0)} sobre un mes normal.`}
      >
        <div className="mt-3">
          <Leyenda
            items={[
              { color: p.marino, texto: "Real" },
              { color: p.azul, texto: "Base" },
              { color: p.rojo, texto: "Conservador (P10)", forma: "raya" },
              { color: p.verde, texto: "Optimista (P90)", forma: "raya" },
              { color: p.azulSuave, texto: "Rango de predicción" },
            ]}
          />
        </div>
        <Grafica
          opciones={opciones}
          etiqueta="Ventas reales y proyectadas en tres escenarios"
          className="mt-2 h-72"
        />
      </Tarjeta>

      <Tarjeta
        titulo="Detalle mensual del escenario base"
        subtitulo={`${String(d.meses_que_cubren_objetivo)} de ${String(d.meses.length)} meses cubren las ventas objetivo (gastos, retiro y reinversión)`}
      >
        <div className="mt-4 hidden overflow-x-auto md:block">
          <table className="w-full border-separate border-spacing-0 text-[13px]">
            <thead>
              <tr className="text-right text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:first-child]:text-left [&>th:last-child]:rounded-r-xl">
                <th scope="col">Mes</th>
                <th scope="col">Conservador</th>
                <th scope="col">Base</th>
                <th scope="col">Optimista</th>
                <th scope="col">Utilidad bruta</th>
                <th scope="col">Gastos</th>
                <th scope="col">Utilidad operacional</th>
                <th scope="col">Cobertura objetivo</th>
                <th scope="col">Efectivo al cierre</th>
              </tr>
            </thead>
            <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5 [&_td]:text-right [&_td]:whitespace-nowrap [&_td:first-child]:text-left">
              {d.meses.map((m) => (
                <tr key={m.mes}>
                  <td>
                    {mesYAnio(m.mes)}
                    <span className="ml-1.5 text-[11px] text-muted-foreground">
                      índice {String(aNumero(m.indice)).replace(".", ",")}
                    </span>
                  </td>
                  <td className="text-muted-foreground">{pesos(m.ventas_conservador)}</td>
                  <td className="font-medium">{pesos(m.ventas)}</td>
                  <td className="text-muted-foreground">{pesos(m.ventas_optimista)}</td>
                  <td>{pesos(m.utilidad_bruta)}</td>
                  <td>{pesos(m.gastos)}</td>
                  <td
                    className={cn(
                      aNumero(m.utilidad_operacional) < 0 && "text-[#c23030] dark:text-destructive",
                    )}
                  >
                    {pesos(m.utilidad_operacional)}
                  </td>
                  <td>
                    <span
                      className={cn(
                        "rounded-full px-2 py-0.5 text-[11px] font-medium",
                        aNumero(m.cobertura_objetivo_pct) >= 100
                          ? "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]"
                          : "bg-[#fdecec] text-[#c23030] dark:bg-[#c23030]/25 dark:text-[#f19a9a]",
                      )}
                    >
                      {m.cobertura_objetivo_pct === null
                        ? "—"
                        : porcentaje(m.cobertura_objetivo_pct, 0)}
                    </span>
                  </td>
                  <td>{m.caja_al_cierre === null ? "—" : pesos(m.caja_al_cierre)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="mt-3 md:hidden">
          {d.meses.map((m) => (
            <li key={m.mes} className="border-t py-3 text-[13px]">
              <div className="flex justify-between">
                <span className="font-medium">{mesYAnio(m.mes)}</span>
                <span className="font-medium">{pesos(m.ventas)}</span>
              </div>
              <div className="mt-1 flex justify-between text-[11px] text-muted-foreground">
                <span>
                  {pesosCortos(m.ventas_conservador)} – {pesosCortos(m.ventas_optimista)}
                </span>
                <span>Utilidad operacional {pesos(m.utilidad_operacional)}</span>
              </div>
            </li>
          ))}
        </ul>
      </Tarjeta>
    </>
  );
}
