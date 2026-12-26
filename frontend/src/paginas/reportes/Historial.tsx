import { Download, Send } from "lucide-react";

import type { InformeDisponible } from "@/api/generado/modelos";
import { useReportesHistorial } from "@/api/generado/reportes/reportes";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";

import { periodoLargo } from "./textos";

const LIMITE = 20;
const FORMATOS: Record<string, string> = { PDF: "PDF", EXCEL: "Excel", ZIP: "ZIP" };

const fecha = (f: string) =>
  new Date(f).toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" });

/** Cada informe que salió del sistema: quién, cuándo, en qué formato y a quién se envió. */
export function Historial({ informes }: { informes: InformeDisponible[] }) {
  const historial = useReportesHistorial({ limite: LIMITE });
  const nombres = Object.fromEntries(informes.map((i) => [i.codigo, i.nombre]));
  const nombre = (codigo: string) =>
    codigo === "paquete" ? "Paquete contable" : (nombres[codigo] ?? codigo);
  const filas = historial.data;

  return (
    <Tarjeta
      titulo="Registro de descargas y envíos"
      subtitulo={`Últimos ${String(LIMITE)} movimientos. El registro no se puede modificar ni borrar.`}
    >
      {historial.isPending ? (
        <Cargando />
      ) : !filas ? (
        <ErrorDeCarga error={historial.error} />
      ) : filas.length === 0 ? (
        <SinDatos>Todavía no se ha generado ningún informe.</SinDatos>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Informe</th>
                  <th scope="col">Período</th>
                  <th scope="col">Formato</th>
                  <th scope="col">Destino</th>
                  <th scope="col">Generado por</th>
                  <th scope="col">Fecha</th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-2.5 [&_td]:align-middle">
                {filas.map((h) => (
                  <tr key={`${h.informe}-${h.generado_en}`}>
                    <td>
                      {nombre(h.informe)}
                      {h.archivos > 1 && (
                        <span className="block text-[11px] text-muted-foreground">
                          {h.archivos} informes
                        </span>
                      )}
                    </td>
                    <td>{periodoLargo(h.periodo, true)}</td>
                    <td>
                      <span className="rounded-full bg-muted px-2 py-0.5 text-[11px]">
                        {FORMATOS[h.formato] ?? h.formato}
                      </span>
                    </td>
                    <td>
                      {h.enviado_a ? (
                        <span className="inline-flex items-center gap-1.5 text-[#1f7a45] dark:text-[#7fd6a4]">
                          <Send className="size-3.5" aria-hidden="true" />
                          {h.enviado_a}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 text-muted-foreground">
                          <Download className="size-3.5" aria-hidden="true" />
                          Descarga
                        </span>
                      )}
                    </td>
                    <td className="text-muted-foreground">{h.generado_por_correo}</td>
                    <td className="whitespace-nowrap text-muted-foreground">
                      {fecha(h.generado_en)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="mt-3 md:hidden">
            {filas.map((h) => (
              <li key={`${h.informe}-${h.generado_en}`} className="border-t py-3 text-[13px]">
                <div className="flex justify-between gap-2">
                  <span className="font-medium">{nombre(h.informe)}</span>
                  <span className="rounded-full bg-muted px-2 py-0.5 text-[11px]">
                    {FORMATOS[h.formato] ?? h.formato}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-muted-foreground">
                  <span>{periodoLargo(h.periodo, true)}</span> ·{" "}
                  {h.enviado_a ? `enviado a ${h.enviado_a}` : "descarga"} · {fecha(h.generado_en)}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </Tarjeta>
  );
}
