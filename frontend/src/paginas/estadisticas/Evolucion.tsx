import { CalendarRange } from "lucide-react";
import { useMemo } from "react";

import type { Evolucion as Datos } from "@/api/generado/modelos";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { FondoMontana } from "@/componentes/tarjetas/FondoMontana";
import { Leyenda, Mosaicos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

/** Bloques 2 y 3: los últimos meses contra la meta y cómo cerraría el año. */
export function Evolucion({ d }: { d: Datos }) {
  const p = paleta(useTema());
  const meses = d.meses;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 46, right: 8, top: 12, bottom: 22 },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: (puntos: { dataIndex: number }[]) => {
          const m = meses[puntos[0]?.dataIndex ?? 0];
          if (!m) return "";
          const contra = (v: string | null, t: string) =>
            v === null ? "" : `<br/>${t}: ${aNumero(v) > 0 ? "+" : ""}${porcentaje(v, 0)}`;
          return (
            `<b>${mesCorto(m.mes)} ${m.mes.slice(0, 4)}${m.en_curso ? " (en curso)" : ""}</b>` +
            `<br/>Ventas: ${pesos(m.ventas)}<br/>Meta: ${pesos(m.meta)} · ${porcentaje(m.cumplimiento_pct, 0)}` +
            `<br/>Margen: ${porcentaje(m.margen_bruto_pct, 1)}` +
            contra(m.contra_mes_anterior_pct, "Contra el mes anterior") +
            contra(m.contra_promedio_3_pct, "Contra los 3 anteriores")
          );
        },
      },
      xAxis: {
        type: "category",
        data: meses.map((m) => mesCorto(m.mes)),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: p.reticula } },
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
          name: "Ventas",
          type: "bar",
          barMaxWidth: 22,
          data: meses.map((m) => ({
            value: aNumero(m.ventas),
            itemStyle: {
              borderRadius: [5, 5, 0, 0],
              color:
                aNumero(m.cumplimiento_pct) >= 100 ? p.verde : m.en_curso ? p.azulSuave : p.azul,
              ...(m.en_curso && { borderColor: p.azul, borderWidth: 1, borderType: "dashed" }),
            },
          })),
        },
        {
          name: "Meta",
          type: "line",
          symbol: "none",
          lineStyle: { color: p.marino, type: "dashed", width: 1.5 },
          data: meses.map((m) => aNumero(m.meta) || null),
        },
      ],
    };
  }, [meses, p]);

  const cerrados = meses.filter((m) => !m.en_curso);
  const mejor = cerrados.reduce<(typeof meses)[number] | undefined>(
    (a, m) => (!a || aNumero(m.ventas) > aNumero(a.ventas) ? m : a),
    undefined,
  );
  const promedio = cerrados.length
    ? cerrados.reduce((a, m) => a + aNumero(m.ventas), 0) / cerrados.length
    : 0;
  const c = d.cierre;

  return (
    <div className="grid grid-cols-1 gap-3 md:gap-3.5 xl:grid-cols-[minmax(0,8fr)_minmax(0,4fr)] xl:gap-4">
      <Tarjeta
        titulo="Mes a mes"
        subtitulo="Ventas de los últimos meses contra la meta de cada uno"
      >
        <div className="mt-3">
          <Leyenda
            items={[
              { color: p.azul, texto: "Ventas" },
              { color: p.verde, texto: "Cumplió la meta" },
              { color: p.marino, texto: "Meta", forma: "raya" },
            ]}
          />
        </div>
        <Grafica
          opciones={opciones}
          etiqueta="Ventas de cada mes contra su meta"
          className="mt-2 h-60"
        />
        <div className="mt-3">
          <Mosaicos
            items={[
              {
                titulo: "Mejor mes",
                valor: mejor ? `${mesCorto(mejor.mes)} · ${pesos(mejor.ventas)}` : "—",
                valorCorto: mejor ? mesCorto(mejor.mes) : "—",
              },
              { titulo: "Promedio", valor: pesos(promedio), valorCorto: pesosCortos(promedio) },
              {
                titulo: "Sobre la meta",
                valor: `${String(c.meses_sobre_meta)} de ${String(cerrados.length)} meses`,
                valorCorto: `${String(c.meses_sobre_meta)}/${String(cerrados.length)}`,
                tono: c.meses_sobre_meta > 0 ? "bueno" : "neutro",
              },
            ]}
          />
        </div>
      </Tarjeta>

      <section className="relative isolate flex min-w-0 flex-col overflow-hidden rounded-[20px] bg-[#0f2347] p-5 text-white shadow-[0_18px_40px_-22px_rgb(15_35_71/0.9)] md:p-[22px]">
        <FondoMontana oscura />
        <p className="flex items-center gap-2 text-[13px] font-medium">
          <CalendarRange className="size-4 text-white/80" aria-hidden="true" />
          Cómo cerraría {c.anio}
        </p>
        <p className="mt-4 text-xs text-white/70">Llevas vendido</p>
        <p className="mt-1 text-[30px] leading-none">{pesos(c.acumulado)}</p>
        <p className="mt-1.5 text-[11px] text-white/65">en {c.dias_corridos} días del año</p>
        <dl className="mt-auto grid gap-2 pt-5 text-[13px]">
          <div className="rounded-[14px] bg-white/10 px-3.5 py-3 backdrop-blur-sm">
            <dt className="text-[11px] text-white/70">Si sigue al mismo ritmo diario</dt>
            <dd className="mt-0.5 text-lg">{pesos(c.a_este_ritmo)}</dd>
          </div>
          <div className="rounded-[14px] bg-white/10 px-3.5 py-3 backdrop-blur-sm">
            <dt className="text-[11px] text-white/70">
              Si el resto del año pesa como el año pasado
            </dt>
            <dd className="mt-0.5 text-lg">
              {c.con_temporada === null
                ? "Falta un año completo de historia"
                : pesos(c.con_temporada)}
            </dd>
          </div>
        </dl>
        {c.peso_diciembre_pct !== null && (
          <p className="mt-3 text-[11px] leading-snug text-white/70">
            El año pasado diciembre fue el {porcentaje(c.peso_diciembre_pct, 0)} de las ventas del
            año.
          </p>
        )}
      </section>
    </div>
  );
}
