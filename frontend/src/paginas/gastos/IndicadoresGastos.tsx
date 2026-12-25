import { CalendarClock, Percent, Receipt, Scale } from "lucide-react";

import type { ResumenGastos } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";

export function IndicadoresGastos({ r }: { r: ResumenGastos }) {
  const total = aNumero(r.total);
  const plan = r.presupuesto_total === null ? null : aNumero(r.presupuesto_total);
  const variacion = r.variacion_pct === null ? null : aNumero(r.variacion_pct);
  const sobreVentas = aNumero(r.gasto_sobre_ventas_pct);
  const ventas = aNumero(r.cascada.ventas);
  const equilibrio = r.punto_de_equilibrio === null ? null : aNumero(r.punto_de_equilibrio);
  const faltan = r.fijos_pendientes.length;
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Gasto del mes"
        Icono={Receipt}
        tono="azul"
        valor={<Cifra valor={r.total} />}
        valorMalo={plan !== null && total > plan}
        nota={`${String(r.movimientos)} ${r.movimientos === 1 ? "movimiento" : "movimientos"}`}
        chip={
          variacion === null
            ? undefined
            : {
                texto: `${variacion > 0 ? "↑" : "↓"} ${porcentaje(Math.abs(variacion), 0)}`,
                tipo: variacion > 0 ? "malo" : "bueno",
              }
        }
        pie={
          plan === null
            ? { izquierda: "Sin presupuesto" }
            : {
                izquierda: `Tope ${pesosCortos(plan)}`,
                derecha:
                  total > plan
                    ? `+${pesosCortos(total - plan)}`
                    : porcentaje((total / plan) * 100, 0),
                derechaMala: total > plan,
              }
        }
        avance={plan ? Math.min(100, (total / plan) * 100) : 0}
      />
      <Indicador
        titulo="Gastos fijos"
        Icono={CalendarClock}
        tono="violeta"
        valor={<Cifra valor={r.fijos} />}
        nota={`${porcentaje(r.fijos_pct, 0)} del gasto total`}
        pie={
          faltan
            ? {
                izquierda: "Sin registrar",
                derecha: `${String(faltan)} ${faltan === 1 ? "fijo" : "fijos"}`,
                derechaMala: true,
              }
            : { izquierda: "Todos registrados" }
        }
        avance={aNumero(r.fijos_pct)}
      />
      <Indicador
        titulo="Gasto sobre ventas"
        Icono={Percent}
        tono="ambar"
        valor={porcentaje(sobreVentas, 1)}
        nota={
          ventas
            ? `$${String(Math.round(sobreVentas))} por cada $100 vendidos`
            : "sin ventas en el mes"
        }
        pie={{ izquierda: `Ventas ${pesosCortos(ventas)}` }}
        avance={Math.min(100, sobreVentas)}
      />
      <Indicador
        titulo="Punto de equilibrio"
        Icono={Scale}
        tono="turquesa"
        valor={equilibrio === null ? "—" : <Cifra valor={equilibrio} />}
        nota="ventas requeridas para cubrir los fijos"
        pie={
          equilibrio === null
            ? { izquierda: "Requiere margen y gastos fijos registrados" }
            : ventas >= equilibrio
              ? {
                  izquierda: "Cubiertos",
                  derecha: `+${pesosCortos(ventas - equilibrio)}`,
                }
              : {
                  izquierda: "Pendiente",
                  derecha: pesos(equilibrio - ventas),
                  derechaMala: true,
                }
        }
        avance={equilibrio ? Math.min(100, (ventas / equilibrio) * 100) : 0}
      />
    </div>
  );
}
