import { ErrorDeCarga } from "@/componentes/tarjetas/Tarjeta";

export function Calculando() {
  return (
    <div aria-busy="true" className="grid grid-cols-2 gap-2.5 xl:grid-cols-3">
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="h-[74px] animate-pulse rounded-[14px] bg-muted" />
      ))}
    </div>
  );
}

export function Fallo({ error }: { error: unknown }) {
  return <ErrorDeCarga error={error} />;
}
