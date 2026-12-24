import { SlidersHorizontal } from "lucide-react";

import { useInventarioFichaDeInventario } from "@/api/generado/inventario/inventario";
import type { ProductoEnBodega } from "@/api/generado/modelos";
import { pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { haceCuanto, nombreDelMovimiento, nombreDelOrigen } from "./textos";

const fecha = (iso: string) =>
  new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" });

interface Props {
  producto: ProductoEnBodega;
  sedeId: string;
  alAjustar?: (p: ProductoEnBodega) => void;
}

/** Lo que se ve al desplegar un producto: sus lotes en orden PEPS y sus últimos movimientos. */
export function DetalleProducto({ producto, sedeId, alAjustar }: Props) {
  const { data, isPending } = useInventarioFichaDeInventario(producto.variante_id, {
    sede_id: sedeId,
  });
  if (isPending || !data)
    return <div className="h-32 animate-pulse rounded-[14px] bg-muted" aria-busy="true" />;
  const veCostos = data.producto.costo_promedio !== null;
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <section className="rounded-[14px] border bg-card p-4">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="text-sm font-medium">Lotes, del más antiguo al más nuevo</h3>
          <span className="text-xs text-muted-foreground">Salen primero los de arriba</span>
        </div>
        {data.lotes.length === 0 ? (
          <p className="mt-3 text-[13px] text-muted-foreground">No quedan unidades en esta sede.</p>
        ) : (
          <ul className="mt-2">
            {data.lotes.map((l, i) => (
              <li
                key={`${l.fecha_entrada}-${String(i)}`}
                className="flex items-center gap-3 border-t py-2.5 text-[13px] first:border-t-0"
              >
                <span
                  aria-hidden="true"
                  className={cn(
                    "size-2 shrink-0 rounded-full",
                    i === 0 ? "bg-[#2563d9]" : "bg-border",
                  )}
                />
                <span className="min-w-0 flex-1">
                  <span className="block">
                    {nombreDelOrigen(l.origen)} · {fecha(l.fecha_entrada)}
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    Quedan {l.cantidad_disponible} de {l.cantidad_inicial}
                  </span>
                </span>
                {veCostos && l.costo_unitario !== null && (
                  <span className="text-right whitespace-nowrap">
                    {pesos(l.costo_unitario)} c/u
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="rounded-[14px] border bg-card p-4">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="text-sm font-medium">Últimos movimientos</h3>
          <span className="text-xs text-muted-foreground">
            {data.vendidas_90_dias} vendidas en 90 días ·{" "}
            {haceCuanto(producto.ultima_venta).toLowerCase()}
          </span>
        </div>
        {data.kardex.length === 0 ? (
          <p className="mt-3 text-[13px] text-muted-foreground">Todavía no tiene movimientos.</p>
        ) : (
          <table className="mt-2 w-full text-[13px]">
            <thead className="sr-only">
              <tr>
                <th scope="col">Fecha</th>
                <th scope="col">Movimiento</th>
                <th scope="col">Cantidad</th>
                <th scope="col">Saldo</th>
              </tr>
            </thead>
            <tbody>
              {[...data.kardex]
                .reverse()
                .slice(0, 8)
                .map((m, i) => {
                  const entra = m.entrada > 0;
                  return (
                    <tr key={`${m.fecha}-${String(i)}`} className="border-t first:border-t-0">
                      <td className="py-2 pr-2 whitespace-nowrap text-muted-foreground">
                        {fecha(m.fecha)}
                      </td>
                      <td className="py-2 pr-2">{nombreDelMovimiento(m.tipo)}</td>
                      <td
                        className={cn(
                          "py-2 pr-2 text-right whitespace-nowrap",
                          entra
                            ? "text-[#1f7a45] dark:text-exito"
                            : "text-[#c23030] dark:text-destructive",
                        )}
                      >
                        {entra ? `+${String(m.entrada)}` : `−${String(m.salida)}`}
                      </td>
                      <td className="py-2 text-right whitespace-nowrap text-muted-foreground">
                        saldo {m.saldo}
                      </td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
        )}
      </section>
      {alAjustar && (
        <div className="lg:col-span-2">
          <button
            type="button"
            onClick={() => {
              alAjustar(producto);
            }}
            className="inline-flex h-9 items-center gap-2 rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
          >
            <SlidersHorizontal className="size-4" aria-hidden="true" />
            Ajustar este producto
          </button>
        </div>
      )}
    </div>
  );
}
