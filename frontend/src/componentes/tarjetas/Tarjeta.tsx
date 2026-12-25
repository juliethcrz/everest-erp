import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";

import { ErrorApi } from "@/api/errores";
import { cn } from "@/lib/utils";

interface PropsTarjeta {
  titulo?: string;
  subtitulo?: string;
  accion?: ReactNode;
  className?: string;
  children: ReactNode;
}

/** Tarjeta blanca muy redondeada del tablero, con título, subtítulo y acción a la derecha. */
export function Tarjeta({ titulo, subtitulo, accion, className, children }: PropsTarjeta) {
  return (
    <section
      className={cn(
        "flex min-w-0 flex-col rounded-[20px] tarjeta bg-card p-5 md:p-[22px]",
        className,
      )}
    >
      {titulo && (
        <header className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-[15px] font-medium">{titulo}</h2>
            {subtitulo && <p className="mt-1 text-xs text-muted-foreground">{subtitulo}</p>}
          </div>
          {accion}
        </header>
      )}
      {children}
    </section>
  );
}

/** Reparte el contenido en todo el alto de la tarjeta para que no queden huecos. */
export function Cuerpo({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn("mt-4 flex flex-1 flex-col justify-between gap-4", className)}>
      {children}
    </div>
  );
}

export function EnlacePildora({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link
      to={to}
      className="shrink-0 rounded-full bg-muted px-3 py-1.5 text-xs text-foreground transition-colors hover:bg-secondary"
    >
      {children}
    </Link>
  );
}

/** Bloques grises mientras llegan los datos, del alto aproximado del contenido real. */
export function Cargando({ className }: { className?: string }) {
  return (
    <div className={cn("mt-4 flex flex-1 flex-col gap-3", className)} aria-busy="true">
      <span className="sr-only">Cargando…</span>
      <div className="h-4 w-2/3 animate-pulse rounded-full bg-muted" />
      <div className="min-h-24 flex-1 animate-pulse rounded-2xl bg-muted" />
    </div>
  );
}

export function SinDatos({ children }: { children: ReactNode }) {
  return (
    <div className="mt-4 flex flex-1 items-center justify-center rounded-2xl bg-muted/60 p-6 text-center text-sm text-muted-foreground">
      {children}
    </div>
  );
}

export function ErrorDeCarga({ error }: { error: unknown }) {
  return (
    <SinDatos>
      <span role="alert">
        {error instanceof ErrorApi
          ? error.message
          : "No fue posible cargar la información. Verifique la conexión."}
      </span>
    </SinDatos>
  );
}

interface Mosaico {
  titulo: string;
  valor: string;
  /** Versión corta para el celular, donde el mosaico mide un tercio de la pantalla. */
  valorCorto?: string;
  tono?: "neutro" | "bueno" | "malo";
}

const FONDO_MOSAICO = {
  neutro: "bg-muted text-muted-foreground",
  bueno: "bg-exito-suave text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
  malo: "bg-destructive-suave text-[#c23030] dark:bg-destructive/15 dark:text-destructive",
} as const;

/** Franja de cifras al pie de una gráfica: «Entró / Salió / Neto», «Promedio / Mejor mes…». */
export function Mosaicos({ items }: { items: (Mosaico & { valorTono?: "malo" })[] }) {
  return (
    <dl className="grid grid-cols-3 gap-2">
      {items.map(({ titulo, valor, valorCorto, tono = "neutro", valorTono }) => (
        <div key={titulo} className={cn("min-w-0 rounded-[14px] px-3 py-2.5", FONDO_MOSAICO[tono])}>
          <dt className="text-[10px] font-semibold tracking-[0.08em] uppercase">{titulo}</dt>
          <dd
            className={cn(
              "mt-1 truncate text-base font-light text-foreground md:text-lg",
              valorTono === "malo" && "text-[#c23030] dark:text-destructive",
            )}
          >
            {valorCorto ? (
              <>
                <span className="md:hidden">{valorCorto}</span>
                <span className="hidden md:inline">{valor}</span>
              </>
            ) : (
              valor
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Leyenda de colores sobre una gráfica. */
export function Leyenda({
  items,
}: {
  items: { color: string; texto: string; forma?: "punto" | "raya" }[];
}) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
      {items.map(({ color, texto, forma }) => (
        <li key={texto} className="flex items-center gap-1.5">
          {forma === "raya" ? (
            <span className="w-3 border-t-2 border-dashed" style={{ borderColor: color }} />
          ) : (
            <span
              className={cn("size-2.5", forma === "punto" ? "rounded-full" : "rounded-[3px]")}
              style={{ background: color }}
            />
          )}
          {texto}
        </li>
      ))}
    </ul>
  );
}
