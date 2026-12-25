import { useState } from "react";

import { useInteligenciaProveedorAlternativo } from "@/api/generado/inteligencia/inteligencia";
import type { PuntoDePartida } from "@/api/generado/modelos";
import { aNumero, pesos } from "@/lib/formato";

import { Cifras, Deslizador, Escenario, Veredicto } from "../Controles";
import { Calculando, Fallo } from "./Estados";
import { dias, pct, useSupuestos } from "./comun";

function Fila({ titulo, a, b }: { titulo: string; a: string; b: string }) {
  return (
    <tr className="[&>td]:border-b [&>td]:px-3 [&>td]:py-2.5">
      <td className="text-muted-foreground">{titulo}</td>
      <td className="text-right">{a}</td>
      <td className="text-right font-medium">{b}</td>
    </tr>
  );
}

export function Proveedor({ base }: { base: PuntoDePartida }) {
  const conocido = base.proveedor.dias_entrega;
  const [descuento, setDescuento] = useState(8);
  const [entrega, setEntrega] = useState(Math.max(1, (conocido ?? 8) + 7));
  const [flete, setFlete] = useState(Math.round(aNumero(base.proveedor.flete_pct)));
  const [actual, setActual] = useState(conocido ?? 8);
  const s = useSupuestos({
    descuento_pct: descuento,
    dias_entrega: entrega,
    flete_pct: flete,
    ...(conocido === null && { dias_actual: actual }),
  });
  const r = useInteligenciaProveedorAlternativo(s, { query: { placeholderData: (p) => p } });
  const d = r.data;
  return (
    <Escenario
      supuestos={
        <>
          <Deslizador
            id="descuento"
            etiqueta="Descuento del proveedor alternativo"
            valor={descuento}
            min={0}
            max={40}
            formato={pct}
            alCambiar={setDescuento}
          />
          <Deslizador
            id="entrega"
            etiqueta="Plazo de entrega"
            valor={entrega}
            min={1}
            max={60}
            formato={dias}
            alCambiar={setEntrega}
          />
          <Deslizador
            id="flete"
            etiqueta="Flete sobre la mercancía"
            valor={flete}
            min={0}
            max={30}
            formato={pct}
            alCambiar={setFlete}
          />
          {conocido === null && (
            <Deslizador
              id="actual"
              etiqueta="Plazo del proveedor actual"
              valor={actual}
              min={1}
              max={60}
              formato={dias}
              alCambiar={setActual}
              ayuda="Sin órdenes para medirlo"
            />
          )}
        </>
      }
      resultado={
        d ? (
          <>
            <div className="overflow-x-auto rounded-[14px] border">
              <table className="w-full text-[13px]">
                <thead>
                  <tr className="bg-muted text-xs text-muted-foreground [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium [&>th]:whitespace-nowrap">
                    <th scope="col" className="text-left">
                      Concepto
                    </th>
                    <th scope="col" className="text-right">
                      {d.actual.nombre}
                    </th>
                    <th scope="col" className="text-right">
                      {d.otro.nombre}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <Fila
                    titulo="Costo mensual con flete"
                    a={pesos(d.actual.costo_con_flete)}
                    b={pesos(d.otro.costo_con_flete)}
                  />
                  <Fila
                    titulo="Plazo de entrega"
                    a={dias(d.actual.dias_entrega)}
                    b={dias(d.otro.dias_entrega)}
                  />
                  <Fila
                    titulo="Inventario de seguridad"
                    a={pesos(d.actual.stock_de_seguridad)}
                    b={pesos(d.otro.stock_de_seguridad)}
                  />
                  <Fila
                    titulo="Costo real"
                    a={pesos(d.actual.costo_real)}
                    b={pesos(d.otro.costo_real)}
                  />
                </tbody>
              </table>
            </div>
            <Cifras
              items={[
                { titulo: "Compra mensual al costo", valor: pesos(d.pedido_mensual_al_costo) },
                {
                  titulo: "Ahorro mensual",
                  valor: pesos(d.ahorro_mensual),
                  tono: aNumero(d.ahorro_mensual) > 0 ? "bueno" : "malo",
                },
                {
                  titulo: "Capital adicional",
                  valor: pesos(d.capital_extra),
                  nota: "inventario de seguridad",
                },
                {
                  titulo: "Recuperación",
                  valor:
                    d.meses_para_recuperar === null
                      ? "—"
                      : `${aNumero(d.meses_para_recuperar).toLocaleString("es-CO", { maximumFractionDigits: 1 })} meses`,
                },
              ]}
              columnas={2}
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
