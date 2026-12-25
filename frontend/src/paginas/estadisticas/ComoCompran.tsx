import { useEstadisticasComoCompran } from "@/api/generado/estadisticas/estadisticas";
import type { Vista } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, porcentaje } from "@/lib/formato";

/** Bloque 7: qué se lleva junto y qué producto hace que la gente vuelva. */
export function ComoCompran({ vista, mes }: { vista: Vista; mes: string }) {
  const consulta = useEstadisticasComoCompran(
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
  return (
    <div className="grid grid-cols-1 gap-3 md:gap-3.5 xl:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] xl:gap-4">
      <Tarjeta
        titulo="Qué se lleva junto"
        subtitulo={`De ${String(d.ventas_analizadas)} ventas del período: con qué acompañan cada producto`}
      >
        {d.canastas.length === 0 ? (
          <SinDatos>Hacen falta más ventas con varios productos.</SinDatos>
        ) : (
          <ul className="mt-3 flex flex-col">
            {d.canastas.map((c) => (
              <li key={c.producto} className="border-t py-3">
                <p className="flex items-baseline justify-between gap-3">
                  <span className="text-sm font-medium">{c.producto}</span>
                  <span className="text-xs whitespace-nowrap text-muted-foreground">
                    {c.ventas} ventas · {porcentaje(c.va_solo_pct, 0)} solo
                  </span>
                </p>
                {c.acompanantes.length > 0 && (
                  <p className="mt-2 flex flex-wrap gap-1.5">
                    {c.acompanantes.map((a) => (
                      <span
                        key={a.producto}
                        title={`${String(a.veces)} veces`}
                        className="rounded-full bg-[#e8effd] px-2.5 py-1 text-xs text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]"
                      >
                        + {a.producto}{" "}
                        <span className="font-medium">{porcentaje(a.porcentaje, 0)}</span>
                      </span>
                    ))}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Tarjeta>
      <Tarjeta
        titulo="La primera compra que trae de vuelta"
        subtitulo="Con qué producto llegaron los clientes y cuántos volvieron a comprar"
      >
        {d.entrada.length === 0 ? (
          <SinDatos>Todavía no hay clientes nuevos en el período.</SinDatos>
        ) : (
          <ul className="mt-3 flex flex-col">
            {d.entrada.map((e) => (
              <li key={e.producto} className="border-t py-2.5">
                <p className="flex items-baseline justify-between gap-3 text-[13px]">
                  <span className="min-w-0 truncate">{e.producto}</span>
                  <span className="text-xs whitespace-nowrap text-muted-foreground">
                    {e.volvieron} de {e.clientas}
                  </span>
                </p>
                <span className="mt-1.5 flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
                  >
                    <span
                      className="block h-full rounded-full bg-[#8b7cf6]"
                      style={{ width: `${String(aNumero(e.volvieron_pct))}%` }}
                    />
                  </span>
                  <span className="w-10 text-right text-xs">{porcentaje(e.volvieron_pct, 0)}</span>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Tarjeta>
    </div>
  );
}
