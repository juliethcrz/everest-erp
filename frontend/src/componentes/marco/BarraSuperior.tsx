import { LogOut, Menu } from "lucide-react";

import type { UsuarioActual } from "@/api/generado/modelos";
import { Button } from "@/componentes/ui/button";
import { iniciales } from "@/lib/texto";

interface Props {
  usuario: UsuarioActual;
  alAbrirMenu: () => void;
  alSalir: () => void;
}

export function BarraSuperior({ usuario, alAbrirMenu, alSalir }: Props) {
  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b bg-card/95 px-4 backdrop-blur md:px-6">
      <Button
        variant="ghost"
        size="icon"
        className="lg:hidden"
        onClick={alAbrirMenu}
        aria-label="Abrir el menú"
      >
        <Menu />
      </Button>
      <div className="ml-auto flex items-center gap-3">
        <div
          aria-hidden="true"
          className="flex size-9 items-center justify-center rounded-full bg-gradient-to-br from-primary to-[#5b9bf8] text-xs font-semibold text-white"
        >
          {iniciales(usuario.nombre)}
        </div>
        <div className="hidden leading-tight sm:block">
          <p className="text-sm font-semibold">{usuario.nombre}</p>
          <p className="text-xs text-muted-foreground">{usuario.roles[0] ?? "Usuario"}</p>
        </div>
        <Button variant="ghost" size="icon" onClick={alSalir} aria-label="Cerrar sesión">
          <LogOut />
        </Button>
      </div>
    </header>
  );
}
