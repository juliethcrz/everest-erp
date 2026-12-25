import type { TipoPeriodo } from "@/api/generado/modelos";
import { useTableroProductos } from "@/api/generado/tablero/tablero";
import { aNumero, pesosCortos } from "@/lib/formato";

import {
  Cargando,
  EnlacePildora,
  ErrorDeCarga,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";

export function Productos({ periodo, className }: { periodo: TipoPeriodo; className?: string }) {
  const { data, error, isPending } = useTableroProductos({ periodo, limite: 7 });
  const maximo = Math.max(1, ...(data ?? []).map((x) => aNumero(x.ventas)));
  return (
    <Tarjeta
      titulo="Productos con mayor venta"
      subtitulo="Por valor vendido"
      accion={<EnlacePildora to="/inventario">Inventario</EnlacePildora>}
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : data.length === 0 ? (
        <SinDatos>Sin ventas en el período seleccionado.</SinDatos>
      ) : (
        <ul className="mt-4 flex flex-1 flex-col justify-between gap-3.5 text-xs">
          {data.map((x) => (
            <li
              key={x.variante_id}
              className="grid grid-cols-[118px_minmax(0,1fr)_48px] items-center gap-2.5 md:grid-cols-[132px_minmax(0,1fr)_52px]"
            >
              <span className="truncate" title={x.descripcion}>
                {x.descripcion}
              </span>
              <span className="h-3.5 rounded-full bg-muted" aria-hidden="true">
                <span
                  className="block h-3.5 rounded-full bg-primary"
                  style={{ width: `${String(Math.max(3, (aNumero(x.ventas) / maximo) * 100))}%` }}
                />
              </span>
              <span className="text-right font-medium">{pesosCortos(x.ventas)}</span>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}
