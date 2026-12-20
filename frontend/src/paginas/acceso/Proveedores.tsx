import { useState } from "react";
import { toast } from "sonner";

// Los logos oficiales van en frontend/public/marcas/ con estos nombres (SVG o PNG).
// Mientras no estén, el botón muestra el nombre del proveedor
const PROVEEDORES = [
  { clave: "google", nombre: "Google" },
  { clave: "microsoft", nombre: "Microsoft" },
  { clave: "apple", nombre: "Apple" },
] as const;

function BotonProveedor({ clave, nombre }: { clave: string; nombre: string }) {
  const [sinLogo, setSinLogo] = useState(false);
  return (
    <button
      type="button"
      aria-label={`Continuar con ${nombre} (próximamente)`}
      onClick={() => {
        toast.info(`Ingresar con ${nombre} llega en una próxima versión.`);
      }}
      className="flex size-[52px] items-center justify-center rounded-full bg-white/80 shadow-[0_4px_12px_-6px_rgb(19_37_74/0.35)] transition outline-none hover:bg-white focus-visible:ring-2 focus-visible:ring-enlace/50 dark:bg-white/10 dark:hover:bg-white/15"
    >
      {sinLogo ? (
        <span className="text-[10px] font-medium text-marca-texto">{nombre}</span>
      ) : (
        <img
          src={`/marcas/${clave}.svg`}
          alt=""
          className="size-[26px] object-contain"
          onError={() => {
            setSinLogo(true);
          }}
        />
      )}
    </button>
  );
}

export function Proveedores() {
  return (
    <div>
      <div className="flex items-center gap-4 text-sm text-marca-texto">
        <span className="h-px flex-1 bg-marca/20" />o continúa con
        <span className="h-px flex-1 bg-marca/20" />
      </div>
      <div className="mt-3.5 flex justify-center gap-5">
        {PROVEEDORES.map((p) => (
          <BotonProveedor key={p.clave} {...p} />
        ))}
      </div>
    </div>
  );
}
