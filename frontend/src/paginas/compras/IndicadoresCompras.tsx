import { HandCoins, PackageCheck, ShoppingBag, Truck } from "lucide-react";

import type {
  EverestApiModulosComprasEsquemasResumenCompras as Resumen,
  ResumenPorPagar,
} from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

import { fecha } from "./textos";

export function IndicadoresCompras({
  resumen: r,
  porPagar: p,
}: {
  resumen: Resumen;
  porPagar: ResumenPorPagar | undefined;
}) {
  const mes = aNumero(r.comprado_mes);
  const antes = aNumero(r.comprado_mes_anterior);
  const deuda = aNumero(p?.total);
  const vencido = aNumero(p?.vencido);
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Comprado este mes"
        Icono={ShoppingBag}
        tono="azul"
        valor={<Cifra valor={r.comprado_mes} />}
        nota={`${String(r.recepciones_mes)} ${r.recepciones_mes === 1 ? "recepción" : "recepciones"}`}
        chip={
          antes
            ? {
                texto: `${mes >= antes ? "↑" : "↓"} ${porcentaje((Math.abs(mes - antes) / antes) * 100, 0)}`,
                tipo: "neutro",
              }
            : undefined
        }
        pie={{ izquierda: `Mes anterior ${pesosCortos(antes)}` }}
        avance={antes ? Math.min(100, (mes / antes) * 100) : 100}
      />
      <Indicador
        titulo="Por recibir"
        Icono={PackageCheck}
        tono="turquesa"
        valor={<Cifra valor={r.pendiente_por_recibir} />}
        nota={`${String(r.ordenes_abiertas)} ${r.ordenes_abiertas === 1 ? "orden abierta" : "órdenes abiertas"}`}
        pie={{
          izquierda: r.proxima_llegada
            ? `Próxima: ${fecha(r.proxima_llegada)}`
            : "Sin fecha estimada",
        }}
        avance={r.ordenes_abiertas ? 50 : 0}
      />
      <Indicador
        titulo="Por pagar"
        Icono={HandCoins}
        tono="rojo"
        valor={<Cifra valor={p?.total ?? 0} />}
        valorMalo={vencido > 0}
        nota={`${String(p?.cuentas ?? 0)} ${p?.cuentas === 1 ? "factura" : "facturas"}`}
        pie={{
          izquierda: vencido > 0 ? `${pesosCortos(vencido)} vencidos` : "Sin saldo vencido",
          derecha: `${pesosCortos(p?.vence_en_7_dias ?? 0)} en 7 días`,
        }}
        avance={deuda ? (vencido / deuda) * 100 : 0}
      />
      <Indicador
        titulo="Flete del mes"
        Icono={Truck}
        tono="ambar"
        valor={<Cifra valor={r.flete_mes} />}
        nota={`${porcentaje(r.flete_mes_pct)} de la mercancía`}
        pie={{
          izquierda:
            aNumero(r.saldo_a_favor_proveedores) > 0
              ? `Saldo a favor con proveedores ${pesosCortos(r.saldo_a_favor_proveedores)}`
              : "Sumado al costo de cada producto",
        }}
        avance={Math.min(100, aNumero(r.flete_mes_pct) * 5)}
      />
    </div>
  );
}
