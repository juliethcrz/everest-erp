import { Gauge, Scale, TrendingUp, Wallet } from "lucide-react";

import type {
  Base,
  Precision,
  Proyeccion,
  PuntoDeEquilibrio,
  Supuestos,
} from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

import { IMPULSOR, mesesDeCobertura } from "./textos";

export function IndicadoresProyeccion({
  base,
  proyeccion,
  precision,
  punto,
  supuestos,
}: {
  base: Base;
  proyeccion: Proyeccion;
  precision: Precision | undefined;
  punto: PuntoDeEquilibrio | undefined;
  supuestos: Supuestos;
}) {
  const equilibrio = base.punto_de_equilibrio === null ? null : aNumero(base.punto_de_equilibrio);
  const ventaBase = aNumero(base.base_mensual);
  const seguridad = punto?.margen_de_seguridad_pct ?? null;
  const egresos =
    aNumero(base.gastos_fijos) +
    aNumero(base.gastos_fijos_adicionales) +
    aNumero(supuestos.retiro_mensual) +
    aNumero(supuestos.reinversion_mensual);
  const cobertura =
    base.caja_hoy === null ? null : mesesDeCobertura(aNumero(base.caja_hoy), egresos);
  const porEscenario = Object.fromEntries(proyeccion.escenarios.map((e) => [e.escenario, e]));
  const precisionPct = precision?.precision_historica_pct ?? null;

  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 md:gap-3 xl:gap-4">
      <Indicador
        titulo="Punto de equilibrio"
        Icono={Scale}
        tono="azul"
        valor={equilibrio === null ? "—" : <Cifra valor={equilibrio} />}
        {...(seguridad !== null && {
          chip: {
            texto: `${porcentaje(seguridad, 0)} de margen de seguridad`,
            tipo: aNumero(seguridad) >= 0 ? ("bueno" as const) : ("malo" as const),
          },
        })}
        {...(equilibrio === null && { nota: "Requiere gastos fijos y margen" })}
        pie={{ izquierda: "Venta base mensual", derecha: pesosCortos(ventaBase) }}
        avance={equilibrio && ventaBase ? (equilibrio / ventaBase) * 100 : 0}
      />
      <Indicador
        titulo="Precisión del modelo"
        Icono={Gauge}
        tono="violeta"
        valor={precisionPct === null ? "—" : porcentaje(precisionPct, 1)}
        nota={
          precisionPct === null
            ? "Requiere 4 meses de historia"
            : `prueba histórica de ${String(precision?.prueba_historica.length ?? 0)} meses`
        }
        pie={{
          izquierda: "Dentro del rango",
          derecha:
            precision?.cobertura_historica_pct == null
              ? "—"
              : porcentaje(precision.cobertura_historica_pct, 0),
        }}
        avance={aNumero(precisionPct)}
      />
      <Indicador
        titulo="Cobertura de caja"
        Icono={Wallet}
        tono="ambar"
        valor={cobertura === null ? "—" : `${String(cobertura).replace(".", ",")} meses`}
        nota={base.caja_hoy === null ? "Requiere registrar la caja" : "de egresos fijos mensuales"}
        pie={{ izquierda: "Egresos fijos del mes", derecha: pesosCortos(egresos) }}
        avance={cobertura === null ? 0 : Math.min(100, (cobertura / 6) * 100)}
      />
      <Indicador
        titulo="Ventas proyectadas 12 meses"
        Icono={TrendingUp}
        tono="verde"
        valor={<Cifra valor={porEscenario.BASE?.ventas ?? 0} />}
        chip={{
          texto: `${IMPULSOR.TENDENCIA.formato(proyeccion.tendencia_mensual_pct)} mensual`,
          tipo: aNumero(proyeccion.tendencia_mensual_pct) >= 0 ? "bueno" : "malo",
        }}
        pie={{
          izquierda: "Rango",
          derecha: `${pesosCortos(porEscenario.CONSERVADOR?.ventas)} – ${pesosCortos(porEscenario.OPTIMISTA?.ventas)}`,
        }}
        avance={
          aNumero(porEscenario.OPTIMISTA?.ventas)
            ? (aNumero(porEscenario.BASE?.ventas) / aNumero(porEscenario.OPTIMISTA?.ventas)) * 100
            : 0
        }
      />
    </div>
  );
}
