import { useState } from "react";

import { useInteligenciaReactivacion } from "@/api/generado/inteligencia/inteligencia";
import type { PuntoDePartida } from "@/api/generado/modelos";
import { pesos } from "@/lib/formato";

import { Cifras, Deslizador, Escenario } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { useSupuestos } from "./comun";

export function Reactivacion({ base }: { base: PuntoDePartida }) {
  const total = Math.max(base.inactivos, 1);
  const [vuelven, setVuelven] = useState(Math.min(5, base.inactivos));
  const s = useSupuestos({ vuelven });
  const r = useInteligenciaReactivacion(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  return (
    <Escenario
      supuestos={
        <>
          <Deslizador
            id="vuelven"
            etiqueta="Clientes reactivados"
            valor={vuelven}
            min={0}
            max={total}
            formato={(v) => String(v)}
            alCambiar={setVuelven}
            ayuda={`${String(base.inactivos)} clientes inactivos`}
          />
          <p className="text-xs text-muted-foreground">
            Cada cliente reactivado se proyecta con su compra mensual histórica.
          </p>
        </>
      }
      resultado={
        d ? (
          <>
            <Cifras
              items={[
                { titulo: "Ventas mensuales recuperadas", valor: pesos(d.venden_al_mes) },
                { titulo: "Ventas anuales recuperadas", valor: pesos(d.venden_al_anio) },
                { titulo: "Utilidad bruta anual", valor: pesos(d.ganancia_al_anio), tono: "bueno" },
                {
                  titulo: "Inversión máxima en la campaña",
                  valor: pesos(d.inversion_maxima),
                  nota: "conserva el 70 % de la utilidad",
                },
                {
                  titulo: "Clientes reactivados",
                  valor: `${String(d.vuelven)} de ${String(d.inactivos)}`,
                },
              ]}
            />
            <p className="text-xs text-muted-foreground">
              La inversión máxima es el presupuesto de campaña (descuentos, mensajes, pauta) que aún
              deja el 70 % de la utilidad bruta anual recuperada.
            </p>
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
