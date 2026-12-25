import { UserPlus } from "lucide-react";
import { useState } from "react";

import {
  useClientesIndicadores,
  useClientesListarClientes,
} from "@/api/generado/clientes/clientes";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { entre, useParametro } from "@/lib/parametros";
import { useDemorado } from "@/lib/useDemorado";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { ClienteNuevo } from "../nueva-venta/ClienteNuevo";
import { MejoresClientes, Segmentos } from "./Abajo";
import { type Filtros, Directorio } from "./Directorio";
import { IndicadoresClientes } from "./IndicadoresClientes";

const POR_PAGINA = 10;

/** Pantalla 7: quiénes son los clientes, cómo compran y cómo pagan. */
export function Clientes() {
  const { usuario } = useSesion();
  const puedeEditar = tienePermiso(usuario, "terceros.gestionar");
  const segmento = entre(
    useParametro("segmento"),
    ["", "CAMPEONES", "LEALES", "POTENCIALES", "EN_RIESGO", "PERDIDOS", "SIN_COMPRAS"] as const,
    "",
  );
  const [filtros, setFiltros] = useState<Filtros>({ buscar: "", segmento, pagina: 0 });
  const [creando, setCreando] = useState(false);
  const buscar = useDemorado(filtros.buscar.trim());
  const indicadores = useClientesIndicadores({ query: { placeholderData: (p) => p } });
  const lista = useClientesListarClientes(
    {
      ...(buscar && { buscar }),
      ...(filtros.segmento && { segmento: filtros.segmento }),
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
            Clientes
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {indicadores.data
              ? `${String(indicadores.data.total_activos)} clientes activos · ${String(indicadores.data.nuevos_del_mes)} nuevos este mes`
              : "Base de clientes, frecuencia de compra y comportamiento de pago."}
          </p>
        </div>
        {puedeEditar && (
          <button
            type="button"
            onClick={() => {
              setCreando(true);
            }}
            className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 md:self-auto dark:bg-white dark:text-[#0e0f11]"
          >
            <UserPlus className="size-4" aria-hidden="true" />
            Nuevo cliente
          </button>
        )}
      </div>

      {indicadores.data ? (
        <IndicadoresClientes datos={indicadores.data} />
      ) : indicadores.error ? (
        <Tarjeta>
          <ErrorDeCarga error={indicadores.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      <Directorio
        filtros={filtros}
        alCambiar={(c) => {
          setFiltros((f) => ({ ...f, ...c }));
        }}
        datos={lista.data}
        conteos={indicadores.data?.por_segmento}
        totalActivos={indicadores.data?.total_activos ?? 0}
        porPagina={POR_PAGINA}
        cargando={lista.isPending}
        error={lista.error}
        puedeEditar={puedeEditar}
        puedeCupo={tienePermiso(usuario, "cartera.exceder_cupo")}
      />

      {indicadores.data && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
          <Segmentos datos={indicadores.data} />
          <MejoresClientes datos={indicadores.data} />
        </div>
      )}

      {creando && (
        <ClienteNuevo
          nombreInicial={filtros.buscar.trim()}
          celularInicial=""
          alCerrar={() => {
            setCreando(false);
          }}
          alCrear={() => {
            setCreando(false);
          }}
        />
      )}
    </div>
  );
}
