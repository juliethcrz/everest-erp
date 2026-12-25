import type { IndicadoresClientes, SegmentoRFM } from "@/api/generado/modelos";
import { Dona } from "@/componentes/graficas/Dona";
import { SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import { SEGMENTOS } from "./segmentos";

type P = { datos: IndicadoresClientes; className?: string };

export function Segmentos({ datos, className }: P) {
  const p = paleta(useTema());
  const colores: Record<SegmentoRFM, string> = {
    CAMPEONES: p.marino,
    LEALES: p.verde,
    POTENCIALES: p.azul,
    EN_RIESGO: p.ambar,
    PERDIDOS: p.rojo,
    SIN_COMPRAS: p.gris,
  };
  const filas = SEGMENTOS.map((s) => ({
    ...s,
    valor: datos.por_segmento[s.clave] ?? 0,
    color: colores[s.clave],
  }));
  const total = filas.reduce((a, f) => a + f.valor, 0);
  return (
    <Tarjeta
      titulo="Segmentos"
      subtitulo="Segmentación por recencia y frecuencia de compra"
      className={className}
    >
      {total === 0 ? (
        <SinDatos>Sin clientes registrados.</SinDatos>
      ) : (
        <div className="mt-4 flex flex-1 flex-wrap items-center justify-center gap-6">
          <Dona
            partes={filas.map((f) => ({ nombre: f.nombre, valor: f.valor, color: f.color }))}
            centro={String(total)}
            debajo="clientes"
            etiqueta={filas.map((f) => `${f.nombre} ${String(f.valor)}`).join(", ")}
          />
          <ul className="min-w-[230px] flex-1 text-[13px]">
            {filas.map((f) => (
              <li key={f.clave} className="flex items-center gap-2.5 border-t py-2.5">
                <span
                  aria-hidden="true"
                  className="size-2.5 shrink-0 rounded-[3px]"
                  style={{ background: f.color }}
                />
                <span className="min-w-0 flex-1">
                  <span className="block">{f.nombre}</span>
                  <span className="block text-[11px] text-muted-foreground">{f.detalle}</span>
                </span>
                <span className="font-medium">{f.valor}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Tarjeta>
  );
}

export function MejoresClientes({ datos, className }: P) {
  const max = Number(datos.top_10[0]?.total_comprado ?? 0);
  return (
    <Tarjeta
      titulo="Top 10 clientes por valor de compra"
      subtitulo="Valor acumulado de compras desde el registro"
      className={className}
    >
      {datos.top_10.length === 0 ? (
        <SinDatos>Sin compras registradas.</SinDatos>
      ) : (
        <ol className="mt-3 flex flex-1 flex-col">
          {datos.top_10.map((c, i) => (
            <li key={c.id} className="flex items-center gap-3 border-t py-2">
              <span className="w-5 text-right text-xs text-muted-foreground">{i + 1}</span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-medium">{c.nombre}</span>
                <span
                  aria-hidden="true"
                  className="mt-1 block h-1.5 overflow-hidden rounded-full bg-muted"
                >
                  <span
                    className="block h-full rounded-full bg-[#2563d9]"
                    style={{
                      width: `${String(max ? (Number(c.total_comprado) / max) * 100 : 0)}%`,
                    }}
                  />
                </span>
              </span>
              <span className="w-24 text-right text-[13px] whitespace-nowrap">
                {pesos(c.total_comprado)}
              </span>
            </li>
          ))}
        </ol>
      )}
    </Tarjeta>
  );
}
