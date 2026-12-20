import { useMarca } from "@/componentes/marca/useMarca";
import { cn } from "@/lib/utils";

/** La montaña de Everest: se usa mientras la empresa no suba su propio logo. */
export function MontanaEverest({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 96 46" aria-hidden="true" className={cn("fill-current", className)}>
      <path d="M0 46 L40 6 L62 28 L72 18 L96 46 L84 46 L72 32 L62 42 L58 38 L40 20 L14 46 Z" />
    </svg>
  );
}

/** Logo grande de la pantalla de ingreso: el de la empresa o la marca Everest ERP. */
export function LogoCompleto({ className }: { className?: string }) {
  const { logo, nombre } = useMarca();
  if (logo) {
    return (
      <img src={logo} alt={nombre} className={cn("max-h-28 w-auto object-contain", className)} />
    );
  }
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

/** El cuadro del logo en la tarjeta de ingreso y en la barra lateral. */
export function LogoCuadro({ className }: { className?: string }) {
  const { logo, nombre } = useMarca();
  return (
    <div
      className={cn(
        "flex items-center justify-center overflow-hidden rounded-[18px]",
        // El logo propio se muestra tal cual, sin marco ni relleno: así no parece un recorte
        logo
          ? "drop-shadow-[0_10px_18px_rgb(11_18_32/0.35)]"
          : "bg-[#13254a] text-white shadow-[0_12px_26px_-12px_rgb(19_37_74/0.7)] dark:bg-[#2e7cf6]",
        className,
      )}
    >
      {logo ? (
        <img src={logo} alt={nombre} className="size-full rounded-[inherit] object-contain" />
      ) : (
        <MontanaEverest className="w-[64%]" />
      )}
    </div>
  );
}
