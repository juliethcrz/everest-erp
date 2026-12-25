import { useState } from "react";

import { useInteligenciaClientesNecesarios } from "@/api/generado/inteligencia/inteligencia";
import type { PuntoDePartida } from "@/api/generado/modelos";
import { aNumero, pesos, pesosCortos } from "@/lib/formato";

import { Cifras, Deslizador, Escenario, Veredicto } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { useSupuestos } from "./comun";

export function Meta({ base }: { base: PuntoDePartida }) {
  const inicial = Math.round(
    aNumero(base.meta_mensual) || aNumero(base.vendido_ultimo_mes) || 5_000_000,
  );
  const tope = Math.max(inicial * 3, 1_000_000);
  const [meta, setMeta] = useState(inicial);
  const s = useSupuestos({ meta });
  const r = useInteligenciaClientesNecesarios(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  return (
    <Escenario
      supuestos={
        <Deslizador
          id="meta"
          etiqueta="Meta de ventas del mes"
          valor={meta}
          min={0}
          max={tope}
          paso={100_000}
          formato={pesos}
          alCambiar={setMeta}
          ayuda={`Meta vigente ${pesosCortos(base.meta_mensual)}`}
        />
      }
      resultado={
        d ? (
          <>
            <Cifras
              items={[
                { titulo: "Clientes requeridos", valor: String(d.clientes_necesarios) },
                { titulo: "Ventas requeridas", valor: String(d.ventas_necesarias) },
                { titulo: "Ticket promedio", valor: pesos(d.ticket_promedio) },
                {
                  titulo: "Ventas por semana",
                  valor: aNumero(d.ventas_por_semana).toLocaleString("es-CO", {
                    maximumFractionDigits: 1,
                  }),
                },
                {
                  titulo: "Ventas por día",
                  valor: aNumero(d.ventas_por_dia).toLocaleString("es-CO", {
                    maximumFractionDigits: 1,
                  }),
                },
                { titulo: "Mejor mes registrado", valor: pesos(d.mejor_mes) },
              ]}
            />
            <Veredicto veredicto={d.veredicto}>{d.explicacion}</Veredicto>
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
