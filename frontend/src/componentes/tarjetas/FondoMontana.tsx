import montana from "@/assets/fondo-ingreso-movil.webp";
import { cn } from "@/lib/utils";

/**
 * La montaña del ingreso teñida de azul noche, detrás de una tarjeta destacada.
 * Va dentro de un contenedor `relative isolate overflow-hidden bg-[#0f2347]`; el velo
 * deja legible el texto. `oscura` sube el velo para cifras grandes sobre la zona clara.
 */
export function FondoMontana({ oscura }: { oscura?: boolean }) {
  return (
    <>
      <img
        src={montana}
        alt=""
        aria-hidden="true"
        className="absolute inset-0 -z-20 h-full w-full object-cover object-[40%_75%] opacity-90 mix-blend-luminosity"
      />
      <div
        aria-hidden="true"
        className={cn(
          "absolute inset-0 -z-10 bg-linear-to-br from-[#0f2347] via-[#0f2347]/70 to-[#0f2347]/10",
          oscura && "to-[#0f2347]/55",
        )}
      />
    </>
  );
}
