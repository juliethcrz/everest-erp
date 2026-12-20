import { Link } from "@tanstack/react-router";

import { LogoCuadro, LogoMarca } from "@/componentes/marca/LogoEmpresa";
import { useMarca } from "@/componentes/marca/useMarca";
import type { GrupoMenu } from "@/navegacion/menu";
import { cn } from "@/lib/utils";

interface Props {
  grupos: GrupoMenu[];
  /** Solo íconos: la franja de la tablet. */
  compacta?: boolean;
  alNavegar?: () => void;
  className?: string;
}

const ACTIVO = "bg-card font-medium text-foreground! shadow-1 hover:bg-card";

/** Barra lateral clara; el ítem activo es una píldora blanca. */
export function BarraLateral({ grupos, compacta, alNavegar, className }: Props) {
  const { nombre, logoPara } = useMarca();
  const tieneLogo = logoPara("claro") !== null;
  return (
    <aside
      className={cn(
        "flex h-full flex-col border-r bg-barra-clara print:hidden",
        compacta ? "w-[76px] items-center" : "w-[232px]",
        className,
      )}
    >
      <div
        className={cn(
          "flex items-center gap-2.5",
          compacta ? "justify-center pt-6 pb-5" : "px-6 pt-7 pb-6",
        )}
      >
        {compacta ? (
          <LogoCuadro className="size-9 shadow-none" />
        ) : (
          <>
            <LogoMarca
              fondo="claro"
              className="max-h-14 max-w-[180px]"
              respaldo={<LogoCuadro className="size-9 shadow-none" />}
            />
            {!tieneLogo && (
              <div className="min-w-0">
                <p className="truncate text-[17px] font-semibold">{nombre}</p>
                <p className="text-[11px] text-muted-foreground">Números claros. Decide mejor.</p>
              </div>
            )}
          </>
        )}
      </div>
      <nav
        aria-label="Menú principal"
        className={cn("flex-1 overflow-y-auto pb-6", compacta ? "px-2" : "px-4")}
      >
        {grupos.map((grupo, i) => (
          <div
            key={grupo.titulo ?? i}
            className={cn(i > 0 && (compacta ? "mt-3 border-t pt-3" : "mt-6"))}
          >
            {grupo.titulo && !compacta && (
              <p className="mb-2 px-3 text-[11px] font-medium tracking-wider text-muted-foreground uppercase">
                {grupo.titulo}
              </p>
            )}
            <ul className={cn("space-y-1", compacta && "flex flex-col items-center")}>
              {grupo.opciones.map(({ ruta, titulo, icono: Icono }) => (
                <li key={ruta}>
                  <Link
                    to={ruta}
                    onClick={alNavegar}
                    title={compacta ? titulo : undefined}
                    aria-label={compacta ? titulo : undefined}
                    activeOptions={{ exact: ruta === "/" }}
                    className={cn(
                      "flex items-center rounded-full text-sm text-[#2b2d31] transition-colors hover:bg-black/5 dark:text-muted-foreground dark:hover:bg-white/5",
                      compacta ? "size-11 justify-center" : "gap-3 px-3 py-2.5",
                    )}
                    activeProps={{ className: ACTIVO }}
                  >
                    <Icono className="size-[17px] shrink-0" aria-hidden="true" />
                    {!compacta && titulo}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </aside>
  );
}
