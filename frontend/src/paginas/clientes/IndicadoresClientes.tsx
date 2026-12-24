import { HeartHandshake, TriangleAlert, UserPlus, Users } from "lucide-react";

import type { IndicadoresClientes as Datos } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { porcentaje } from "@/lib/formato";

export function IndicadoresClientes({ datos: d }: { datos: Datos }) {
  const conCompras = d.total_activos - (d.por_segmento.SIN_COMPRAS ?? 0);
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Clientes activos"
        Icono={Users}
        tono="azul"
        valor={d.total_activos.toLocaleString("es-CO")}
        chip={
          d.nuevos_del_mes
            ? { texto: `+${String(d.nuevos_del_mes)} este mes`, tipo: "bueno" }
            : undefined
        }
        nota={d.nuevos_del_mes ? undefined : "sin nuevos este mes"}
        pie={{ izquierda: `${String(conCompras)} ya compraron` }}
        avance={d.total_activos ? (conCompras / d.total_activos) * 100 : 0}
      />
      <Indicador
        titulo="Valor por cliente"
        Icono={UserPlus}
        tono="violeta"
        valor={<Cifra valor={d.valor_promedio} />}
        nota="lo que compra en promedio"
        pie={{ izquierda: "Entre los que ya compraron" }}
        avance={100}
      />
      <Indicador
        titulo="Vuelven a comprar"
        Icono={HeartHandshake}
        tono="verde"
        valor={porcentaje(d.retencion_pct, 0)}
        nota="compraron dos veces o más"
        pie={{ izquierda: "Retención" }}
        avance={d.retencion_pct}
      />
      <Indicador
        titulo="En riesgo"
        Icono={TriangleAlert}
        tono="ambar"
        valor={String(d.en_riesgo)}
        valorMalo={d.en_riesgo > 0}
        nota="hace rato no compran"
        pie={{
          izquierda: `${String(d.por_segmento.PERDIDOS ?? 0)} ya se perdieron`,
          derechaMala: true,
        }}
        avance={d.total_activos ? (d.en_riesgo / d.total_activos) * 100 : 0}
      />
    </div>
  );
}
