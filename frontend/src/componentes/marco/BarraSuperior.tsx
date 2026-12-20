import { LogOut, Moon, Search, Sun, X } from "lucide-react";
import { useState } from "react";

import type { UsuarioActual } from "@/api/generado/modelos";
import { LogoCuadro } from "@/componentes/marca/LogoEmpresa";
import { useMarca } from "@/componentes/marca/useMarca";
import { cambiarTema, useTema } from "@/lib/tema";
import { iniciales } from "@/lib/texto";
import type { OpcionMenu } from "@/navegacion/menu";

import { Buscador } from "./Buscador";

interface Props {
  usuario: UsuarioActual;
  opciones: OpcionMenu[];
  alSalir: () => void;
}

const REDONDO =
  "flex size-10 shrink-0 items-center justify-center rounded-full border bg-card transition-colors hover:bg-muted md:size-12";

export function BarraSuperior({ usuario, opciones, alSalir }: Props) {
  const { nombre } = useMarca();
  const tema = useTema();
  const oscuro = tema === "oscuro";
  // En celular el buscador se despliega bajo la barra para no apretar el logo
  const [buscando, setBuscando] = useState(false);
  return (
    <header className="px-4 py-3 max-md:rounded-none max-md:border-x-0 max-md:border-t-0 max-md:vidrio md:px-6 md:pt-5 md:pb-0 xl:px-8 print:hidden">
      {/* Mismo ancho que el contenido, para que el buscador y el título queden alineados */}
      <div className="mx-auto flex w-full max-w-[1400px] flex-wrap items-center gap-3 md:flex-nowrap md:gap-5">
        <div className="flex min-w-0 items-center gap-2.5 md:hidden">
          <LogoCuadro className="size-9 shadow-none" />
          <p className="truncate text-[17px] font-semibold">{nombre}</p>
        </div>
        <Buscador opciones={opciones} className="hidden min-w-0 flex-1 md:block" />
        <div className="ml-auto flex shrink-0 items-center gap-2 md:gap-2.5">
          <button
            type="button"
            className={`${REDONDO} md:hidden`}
            aria-label={buscando ? "Cerrar el buscador" : "Buscar en el sistema"}
            aria-expanded={buscando}
            onClick={() => {
              setBuscando((b) => !b);
            }}
          >
            {buscando ? (
              <X className="size-4" aria-hidden="true" />
            ) : (
              <Search className="size-4" aria-hidden="true" />
            )}
          </button>
          <button
            type="button"
            className={REDONDO}
            onClick={() => {
              cambiarTema(oscuro ? "claro" : "oscuro");
            }}
            aria-label={oscuro ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
          >
            {oscuro ? (
              <Sun className="size-4 md:size-5" aria-hidden="true" />
            ) : (
              <Moon className="size-4 md:size-5" aria-hidden="true" />
            )}
          </button>
          <div className="hidden items-center gap-3 rounded-full border bg-card py-1.5 pr-5 pl-1.5 shadow-[0_10px_26px_-18px_rgb(19_37_74/0.45)] sm:flex">
            <span
              aria-hidden="true"
              className="flex size-8 items-center justify-center rounded-full bg-[#13254a] text-xs font-semibold text-white md:size-10 md:text-sm"
            >
              {iniciales(usuario.nombre)}
            </span>
            <span className="leading-tight">
              <span className="block text-[13px] font-medium md:text-[15px]">{usuario.nombre}</span>
              <span className="block text-[11px] text-muted-foreground md:text-xs">
                {usuario.roles[0] ?? "Usuario"}
              </span>
            </span>
          </div>
          <button type="button" className={REDONDO} onClick={alSalir} aria-label="Cerrar sesión">
            <LogOut className="size-4 md:size-5" aria-hidden="true" />
          </button>
        </div>
        {buscando && (
          <Buscador
            opciones={opciones}
            className="w-full md:hidden"
            autoFocus
            alElegir={() => {
              setBuscando(false);
            }}
          />
        )}
      </div>
    </header>
  );
}
