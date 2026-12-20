import { Outlet, useNavigate } from "@tanstack/react-router";
import { useMemo, useState } from "react";

import { useSistemaListarModulos } from "@/api/generado/sistema/sistema";
import { BarraInferior } from "@/componentes/marco/BarraInferior";
import { BarraLateral } from "@/componentes/marco/BarraLateral";
import { BarraSuperior } from "@/componentes/marco/BarraSuperior";
import { menuVisible } from "@/navegacion/menu";
import { salir } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

/**
 * Estructura de las pantallas internas. Computador: barra lateral completa. Tablet: franja de
 * íconos. Celular: menú inferior con «Más», que abre la barra completa encima.
 */
export function Marco() {
  const { usuario } = useSesion();
  const navegar = useNavigate();
  const [menuAbierto, setMenuAbierto] = useState(false);
  const { data: modulos } = useSistemaListarModulos({ query: { staleTime: 5 * 60_000 } });

  const grupos = useMemo(() => {
    const apagados = new Set((modulos ?? []).filter((m) => !m.activo).map((m) => m.codigo));
    return menuVisible(usuario, apagados);
  }, [usuario, modulos]);

  if (!usuario) return null;

  const cerrarSesion = async () => {
    await salir();
    await navegar({ to: "/ingresar" });
  };

  return (
    <div className="fondo-app flex min-h-dvh">
      <BarraLateral
        grupos={grupos}
        className="sticky top-3.5 m-3.5 mr-0 hidden h-[calc(100dvh-1.75rem)] shrink-0 xl:flex"
      />
      <BarraLateral
        grupos={grupos}
        compacta
        className="sticky top-3 m-3 mr-0 hidden h-[calc(100dvh-1.5rem)] shrink-0 md:flex xl:hidden"
      />

      {menuAbierto && (
        <div
          className="fixed inset-0 z-40 md:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Menú"
        >
          <button
            type="button"
            aria-label="Cerrar el menú"
            className="absolute inset-0 bg-foreground/40"
            onClick={() => {
              setMenuAbierto(false);
            }}
          />
          <BarraLateral
            grupos={grupos}
            className="relative m-3 h-[calc(100dvh-1.5rem)] shadow-3"
            alNavegar={() => {
              setMenuAbierto(false);
            }}
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <BarraSuperior
          usuario={usuario}
          opciones={grupos.flatMap((g) => g.opciones)}
          alSalir={() => void cerrarSesion()}
        />
        <main className="flex-1 px-4 pt-5 pb-28 md:px-6 md:pb-8 xl:px-8">
          <Outlet />
        </main>
        <BarraInferior
          grupos={grupos}
          className="md:hidden"
          alAbrirMenu={() => {
            setMenuAbierto(true);
          }}
        />
      </div>
    </div>
  );
}
