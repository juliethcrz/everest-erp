import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import type { ProveedorSalida, TipoDocumento } from "@/api/generado/modelos";
import {
  tercerosActualizarProveedor,
  tercerosCrearProveedor,
} from "@/api/generado/proveedores/proveedores";
import { useTerritorioListarMunicipios } from "@/api/generado/territorio/territorio";
import { BOTON_PRIMARIO, BOTON_SECUNDARIO, CAMPO, Ventana } from "@/componentes/ui/Ventana";
import { useDemorado } from "@/lib/useDemorado";

const TIPOS: { tipo: TipoDocumento; nombre: string }[] = [
  { tipo: "NIT", nombre: "NIT" },
  { tipo: "CC", nombre: "Cédula de ciudadanía" },
  { tipo: "CE", nombre: "Cédula de extranjería" },
  { tipo: "PASAPORTE", nombre: "Pasaporte" },
  { tipo: "SIN_IDENTIFICAR", nombre: "Sin documento" },
];

/** Crear un proveedor o actualizar su contacto y sus condiciones de crédito. */
export function FormularioProveedor({
  proveedor,
  alCerrar,
}: {
  proveedor?: ProveedorSalida;
  alCerrar: () => void;
}) {
  const [nombre, setNombre] = useState(proveedor?.nombre ?? "");
  const [tipo, setTipo] = useState<TipoDocumento>(proveedor?.tipo_documento ?? "NIT");
  const [documento, setDocumento] = useState(proveedor?.numero_documento ?? "");
  const [celular, setCelular] = useState(proveedor?.celular ?? "");
  const [correo, setCorreo] = useState(proveedor?.correo ?? "");
  const [direccion, setDireccion] = useState(proveedor?.direccion ?? "");
  const [municipio, setMunicipio] = useState(proveedor?.ubicacion?.municipio_codigo ?? "");
  const [lugar, setLugar] = useState(proveedor?.ubicacion?.municipio ?? "");
  const [dias, setDias] = useState(proveedor?.dias_credito ?? 0);
  const buscar = useDemorado(lugar.trim(), 250);
  const municipios = useTerritorioListarMunicipios(
    { buscar, limite: 8 },
    { query: { enabled: buscar.length >= 2 && !municipio } },
  );
  const consultas = useQueryClient();
  const contacto = {
    celular: celular.trim() || null,
    correo: correo.trim() || null,
    direccion: direccion.trim() || null,
    municipio_codigo: municipio || null,
    dias_credito: dias,
  };
  const guardar = useMutation({
    mutationFn: () =>
      proveedor
        ? tercerosActualizarProveedor(proveedor.id, { nombre: nombre.trim(), ...contacto })
        : tercerosCrearProveedor({
            nombre: nombre.trim(),
            tipo_documento: tipo,
            numero_documento: tipo === "SIN_IDENTIFICAR" ? null : documento.trim() || null,
            ...contacto,
          }),
    onSuccess: (p) => {
      toast.success(proveedor ? `${p.nombre}: datos actualizados` : `${p.nombre} quedó registrado`);
      void consultas.invalidateQueries({ queryKey: ["/api/proveedores"] });
      alCerrar();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible guardar el proveedor");
    },
  });
  const celularValido = celular.trim() === "" || /^3\d{9}$/.test(celular.replace(/\D/g, ""));
  const documentoValido =
    proveedor || tipo === "SIN_IDENTIFICAR" || /^[0-9A-Za-z-]{3,20}$/.test(documento.trim());
  const valido = nombre.trim().length >= 2 && celularValido && documentoValido;

  return (
    <Ventana
      titulo={proveedor ? `Editar ${proveedor.nombre}` : "Nuevo proveedor"}
      descripcion="Datos de contacto y plazo de crédito que otorga el proveedor."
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
            {proveedor ? "Guardar cambios" : "Registrar proveedor"}
          </button>
        </>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid gap-1.5 text-[13px] font-medium sm:col-span-2">
          Razón social o nombre
          <input
            value={nombre}
            onChange={(e) => {
              setNombre(e.target.value);
            }}
            className={CAMPO}
          />
        </label>
        {!proveedor && (
          <>
            <label className="grid gap-1.5 text-[13px] font-medium">
              Tipo de documento
              <select
                value={tipo}
                onChange={(e) => {
                  setTipo(e.target.value as TipoDocumento);
                }}
                className={CAMPO}
              >
                {TIPOS.map((t) => (
                  <option key={t.tipo} value={t.tipo}>
                    {t.nombre}
                  </option>
                ))}
              </select>
            </label>
            <label className="grid gap-1.5 text-[13px] font-medium">
              Número de documento
              <input
                value={documento}
                disabled={tipo === "SIN_IDENTIFICAR"}
                placeholder={tipo === "NIT" ? "900123456-1" : ""}
                onChange={(e) => {
                  setDocumento(e.target.value);
                }}
                className={CAMPO}
              />
            </label>
          </>
        )}
        <label className="grid gap-1.5 text-[13px] font-medium">
          Celular
          <input
            inputMode="numeric"
            value={celular}
            placeholder="3001234567"
            onChange={(e) => {
              setCelular(e.target.value.replace(/\D/g, "").slice(0, 10));
            }}
            className={CAMPO}
          />
          {!celularValido && (
            <span className="text-[11px] font-normal text-destructive">
              10 dígitos, inicia en 3.
            </span>
          )}
        </label>
        <label className="grid gap-1.5 text-[13px] font-medium">
          Correo
          <input
            type="email"
            value={correo}
            onChange={(e) => {
              setCorreo(e.target.value);
            }}
            className={CAMPO}
          />
        </label>
        <label className="grid gap-1.5 text-[13px] font-medium sm:col-span-2">
          Dirección
          <input
            value={direccion}
            placeholder="Cra. 10 # 10-20, San Victorino"
            onChange={(e) => {
              setDireccion(e.target.value);
            }}
            className={CAMPO}
          />
        </label>
        <div className="relative grid gap-1.5 text-[13px] font-medium">
          <label htmlFor="municipio-proveedor">Municipio</label>
          <input
            id="municipio-proveedor"
            value={lugar}
            autoComplete="off"
            placeholder="Bogotá, Tunja…"
            onChange={(e) => {
              setLugar(e.target.value);
              setMunicipio("");
            }}
            className={CAMPO}
          />
          {!municipio && (municipios.data?.length ?? 0) > 0 && (
            <ul className="absolute inset-x-0 top-full z-10 mt-1 max-h-56 overflow-auto rounded-xl border bg-card p-1 shadow-3">
              {municipios.data?.map((m) => (
                <li key={m.codigo}>
                  <button
                    type="button"
                    onClick={() => {
                      setMunicipio(m.codigo);
                      setLugar(m.nombre);
                    }}
                    className="w-full rounded-lg px-3 py-2 text-left text-sm font-normal hover:bg-muted"
                  >
                    {m.nombre}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <label className="grid gap-1.5 text-[13px] font-medium">
          Días de crédito
          <input
            inputMode="numeric"
            value={dias || ""}
            placeholder="0 = contado"
            onChange={(e) => {
              setDias(Math.min(180, Number(e.target.value.replace(/\D/g, "") || 0)));
            }}
            className={CAMPO}
          />
        </label>
      </div>
    </Ventana>
  );
}
