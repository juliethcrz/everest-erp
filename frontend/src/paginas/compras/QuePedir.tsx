import { ShoppingCart } from "lucide-react";

import { useComprasSugerenciasDeCompra } from "@/api/generado/compras/compras";
import type { Sugerencia } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import type { LineaCompra } from "./FormularioCompra";
import { SUGERENCIA } from "./textos";

interface Props {
  sedeId: string;
  alPedir?: (proveedorId: string, lineas: LineaCompra[]) => void;
}

/** Qué conviene pedir, agrupado por proveedor: cada grupo se vuelve una orden con un clic. */
export function QuePedir({ sedeId, alPedir }: Props) {
  const { data, isPending, error } = useComprasSugerenciasDeCompra({ sede_id: sedeId });
  if (isPending) return <Cargando />;
  if (error) return <ErrorDeCarga error={error} />;
  const pedir = data.filter((s) => s.cantidad_sugerida > 0);
  if (!pedir.length)
    return <SinDatos>Sin reposiciones urgentes: el inventario cubre la demanda.</SinDatos>;

  const grupos = new Map<string, { nombre: string; items: Sugerencia[] }>();
  for (const s of pedir) {
    const clave = s.proveedor_id ?? "";
    const g = grupos.get(clave) ?? { nombre: s.proveedor ?? "Sin proveedor anterior", items: [] };
    g.items.push(s);
    grupos.set(clave, g);
  }

  return (
    <div className="mt-4 grid gap-4">
      {[...grupos.entries()].map(([proveedorId, g]) => {
        const valor = g.items.reduce(
          (t, s) => t + aNumero(s.costo_estimado) * s.cantidad_sugerida,
          0,
        );
        return (
          <section key={proveedorId || "ninguno"} className="rounded-2xl border">
            <header className="flex flex-wrap items-center justify-between gap-3 border-b bg-muted/60 px-4 py-3">
              <div>
                <h3 className="text-sm font-medium">{g.nombre}</h3>
                <p className="text-xs text-muted-foreground">
                  {g.items.length === 1 ? "1 producto" : `${String(g.items.length)} productos`} ·
                  aprox. {pesos(valor)}
                </p>
              </div>
              {alPedir && proveedorId && (
                <button
                  type="button"
                  onClick={() => {
                    alPedir(
                      proveedorId,
                      g.items.map((s) => ({
                        varianteId: s.variante_id,
                        nombre: s.descripcion,
                        sku: s.sku,
                        cantidad: s.cantidad_sugerida,
                        costo: Math.round(aNumero(s.costo_estimado)),
                      })),
                    );
                  }}
                  className="inline-flex h-9 items-center gap-2 rounded-full bg-[#0e0f11] px-4 text-[13px] text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
                >
                  <ShoppingCart className="size-4" aria-hidden="true" />
                  Crear orden
                </button>
              )}
            </header>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-[13px]">
                <thead>
                  <tr className="text-left text-xs text-muted-foreground [&>th]:px-4 [&>th]:py-2 [&>th]:font-medium [&>th]:whitespace-nowrap">
                    <th scope="col">Producto</th>
                    <th scope="col">Estado</th>
                    <th scope="col" className="text-right">
                      Hay
                    </th>
                    <th scope="col" className="text-right">
                      Viene
                    </th>
                    <th scope="col" className="text-right">
                      Vende/semana
                    </th>
                    <th scope="col" className="text-right">
                      Alcanza
                    </th>
                    <th scope="col" className="text-right">
                      Pedir
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {g.items.map((s) => (
                    <tr key={s.variante_id} className="border-t [&>td]:px-4 [&>td]:py-2.5">
                      <td>
                        <span className="block font-medium">{s.descripcion}</span>
                        <span className="block text-xs text-muted-foreground">{s.razon}</span>
                      </td>
                      <td>
                        <span
                          className={cn(
                            "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
                            SUGERENCIA[s.estado].chip,
                          )}
                        >
                          {SUGERENCIA[s.estado].nombre}
                        </span>
                      </td>
                      <td className="text-right">
                        {s.stock}{" "}
                        <span className="text-xs text-muted-foreground">/ {s.stock_minimo}</span>
                      </td>
                      <td className="text-right text-muted-foreground">{s.en_camino || "—"}</td>
                      <td className="text-right">
                        {aNumero(s.venta_semanal).toLocaleString("es-CO", {
                          maximumFractionDigits: 1,
                        })}
                      </td>
                      <td
                        className={cn(
                          "text-right whitespace-nowrap",
                          s.dias_que_alcanza !== null &&
                            s.dias_que_alcanza <= 7 &&
                            "text-[#c23030] dark:text-destructive",
                        )}
                      >
                        {s.dias_que_alcanza === null ? "—" : `${String(s.dias_que_alcanza)} días`}
                      </td>
                      <td className="text-right font-medium">{s.cantidad_sugerida}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </div>
  );
}
