import { useInteligenciaCambiosDePrecio } from "@/api/generado/inteligencia/inteligencia";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { fecha } from "../compras/textos";
import { EFECTO } from "./textos";

const signo = (v: string | null) =>
  v === null ? "—" : `${aNumero(v) > 0 ? "+" : ""}${porcentaje(v, 0)}`;
const u = (v: string) => aNumero(v).toLocaleString("es-CO", { maximumFractionDigits: 1 });

/** Cómo respondió el volumen a cada cambio de precio de los últimos meses. */
export function CambiosPrecio() {
  const consulta = useInteligenciaCambiosDePrecio();
  const lista = consulta.data ?? [];
  return (
    <Tarjeta
      titulo="Seguimiento de cambios de precio"
      subtitulo="Volumen mensual antes y después de cada ajuste de precio"
    >
      {consulta.isPending ? (
        <Cargando />
      ) : consulta.error ? (
        <ErrorDeCarga error={consulta.error} />
      ) : lista.length === 0 ? (
        <SinDatos>Sin cambios de precio con historial suficiente para evaluar.</SinDatos>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[760px] border-separate border-spacing-0 text-[13px]">
            <thead>
              <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                <th scope="col">Producto</th>
                <th scope="col">Fecha</th>
                <th scope="col" className="text-right">
                  Precio
                </th>
                <th scope="col" className="text-right">
                  Cambio
                </th>
                <th scope="col" className="text-right">
                  Unidades/mes
                </th>
                <th scope="col" className="text-right">
                  Volumen
                </th>
                <th scope="col">Efecto</th>
              </tr>
            </thead>
            <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5">
              {lista.map((c) => (
                <tr key={`${c.variante_id}-${c.fecha}`}>
                  <td>
                    {c.nombre}
                    <span className="block text-[11px] text-muted-foreground">{c.sku}</span>
                  </td>
                  <td className="whitespace-nowrap">{fecha(c.fecha)}</td>
                  <td className="text-right whitespace-nowrap">
                    <span className="text-muted-foreground">{pesos(c.precio_anterior)} → </span>
                    {pesos(c.precio_nuevo)}
                  </td>
                  <td className="text-right">{signo(c.cambio_pct)}</td>
                  <td className="text-right whitespace-nowrap">
                    {u(c.unidades_mes_antes)} → {u(c.unidades_mes_despues)}
                  </td>
                  <td
                    className={cn(
                      "text-right",
                      c.volumen_pct !== null &&
                        aNumero(c.volumen_pct) < 0 &&
                        "text-[#c23030] dark:text-[#f19a9a]",
                    )}
                  >
                    {signo(c.volumen_pct)}
                  </td>
                  <td>
                    <span
                      className={cn(
                        "rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
                        EFECTO[c.efecto].chip,
                      )}
                    >
                      {EFECTO[c.efecto].nombre}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Tarjeta>
  );
}
