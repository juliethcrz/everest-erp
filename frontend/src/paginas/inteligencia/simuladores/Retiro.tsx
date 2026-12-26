import { useMemo, useState } from "react";

import { useInteligenciaCapacidadRetiro } from "@/api/generado/inteligencia/inteligencia";
import type { PuntoDePartida } from "@/api/generado/modelos";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { aNumero, mesCorto, pesos, pesosCortos } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import { Cifras, Deslizador, Escenario } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { useSupuestos } from "./comun";

export function Retiro({ base }: { base: PuntoDePartida }) {
  const inicial = Math.round(aNumero(base.retiro_mensual)) || 1_000_000;
  const tope = Math.max(inicial * 3, Math.round(aNumero(base.vendido_ultimo_mes) * 0.5), 2_000_000);
  const [retiro, setRetiro] = useState(inicial);
  const s = useSupuestos({ retiro_mensual: retiro });
  const r = useInteligenciaCapacidadRetiro(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  const p = paleta(useTema());
  const meses = d?.meses;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const filas = meses ?? [];
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 46, right: 8, top: 12, bottom: 22 },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: number) => pesos(v),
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
        axisLabel: { ...ejes, formatter: pesosCortos },
        splitLine: { lineStyle: { color: p.reticula } },
      },
      series: [
        {
          name: "Utilidad operacional",
          type: "bar",
          barMaxWidth: 18,
          data: filas.map((m) => ({
            value: aNumero(m.utilidad_operacional),
            itemStyle: { color: m.alcanza ? p.verde : p.rojo, borderRadius: [4, 4, 0, 0] },
          })),
        },
        {
          name: "Caja al cierre",
          type: "line",
          symbolSize: 5,
          lineStyle: { color: p.marino, width: 2 },
          itemStyle: { color: p.marino },
          data: filas.map((m) => (m.caja_al_cierre === null ? null : aNumero(m.caja_al_cierre))),
        },
      ],
    };
  }, [meses, p]);

  return (
    <Escenario
      supuestos={
        <>
          <Deslizador
            id="retiro"
            etiqueta="Retiro mensual del propietario"
            valor={retiro}
            min={0}
            max={tope}
            paso={50_000}
            formato={pesos}
            alCambiar={setRetiro}
            ayuda={`Supuesto vigente ${pesosCortos(base.retiro_mensual)}`}
          />
          <p className="text-xs text-muted-foreground">
            Proyección a 12 meses con el modelo de Proyecciones: tendencia estimada y reinversión
            mensual.
          </p>
        </>
      }
      resultado={
        d ? (
          <>
            {d.falta_contar_caja && (
              <p className="rounded-[14px] bg-[#fdf3e1] px-3.5 py-2.5 text-xs text-[#7a4a0a] dark:bg-[#a25e0b]/15 dark:text-[#f4c983]">
                Sin saldo de caja registrado: la proyección de caja no está disponible. Registrarlo
                en Proyecciones.
              </p>
            )}
            <Cifras
              items={[
                {
                  titulo: "Ventas mensuales requeridas",
                  valor: d.ventas_objetivo === null ? "—" : pesos(d.ventas_objetivo),
                  nota: "gastos fijos, retiro y reinversión",
                },
                {
                  titulo: "Meses con déficit",
                  valor: `${String(d.meses_que_no_alcanzan)} de ${String(d.meses.length)}`,
                  tono: d.meses_que_no_alcanzan > 0 ? "malo" : "bueno",
                },
                {
                  titulo: "Caja al final del período",
                  valor: d.caja_al_cerrar === null ? "—" : pesos(d.caja_al_cerrar),
                  ...(d.caja_al_cerrar !== null && {
                    tono: aNumero(d.caja_al_cerrar) < 0 ? ("malo" as const) : ("bueno" as const),
                  }),
                },
                {
                  titulo: "Primer mes sin caja",
                  valor: d.primer_mes_sin_caja
                    ? `${mesCorto(d.primer_mes_sin_caja)} ${d.primer_mes_sin_caja.slice(0, 4)}`
                    : "Ninguno",
                  ...(d.primer_mes_sin_caja && { tono: "malo" as const }),
                },
              ]}
              columnas={2}
            />
            <div className="rounded-[14px] border p-3">
              <p className="text-xs text-muted-foreground">
                Utilidad operacional proyectada (verde: cubre retiro y reinversión) y caja al cierre
              </p>
              <Grafica
                opciones={opciones}
                etiqueta="Utilidad operacional y caja proyectadas por mes"
                className="mt-1 h-52"
              />
            </div>
          </>
        ) : r.error ? (
          <Fallo error={r.error} />
        ) : (
          <Calculando />
        )
      }
    />
  );
}
