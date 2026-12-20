import type { SegmentoRFM } from "@/api/generado/modelos";
import { useTableroSegmentacion } from "@/api/generado/tablero/tablero";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";

import { Dona } from "@/componentes/graficas/Dona";
import {
  Cargando,
  EnlacePildora,
  ErrorDeCarga,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { SEGMENTOS } from "./calculos";

export function Segmentacion({ className }: { className?: string }) {
  const { data, error, isPending } = useTableroSegmentacion();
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
    valor: data?.por_segmento[s.clave] ?? 0,
    color: colores[s.clave],
  }));

  return (
    <Tarjeta
      titulo="Segmentación de clientes"
      subtitulo="Por recencia y frecuencia"
      accion={<EnlacePildora to="/clientes">Ver todos</EnlacePildora>}
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : !data || data.total_clientes === 0 ? (
        <SinDatos>Aún no hay clientes registrados.</SinDatos>
      ) : (
        <div className="mt-4 flex flex-1 flex-wrap items-center gap-x-5 gap-y-4">
          <Dona
            tamano={124}
            partes={filas
              .filter((f) => f.valor > 0)
              .map((f) => ({ nombre: f.nombre, valor: f.valor, color: f.color }))}
            centro={String(data.total_clientes)}
            debajo="clientes"
            etiqueta={`${String(data.total_clientes)} clientes: ${filas.map((f) => `${String(f.valor)} ${f.nombre.toLowerCase()}`).join(", ")}`}
          />
          <ul className="min-w-[180px] flex-1">
            {filas.map((f) => (
              <li key={f.clave} className="flex items-center gap-2.5 border-t py-1.5">
                <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: f.color }} />
                <span className="min-w-0">
                  <span className="block text-[13px]">{f.nombre}</span>
                  <span className="block truncate text-[11px] text-muted-foreground">
                    {f.detalle}
                  </span>
                </span>
                <span className="ml-auto text-base font-light">{f.valor}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Tarjeta>
  );
}
