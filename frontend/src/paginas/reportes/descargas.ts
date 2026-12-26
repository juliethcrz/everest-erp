import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import type { Formato, InformeDisponible } from "@/api/generado/modelos";
import {
  getReportesGenerarUrl,
  getReportesHistorialQueryKey,
} from "@/api/generado/reportes/reportes";
import { abrirArchivo, descargarArchivo } from "@/lib/archivos";

import { FORMATO } from "./textos";

/** Genera un informe: el PDF se abre en otra pestaña y el Excel se descarga. */
export function useDescargar(mes: string) {
  const consultas = useQueryClient();
  return (informe: InformeDisponible, formato: Formato) => {
    const ruta = getReportesGenerarUrl(informe.codigo, { mes, formato });
    const tarea =
      formato === "PDF"
        ? abrirArchivo(ruta)
        : descargarArchivo(ruta, `${informe.nombre} ${mes}.${FORMATO[formato].extension}`);
    tarea
      .then(() => {
        void consultas.invalidateQueries({ queryKey: getReportesHistorialQueryKey() });
      })
      .catch((e: unknown) => {
        toast.error(e instanceof ErrorApi ? e.message : "No fue posible generar el informe");
      });
  };
}
