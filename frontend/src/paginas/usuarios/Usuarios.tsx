import { KeyRound, MoreHorizontal, Pencil, Power, Search, UserPlus } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useState } from "react";

import { useInventarioListarSedes } from "@/api/generado/inventario/inventario";
import type { UsuarioSalida } from "@/api/generado/modelos";
import { useUsuariosListarUsuarios } from "@/api/generado/usuarios/usuarios";
import {
  Cargando,
  ErrorDeCarga,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { iniciales } from "@/lib/texto";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";
import { useSesion } from "@/sesion/useSesion";

import { CambiarEstado, FormularioUsuario, RestablecerContrasena } from "./Dialogos";
import { Roles } from "./Roles";
import { ultimoAcceso } from "./textos";

type Seccion = "usuarios" | "roles";
type Filtro = "todos" | "activos" | "inactivos";
type Dialogo =
  | { tipo: "crear" }
  | { tipo: "editar"; usuario: UsuarioSalida }
  | { tipo: "clave"; usuario: UsuarioSalida }
  | { tipo: "estado"; usuario: UsuarioSalida };

const CHIP_ACTIVO = "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]";

/** Usuarios del sistema: acceso, roles y sede de cada persona. */
export function Usuarios() {
  const { usuario: yo } = useSesion();
  const [seccion, setSeccion] = useState<Seccion>("usuarios");
  const [texto, setTexto] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [dialogo, setDialogo] = useState<Dialogo | null>(null);
  const [ahora] = useState(() => Date.now());
  const buscar = useDemorado(texto.trim());
  const lista = useUsuariosListarUsuarios(
    { ...(buscar && { buscar }), limite: 100 },
    { query: { placeholderData: (p) => p } },
  );
  const sedes = useInventarioListarSedes();
  const todos = lista.data?.elementos ?? [];
  const visibles = todos.filter((u) =>
    filtro === "todos" ? true : filtro === "activos" ? u.activo : !u.activo,
  );
  const activos = todos.filter((u) => u.activo).length;
  const sinIngreso = todos.filter(
    (u) =>
      u.activo &&
      (!u.ultimo_acceso || ahora - new Date(u.ultimo_acceso).getTime() > 30 * 86_400_000),
  ).length;
  const sede = (id: string | null) =>
    id ? (sedes.data?.find((s) => s.id === id)?.nombre ?? "—") : "Todas las sedes";
  const cerrar = () => {
    setDialogo(null);
  };

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Usuarios
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            Accesos al sistema, roles y sede de cada persona. Cada cambio queda en la bitácora.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setDialogo({ tipo: "crear" });
          }}
          className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 md:self-auto dark:bg-white dark:text-[#0e0f11]"
        >
          <UserPlus className="size-4" aria-hidden="true" />
          Nuevo usuario
        </button>
      </div>

      <Tarjeta>
        <Mosaicos
          items={[
            { titulo: "Usuarios activos", valor: String(activos) },
            { titulo: "Inactivos", valor: String(todos.length - activos) },
            {
              titulo: "Sin ingresar en 30 días",
              valor: String(sinIngreso),
              ...(sinIngreso > 0 && { valorTono: "malo" as const }),
            },
          ]}
        />
      </Tarjeta>

      <div
        role="tablist"
        aria-label="Secciones de usuarios"
        className="flex gap-0.5 self-start rounded-full bg-muted p-1"
      >
        {(
          [
            ["usuarios", "Usuarios"],
            ["roles", "Roles y permisos"],
          ] as const
        ).map(([clave, nombre]) => (
          <button
            key={clave}
            type="button"
            role="tab"
            aria-selected={seccion === clave}
            onClick={() => {
              setSeccion(clave);
            }}
            className={cn(
              "h-9 rounded-full px-4 text-[13px] whitespace-nowrap text-muted-foreground",
              seccion === clave && "bg-card font-medium text-foreground shadow-1",
            )}
          >
            {nombre}
          </button>
        ))}
      </div>

      {seccion === "roles" ? (
        <Roles />
      ) : (
        <Tarjeta titulo="Usuarios del sistema" subtitulo={`${String(todos.length)} registrados`}>
          <div className="mt-4 flex flex-col gap-2 md:flex-row md:items-center">
            <label className="flex h-10 w-full items-center gap-2 rounded-full border bg-background px-4 text-sm md:flex-1">
              <Search className="size-4 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">Buscar usuario</span>
              <input
                value={texto}
                onChange={(e) => {
                  setTexto(e.target.value);
                }}
                placeholder="Buscar por nombre o correo…"
                className="min-w-0 flex-1 bg-transparent outline-none"
              />
            </label>
            <div className="flex gap-0.5 self-start rounded-full bg-muted p-1">
              {(
                [
                  ["todos", "Todos"],
                  ["activos", "Activos"],
                  ["inactivos", "Inactivos"],
                ] as const
              ).map(([clave, nombre]) => (
                <button
                  key={clave}
                  type="button"
                  aria-pressed={filtro === clave}
                  onClick={() => {
                    setFiltro(clave);
                  }}
                  className={cn(
                    "h-8 rounded-full px-3.5 text-xs text-muted-foreground",
                    filtro === clave && "bg-card font-medium text-foreground shadow-1",
                  )}
                >
                  {nombre}
                </button>
              ))}
            </div>
          </div>
          {lista.isPending ? (
            <Cargando />
          ) : !lista.data ? (
            <ErrorDeCarga error={lista.error} />
          ) : visibles.length === 0 ? (
            <SinDatos>No hay usuarios con ese criterio.</SinDatos>
          ) : (
            <ul className="mt-3">
              {visibles.map((u) => {
                const propio = u.id === yo?.id;
                return (
                  <li
                    key={u.id}
                    className={cn(
                      "grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 border-t py-3 md:grid-cols-[auto_minmax(0,2.2fr)_minmax(0,2fr)_minmax(0,1.2fr)_minmax(0,1fr)_auto_auto]",
                      !u.activo && "opacity-60",
                    )}
                  >
                    <span
                      aria-hidden="true"
                      className="flex size-9 items-center justify-center rounded-full bg-[#0f2347] text-xs font-medium text-white dark:bg-[#2563d9]"
                    >
                      {iniciales(u.nombre)}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm">
                        {u.nombre}
                        {propio && (
                          <span className="ml-1.5 text-[11px] text-muted-foreground">(usted)</span>
                        )}
                      </p>
                      <p className="truncate text-xs text-muted-foreground">{u.correo}</p>
                      <p className="mt-1 flex flex-wrap gap-1 md:hidden">
                        {u.roles.map((r) => (
                          <span key={r} className="rounded-full bg-muted px-2 py-0.5 text-[11px]">
                            {r}
                          </span>
                        ))}
                      </p>
                    </div>
                    <p className="hidden flex-wrap gap-1 md:flex">
                      {u.roles.map((r) => (
                        <span key={r} className="rounded-full bg-muted px-2 py-0.5 text-[11px]">
                          {r}
                        </span>
                      ))}
                    </p>
                    <p className="hidden text-xs text-muted-foreground md:block">
                      {sede(u.sede_id)}
                    </p>
                    <p className="hidden text-xs text-muted-foreground md:block">
                      {ultimoAcceso(u.ultimo_acceso)}
                    </p>
                    <span
                      className={cn(
                        "hidden rounded-full px-2 py-0.5 text-[11px] font-medium md:inline",
                        u.activo ? CHIP_ACTIVO : "bg-muted text-muted-foreground",
                      )}
                    >
                      {u.activo ? "Activo" : "Inactivo"}
                    </span>
                    <DropdownMenu.Root>
                      <DropdownMenu.Trigger
                        aria-label={`Acciones de ${u.nombre}`}
                        className="inline-flex size-9 items-center justify-center rounded-full hover:bg-muted"
                      >
                        <MoreHorizontal className="size-4" aria-hidden="true" />
                      </DropdownMenu.Trigger>
                      <DropdownMenu.Portal>
                        <DropdownMenu.Content
                          align="end"
                          className="z-50 min-w-52 rounded-xl border bg-card p-1 text-sm shadow-3"
                        >
                          <DropdownMenu.Item
                            onSelect={() => {
                              setDialogo({ tipo: "editar", usuario: u });
                            }}
                            className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 outline-none data-highlighted:bg-muted"
                          >
                            <Pencil className="size-4" aria-hidden="true" />
                            Editar nombre, sede y roles
                          </DropdownMenu.Item>
                          <DropdownMenu.Item
                            disabled={!u.activo}
                            onSelect={() => {
                              setDialogo({ tipo: "clave", usuario: u });
                            }}
                            className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 outline-none data-disabled:opacity-40 data-highlighted:bg-muted"
                          >
                            <KeyRound className="size-4" aria-hidden="true" />
                            Restablecer contraseña
                          </DropdownMenu.Item>
                          <DropdownMenu.Item
                            disabled={propio}
                            onSelect={() => {
                              setDialogo({ tipo: "estado", usuario: u });
                            }}
                            className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-[#c23030] outline-none data-disabled:opacity-40 data-highlighted:bg-muted dark:text-[#f19a9a]"
                          >
                            <Power className="size-4" aria-hidden="true" />
                            {u.activo ? "Desactivar acceso" : "Reactivar acceso"}
                          </DropdownMenu.Item>
                        </DropdownMenu.Content>
                      </DropdownMenu.Portal>
                    </DropdownMenu.Root>
                  </li>
                );
              })}
            </ul>
          )}
        </Tarjeta>
      )}

      {dialogo?.tipo === "crear" && <FormularioUsuario alCerrar={cerrar} />}
      {dialogo?.tipo === "editar" && (
        <FormularioUsuario usuario={dialogo.usuario} alCerrar={cerrar} />
      )}
      {dialogo?.tipo === "clave" && (
        <RestablecerContrasena usuario={dialogo.usuario} alCerrar={cerrar} />
      )}
      {dialogo?.tipo === "estado" && <CambiarEstado usuario={dialogo.usuario} alCerrar={cerrar} />}
    </div>
  );
}
