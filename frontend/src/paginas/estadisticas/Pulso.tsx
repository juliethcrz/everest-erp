import { Coins, Receipt, ShoppingBag, TrendingUp } from "lucide-react";

import type { Pulso as Datos } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

import { cambio, puntos } from "./textos";

const avance = (actual: string, anterior: string | null) => {
  const a = aNumero(anterior);
  return a ? (aNumero(actual) / a) * 100 : 100;
};

/** Bloque 1: cómo le fue al período contra el anterior. */
export function Pulso({ d }: { d: Datos }) {
  const resultado = aNumero(d.resultado);
  const bruta = aNumero(d.ganancia_bruta.actual);
  const comparar = d.periodo.compara_desde !== null;
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Ventas"
        Icono={ShoppingBag}
        tono="azul"
        valor={<Cifra valor={d.ventas.actual} />}
        chip={cambio(d.ventas.variacion_pct)}
        nota={`${d.numero_ventas.actual} ventas`}
        pie={
          comparar
            ? {
                izquierda: `Período anterior ${pesosCortos(d.ventas.anterior)}`,
                derecha: `${d.clientes.actual} clientes`,
              }
            : { izquierda: "Sin período de comparación", derecha: `${d.clientes.actual} clientes` }
        }
        avance={avance(d.ventas.actual, d.ventas.anterior)}
      />
      <Indicador
        titulo="Utilidad bruta"
        Icono={TrendingUp}
        tono="verde"
        valor={<Cifra valor={d.ganancia_bruta.actual} />}
        chip={cambio(d.ganancia_bruta.variacion_pct)}
        nota={`margen ${porcentaje(d.margen_bruto_pct.actual, 1)}`}
        pie={{
          izquierda: "Margen",
          ...(d.margen_bruto_pct.diferencia_puntos !== null && {
            derecha: puntos(d.margen_bruto_pct.diferencia_puntos) ?? "",
            derechaMala: aNumero(d.margen_bruto_pct.diferencia_puntos) < 0,
          }),
        }}
        avance={aNumero(d.margen_bruto_pct.actual)}
      />
      <Indicador
        titulo="Ticket promedio"
        Icono={Receipt}
        tono="violeta"
        valor={<Cifra valor={d.ticket_promedio.actual} />}
        chip={cambio(d.ticket_promedio.variacion_pct)}
        nota={
          d.unidades_por_venta === null
            ? "sin ventas"
            : `${new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 }).format(aNumero(d.unidades_por_venta))} u. por venta`
        }
        pie={{ izquierda: "Unidades", derecha: String(d.unidades) }}
        avance={avance(d.ticket_promedio.actual, d.ticket_promedio.anterior)}
      />
      <Indicador
        titulo="Utilidad operacional"
        Icono={Coins}
        tono="turquesa"
        valor={<Cifra valor={d.resultado} />}
        valorMalo={resultado < 0}
        nota="utilidad bruta menos gastos"
        pie={{ izquierda: "Gastos", derecha: pesosCortos(d.gastos) }}
        avance={bruta > 0 ? (Math.max(0, resultado) / bruta) * 100 : 0}
      />
    </div>
  );
}
