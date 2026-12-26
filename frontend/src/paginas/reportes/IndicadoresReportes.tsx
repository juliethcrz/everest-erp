import { ArrowDownUp, CircleDollarSign, Percent, TrendingUp } from "lucide-react";

import type { ResumenDelMes } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

export function IndicadoresReportes({ r }: { r: ResumenDelMes }) {
  const ventas = aNumero(r.ventas);
  const variacion = r.variacion_mes_anterior_pct;
  const operacional = aNumero(r.utilidad_operacional);
  const flujo = aNumero(r.flujo_neto_de_caja);
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 md:gap-3 xl:gap-4">
      <Indicador
        titulo="Ventas del período"
        Icono={CircleDollarSign}
        tono="azul"
        valor={<Cifra valor={ventas} />}
        {...(variacion !== null && {
          chip: {
            texto: `${aNumero(variacion) > 0 ? "+" : ""}${porcentaje(variacion)} vs. mes anterior`,
            tipo: aNumero(variacion) >= 0 ? ("bueno" as const) : ("malo" as const),
          },
        })}
        nota={r.en_curso ? "período en curso" : undefined}
        serie={r.ultimos_meses.map((m) => aNumero(m.ventas))}
        pie={{
          izquierda: `${String(r.numero_ventas)} ventas · ${String(r.clientes)} clientes`,
        }}
        avance={(ventas / Math.max(1, ...r.ultimos_meses.map((m) => aNumero(m.ventas)))) * 100}
      />
      <Indicador
        titulo="Utilidad bruta"
        Icono={Percent}
        tono="verde"
        valor={<Cifra valor={r.utilidad_bruta} />}
        chip={{ texto: `margen ${porcentaje(r.margen_bruto_pct)}`, tipo: "neutro" }}
        pie={{ izquierda: "Costo de ventas", derecha: pesosCortos(r.costo_de_ventas) }}
        avance={aNumero(r.margen_bruto_pct)}
      />
      <Indicador
        titulo="Utilidad operacional"
        Icono={TrendingUp}
        tono="violeta"
        valor={<Cifra valor={operacional} />}
        valorMalo={operacional < 0}
        nota={`gastos ${pesosCortos(r.gastos)}`}
        serie={r.ultimos_meses.map((m) => aNumero(m.utilidad_operacional))}
        pie={{
          izquierda: "Margen operacional",
          derecha: ventas ? porcentaje((operacional / ventas) * 100) : "—",
          derechaMala: operacional < 0,
        }}
        avance={ventas ? Math.max(0, (operacional / ventas) * 100) : 0}
      />
      <Indicador
        titulo="Flujo neto de caja"
        Icono={ArrowDownUp}
        tono="ambar"
        valor={<Cifra valor={flujo} />}
        valorMalo={flujo < 0}
        nota="cobros menos pagos efectivos"
        pie={{
          izquierda: "Ventas a crédito pendientes",
          derecha: pesosCortos(r.ventas_a_credito_pendientes),
        }}
        avance={ventas ? (aNumero(r.ventas_a_credito_pendientes) / ventas) * 100 : 0}
      />
    </div>
  );
}
