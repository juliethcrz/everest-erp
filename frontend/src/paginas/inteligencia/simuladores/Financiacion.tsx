import { useState } from "react";

import { useInteligenciaFinanciacion } from "@/api/generado/inteligencia/inteligencia";
import { aNumero, pesos, porcentaje } from "@/lib/formato";

import { Cifras, Deslizador, Escenario, Veredicto } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { useSupuestos, veces } from "./comun";

const tasa = (v: number) => porcentaje(v, 1);
const meses = (v: number) => `${String(v)} ${v === 1 ? "mes" : "meses"}`;

export function Financiacion() {
  const [monto, setMonto] = useState(5_000_000);
  const [interes, setInteres] = useState(2);
  const [plazo, setPlazo] = useState(6);
  const [rotaciones, setRotaciones] = useState(1);
  const s = useSupuestos({
    monto: Math.max(monto, 1),
    interes_mensual_pct: interes,
    meses: plazo,
    rotaciones,
  });
  const r = useInteligenciaFinanciacion(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  const neto = aNumero(d?.resultado_neto);
  return (
    <Escenario
      supuestos={
        <>
          <Deslizador
            id="monto"
            etiqueta="Monto del crédito"
            valor={monto}
            min={500_000}
            max={50_000_000}
            paso={500_000}
            formato={pesos}
            alCambiar={setMonto}
          />
          <Deslizador
            id="interes"
            etiqueta="Tasa de interés mensual"
            valor={interes}
            min={0}
            max={6}
            paso={0.1}
            formato={tasa}
            alCambiar={setInteres}
          />
          <Deslizador
            id="plazo"
            etiqueta="Plazo"
            valor={plazo}
            min={1}
            max={36}
            formato={meses}
            alCambiar={setPlazo}
          />
          <Deslizador
            id="rotaciones"
            etiqueta="Rotaciones de la mercancía financiada"
            valor={rotaciones}
            min={1}
            max={12}
            formato={veces}
            alCambiar={setRotaciones}
            ayuda="veces que se vende en el plazo"
          />
        </>
      }
      resultado={
        d ? (
          <>
            <Cifras
              items={[
                { titulo: "Cuota mensual", valor: pesos(d.cuota), nota: "sistema francés" },
                { titulo: "Intereses totales", valor: pesos(d.intereses), tono: "malo" },
                {
                  titulo: "Utilidad bruta generada",
                  valor: pesos(d.utilidad_generada),
                  nota: "margen del último mes",
                },
                {
                  titulo: "Resultado neto",
                  valor: pesos(d.resultado_neto),
                  tono: neto >= 0 ? "bueno" : "malo",
                },
                {
                  titulo: "Tasa máxima de equilibrio",
                  valor:
                    d.interes_maximo_pct === null
                      ? "—"
                      : `${tasa(aNumero(d.interes_maximo_pct))} mensual`,
                  nota: "la utilidad apenas cubre los intereses",
                },
              ]}
              columnas={2}
            />
            <Veredicto veredicto={d.veredicto}>
              {neto >= 0
                ? `La utilidad de la mercancía financiada cubre los intereses con un excedente de ${pesos(neto)}.`
                : `Los intereses superan la utilidad de la mercancía financiada en ${pesos(-neto)}.`}
            </Veredicto>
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
