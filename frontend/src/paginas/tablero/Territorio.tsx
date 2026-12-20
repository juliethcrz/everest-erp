import { Map as Mapa } from "lucide-react";

import type { TipoPeriodo } from "@/api/generado/modelos";
import { useTableroTerritorio } from "@/api/generado/tablero/tablero";
import { aNumero, pesosCortos } from "@/lib/formato";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";

const ESCALA = ["#e8effd", "#b9d0fa", "#7fa9f4", "#2e7cf6", "#13254a"];
// En modo oscuro el tono más alto se aclara para no perderse en el fondo
const ESCALA_OSCURA = ["#26365a", "#3a5488", "#5b7fc4", "#2e7cf6", "#9bb8f0"];

function Avance({ valor, total, texto }: { valor: number; total: number; texto: string }) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">
        <span className="text-xl font-light text-foreground">{valor}</span>&nbsp; {texto}
      </p>
      <div className="mt-1.5 h-[5px] rounded-full bg-border">
        <div
          className="h-[5px] min-w-[5px] rounded-full bg-[#13254a] dark:bg-[#9bb8f0]"
          style={{ width: `${String(total ? (valor / total) * 100 : 0)}%` }}
        />
      </div>
    </div>
  );
}

/** Dónde se vende. El mapa del DANE se dibuja cuando se cargue su geometría. */
export function Territorio({
  periodo,
  apilado,
  className,
}: {
  periodo: TipoPeriodo;
  apilado?: boolean;
  className?: string;
}) {
  const { data, error, isPending } = useTableroTerritorio({ periodo });
  const escala = useTema() === "oscuro" ? ESCALA_OSCURA : ESCALA;
  const municipios = [...(data?.por_municipio ?? [])]
    .sort((a, b) => aNumero(b.ventas) - aNumero(a.ventas))
    .slice(0, 5);
  const maximo = Math.max(1, ...municipios.map((m) => aNumero(m.ventas)));
  return (
    <Tarjeta
      titulo="Ventas por territorio"
      subtitulo="Dónde está comprando Colombia"
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : (
        <div className={cn("mt-4 flex flex-1 flex-col gap-3.5", !apilado && "md:flex-row")}>
          <div className="flex min-h-52 flex-1 flex-col items-center justify-center gap-2 rounded-2xl border-[1.5px] border-dashed bg-muted/50 p-4 text-center">
            <Mapa className="size-8 text-muted-foreground" aria-hidden="true" />
            <p className="text-[13px] font-medium">Mapa oficial del DANE</p>
            <p className="text-[11px] text-muted-foreground">
              Pendiente de cargar la geometría de los 32 departamentos
            </p>
          </div>
          <div className="flex min-w-0 flex-[1.3] flex-col justify-between gap-2.5">
            <div className="space-y-2.5 rounded-[14px] bg-muted p-4">
              <p className="text-[10px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
                Cobertura territorial
              </p>
              <Avance
                valor={data.departamentos_con_ventas}
                total={data.total_departamentos}
                texto={`de ${String(data.total_departamentos)} departamentos`}
              />
              <Avance
                valor={data.municipios_con_ventas}
                total={data.total_municipios}
                texto={`de ${data.total_municipios.toLocaleString("es-CO")} municipios`}
              />
            </div>
            {municipios.length ? (
              <ul className="text-[13px]">
                {municipios.map((m) => {
                  const nivel = Math.min(4, Math.floor((aNumero(m.ventas) / maximo) * 4.999));
                  return (
                    <li key={m.codigo} className="flex items-center gap-2.5 border-t py-2">
                      <span
                        className="size-2.5 shrink-0 rounded-[3px]"
                        style={{ background: escala[nivel] }}
                      />
                      <span className="truncate">
                        {m.nombre}, {m.departamento}
                      </span>
                      <span className="ml-auto font-medium">{pesosCortos(m.ventas)}</span>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="text-[13px] text-muted-foreground">Aún no hay ventas con municipio.</p>
            )}
            {data.clientes_sin_municipio > 0 && (
              <p className="text-[11px] text-muted-foreground">
                {data.clientes_sin_municipio} clientes sin municipio no aparecen aquí.
              </p>
            )}
            <div
              className="flex items-center gap-2 text-[10px] text-muted-foreground"
              aria-hidden="true"
            >
              Menor
              <span className="flex flex-1 gap-0.5 overflow-hidden rounded-full">
                {escala.map((c) => (
                  <span key={c} className="h-2 flex-1" style={{ background: c }} />
                ))}
              </span>
              Mayor
            </div>
          </div>
        </div>
      )}
    </Tarjeta>
  );
}
