import { CalendarClock, CircleAlert, HandCoins, Wallet } from "lucide-react";

import type { PanoramaCartera } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { variacion } from "@/componentes/indicadores/variacion";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

export function IndicadoresCartera({ panorama: p }: { panorama: PanoramaCartera }) {
  const total = aNumero(p.total);
  const vencido = aNumero(p.vencido);
  const porVencer = aNumero(p.por_vencer_7_dias);
  const recaudo30 = p.recaudo_por_dia.reduce((s, d) => s + aNumero(d.total), 0);
  const semana = p.proximos_vencimientos.filter((v) => v.dias <= 7).length;
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Por cobrar"
        Icono={Wallet}
        tono="azul"
        valor={<Cifra valor={p.total} />}
        nota={`${String(p.clientes_con_deuda)} ${p.clientes_con_deuda === 1 ? "cliente" : "clientes"}`}
        pie={{
          izquierda: "Al día",
          derecha: total ? porcentaje(((total - vencido) / total) * 100, 0) : "—",
        }}
        avance={total ? ((total - vencido) / total) * 100 : 100}
      />
      <Indicador
        titulo="Vencido"
        Icono={CircleAlert}
        tono="rojo"
        valor={<Cifra valor={p.vencido} />}
        valorMalo={vencido > 0}
        nota={`${String(p.clientes_en_mora)} en mora`}
        pie={{
          izquierda: "del total de la cartera",
          derecha: total ? porcentaje((vencido / total) * 100, 0) : "0%",
          derechaMala: vencido > 0,
        }}
        avance={total ? (vencido / total) * 100 : 0}
      />
      <Indicador
        titulo="Vence esta semana"
        Icono={CalendarClock}
        tono="ambar"
        valor={<Cifra valor={p.por_vencer_7_dias} />}
        nota="próximos 7 días"
        pie={{ izquierda: semana === 1 ? "1 cuenta" : `${String(semana)} cuentas` }}
        avance={total ? (porVencer / total) * 100 : 0}
      />
      <Indicador
        titulo="Recaudado este mes"
        Icono={HandCoins}
        tono="verde"
        valor={<Cifra valor={p.recaudado_mes} />}
        chip={variacion(p.recaudado_variacion_pct)}
        nota={`${String(p.recibos_mes)} ${p.recibos_mes === 1 ? "abono" : "abonos"}`}
        serie={p.recaudo_por_dia.map((d) => aNumero(d.total))}
        pie={{ izquierda: `30 días ${pesosCortos(recaudo30)}` }}
        avance={total + recaudo30 ? (recaudo30 / (total + recaudo30)) * 100 : 0}
      />
    </div>
  );
}
