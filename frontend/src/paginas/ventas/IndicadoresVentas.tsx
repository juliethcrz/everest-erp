import { ChartLine, CircleDollarSign, Percent, Ticket } from "lucide-react";

import type { PanoramaVentas } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { variacion } from "@/componentes/indicadores/variacion";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

/** Los cuatro indicadores de ventas; el margen solo para quien ve costos. */
export function IndicadoresVentas({ panorama }: { panorama: PanoramaVentas }) {
  const { mes, margen, ticket, historico } = panorama;
  const serie = panorama.por_dia.map((d) => aNumero(d.total));
  const avanceMeta = aNumero(mes.meta) ? (aNumero(mes.total) / aNumero(mes.meta)) * 100 : 0;
  const total = aNumero(historico.total);
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Ventas del mes"
        Icono={CircleDollarSign}
        tono="azul"
        valor={<Cifra valor={mes.total} />}
        chip={variacion(mes.variacion_pct)}
        nota={`${String(mes.numero_ventas)} ventas`}
        serie={serie}
        pie={{ izquierda: `Meta ${pesosCortos(mes.meta)}`, derecha: porcentaje(avanceMeta, 0) }}
        avance={avanceMeta}
      />
      {margen ? (
        <Indicador
          titulo="Margen bruto"
          Icono={Percent}
          tono="verde"
          valor={porcentaje(margen.margen_pct)}
          chip={{
            texto: `${aNumero(margen.diferencia_pts) >= 0 ? "↑" : "↓"} ${porcentaje(Math.abs(aNumero(margen.diferencia_pts))).replace("%", " pts")}`,
            tipo: aNumero(margen.diferencia_pts) >= 0 ? "bueno" : "malo",
          }}
          nota={aNumero(margen.diferencia_pts) >= 0 ? "sobre objetivo" : "bajo objetivo"}
          pie={{
            izquierda: `Costo ${pesosCortos(margen.costo)}`,
            derecha: `Objetivo ${porcentaje(margen.objetivo_pct, 0)}`,
          }}
          avance={(aNumero(margen.margen_pct) / (aNumero(margen.objetivo_pct) || 1)) * 100}
        />
      ) : (
        <Indicador
          titulo="Ventas de hoy"
          Icono={Percent}
          tono="verde"
          valor={<Cifra valor={panorama.por_dia.at(-1)?.total ?? 0} />}
          nota="registradas hoy"
          pie={{ izquierda: `Meta diaria ${pesosCortos(mes.meta_diaria)}` }}
          avance={
            aNumero(mes.meta_diaria)
              ? (aNumero(panorama.por_dia.at(-1)?.total) / aNumero(mes.meta_diaria)) * 100
              : 0
          }
        />
      )}
      <Indicador
        titulo="Ticket promedio"
        Icono={Ticket}
        tono="violeta"
        valor={ticket.promedio === null ? "—" : <Cifra valor={ticket.promedio} />}
        chip={variacion(ticket.variacion_pct)}
        nota="vs mes anterior"
        pie={{ izquierda: "Promedio por venta del mes" }}
        avance={100}
      />
      <Indicador
        titulo="Total histórico"
        Icono={ChartLine}
        tono="turquesa"
        valor={<Cifra valor={historico.total} />}
        chip={{ texto: `${String(historico.numero_ventas)} ventas`, tipo: "neutro" }}
        nota={
          historico.primera_venta
            ? `desde ${new Date(`${historico.primera_venta}T12:00:00`).toLocaleDateString("es-CO", { month: "short", year: "numeric" })}`
            : undefined
        }
        pie={{
          izquierda: `${porcentaje(total ? (aNumero(historico.cobrado) / total) * 100 : 0, 0)} cobrado`,
          derecha: `${pesosCortos(historico.pendiente)} pendiente`,
          derechaMala: aNumero(historico.pendiente) > 0,
        }}
        avance={total ? (aNumero(historico.cobrado) / total) * 100 : 0}
      />
    </div>
  );
}
