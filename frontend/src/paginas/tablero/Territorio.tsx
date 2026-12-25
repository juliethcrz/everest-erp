import type { TipoPeriodo } from "@/api/generado/modelos";
import { useTableroTerritorio } from "@/api/generado/tablero/tablero";
import { aNumero, pesos, pesosCortos } from "@/lib/formato";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { ESCALA_MAPA, ESCALA_MAPA_OSCURA, nivel } from "@/componentes/graficas/mapa/escala";
import { MapaPerezoso } from "@/componentes/graficas/mapa/MapaPerezoso";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";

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

/** Dónde se vende: el mapa del DANE por municipio y los cinco que más compran. */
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
  const escala = useTema() === "oscuro" ? ESCALA_MAPA_OSCURA : ESCALA_MAPA;
  const municipios = [...(data?.por_municipio ?? [])]
    .sort((a, b) => aNumero(b.ventas) - aNumero(a.ventas))
    .slice(0, 5);
  const maximo = Math.max(0, ...municipios.map((m) => aNumero(m.ventas)));
  return (
    <Tarjeta
      titulo="Ventas por territorio"
      subtitulo="Distribución geográfica de las ventas"
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : (
        <div className={cn("mt-4 flex flex-1 flex-col gap-3.5", !apilado && "md:flex-row")}>
          <MapaPerezoso
            compacto
            className="min-w-0 flex-[1.2]"
            etiqueta={`Mapa de Colombia con ${String(data.municipios_con_ventas)} municipios con ventas`}
            ventas={data.por_municipio.map((m) => ({
              codigo: m.codigo,
              valor: aNumero(m.ventas),
              detalle: [
                pesos(m.ventas),
                `${String(m.clientes)} ${m.clientes === 1 ? "cliente" : "clientes"}`,
              ],
            }))}
          />
          <div className="flex min-w-0 flex-1 flex-col justify-between gap-2.5">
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
                  const tono = nivel(aNumero(m.ventas), maximo);
                  return (
                    <li key={m.codigo} className="flex items-center gap-2.5 border-t py-2">
                      <span
                        className="size-2.5 shrink-0 rounded-[3px]"
                        style={{ background: escala[tono] }}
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
              <p className="text-[13px] text-muted-foreground">
                Sin ventas con municipio registrado.
              </p>
            )}
            {data.clientes_sin_municipio > 0 && (
              <p className="text-[11px] text-muted-foreground">
                {data.clientes_sin_municipio} clientes sin municipio no se incluyen en el mapa.
              </p>
            )}
          </div>
        </div>
      )}
    </Tarjeta>
  );
}
