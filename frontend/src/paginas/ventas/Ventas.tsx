import { Link } from "@tanstack/react-router";
import { Plus } from "lucide-react";
import { useState } from "react";

import { useVentasListarVentas, useVentasPanoramaDeVentas } from "@/api/generado/ventas/ventas";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { useDemorado } from "@/lib/useDemorado";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { MediosDePago, MejoresClientes, RequiereAtencion, VentasPorDia } from "./Abajo";
import { type Filtros, Historial } from "./Historial";
import { IndicadoresVentas } from "./IndicadoresVentas";
import { mesDe, rangoDelMes } from "./textos";

const POR_PAGINA = 10;

/** Pantalla 2: el registro de ventas. */
export function Ventas() {
  const { usuario } = useSesion();
  const veCostos = tienePermiso(usuario, "costos.ver");
  const [filtros, setFiltros] = useState<Filtros>({
    mes: mesDe(new Date()),
    buscar: "",
    medio: "",
    pestana: "",
    pagina: 0,
  });
  const buscar = useDemorado(filtros.buscar.trim());
  const { desde, hasta } = rangoDelMes(filtros.mes);
  const comunes = {
    desde,
    hasta,
    ...(buscar && { buscar }),
    ...(filtros.medio && { medio_pago: filtros.medio }),
  };

  const panorama = useVentasPanoramaDeVentas(comunes, {
    query: { placeholderData: (previo) => previo },
  });
  const lista = useVentasListarVentas(
    {
      ...comunes,
      ...(filtros.pestana && { situacion: filtros.pestana }),
      limite: POR_PAGINA,
      desplazamiento: filtros.pagina * POR_PAGINA,
    },
    { query: { placeholderData: (previo) => previo } },
  );

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Ventas
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {panorama.data
              ? `${String(panorama.data.historico.numero_ventas)} ventas registradas · ${String(panorama.data.mes.numero_ventas)} este mes`
              : "El registro de todo lo que se ha vendido."}
          </p>
        </div>
        {tienePermiso(usuario, "ventas.crear") && (
          <Link
            to="/ventas/nueva"
            className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 md:self-auto dark:bg-white dark:text-[#0e0f11]"
          >
            <Plus className="size-4" aria-hidden="true" />
            Nueva venta
          </Link>
        )}
      </div>

      {panorama.data ? (
        <IndicadoresVentas panorama={panorama.data} />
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

      <Historial
        filtros={filtros}
        alCambiar={(cambios) => {
          setFiltros((f) => ({ ...f, ...cambios }));
        }}
        panorama={panorama.data}
        ventas={lista.data?.elementos}
        total={lista.data?.total ?? 0}
        porPagina={POR_PAGINA}
        cargando={lista.isPending}
        error={lista.error}
        veCostos={veCostos}
      />

      {panorama.data && (
        <>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] xl:gap-4">
            <VentasPorDia panorama={panorama.data} />
            <MediosDePago panorama={panorama.data} />
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
            <MejoresClientes panorama={panorama.data} />
            <RequiereAtencion panorama={panorama.data} />
          </div>
        </>
      )}
    </div>
  );
}
