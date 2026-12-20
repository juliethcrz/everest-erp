import { useState } from "react";

import { TipoPeriodo } from "@/api/generado/modelos";
import { useSistemaListarModulos } from "@/api/generado/sistema/sistema";
import {
  useTableroFlujoDeCaja,
  useTableroHistorial,
  useTableroResumen,
} from "@/api/generado/tablero/tablero";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { Alertas } from "./Alertas";
import { Cobros } from "./Cobros";
import { Encabezado } from "./Encabezado";
import { FlujoDeCaja } from "./FlujoDeCaja";
import { Historial } from "./Historial";
import { Indicadores } from "./Indicadores";
import { MetaDelMes } from "./MetaDelMes";
import { MixCategorias } from "./MixCategorias";
import { Productos } from "./Productos";
import { Segmentacion } from "./Segmentacion";
import { ErrorDeCarga, Tarjeta } from "./Tarjeta";
import { Territorio } from "./Territorio";

/*
 * Una sola cuadrícula para los tres tamaños; cada tarjeta dice su lugar con order y col-span.
 * Celular: una columna. Tablet (md): dos columnas emparejadas por alto. Computador (xl): 24
 * columnas en filas de 3, 2 y 3 tarjetas, como el diseño aprobado.
 */
const LUGAR = {
  meta: "order-1 xl:col-span-7",
  historial: "order-2 xl:col-span-10",
  mix: "order-3 xl:col-span-7",
  territorio: "order-9 md:order-7 md:col-span-2 xl:order-4 xl:col-span-12",
  flujo: "order-4 md:order-5 xl:col-span-12",
  productos: "order-7 md:order-8 md:col-span-2 xl:order-6 xl:col-span-8",
  segmentacion: "order-8 md:order-4 xl:order-7 xl:col-span-8",
  alertas: "order-6 xl:order-8 xl:col-span-8",
  cobros: "order-5 md:order-9 md:col-span-2 xl:col-span-24",
} as const;

export function Tablero() {
  const { usuario } = useSesion();
  const [periodo, setPeriodo] = useState<TipoPeriodo>(TipoPeriodo.MES);
  const resumen = useTableroResumen({ periodo });
  // Historial y flujo se comparten con las tarjetas de abajo: la misma consulta, una sola petición
  const historial = useTableroHistorial({ meses: 6 });
  const flujo = useTableroFlujoDeCaja({ meses: 6 });
  const { data: modulos } = useSistemaListarModulos({ query: { staleTime: 5 * 60_000 } });
  const carteraApagada = modulos?.some((m) => m.codigo === "CARTERA" && !m.activo) ?? false;
  const veCobros = tienePermiso(usuario, "cartera.ver") && !carteraApagada;
  const nombre = usuario?.nombre.split(" ")[0] ?? "";

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <Encabezado
        nombre={nombre}
        periodo={periodo}
        alCambiarPeriodo={setPeriodo}
        resumen={resumen.data}
      />

      {resumen.data ? (
        <Indicadores resumen={resumen.data} historial={historial.data} flujo={flujo.data} />
      ) : resumen.error ? (
        <Tarjeta>
          <ErrorDeCarga error={resumen.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-5 xl:gap-3.5" aria-busy="true">
          {Array.from({ length: 5 }, (_, i) => (
            <div
              key={i}
              className={`h-44 animate-pulse rounded-[20px] bg-card ${i === 4 ? "col-span-2 md:col-span-1" : ""}`}
            />
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:grid-cols-24 xl:gap-4">
        {resumen.data ? (
          <MetaDelMes meta={resumen.data.meta} desde={resumen.data.desde} className={LUGAR.meta} />
        ) : (
          <div
            className={`min-h-96 animate-pulse rounded-[20px] bg-[#dce7fc] dark:bg-[#1c2d52] ${LUGAR.meta}`}
          />
        )}
        <Historial className={LUGAR.historial} />
        <MixCategorias periodo={periodo} className={LUGAR.mix} />
        <Territorio periodo={periodo} className={LUGAR.territorio} />
        <FlujoDeCaja caja={resumen.data?.caja} className={LUGAR.flujo} />
        <Productos periodo={periodo} className={LUGAR.productos} />
        <Segmentacion className={LUGAR.segmentacion} />
        <Alertas className={LUGAR.alertas} />
        {veCobros && <Cobros className={LUGAR.cobros} />}
      </div>
    </div>
  );
}
