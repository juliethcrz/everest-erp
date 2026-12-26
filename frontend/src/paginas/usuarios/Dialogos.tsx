import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, RefreshCw } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useInventarioListarSedes } from "@/api/generado/inventario/inventario";
import type { UsuarioSalida } from "@/api/generado/modelos";
import {
  useUsuariosListarRoles,
  usuariosActivarUsuario,
  usuariosActualizarUsuario,
  usuariosCrearUsuario,
  usuariosDesactivarUsuario,
  usuariosRestablecerContrasena,
} from "@/api/generado/usuarios/usuarios";
import { BOTON_PRIMARIO, BOTON_SECUNDARIO, CAMPO, Ventana } from "@/componentes/ui/Ventana";
import { cn } from "@/lib/utils";

import { contrasenaTemporal } from "./textos";

const PATRON_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function useListo(alCerrar: () => void) {
  const consultas = useQueryClient();
  return () => {
    void consultas.invalidateQueries({ queryKey: ["/api/usuarios"] });
    alCerrar();
  };
}

const fallo = (texto: string) => (e: unknown) => {
  toast.error(e instanceof ErrorApi ? e.message : texto);
};

/** La contraseña temporal a la vista, con botón para copiarla y para generar otra. */
function ClaveTemporal({ clave, alCambiar }: { clave: string; alCambiar: (c: string) => void }) {
  const [copiada, setCopiada] = useState(false);
  return (
    <div className="grid gap-1.5 text-[13px] font-medium">
      Contraseña temporal
      <div className="flex gap-2">
        <code className="flex h-10 min-w-0 flex-1 items-center rounded-lg border bg-muted px-3 font-mono text-sm font-normal tracking-wide">
          {clave}
        </code>
        <button
          type="button"
          aria-label="Copiar contraseña"
          onClick={() => {
            void navigator.clipboard.writeText(clave).then(() => {
              setCopiada(true);
            });
          }}
          className="inline-flex size-10 items-center justify-center rounded-lg border hover:bg-muted"
        >
          {copiada ? <Check className="size-4" /> : <Copy className="size-4" />}
        </button>
        <button
          type="button"
          aria-label="Generar otra contraseña"
          onClick={() => {
            alCambiar(contrasenaTemporal());
            setCopiada(false);
          }}
          className="inline-flex size-10 items-center justify-center rounded-lg border hover:bg-muted"
        >
          <RefreshCw className="size-4" />
        </button>
      </div>
      <span className="text-[11px] font-normal text-muted-foreground">
        Entréguela por un canal privado. El sistema exige cambiarla en el primer ingreso.
      </span>
    </div>
  );
}

/** Crear un usuario o cambiar su nombre, sede y roles. */
export function FormularioUsuario({
  usuario,
  alCerrar,
}: {
  usuario?: UsuarioSalida;
  alCerrar: () => void;
}) {
  const roles = useUsuariosListarRoles();
  const sedes = useInventarioListarSedes();
  const [correo, setCorreo] = useState(usuario?.correo ?? "");
  const [nombre, setNombre] = useState(usuario?.nombre ?? "");
  const [sede, setSede] = useState(usuario?.sede_id ?? "");
  const [elegidos, setElegidos] = useState<string[] | null>(null);
  const [clave, setClave] = useState(contrasenaTemporal);
  // Los roles del usuario llegan por nombre; se traducen a id cuando cargan
  const actuales =
    elegidos ??
    (roles.data ?? []).filter((r) => usuario?.roles.includes(r.nombre)).map((r) => r.id);
  const listo = useListo(alCerrar);
  const guardar = useMutation({
    mutationFn: () =>
      usuario
        ? usuariosActualizarUsuario(usuario.id, {
            nombre: nombre.trim(),
            sede_id: sede || null,
            roles: actuales,
          })
        : usuariosCrearUsuario({
            correo: correo.trim(),
            nombre: nombre.trim(),
            contrasena: clave,
            sede_id: sede || null,
            roles: actuales,
          }),
    onSuccess: (u) => {
      toast.success(usuario ? `${u.nombre}: cambios guardados` : `${u.nombre} ya puede ingresar`);
      listo();
    },
    onError: fallo("No fue posible guardar el usuario"),
  });
  const valido =
    nombre.trim().length >= 2 &&
    actuales.length > 0 &&
    (usuario || PATRON_CORREO.test(correo.trim()));

  return (
    <Ventana
      titulo={usuario ? `Editar a ${usuario.nombre}` : "Nuevo usuario"}
      descripcion={
        usuario
          ? usuario.correo
          : "La persona ingresa con su correo y la contraseña temporal, que debe cambiar al entrar."
      }
      alCerrar={alCerrar}
      pie={
        <>
          <button type="button" onClick={alCerrar} className={BOTON_SECUNDARIO}>
            Cancelar
          </button>
          <button
            type="button"
            disabled={!valido || guardar.isPending}
            onClick={() => {
              guardar.mutate();
            }}
            className={BOTON_PRIMARIO}
          >
            {usuario ? "Guardar cambios" : "Crear usuario"}
          </button>
        </>
      }
    >
      <div className="grid gap-4">
        {!usuario && (
          <label className="grid gap-1.5 text-[13px] font-medium">
            Correo
            <input
              type="email"
              value={correo}
              onChange={(e) => {
                setCorreo(e.target.value);
              }}
              placeholder="nombre@everest.co"
              className={CAMPO}
            />
          </label>
        )}
        <label className="grid gap-1.5 text-[13px] font-medium">
          Nombre completo
          <input
            value={nombre}
            onChange={(e) => {
              setNombre(e.target.value);
            }}
            className={CAMPO}
          />
        </label>
        <label className="grid gap-1.5 text-[13px] font-medium">
          Sede
          <select
            value={sede}
            onChange={(e) => {
              setSede(e.target.value);
            }}
            className={CAMPO}
          >
            <option value="">Todas las sedes</option>
            {sedes.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="grid gap-1.5">
          <legend className="mb-1.5 text-[13px] font-medium">Roles</legend>
          {roles.data?.map((r) => {
            const marcado = actuales.includes(r.id);
            return (
              <label
                key={r.id}
                className={cn(
                  "flex cursor-pointer items-start gap-3 rounded-[12px] border px-3 py-2.5 text-[13px]",
                  marcado && "border-[#2e7cf6] bg-[#eef4fe] dark:bg-[#2563d9]/15",
                )}
              >
                <input
                  type="checkbox"
                  checked={marcado}
                  onChange={() => {
                    setElegidos(marcado ? actuales.filter((x) => x !== r.id) : [...actuales, r.id]);
                  }}
                  className="mt-0.5"
                />
                <span>
                  <span className="font-medium">{r.nombre}</span>
                  <span className="block text-[11px] text-muted-foreground">
                    {r.descripcion ?? `${String(r.permisos.length)} permisos`}
                  </span>
                </span>
              </label>
            );
          })}
        </fieldset>
        {!usuario && <ClaveTemporal clave={clave} alCambiar={setClave} />}
      </div>
    </Ventana>
  );
}

/** Asigna una contraseña temporal; el usuario debe cambiarla al ingresar. */
export function RestablecerContrasena({
  usuario,
  alCerrar,
}: {
  usuario: UsuarioSalida;
  alCerrar: () => void;
}) {
  const [clave, setClave] = useState(contrasenaTemporal);
  const listo = useListo(alCerrar);
  const guardar = useMutation({
    mutationFn: () => usuariosRestablecerContrasena(usuario.id, { contrasena: clave }),
    onSuccess: () => {
      toast.success(`Contraseña temporal asignada a ${usuario.nombre}`);
      listo();
    },
    onError: fallo("No fue posible restablecer la contraseña"),
  });
  return (
    <Ventana
      titulo="Restablecer contraseña"
      descripcion={`${usuario.nombre} deberá cambiarla en su próximo ingreso. Las sesiones abiertas se cierran.`}
      ancho="sm"
      alCerrar={alCerrar}
      pie={
        <>
          <button type="button" onClick={alCerrar} className={BOTON_SECUNDARIO}>
            Cancelar
          </button>
          <button
            type="button"
            disabled={guardar.isPending}
            onClick={() => {
              guardar.mutate();
            }}
            className={BOTON_PRIMARIO}
          >
            Asignar contraseña
          </button>
        </>
      }
    >
      <ClaveTemporal clave={clave} alCambiar={setClave} />
    </Ventana>
  );
}

/** Quita o devuelve el acceso. El usuario no se borra: su historial sigue en la bitácora. */
export function CambiarEstado({
  usuario,
  alCerrar,
}: {
  usuario: UsuarioSalida;
  alCerrar: () => void;
}) {
  const listo = useListo(alCerrar);
  const desactivar = usuario.activo;
  const guardar = useMutation({
    mutationFn: () =>
      desactivar ? usuariosDesactivarUsuario(usuario.id) : usuariosActivarUsuario(usuario.id),
    onSuccess: () => {
      toast.success(
        desactivar
          ? `${usuario.nombre} ya no puede ingresar`
          : `${usuario.nombre} recuperó el acceso`,
      );
      listo();
    },
    onError: fallo("No fue posible cambiar el acceso"),
  });
  return (
    <Ventana
      titulo={desactivar ? `Desactivar a ${usuario.nombre}` : `Reactivar a ${usuario.nombre}`}
      descripcion={
        desactivar
          ? "Pierde el acceso de inmediato y se cierran sus sesiones. Sus registros y su historial se conservan."
          : "Vuelve a ingresar con su contraseña actual y los roles que tenía."
      }
      ancho="sm"
      alCerrar={alCerrar}
      pie={
        <>
          <button type="button" onClick={alCerrar} className={BOTON_SECUNDARIO}>
            Cancelar
          </button>
          <button
            type="button"
            disabled={guardar.isPending}
            onClick={() => {
              guardar.mutate();
            }}
            className={cn(
              BOTON_PRIMARIO,
              desactivar && "bg-[#c23030] dark:bg-[#c23030] dark:text-white",
            )}
          >
            {desactivar ? "Desactivar acceso" : "Reactivar acceso"}
          </button>
        </>
      }
    >
      <p className="text-[13px]">
        {usuario.correo} · {usuario.roles.join(", ")}
      </p>
    </Ventana>
  );
}
