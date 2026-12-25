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

const ACTIVO =
  "bg-card font-medium text-foreground! shadow-[0_6px_16px_-8px_rgb(19_37_74/0.35)] hover:bg-card";

/** Barra lateral de vidrio sobre el fondo; el ítem activo es una píldora blanca. */
export function BarraLateral({ grupos, compacta, alNavegar, className }: Props) {
  const { nombre, logoPara } = useMarca();
  const tieneLogo = logoPara("claro") !== null;
  return (
    <aside
      className={cn(
        "flex h-full flex-col rounded-[26px] vidrio print:hidden",
        compacta ? "w-20 items-center" : "w-[272px]",
        className,
      )}
    >
      <div
        className={cn(
          "flex items-center gap-3",
          compacta ? "justify-center pt-6 pb-5" : "px-6 pt-8 pb-7",
        )}
      >
        {compacta ? (
          <LogoCuadro className="size-11 shadow-none" />
        ) : (
          <>
            <LogoMarca
              fondo="claro"
              className="max-h-16 max-w-[210px]"
              respaldo={<LogoCuadro className="size-12 shadow-none" />}
            />
            {!tieneLogo && (
              <div className="min-w-0">
                <p className="truncate text-[21px] font-semibold tracking-tight">{nombre}</p>
                <p className="text-[11px] text-muted-foreground">
                  Números claros, mejores decisiones.
                </p>
              </div>
            )}
          </>
        )}
      </div>
      <nav
        aria-label="Menú principal"
        className={cn("flex-1 overflow-y-auto pb-6", compacta ? "px-2" : "px-5")}
      >
        {grupos.map((grupo, i) => (
          <div
            key={grupo.titulo ?? i}
            className={cn(
              i > 0 &&
                (compacta ? "mt-3 border-t border-white/60 pt-3 dark:border-white/10" : "mt-6"),
            )}
          >
            {grupo.titulo && !compacta && (
              <p className="mb-2 px-3.5 text-[11px] font-medium tracking-wider text-[#4a5878] uppercase dark:text-muted-foreground">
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
                      "flex items-center rounded-full text-[15px] text-[#1e2a44] transition-colors hover:bg-white/50 dark:text-muted-foreground dark:hover:bg-white/5",
                      compacta ? "size-11 justify-center" : "gap-3 px-3.5 py-[11px]",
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
