import type { UseQueryResult } from "@tanstack/react-query";
import { Eye, FileSpreadsheet, FileText } from "lucide-react";

import type { InformeDisponible } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { cn } from "@/lib/utils";

import { useDescargar } from "./descargas";
import { GRUPO, ORDEN_DE_GRUPOS, periodoLargo } from "./textos";

const BOTON =
  "inline-flex h-8 items-center gap-1.5 rounded-full border bg-card px-3 text-xs hover:bg-muted";

/** Los once informes, agrupados por tipo, con vista previa y descarga en PDF o Excel. */
export function Catalogo({
  consulta,
  mes,
  alVer,
}: {
  consulta: UseQueryResult<InformeDisponible[], unknown>;
  mes: string;
  alVer: (informe: InformeDisponible) => void;
}) {
  const descargar = useDescargar(mes);
  const lista = consulta.data;
  return (
    <Tarjeta
      titulo="Informes del período"
      subtitulo={`Corte de ${periodoLargo(mes)}. Cada descarga queda registrada con usuario, fecha y formato.`}
    >
      {consulta.isPending ? (
        <Cargando />
      ) : !lista ? (
        <ErrorDeCarga error={consulta.error} />
      ) : (
        <div className="mt-4 flex flex-col gap-5">
          {ORDEN_DE_GRUPOS.map((grupo) => {
            const g = GRUPO[grupo];
            const informes = lista.filter((i) => i.grupo === grupo);
            if (informes.length === 0) return null;
            return (
              <section key={grupo}>
                <div className="flex items-center gap-2.5">
                  <span
                    aria-hidden="true"
                    className={cn("flex size-8 items-center justify-center rounded-[10px]", g.tono)}
                  >
                    <g.Icono className="size-4" />
                  </span>
                  <div>
                    <h3 className="text-[13px] font-medium">{g.nombre}</h3>
                    <p className="text-[11px] text-muted-foreground">{g.descripcion}</p>
                  </div>
                </div>
                <ul className="mt-2">
                  {informes.map((i) => (
                    <li
                      key={i.codigo}
                      className="flex flex-col gap-2 border-t py-3 md:flex-row md:items-center md:justify-between"
                    >
                      <div className="min-w-0">
                        <p className="flex flex-wrap items-center gap-2 text-sm">
                          {i.nombre}
                          {i.en_el_paquete && (
                            <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                              En el paquete contable
                            </span>
                          )}
                        </p>
                        <p className="mt-0.5 text-xs text-muted-foreground">{i.descripcion}</p>
                      </div>
                      <div className="flex shrink-0 gap-1.5">
                        <button
                          type="button"
                          onClick={() => {
                            alVer(i);
                          }}
                          className={BOTON}
                        >
                          <Eye className="size-3.5" aria-hidden="true" />
                          Vista previa
                        </button>
                        <button
                          type="button"
                          aria-label={`Descargar ${i.nombre} en PDF`}
                          onClick={() => {
                            descargar(i, "PDF");
                          }}
                          className={BOTON}
                        >
                          <FileText className="size-3.5" aria-hidden="true" />
                          PDF
                        </button>
                        <button
                          type="button"
                          aria-label={`Descargar ${i.nombre} en Excel`}
                          onClick={() => {
                            descargar(i, "EXCEL");
                          }}
                          className={BOTON}
                        >
                          <FileSpreadsheet className="size-3.5" aria-hidden="true" />
                          Excel
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      )}
    </Tarjeta>
  );
}
