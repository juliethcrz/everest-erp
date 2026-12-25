import { HandCoins } from "lucide-react";
import { useState } from "react";

import {
  useCarteraClientesConDeuda,
  useCarteraPanoramaDeCartera,
} from "@/api/generado/cartera/cartera";
import type { DeudorCartera } from "@/api/generado/modelos";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { useParametro } from "@/lib/parametros";
import { useDemorado } from "@/lib/useDemorado";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { AbonosRecientes, Antiguedad, ProximosVencimientos, Recaudo } from "./Abajo";
import { Abono } from "./Abono";
import { type Filtros, Deudores } from "./Deudores";
import { IndicadoresCartera } from "./IndicadoresCartera";

const POR_PAGINA = 10;

/** Pantalla 5: lo que deben los clientes, en qué estado está y los abonos. */
export function Cartera() {
  const { usuario } = useSesion();
  const puedeAbonar = tienePermiso(usuario, "cartera.abonar");
  const filtro = useParametro("solo_en_mora") === "true" ? "MORA" : "";
  const [filtros, setFiltros] = useState<Filtros>({ buscar: "", filtro, pagina: 0 });
  const [abono, setAbono] = useState<{ deudor: DeudorCartera | null } | null>(null);
  const buscar = useDemorado(filtros.buscar.trim());

  const panorama = useCarteraPanoramaDeCartera({ query: { placeholderData: (p) => p } });
  const deudores = useCarteraClientesConDeuda(
    {
      ...(buscar && { buscar }),
      ...(filtros.filtro && { filtro: filtros.filtro }),
      limite: POR_PAGINA,
      desplazamiento: filtros.pagina * POR_PAGINA,
    },
    { query: { placeholderData: (p) => p } },
  );

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Cartera
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {panorama.data
              ? `${String(panorama.data.clientes_con_deuda)} clientes con saldo de ${pesos(panorama.data.total)} · ${String(panorama.data.clientes_en_mora)} en mora`
              : "Cuentas por cobrar y recaudo."}
          </p>
        </div>
        {puedeAbonar && (
          <button
            type="button"
            onClick={() => {
              setAbono({ deudor: null });
            }}
            className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 md:self-auto dark:bg-white dark:text-[#0e0f11]"
          >
            <HandCoins className="size-4" aria-hidden="true" />
            Registrar abono
          </button>
        )}
      </div>

      {panorama.data ? (
        <IndicadoresCartera panorama={panorama.data} />
      ) : panorama.error ? (
        <Tarjeta>
          <ErrorDeCarga error={panorama.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      <Deudores
        filtros={filtros}
        alCambiar={(c) => {
          setFiltros((f) => ({ ...f, ...c }));
        }}
        datos={deudores.data}
        porPagina={POR_PAGINA}
        cargando={deudores.isPending}
        error={deudores.error}
        alAbonar={
          puedeAbonar
            ? (d) => {
                setAbono({ deudor: d });
              }
            : undefined
        }
      />

      {panorama.data && (
        <>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
            <Antiguedad panorama={panorama.data} />
            <Recaudo panorama={panorama.data} />
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
            <ProximosVencimientos panorama={panorama.data} />
            <AbonosRecientes
              panorama={panorama.data}
              puedeEliminar={tienePermiso(usuario, "cartera.eliminar_abono")}
            />
          </div>
        </>
      )}

      {abono && (
        <Abono
          inicial={abono.deudor}
          alCerrar={() => {
            setAbono(null);
          }}
        />
      )}
    </div>
  );
}
