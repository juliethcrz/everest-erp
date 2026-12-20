import type * as React from "react";

import { type Fondo, useMarca } from "@/componentes/marca/useMarca";
import { cn } from "@/lib/utils";

/** La montaña de Everest: se usa mientras la empresa no suba su propio logo. */
export function MontanaEverest({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 96 46" aria-hidden="true" className={cn("fill-current", className)}>
      <path d="M0 46 L40 6 L62 28 L72 18 L96 46 L84 46 L72 32 L62 42 L58 38 L40 20 L14 46 Z" />
    </svg>
  );
}

/** El cuadro azul con la montaña: la marca por defecto mientras no haya logo propio. */
export function LogoCuadro({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "flex items-center justify-center rounded-[18px] bg-[#13254a] text-white shadow-[0_12px_26px_-12px_rgb(19_37_74/0.7)] dark:bg-[#2e7cf6]",
        className,
      )}
    >
      <MontanaEverest className="w-[64%]" />
    </div>
  );
}

interface PropsLogo {
  /** Sobre qué fondo se ve: decide cuál de las dos versiones del logo usar. */
  fondo: Fondo;
  className?: string;
  /** Lo que se muestra si la empresa no ha subido ningún logo. */
  respaldo: React.ReactNode;
}

/**
 * El logo de la empresa tal cual, sin marco ni fondo: su tamaño lo limita el contenedor y
 * conserva sus proporciones, sea redondo, cuadrado o alargado.
 */
export function LogoMarca({ fondo, className, respaldo }: PropsLogo) {
  const { logoPara, nombre } = useMarca();
  const logo = logoPara(fondo);
  if (!logo) return <>{respaldo}</>;
  return <img src={logo} alt={nombre} className={cn("h-auto w-auto object-contain", className)} />;
}

/** La marca Everest ERP completa, para la pantalla de ingreso sin logo propio. */
export function MarcaEverest({ className }: { className?: string }) {
  return (
    <div className={cn("flex w-52 flex-col items-center text-marca", className)}>
      <MontanaEverest className="h-12 w-24" />
      <p className="mt-3.5 mr-[-0.42em] font-titulo text-[31px] leading-none font-semibold tracking-[0.42em]">
        EVEREST
      </p>
      <div className="mt-3 flex w-full items-center gap-4">
        <span className="h-px flex-1 bg-current opacity-55" />
        <span className="mr-[-0.35em] font-titulo text-[15px] font-medium tracking-[0.35em]">
          ERP
        </span>
        <span className="h-px flex-1 bg-current opacity-55" />
      </div>
    </div>
  );
}
