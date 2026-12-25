import { Boxes, CircleDollarSign, PackageX, Snowflake } from "lucide-react";

import type { PanoramaInventario } from "@/api/generado/modelos";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { aNumero, pesosCortos, porcentaje } from "@/lib/formato";

export function IndicadoresInventario({ panorama: p }: { panorama: PanoramaInventario }) {
  const conteos = {
    BAJO: p.conteos.BAJO ?? 0,
    AGOTADO: p.conteos.AGOTADO ?? 0,
    SIN_VENTAS: p.conteos.SIN_VENTAS ?? 0,
  };
  const porReponer = conteos.BAJO + conteos.AGOTADO;
  const conCosto = p.valor_costo !== null;
  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:gap-3.5">
      <Indicador
        titulo="Valor del inventario"
        Icono={CircleDollarSign}
        tono="azul"
        valor={<Cifra valor={(conCosto ? p.valor_costo : p.valor_venta) ?? 0} />}
        nota={conCosto ? "costo PEPS" : "a precio de venta"}
        chip={
          p.margen_potencial_pct !== null
            ? { texto: `${porcentaje(p.margen_potencial_pct, 0)} margen`, tipo: "bueno" }
            : undefined
        }
        pie={
          conCosto
            ? { izquierda: `A precio de venta ${pesosCortos(p.valor_venta)}` }
            : { izquierda: `${String(p.referencias)} referencias` }
        }
        avance={
          conCosto && aNumero(p.valor_venta)
            ? (aNumero(p.valor_costo) / aNumero(p.valor_venta)) * 100
            : 100
        }
      />
      <Indicador
        titulo="Unidades en bodega"
        Icono={Boxes}
        tono="turquesa"
        valor={p.unidades.toLocaleString("es-CO")}
        nota="movimiento de 30 días"
        pie={{
          izquierda: `+${p.entradas_30_dias.toLocaleString("es-CO")} entradas`,
          derecha: `−${p.salidas_30_dias.toLocaleString("es-CO")} salidas`,
        }}
        avance={
          p.entradas_30_dias + p.salidas_30_dias
            ? (p.salidas_30_dias / (p.entradas_30_dias + p.salidas_30_dias)) * 100
            : 0
        }
      />
      <Indicador
        titulo="Por reponer"
        Icono={PackageX}
        tono="ambar"
        valor={String(porReponer)}
        valorMalo={conteos.AGOTADO > 0}
        nota="agotados o bajo el mínimo"
        pie={{
          izquierda: `${String(conteos.AGOTADO)} ${conteos.AGOTADO === 1 ? "agotado" : "agotados"}`,
          derecha: `${String(conteos.BAJO)} bajo mínimo`,
          derechaMala: conteos.BAJO > 0,
        }}
        avance={p.referencias ? ((p.referencias - porReponer) / p.referencias) * 100 : 100}
      />
      <Indicador
        titulo="Sin ventas en 90 días"
        Icono={Snowflake}
        tono="violeta"
        valor={
          p.valor_sin_ventas !== null ? (
            <Cifra valor={p.valor_sin_ventas} />
          ) : (
            String(p.unidades_sin_ventas)
          )
        }
        nota={
          p.valor_sin_ventas !== null
            ? `${String(p.unidades_sin_ventas)} unidades sin rotación`
            : "unidades sin rotación"
        }
        pie={{
          izquierda: `${String(conteos.SIN_VENTAS)} ${conteos.SIN_VENTAS === 1 ? "producto" : "productos"}`,
          derecha: p.unidades
            ? `${porcentaje((p.unidades_sin_ventas / p.unidades) * 100, 0)} del stock`
            : undefined,
        }}
        avance={p.unidades ? (p.unidades_sin_ventas / p.unidades) * 100 : 0}
      />
    </div>
  );
}
