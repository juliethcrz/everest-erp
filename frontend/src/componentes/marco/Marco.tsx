import { Outlet, useNavigate } from "@tanstack/react-router";
import { useMemo, useState } from "react";

import { useSistemaListarModulos } from "@/api/generado/sistema/sistema";
import { BarraLateral } from "@/componentes/marco/BarraLateral";
import { BarraSuperior } from "@/componentes/marco/BarraSuperior";
import { menuVisible } from "@/navegacion/menu";
import { salir } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

/** Estructura de todas las pantallas internas: barra lateral, barra superior y contenido. */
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
    <div className="flex min-h-dvh">
      <BarraLateral grupos={grupos} className="sticky top-0 hidden h-dvh shrink-0 lg:flex" />

      {menuAbierto && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true">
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
            className="relative shadow-3"
            alNavegar={() => {
              setMenuAbierto(false);
            }}
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <BarraSuperior
          usuario={usuario}
          alAbrirMenu={() => {
            setMenuAbierto(true);
          }}
          alSalir={() => void cerrarSesion()}
        />
        <main className="flex-1 px-4 py-6 md:px-8 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
