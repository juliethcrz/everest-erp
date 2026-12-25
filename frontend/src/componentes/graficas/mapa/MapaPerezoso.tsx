import { lazy, Suspense } from "react";

import type { MapaColombia as Mapa } from "./MapaColombia";

const MapaColombia = lazy(() =>
  import("./MapaColombia").then((m) => ({ default: m.MapaColombia })),
);

/** El mapa se descarga aparte (ECharts geo, canvas y la geometría) solo cuando se muestra. */
export function MapaPerezoso(props: Parameters<typeof Mapa>[0]) {
  return (
    <Suspense
      fallback={
        <div
          aria-busy="true"
          className="h-[380px] animate-pulse rounded-[16px] bg-muted md:h-[480px]"
        />
      }
    >
      <MapaColombia {...props} />
    </Suspense>
  );
}
