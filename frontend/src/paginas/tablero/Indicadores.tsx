import { CircleDollarSign, Percent, Target, Users, Wallet } from "lucide-react";

import type { MesCaja, MesVentas, Resumen } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { variacion } from "@/componentes/indicadores/variacion";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

import { acumular } from "./calculos";

interface Props {
  resumen: Resumen;
  historial: MesVentas[] | undefined;
  flujo: MesCaja[] | undefined;
}

/** Los cinco indicadores de arriba: en una fila en computador y tablet, en dos columnas en celular. */
export function Indicadores({ resumen, historial, flujo }: Props) {
  const { ventas, caja, margen, cartera, meta } = resumen;
  const neto = aNumero(caja.neto);
  const pendiente = aNumero(cartera.pendiente);
  const enMora = aNumero(cartera.en_mora);

  const serieAcumulada = acumular(ventas.serie.map((p) => aNumero(p.valor)));

  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-5 xl:gap-3.5">
      <Indicador
        titulo="Ventas"
        Icono={CircleDollarSign}
        tono="azul"
        valor={<Cifra valor={ventas.total} />}
        chip={variacion(ventas.variacion_pct)}
        nota={
          ventas.variacion_pct === null ? `${String(ventas.numero_ventas)} ventas` : "vs anterior"
        }
        serie={ventas.serie.map((p) => aNumero(p.valor))}
        pie={{
          izquierda: `Meta ${pesosCortos(meta.meta)}`,
          derecha: porcentaje(meta.avance_pct, 0),
        }}
        avance={aNumero(meta.avance_pct)}
      />
      <Indicador
        titulo="Flujo de caja"
        Icono={Wallet}
        tono="rojo"
        valor={<Cifra valor={caja.neto} />}
        valorMalo={neto < 0}
        chip={neto < 0 ? { texto: "Déficit", tipo: "malo" } : { texto: "Superávit", tipo: "bueno" }}
        nota="neto"
        serie={flujo?.map((m) => aNumero(m.neto))}
        pie={{
          izquierda: `+${pesosCortos(caja.entro)} ingresos · −${pesosCortos(caja.salio)} egresos`,
        }}
        avance={aNumero(caja.salio) > 0 ? (aNumero(caja.entro) / aNumero(caja.salio)) * 100 : 100}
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
          serie={historial?.flatMap((m) => (m.margen_pct === null ? [] : [aNumero(m.margen_pct)]))}
          pie={{
            izquierda: `Objetivo ${porcentaje(margen.objetivo_pct, 0)}`,
            derecha: porcentaje(
              (aNumero(margen.margen_pct) / (aNumero(margen.objetivo_pct) || 1)) * 100,
              0,
            ),
          }}
          avance={(aNumero(margen.margen_pct) / (aNumero(margen.objetivo_pct) || 1)) * 100}
        />
      ) : (
        <Indicador
          titulo="Margen bruto"
          Icono={Percent}
          tono="verde"
          valor="—"
          nota="Requiere el permiso de ver costos"
          pie={{ izquierda: "Sin acceso" }}
          avance={0}
        />
      )}
      <Indicador
        titulo="Cartera"
        Icono={Users}
        tono="ambar"
        valor={<Cifra valor={cartera.pendiente} />}
        chip={{ texto: `${String(cartera.cuentas_activas)} cuentas`, tipo: "neutro" }}
        nota="activas"
        centro={
          <dl className="w-full space-y-1 text-[11px]">
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">Al día</dt>
              <dd>{pesosCortos(pendiente - enMora)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">En mora</dt>
              <dd className="text-[#c23030] dark:text-destructive">{pesosCortos(enMora)}</dd>
            </div>
          </dl>
        }
        pie={{
          izquierda: `${String(cartera.cuentas_vencidas)} vencidas`,
          derecha: `${pesosCortos(enMora)} en mora`,
          derechaMala: enMora > 0,
        }}
        avance={pendiente > 0 ? (enMora / pendiente) * 100 : 0}
      />
      <AvanceDelEquilibrio resumen={resumen} serie={serieAcumulada} />
    </div>
  );
}

function AvanceDelEquilibrio({ resumen, serie }: { resumen: Resumen; serie: number[] }) {
  const pnp = resumen.equilibrio;
  const comun = { titulo: "Punto de equilibrio", Icono: Target, tono: "turquesa" as const };
  if (!pnp || pnp.punto_de_equilibrio === null) {
    return (
      <div className="col-span-2 grid md:col-span-1">
        <Indicador
          {...comun}
          valor="—"
          nota={pnp ? "Requiere gastos fijos registrados" : "Requiere permiso de costos"}
          pie={{ izquierda: "Ventas requeridas para cubrir los gastos fijos" }}
          avance={0}
        />
      </div>
    );
  }
  const falta = aNumero(pnp.falta);
  return (
    <div className="col-span-2 grid md:col-span-1">
      <Indicador
        {...comun}
        valor={falta > 0 ? <Cifra valor={falta} /> : "Cubierto"}
        chip={
          pnp.ventas_que_faltan
            ? { texto: `≈ ${String(pnp.ventas_que_faltan)} ventas`, tipo: "neutro" }
            : undefined
        }
        nota={`${String(resumen.meta.dias_restantes)} días`}
        serie={serie}
        pie={{ izquierda: "Equilibrio", derecha: `${porcentaje(pnp.cubierto_pct, 0)} cubierto` }}
        avance={aNumero(pnp.cubierto_pct)}
      />
    </div>
  );
}
