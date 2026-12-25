import type { TipoPeriodo } from "@/api/generado/modelos";
import { useTableroCategorias } from "@/api/generado/tablero/tablero";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";
import { coloresDeSerie, paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import { Dona } from "@/componentes/graficas/Dona";
import { Cargando, Cuerpo, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";

const MAXIMO = 6;

export function MixCategorias({
  periodo,
  className,
}: {
  periodo: TipoPeriodo;
  className?: string;
}) {
  const { data, error, isPending } = useTableroCategorias({ periodo });
  const p = paleta(useTema());
  const colores = coloresDeSerie(p);

  // Más de seis categorías no se leen en un anillo: el resto se junta en «Otras»
  const ordenadas = [...(data ?? [])].sort((a, b) => aNumero(b.ventas) - aNumero(a.ventas));
  const visibles = ordenadas.slice(0, ordenadas.length > MAXIMO ? MAXIMO - 1 : MAXIMO);
  const resto = ordenadas.slice(visibles.length);
  const partes = visibles.map((c, i) => ({
    nombre: c.categoria,
    valor: aNumero(c.ventas),
    pct: aNumero(c.participacion_pct),
    color: colores[i % colores.length] ?? p.gris,
  }));
  if (resto.length) {
    partes.push({
      nombre: "Otras",
      valor: resto.reduce((s, c) => s + aNumero(c.ventas), 0),
      pct: resto.reduce((s, c) => s + aNumero(c.participacion_pct), 0),
      color: p.gris,
    });
  }
  const total = partes.reduce((s, x) => s + x.valor, 0);

  return (
    <Tarjeta
      titulo="Ventas por categoría"
      subtitulo="Participación en las ventas"
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : total === 0 ? (
        <SinDatos>Sin ventas en el período seleccionado.</SinDatos>
      ) : (
        <Cuerpo>
          <Dona
            partes={partes}
            centro={pesosCortos(total)}
            debajo="ventas totales"
            etiqueta={partes.map((x) => `${x.nombre} ${porcentaje(x.pct, 0)}`).join(", ")}
          />
          <ul className="text-[13px]">
            {partes.map((x) => (
              <li key={x.nombre} className="flex items-center gap-2.5 border-t py-2">
                <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: x.color }} />
                <span className="truncate">{x.nombre}</span>
                <span className="ml-auto font-medium">{porcentaje(x.pct, 0)}</span>
              </li>
            ))}
          </ul>
        </Cuerpo>
      )}
    </Tarjeta>
  );
}
