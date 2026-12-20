import { LogOut, Moon, Sun } from "lucide-react";

import type { UsuarioActual } from "@/api/generado/modelos";
import { LogoCuadro } from "@/componentes/marca/LogoEmpresa";
import { useMarca } from "@/componentes/marca/useMarca";
import { cambiarTema, useTema } from "@/lib/tema";
import { iniciales } from "@/lib/texto";

interface Props {
  usuario: UsuarioActual;
  alSalir: () => void;
}

const REDONDO =
  "flex size-10 shrink-0 items-center justify-center rounded-full border bg-card transition-colors hover:bg-muted";

export function BarraSuperior({ usuario, alSalir }: Props) {
  const { nombre } = useMarca();
  const tema = useTema();
  const oscuro = tema === "oscuro";
  return (
    <header className="flex items-center gap-3 px-4 py-3 max-md:rounded-none max-md:border-x-0 max-md:border-t-0 max-md:vidrio md:px-6 md:pt-5 md:pb-0 xl:px-8 print:hidden">
      <div className="flex min-w-0 items-center gap-2.5 md:hidden">
        <LogoCuadro className="size-9 shadow-none" />
        <p className="truncate text-[17px] font-semibold">{nombre}</p>
      </div>
      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          className={REDONDO}
          onClick={() => {
            cambiarTema(oscuro ? "claro" : "oscuro");
          }}
          aria-label={oscuro ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
        >
          {oscuro ? (
            <Sun className="size-4" aria-hidden="true" />
          ) : (
            <Moon className="size-4" aria-hidden="true" />
          )}
        </button>
        <div className="hidden items-center gap-2.5 rounded-full border bg-card py-1 pr-3 pl-1 sm:flex">
          <span
            aria-hidden="true"
            className="flex size-8 items-center justify-center rounded-full bg-[#13254a] text-xs font-semibold text-white"
          >
            {iniciales(usuario.nombre)}
          </span>
          <span className="leading-tight">
            <span className="block text-[13px] font-medium">{usuario.nombre}</span>
            <span className="block text-[11px] text-muted-foreground">
              {usuario.roles[0] ?? "Usuario"}
            </span>
          </span>
        </div>
        <button type="button" className={REDONDO} onClick={alSalir} aria-label="Cerrar sesión">
          <LogOut className="size-4" aria-hidden="true" />
        </button>
      </div>
    </header>
  );
}
