import { useState } from "react";
import { toast } from "sonner";

// Los logos van en frontend/public/marcas/ con estos nombres, en SVG o en PNG. Se busca
// primero el SVG y luego el PNG; si no hay ninguno, el botón muestra el nombre
const FORMATOS = ["svg", "png"] as const;
const PROVEEDORES = [
  { clave: "google", nombre: "Google" },
  { clave: "microsoft", nombre: "Microsoft" },
  { clave: "apple", nombre: "Apple" },
] as const;

function BotonProveedor({ clave, nombre }: { clave: string; nombre: string }) {
  const [intento, setIntento] = useState(0);
  const formato = FORMATOS[intento];
  return (
    <button
      type="button"
      aria-label={`Continuar con ${nombre} (próximamente)`}
      onClick={() => {
        toast.info(`El ingreso con ${nombre} estará disponible en una próxima versión.`);
      }}
      className="flex size-[52px] items-center justify-center rounded-full bg-white/80 shadow-[0_4px_12px_-6px_rgb(19_37_74/0.35)] transition outline-none hover:bg-white focus-visible:ring-2 focus-visible:ring-enlace/50 dark:bg-white/90 dark:hover:bg-white"
    >
      {formato === undefined ? (
        <span className="text-[10px] font-medium text-marca-texto">{nombre}</span>
      ) : (
        <img
          src={`/marcas/${clave}.${formato}`}
          alt=""
          className="size-[26px] object-contain"
          onError={() => {
            setIntento((i) => i + 1);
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
