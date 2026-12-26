import type { UseQueryResult } from "@tanstack/react-query";

import type { MesEvaluado, Precision as Datos } from "@/api/generado/modelos";
import {
  Cargando,
  ErrorDeCarga,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { mesYAnio } from "./textos";

function Tabla({ filas, vacio }: { filas: MesEvaluado[]; vacio: string }) {
  if (filas.length === 0) return <SinDatos>{vacio}</SinDatos>;
  return (
    <>
      <div className="mt-4 hidden overflow-x-auto md:block">
        <table className="w-full border-separate border-spacing-0 text-[13px]">
          <thead>
            <tr className="text-right text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:first-child]:text-left [&>th:last-child]:rounded-r-xl">
              <th scope="col">Mes</th>
              <th scope="col">Rango proyectado</th>
              <th scope="col">Proyectado</th>
              <th scope="col">Real</th>
              <th scope="col">Error</th>
              <th scope="col">Resultado</th>
            </tr>
          </thead>
          <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5 [&_td]:text-right [&_td]:whitespace-nowrap [&_td:first-child]:text-left">
            {filas.map((f) => (
              <tr key={f.mes}>
                <td>
                  {mesYAnio(f.mes)}
                  {f.con_ajustes && (
                    <span className="ml-1.5 text-[11px] text-muted-foreground">con ajustes</span>
                  )}
                </td>
                <td className="text-muted-foreground">
                  {pesos(f.conservador)} – {pesos(f.optimista)}
                </td>
                <td>{pesos(f.proyectado)}</td>
                <td className="font-medium">{f.real === null ? "En curso" : pesos(f.real)}</td>
                <td>{f.error_pct === null ? "—" : porcentaje(f.error_pct)}</td>
                <td>
                  <Resultado f={f} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mt-3 md:hidden">
        {filas.map((f) => (
          <li
            key={f.mes}
            className="flex items-center justify-between gap-3 border-t py-3 text-[13px]"
          >
            <span>
              <span className="font-medium">{mesYAnio(f.mes)}</span>
              <span className="block text-[11px] text-muted-foreground">
                Proyectado {pesos(f.proyectado)} · real{" "}
                {f.real === null ? "en curso" : pesos(f.real)}
              </span>
            </span>
            <Resultado f={f} />
          </li>
        ))}
      </ul>
    </>
  );
}

function Resultado({ f }: { f: MesEvaluado }) {
  if (f.dentro_del_rango === null)
    return <span className="text-[11px] text-muted-foreground">Pendiente</span>;
  return (
    <span
      className={cn(
        "rounded-full px-2 py-0.5 text-[11px] font-medium",
        f.dentro_del_rango
          ? "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]"
          : "bg-[#fdf3e1] text-[#a25e0b] dark:bg-[#a25e0b]/25 dark:text-[#f4c983]",
      )}
    >
      {f.dentro_del_rango ? "Dentro del rango" : "Fuera del rango"}
    </span>
  );
}

/** Qué tan cerca estuvo el modelo de lo que pasó: prueba histórica y proyecciones registradas. */
export function Precision({ consulta }: { consulta: UseQueryResult<Datos, unknown> }) {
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
    <>
      <Tarjeta
        titulo="Prueba histórica"
        subtitulo="Cada mes se proyecta solo con los meses anteriores a él y se compara con lo vendido. Mide el método, sin ajustes de la administración."
      >
        <div className="mt-3" />
        <Mosaicos
          items={[
            {
              titulo: "Precisión (100 − error medio)",
              valor:
                d.precision_historica_pct === null ? "—" : porcentaje(d.precision_historica_pct),
            },
            {
              titulo: "Meses dentro del rango",
              valor:
                d.cobertura_historica_pct === null ? "—" : porcentaje(d.cobertura_historica_pct, 0),
            },
            { titulo: "Meses evaluados", valor: String(d.prueba_historica.length) },
          ]}
        />
        <Tabla
          filas={d.prueba_historica}
          vacio="Se requieren al menos 4 meses representativos para la prueba histórica."
        />
      </Tarjeta>
      <Tarjeta
        titulo="Proyecciones registradas"
        subtitulo="La proyección de cada mes queda fijada la primera vez que se consulta en ese mes, con los ajustes vigentes, y se evalúa al cierre."
      >
        <div className="mt-3" />
        <Mosaicos
          items={[
            {
              titulo: "Precisión registrada",
              valor:
                d.precision_registrada_pct === null ? "—" : porcentaje(d.precision_registrada_pct),
            },
            { titulo: "Meses registrados", valor: String(d.registradas.length) },
          ]}
        />
        <Tabla filas={d.registradas} vacio="Todavía no hay proyecciones registradas." />
      </Tarjeta>
    </>
  );
}
