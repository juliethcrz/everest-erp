import { ShieldCheck } from "lucide-react";

import {
  useUsuariosListarPermisos,
  useUsuariosListarRoles,
} from "@/api/generado/usuarios/usuarios";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";

import { MODULO, moduloDe } from "./textos";

/** Qué puede hacer cada rol, agrupado por módulo. Los roles del sistema no se editan. */
export function Roles() {
  const roles = useUsuariosListarRoles();
  const permisos = useUsuariosListarPermisos();
  const descripcion = Object.fromEntries(
    (permisos.data ?? []).map((p) => [p.codigo, p.descripcion]),
  );
  if (roles.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!roles.data)
    return (
      <Tarjeta>
        <ErrorDeCarga error={roles.error} />
      </Tarjeta>
    );
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:gap-4">
      {roles.data.map((r) => {
        const modulos = new Map<string, string[]>();
        for (const p of r.permisos)
          modulos.set(moduloDe(p), [...(modulos.get(moduloDe(p)) ?? []), p]);
        return (
          <Tarjeta
            key={r.id}
            titulo={r.nombre}
            subtitulo={`${r.descripcion ?? "Rol personalizado"} · ${String(r.permisos.length)} permisos`}
            accion={
              r.es_del_sistema ? (
                <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                  <ShieldCheck className="size-3" aria-hidden="true" />
                  Del sistema
                </span>
              ) : undefined
            }
          >
            <dl className="mt-3">
              {[...modulos].map(([modulo, lista]) => (
                <div key={modulo} className="border-t py-2 text-[13px]">
                  <dt className="font-medium">{MODULO[modulo] ?? modulo}</dt>
                  <dd className="mt-0.5 text-xs text-muted-foreground">
                    {lista.map((p) => descripcion[p] ?? p).join(" · ")}
                  </dd>
                </div>
              ))}
            </dl>
          </Tarjeta>
        );
      })}
    </div>
  );
}
