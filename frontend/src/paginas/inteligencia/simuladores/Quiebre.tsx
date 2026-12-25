import { useState } from "react";

import { useInteligenciaQuiebreInventario } from "@/api/generado/inteligencia/inteligencia";
import { pesos } from "@/lib/formato";

import { Cifras, Deslizador, Escenario } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { useSupuestos } from "./comun";

const unidades = (v: number) => `${String(v)} u.`;
const n = (v: string) => Number(v).toLocaleString("es-CO", { maximumFractionDigits: 1 });

export function Quiebre() {
  const [extra, setExtra] = useState(2);
  const s = useSupuestos({ unidades_extra: extra });
  const r = useInteligenciaQuiebreInventario(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  return (
    <Escenario
      supuestos={
        <>
          <Deslizador
            id="extra"
            etiqueta="Stock de seguridad adicional por referencia"
            valor={extra}
            min={0}
            max={20}
            formato={unidades}
            alCambiar={setExtra}
          />
          <p className="text-xs text-muted-foreground">
            Se estiman las ventas no realizadas de los últimos 90 días con la venta diaria de cada
            producto mientras estuvo agotado.
          </p>
        </>
      }
      resultado={
        d ? (
          <>
            <Cifras
              items={[
                {
                  titulo: "Días sin existencias",
                  valor: String(d.dias_agotado),
                  nota: "suma de todas las referencias",
                },
                { titulo: "Unidades no vendidas", valor: n(d.unidades_perdidas) },
                { titulo: "Ventas no realizadas", valor: pesos(d.ventas_perdidas), tono: "malo" },
                { titulo: "Utilidad no realizada", valor: pesos(d.ganancia_perdida), tono: "malo" },
                { titulo: "Inversión en stock adicional", valor: pesos(d.capital_extra) },
                {
                  titulo: "Utilidad recuperable",
                  valor: pesos(d.ganancia_recuperada),
                  tono: "bueno",
                },
              ]}
            />
            {d.productos.length > 0 ? (
              <div className="overflow-x-auto rounded-[14px] border">
                <table className="w-full min-w-[480px] text-[13px]">
                  <thead>
                    <tr className="bg-muted text-left text-xs text-muted-foreground [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium [&>th]:whitespace-nowrap">
                      <th scope="col">Producto</th>
                      <th scope="col" className="text-right">
                        Días agotado
                      </th>
                      <th scope="col" className="text-right">
                        Unidades
                      </th>
                      <th scope="col" className="text-right">
                        Ventas no realizadas
                      </th>
                    </tr>
                  </thead>
                  <tbody className="[&_td]:border-t [&_td]:px-3 [&_td]:py-2">
                    {d.productos.map((p) => (
                      <tr key={p.variante_id}>
                        <td>
                          {p.nombre}
                          <span className="block text-[11px] text-muted-foreground">{p.sku}</span>
                        </td>
                        <td className="text-right">{p.dias_agotado}</td>
                        <td className="text-right">{n(p.unidades_perdidas)}</td>
                        <td className="text-right whitespace-nowrap">{pesos(p.ventas_perdidas)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="rounded-[14px] bg-muted px-3.5 py-3 text-[13px]">
                Sin quiebres de inventario en los últimos 90 días.
              </p>
            )}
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
