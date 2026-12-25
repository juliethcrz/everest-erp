import { useState } from "react";

import { useInteligenciaSensibilidadCostos } from "@/api/generado/inteligencia/inteligencia";
import { aNumero, pesos, porcentaje } from "@/lib/formato";

import { Cifras, Deslizador, Escenario } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { useSupuestos } from "./comun";

const signo = (v: number) => `${v > 0 ? "+" : ""}${porcentaje(v, 0)}`;

export function Costos() {
  const [aumento, setAumento] = useState(10);
  const s = useSupuestos({ aumento_pct: aumento });
  const r = useInteligenciaSensibilidadCostos(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  return (
    <Escenario
      supuestos={
        <>
          <Deslizador
            id="aumento"
            etiqueta="Variación del costo de la mercancía"
            valor={aumento}
            min={-30}
            max={60}
            formato={signo}
            alCambiar={setAumento}
          />
          <p className="text-xs text-muted-foreground">
            Sobre las ventas y el margen bruto del último mes, con los precios actuales.
          </p>
        </>
      }
      resultado={
        d ? (
          <>
            <Cifras
              items={[
                { titulo: "Margen bruto actual", valor: porcentaje(d.margen_actual_pct, 1) },
                {
                  titulo: "Margen bruto proyectado",
                  valor: porcentaje(d.margen_nuevo_pct, 1),
                  tono:
                    aNumero(d.margen_nuevo_pct) < aNumero(d.margen_actual_pct) ? "malo" : "bueno",
                },
                {
                  titulo: "Utilidad bruta actual",
                  valor: pesos(d.ganancia_mes_actual),
                  nota: "mensual",
                },
                {
                  titulo: "Utilidad bruta proyectada",
                  valor: pesos(d.ganancia_mes_nueva),
                  nota: "mensual",
                },
                {
                  titulo: "Variación mensual",
                  valor: pesos(-aNumero(d.perdida_mensual)),
                  tono: aNumero(d.perdida_mensual) > 0 ? "malo" : "bueno",
                },
              ]}
              columnas={2}
            />
            <div className="grid gap-2.5 sm:grid-cols-2">
              <div className="rounded-[14px] border p-3.5">
                <p className="text-xs text-muted-foreground">
                  Ajuste de precio para conservar la utilidad
                </p>
                <p className="mt-1 text-2xl font-light">
                  {signo(aNumero(d.subir_para_misma_ganancia_pct))}
                </p>
              </div>
              <div className="rounded-[14px] border p-3.5">
                <p className="text-xs text-muted-foreground">
                  Ajuste de precio para conservar el margen
                </p>
                <p className="mt-1 text-2xl font-light">
                  {signo(aNumero(d.subir_para_mismo_margen_pct))}
                </p>
              </div>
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
