import { MapPin } from "lucide-react";

import { useEstadisticasTerritorioDelPeriodo } from "@/api/generado/estadisticas/estadisticas";
import type { Vista } from "@/api/generado/modelos";
import { MapaPerezoso } from "@/componentes/graficas/mapa/MapaPerezoso";
import {
  Cargando,
  ErrorDeCarga,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";

const MUNICIPIOS = 10;

/** Bloque 12: dónde se vende y qué pueblos cercanos todavía no compran. */
export function Territorio({ vista, mes }: { vista: Vista; mes: string }) {
  const consulta = useEstadisticasTerritorioDelPeriodo(
    { vista, mes },
    { query: { placeholderData: (p) => p } },
  );
  const d = consulta.data;
  if (consulta.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!d)
    return (
      <Tarjeta>
        <ErrorDeCarga error={consulta.error} />
      </Tarjeta>
    );
  const municipios = d.municipios.slice(0, MUNICIPIOS);
  const mayor = Math.max(1, ...municipios.map((m) => aNumero(m.participacion_pct)));
  return (
    <>
      <Tarjeta
        titulo="Distribución geográfica"
        subtitulo="Ventas del período por departamento y municipio"
      >
        <div className="mt-4">
          <Mosaicos
            items={[
              { titulo: "Ventas", valor: pesos(d.ventas), valorCorto: pesosCortos(d.ventas) },
              {
                titulo: "Departamentos",
                valor: `${String(d.departamentos_con_ventas)} de ${String(d.total_departamentos)}`,
              },
              {
                titulo: "Municipios",
                valor: `${String(d.municipios_con_ventas)} de ${d.total_municipios.toLocaleString("es-CO")}`,
              },
            ]}
          />
        </div>
        {d.clientes_sin_municipio > 0 && (
          <p className="mt-3 rounded-xl bg-[#fdf3e1] px-3.5 py-2.5 text-xs text-[#7a4a0a] dark:bg-[#a25e0b]/15 dark:text-[#f4c983]">
            {d.clientes_sin_municipio}{" "}
            {d.clientes_sin_municipio === 1 ? "cliente sin municipio" : "clientes sin municipio"}:
            se excluyen del análisis territorial hasta completar el dato en su ficha.
          </p>
        )}
        <MapaPerezoso
          className="mt-4"
          etiqueta={`Mapa de Colombia con ${String(d.municipios_con_ventas)} municipios con ventas`}
          ventas={d.municipios.map((m) => ({
            codigo: m.codigo,
            valor: aNumero(m.ventas),
            detalle: [
              `${pesos(m.ventas)} · ${porcentaje(m.participacion_pct, 0)} de las ventas`,
              `${String(m.clientes)} ${m.clientes === 1 ? "cliente" : "clientes"} · ticket ${pesos(m.ticket_promedio)}`,
            ],
          }))}
          cercanos={d.vecinos_sin_tocar.map((v) => ({
            codigo: v.codigo,
            detalle: `Sin ventas · a ${String(Math.round(aNumero(v.distancia_km)))} km de ${v.cerca_de}`,
          }))}
        />
        {d.municipios.length === 0 ? (
          <SinDatos>Sin ventas con municipio en el período.</SinDatos>
        ) : (
          <div className="mt-4 grid gap-6 md:grid-cols-2">
            <div>
              <p className="text-xs font-medium">Municipios con mayor venta</p>
              <ul className="mt-2 flex flex-col">
                {municipios.map((m) => (
                  <li key={m.codigo} className="border-t py-2.5">
                    <p className="flex items-baseline gap-3 text-[13px]">
                      <span className="min-w-0 flex-1 truncate">
                        {m.nombre}{" "}
                        <span className="text-xs text-muted-foreground">{m.departamento}</span>
                      </span>
                      <span className="w-24 text-right whitespace-nowrap">{pesos(m.ventas)}</span>
                    </p>
                    <span className="mt-1.5 flex items-center gap-3">
                      <span
                        aria-hidden="true"
                        className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
                      >
                        <span
                          className="block h-full rounded-full bg-[#2ba8a0]"
                          style={{
                            width: `${String((aNumero(m.participacion_pct) / mayor) * 100)}%`,
                          }}
                        />
                      </span>
                      <span className="w-40 text-right text-[11px] whitespace-nowrap text-muted-foreground">
                        {porcentaje(m.participacion_pct, 0)} · {m.clientes}{" "}
                        {m.clientes === 1 ? "cliente" : "clientes"} · ticket{" "}
                        {pesosCortos(m.ticket_promedio)}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <p className="text-xs font-medium">Por departamento</p>
              <ul className="mt-2 flex flex-col">
                {d.departamentos.map((x) => (
                  <li
                    key={x.codigo}
                    className="flex items-baseline gap-3 border-t py-2.5 text-[13px]"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block">{x.nombre}</span>
                      <span className="block text-[11px] text-muted-foreground">
                        {x.municipios_con_ventas} de {x.total_municipios.toLocaleString("es-CO")}{" "}
                        municipios · {x.clientes} {x.clientes === 1 ? "cliente" : "clientes"}
                      </span>
                    </span>
                    <span className="text-right">
                      <span className="block whitespace-nowrap">{pesos(x.ventas)}</span>
                      <span className="block text-[11px] text-muted-foreground">
                        {porcentaje(x.participacion_pct, 0)}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </Tarjeta>
      {d.vecinos_sin_tocar.length > 0 && (
        <Tarjeta
          titulo="Municipios cercanos sin ventas"
          subtitulo="Mercados potenciales próximos a la zona de ventas actual"
        >
          <ul className="mt-3 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
            {d.vecinos_sin_tocar.map((v) => (
              <li key={v.codigo} className="flex items-center gap-3 rounded-[16px] border p-3.5">
                <span
                  aria-hidden="true"
                  className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#e3f4f3] text-[#1f8a84] dark:bg-[#1f8a84]/25 dark:text-[#7fd6cf]"
                >
                  <MapPin className="size-4" />
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{v.nombre}</span>
                  <span className="block truncate text-xs text-muted-foreground">
                    a {Math.round(aNumero(v.distancia_km))} km de {v.cerca_de}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </Tarjeta>
      )}
    </>
  );
}
