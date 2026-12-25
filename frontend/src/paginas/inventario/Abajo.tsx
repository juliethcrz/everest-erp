import type { PanoramaInventario } from "@/api/generado/modelos";
import { Dona } from "@/componentes/graficas/Dona";
import { EnlacePildora, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { ESTADO } from "./textos";

type P = { panorama: PanoramaInventario; className?: string };

export function PorCategoria({ panorama, className }: P) {
  const p = paleta(useTema());
  const colores = [p.marino, p.azul, p.turquesa, p.violeta, p.ambar, p.verde];
  const partes = panorama.por_categoria.slice(0, 6).map((c, i) => ({
    nombre: c.categoria,
    valor: aNumero(c.valor),
    pct: c.participacion_pct,
    unidades: c.unidades,
    color: colores[i % colores.length] ?? p.gris,
  }));
  const aCosto = panorama.valor_costo !== null;
  return (
    <Tarjeta
      titulo="Por categoría"
      subtitulo={aCosto ? "Valor del inventario por categoría" : "A precio de venta"}
      className={className}
    >
      {partes.length === 0 ? (
        <SinDatos>Sin existencias en la sede.</SinDatos>
      ) : (
        <div className="mt-4 flex flex-1 flex-wrap items-center justify-center gap-6">
          <Dona
            partes={partes}
            centro={pesosCortos(aCosto ? panorama.valor_costo : panorama.valor_venta)}
            debajo="en bodega"
            etiqueta={partes.map((x) => `${x.nombre} ${porcentaje(x.pct, 0)}`).join(", ")}
          />
          <ul className="min-w-[220px] flex-1 text-[13px]">
            {partes.map((x) => (
              <li key={x.nombre} className="flex items-center gap-2.5 border-t py-2.5">
                <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: x.color }} />
                <span className="min-w-0 flex-1 truncate">{x.nombre}</span>
                <span className="text-muted-foreground">{x.unidades} u.</span>
                <span className="w-14 text-right text-muted-foreground">
                  {pesosCortos(x.valor)}
                </span>
                <span className="w-10 text-right font-medium">{porcentaje(x.pct, 0)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Tarjeta>
  );
}

export function PorReponer({ panorama, className, puedeComprar }: P & { puedeComprar: boolean }) {
  return (
    <Tarjeta
      titulo="Por reponer"
      subtitulo="Agotados o bajo el mínimo, ordenados por rotación"
      accion={puedeComprar ? <EnlacePildora to="/compras">Nueva compra</EnlacePildora> : undefined}
      className={className}
    >
      {panorama.por_reponer.length === 0 ? (
        <SinDatos>Todas las referencias superan el stock mínimo.</SinDatos>
      ) : (
        <ul className="mt-3 flex flex-1 flex-col">
          {panorama.por_reponer.map((r) => (
            <li key={r.variante_id} className="flex items-center gap-3 border-t py-2.5">
              <span
                aria-hidden="true"
                className={cn(
                  "flex size-[34px] shrink-0 items-center justify-center rounded-[10px] text-sm font-medium",
                  ESTADO[r.estado].chip,
                )}
              >
                {r.cantidad}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-medium">
                  {[r.nombre, r.detalle].filter(Boolean).join(" · ")}
                </span>
                <span className="block text-xs text-muted-foreground">
                  {r.estado === "AGOTADO"
                    ? "Agotado"
                    : `Quedan ${String(r.cantidad)}, mínimo ${String(r.stock_minimo)}`}
                </span>
              </span>
              <span className="text-right">
                <span className="block text-[13px]">{r.vendidas_30_dias}</span>
                <span className="block text-[11px] text-muted-foreground">vendidas 30 d</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}
