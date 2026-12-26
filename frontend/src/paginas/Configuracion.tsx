import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImageUp, Loader2 } from "lucide-react";
import { useRef, useState } from "react";
import type * as React from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useAdjuntosSubir } from "@/api/generado/adjuntos/adjuntos";
import {
  configuracionActualizar,
  getConfiguracionMarcaQueryKey,
  getConfiguracionObtenerQueryKey,
  useConfiguracionObtener,
} from "@/api/generado/configuracion/configuracion";
import type { EmpresaActualizar, EmpresaSalida, EntidadAdjunto } from "@/api/generado/modelos";
import { MontanaEverest } from "@/componentes/marca/LogoEmpresa";
import { type Fondo, useMarca } from "@/componentes/marca/useMarca";
import { Button } from "@/componentes/ui/button";
import { Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { CAMPO } from "@/componentes/ui/Ventana";
import { aNumero } from "@/lib/formato";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

const PATRON_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

const TIPOS = "image/png,image/jpeg,image/webp";

const VERSIONES: {
  fondo: Fondo;
  entidad: EntidadAdjunto;
  titulo: string;
  ayuda: string;
}[] = [
  {
    fondo: "claro",
    entidad: "EMPRESA",
    titulo: "Para fondos claros",
    ayuda: "Se muestra en el ingreso, en Configuración y en los comprobantes y recibos en PDF.",
  },
  {
    fondo: "oscuro",
    entidad: "LOGO_OSCURO",
    titulo: "Para fondos oscuros",
    ayuda:
      "Se muestra en el menú lateral y en el modo oscuro. Si el logo tiene letras negras, cargue aquí una versión con letras blancas o sin texto.",
  },
];

function SubirLogo({ fondo, entidad, titulo, ayuda }: (typeof VERSIONES)[number]) {
  const archivo = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { [fondo]: actual, nombre } = useMarca();
  const subir = useAdjuntosSubir({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey: getConfiguracionMarcaQueryKey() });
        toast.success("Logo actualizado.");
      },
      onError: (error) => {
        toast.error(error instanceof ErrorApi ? error.message : "No fue posible cargar el logo.");
      },
    },
  });

  const elegir = (evento: React.ChangeEvent<HTMLInputElement>) => {
    const elegido = evento.target.files?.[0];
    evento.target.value = "";
    if (elegido) subir.mutate({ data: { entidad, archivo: elegido } });
  };

  return (
    <Tarjeta titulo={titulo} subtitulo={ayuda}>
      <div className="mt-4 grid gap-5">
        {/* La vista previa va sobre el mismo fondo donde se usará el logo */}
        <div
          className={cn(
            "flex h-44 items-center justify-center rounded-xl p-6",
            fondo === "oscuro" ? "bg-barra" : "border bg-white",
          )}
        >
          {actual ? (
            <img src={actual} alt={nombre} className="max-h-full max-w-full object-contain" />
          ) : (
            <div
              className={cn(
                "flex flex-col items-center gap-2 text-sm",
                fondo === "oscuro" ? "text-barra-texto" : "text-muted-foreground",
              )}
            >
              <MontanaEverest className="h-8 w-16 opacity-40" />
              Sin logo
            </div>
          )}
        </div>
        <input
          ref={archivo}
          type="file"
          accept={TIPOS}
          className="hidden"
          onChange={elegir}
          aria-label={`Archivo del logo ${titulo.toLowerCase()}`}
        />
        <Button
          onClick={() => archivo.current?.click()}
          disabled={subir.isPending}
          variant="oscuro"
          className="justify-self-start"
        >
          {subir.isPending ? <Loader2 className="animate-spin" /> : <ImageUp />}
          {actual ? "Cambiar logo" : "Cargar logo"}
        </Button>
      </div>
    </Tarjeta>
  );
}

function useGuardarEmpresa(mensaje: string, alGuardar?: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (datos: EmpresaActualizar) => configuracionActualizar(datos),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: getConfiguracionObtenerQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getConfiguracionMarcaQueryKey() });
      alGuardar?.();
      toast.success(mensaje);
    },
    onError: (error) => {
      toast.error(
        error instanceof ErrorApi ? error.message : "No fue posible guardar los cambios.",
      );
    },
  });
}

type CamposEmpresa = "nombre" | "nit" | "direccion" | "ciudad" | "telefono" | "correo";
const CAMPOS_EMPRESA: {
  campo: CamposEmpresa;
  etiqueta: string;
  ayuda?: string;
  ancho?: boolean;
}[] = [
  { campo: "nombre", etiqueta: "Razón social o nombre comercial", ancho: true },
  { campo: "nit", etiqueta: "NIT" },
  { campo: "telefono", etiqueta: "Teléfono de contacto" },
  { campo: "direccion", etiqueta: "Dirección" },
  { campo: "ciudad", etiqueta: "Ciudad" },
  {
    campo: "correo",
    etiqueta: "Correo de contacto",
    ayuda: "Aparece en la ayuda de la pantalla de ingreso y en los documentos.",
    ancho: true,
  },
];

/** Datos que identifican a la empresa en los documentos y en la pantalla de ingreso. */
function DatosEmpresa({ empresa, puede }: { empresa: EmpresaSalida; puede: boolean }) {
  const original = (c: CamposEmpresa) => empresa[c] ?? "";
  const [valores, setValores] = useState<Partial<Record<CamposEmpresa, string>>>({});
  const valor = (c: CamposEmpresa) => valores[c] ?? original(c);
  const cambiados = CAMPOS_EMPRESA.filter(({ campo }) => valor(campo).trim() !== original(campo));
  const guardar = useGuardarEmpresa("Datos de la empresa actualizados.", () => {
    setValores({});
  });
  const valido = valor("nombre").trim().length >= 2;
  return (
    <Tarjeta
      titulo="Datos de la empresa"
      subtitulo="Encabezan los comprobantes, recibos e informes."
    >
      <form
        className="mt-4 grid gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          guardar.mutate(
            Object.fromEntries(cambiados.map(({ campo }) => [campo, valor(campo).trim() || null])),
          );
        }}
      >
        {CAMPOS_EMPRESA.map(({ campo, etiqueta, ayuda, ancho }) => (
          <label
            key={campo}
            className={cn("grid gap-1.5 text-[13px] font-medium", ancho && "sm:col-span-2")}
          >
            {etiqueta}
            <input
              value={valor(campo)}
              disabled={!puede}
              type={campo === "correo" ? "email" : "text"}
              onChange={(e) => {
                setValores((v) => ({ ...v, [campo]: e.target.value }));
              }}
              className={CAMPO}
            />
            {ayuda && (
              <span className="text-[11px] font-normal text-muted-foreground">{ayuda}</span>
            )}
          </label>
        ))}
        {puede && (
          <div className="sm:col-span-2">
            <Button
              type="submit"
              variant="oscuro"
              disabled={!valido || cambiados.length === 0 || guardar.isPending}
            >
              {guardar.isPending && <Loader2 className="animate-spin" />}
              Guardar datos
            </Button>
          </div>
        )}
      </form>
    </Tarjeta>
  );
}

type CamposParametro =
  "meta_ventas_mensual" | "margen_objetivo_pct" | "ticket_objetivo" | "descuento_maximo_pct";
const PARAMETROS: {
  campo: CamposParametro;
  etiqueta: string;
  ayuda: string;
  pesos: boolean;
}[] = [
  {
    campo: "meta_ventas_mensual",
    etiqueta: "Meta de ventas mensual",
    ayuda: "Avance del mes en el tablero e Inteligencia.",
    pesos: true,
  },
  {
    campo: "margen_objetivo_pct",
    etiqueta: "Margen bruto objetivo (%)",
    ayuda: "Referencia del indicador de margen del tablero.",
    pesos: false,
  },
  {
    campo: "ticket_objetivo",
    etiqueta: "Ticket promedio objetivo",
    ayuda: "Opcional. Valor de referencia por venta.",
    pesos: true,
  },
  {
    campo: "descuento_maximo_pct",
    etiqueta: "Descuento máximo por venta (%)",
    ayuda: "Tope que el sistema permite al vender. Superarlo exige un permiso especial.",
    pesos: false,
  },
];

/** Los números con los que el sistema mide el negocio. */
function Parametros({ empresa, puede }: { empresa: EmpresaSalida; puede: boolean }) {
  const original = (c: CamposParametro) => (empresa[c] === null ? "" : String(aNumero(empresa[c])));
  const [valores, setValores] = useState<Partial<Record<CamposParametro, string>>>({});
  const valor = (c: CamposParametro) => valores[c] ?? original(c);
  const cambiados = PARAMETROS.filter(({ campo }) => valor(campo) !== original(campo));
  const fueraDeRango = PARAMETROS.some(
    ({ campo, pesos }) =>
      !pesos && valor(campo) !== "" && (Number(valor(campo)) < 0 || Number(valor(campo)) > 100),
  );
  const guardar = useGuardarEmpresa("Parámetros del negocio actualizados.", () => {
    setValores({});
  });
  return (
    <Tarjeta
      titulo="Parámetros del negocio"
      subtitulo="Metas y límites que usan el tablero, las ventas y los análisis."
    >
      <form
        className="mt-4 grid gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          guardar.mutate(
            Object.fromEntries(
              cambiados.map(({ campo }) => [campo, valor(campo) === "" ? null : valor(campo)]),
            ),
          );
        }}
      >
        {PARAMETROS.map(({ campo, etiqueta, ayuda, pesos }) => (
          <label key={campo} className="grid gap-1.5 text-[13px] font-medium">
            {etiqueta}
            <input
              inputMode={pesos ? "numeric" : "decimal"}
              disabled={!puede}
              value={
                pesos && valor(campo)
                  ? Number(valor(campo)).toLocaleString("es-CO")
                  : valor(campo).replace(".", ",")
              }
              onChange={(e) => {
                const limpio = pesos
                  ? e.target.value.replace(/\D/g, "").slice(0, 12)
                  : e.target.value
                      .replace(/[^\d,]/g, "")
                      .replace(",", ".")
                      .slice(0, 6);
                setValores((v) => ({ ...v, [campo]: limpio }));
              }}
              className={cn(CAMPO, "text-right")}
            />
            <span className="text-[11px] font-normal text-muted-foreground">{ayuda}</span>
          </label>
        ))}
        {fueraDeRango && (
          <p className="text-xs text-destructive sm:col-span-2">Los porcentajes van de 0 a 100.</p>
        )}
        {puede && (
          <div className="sm:col-span-2">
            <Button
              type="submit"
              variant="oscuro"
              disabled={fueraDeRango || cambiados.length === 0 || guardar.isPending}
            >
              {guardar.isPending && <Loader2 className="animate-spin" />}
              Guardar parámetros
            </Button>
          </div>
        )}
      </form>
    </Tarjeta>
  );
}

/** El correo al que Reportes envía el paquete contable de cada mes. */
function CorreoDelContador({ empresa, puede }: { empresa: EmpresaSalida; puede: boolean }) {
  const actual = empresa.correo_contador ?? "";
  const [valor, setValor] = useState<string | null>(null);
  const correo = valor ?? actual;
  const guardar = useGuardarEmpresa("Correo del contador guardado.", () => {
    setValor(null);
  });
  const valido = correo.trim() === "" || PATRON_CORREO.test(correo.trim());
  return (
    <Tarjeta
      titulo="Correo del contador"
      subtitulo="Destino predeterminado del paquete contable que se envía desde Reportes."
    >
      <form
        className="mt-4 flex flex-col gap-3 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault();
          guardar.mutate({ correo_contador: correo.trim() || null });
        }}
      >
        <input
          type="email"
          aria-label="Correo del contador"
          placeholder="contador@estudio.co"
          disabled={!puede}
          value={correo}
          onChange={(e) => {
            setValor(e.target.value);
          }}
          className={cn(CAMPO, "flex-1")}
        />
        {puede && (
          <Button
            type="submit"
            variant="oscuro"
            disabled={!valido || correo.trim() === actual || guardar.isPending}
          >
            {guardar.isPending && <Loader2 className="animate-spin" />}
            Guardar
          </Button>
        )}
      </form>
      {!valido && <p className="mt-2 text-xs text-destructive">Verifique el formato del correo.</p>}
    </Tarjeta>
  );
}

/** Configuración: datos de la empresa, parámetros del negocio, logo y contabilidad. */
export function Configuracion() {
  const { usuario } = useSesion();
  const puede = tienePermiso(usuario, "configuracion.gestionar");
  const empresa = useConfiguracionObtener();
  const e = empresa.data;
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div>
        <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
          Configuración
        </h1>
        <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
          Datos de la empresa, parámetros del negocio e identidad visual.
          {!puede && " Solo el administrador puede modificarlos."}
        </p>
      </div>
      {e && (
        <div className="grid grid-cols-1 gap-3 md:gap-3.5 xl:grid-cols-2 xl:gap-4">
          <DatosEmpresa empresa={e} puede={puede} />
          <div className="flex flex-col gap-3 md:gap-3.5 xl:gap-4">
            <Parametros empresa={e} puede={puede} />
            <CorreoDelContador empresa={e} puede={puede} />
          </div>
        </div>
      )}
      <div>
        <h2 className="mt-2 text-[15px] font-medium">Logo de la empresa</h2>
        <p className="mt-1 max-w-2xl text-xs text-muted-foreground">
          PNG con fondo transparente se ve mejor. El sistema recorta solo el espacio vacío que rodea
          el dibujo, para que el logo se vea grande.
        </p>
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:gap-4">
        {VERSIONES.map((version) => (
          <SubirLogo key={version.fondo} {...version} />
        ))}
      </div>
    </div>
  );
}
