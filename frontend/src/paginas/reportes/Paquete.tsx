import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Archive, Check, Mail, Send } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  configuracionActualizar,
  getConfiguracionObtenerQueryKey,
  useConfiguracionObtener,
} from "@/api/generado/configuracion/configuracion";
import type { InformeDisponible } from "@/api/generado/modelos";
import {
  getReportesHistorialQueryKey,
  getReportesPaqueteUrl,
  reportesEnviarPaquete,
} from "@/api/generado/reportes/reportes";
import { Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { descargarArchivo } from "@/lib/archivos";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { FORMATO, PATRON_CORREO, periodoLargo } from "./textos";

/** El paquete contable del mes: se descarga en un ZIP o se envía al contador con el ZIP adjunto. */
export function Paquete({ informes, mes }: { informes: InformeDisponible[]; mes: string }) {
  const { usuario } = useSesion();
  const puedeConfigurar = tienePermiso(usuario, "configuracion.gestionar");
  const recomendados = informes.filter((i) => i.en_el_paquete).map((i) => i.codigo);
  const [elegidos, setElegidos] = useState<string[]>(recomendados);
  const configuracion = useConfiguracionObtener();
  const guardado = configuracion.data?.correo_contador ?? "";
  const [para, setPara] = useState<string | null>(null);
  const destino = para ?? guardado;
  const [mensaje, setMensaje] = useState("");
  const [recordar, setRecordar] = useState(true);
  const [confirmando, setConfirmando] = useState(false);
  const [bajando, setBajando] = useState(false);
  const consultas = useQueryClient();
  const orden = informes.map((i) => i.codigo).filter((c) => elegidos.includes(c));
  const correoValido = PATRON_CORREO.test(destino.trim());

  const enviar = useMutation({
    mutationFn: async () => {
      const registro = await reportesEnviarPaquete({
        mes,
        informes: orden,
        para: destino.trim(),
        mensaje: mensaje.trim() || null,
      });
      if (puedeConfigurar && recordar && destino.trim() !== guardado) {
        await configuracionActualizar({ correo_contador: destino.trim() });
        void consultas.invalidateQueries({ queryKey: getConfiguracionObtenerQueryKey() });
      }
      return registro;
    },
    onSuccess: (r) => {
      toast.success(`Paquete enviado a ${r.enviado_a ?? destino}`);
      setConfirmando(false);
      setMensaje("");
      void consultas.invalidateQueries({ queryKey: getReportesHistorialQueryKey() });
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible enviar el paquete");
    },
  });

  const descargar = () => {
    setBajando(true);
    descargarArchivo(getReportesPaqueteUrl(), `Paquete contable ${mes}.zip`, {
      method: "POST",
      body: JSON.stringify({ mes, informes: orden }),
    })
      .then(() => {
        void consultas.invalidateQueries({ queryKey: getReportesHistorialQueryKey() });
      })
      .catch((e: unknown) => {
        toast.error(e instanceof ErrorApi ? e.message : "No fue posible generar el paquete");
      })
      .finally(() => {
        setBajando(false);
      });
  };

  return (
    <Tarjeta
      titulo="Paquete contable"
      subtitulo={`Los informes de ${periodoLargo(mes)} en un solo ZIP, cada uno en el formato que usa el contador.`}
      className="xl:self-start"
    >
      <div className="mt-3 flex items-center justify-between text-xs">
        <span className="text-muted-foreground">
          {orden.length} de {informes.length} informes
        </span>
        <button
          type="button"
          onClick={() => {
            setElegidos(recomendados);
          }}
          className="text-[#2563d9] hover:underline dark:text-[#9bb8f0]"
        >
          Restablecer selección
        </button>
      </div>
      <ul className="mt-2">
        {informes.map((i) => {
          const marcado = elegidos.includes(i.codigo);
          return (
            <li key={i.codigo} className="border-t">
              <label className="flex cursor-pointer items-center gap-3 py-2.5 text-[13px]">
                <input
                  type="checkbox"
                  checked={marcado}
                  onChange={() => {
                    setElegidos((x) =>
                      marcado ? x.filter((c) => c !== i.codigo) : [...x, i.codigo],
                    );
                    setConfirmando(false);
                  }}
                  className="peer sr-only"
                />
                <span
                  aria-hidden="true"
                  className={cn(
                    "flex size-5 shrink-0 items-center justify-center rounded-[6px] border peer-focus-visible:ring-2 peer-focus-visible:ring-[#2e7cf6]",
                    marcado &&
                      "border-transparent bg-[#0e0f11] text-white dark:bg-white dark:text-[#0e0f11]",
                  )}
                >
                  {marcado && <Check className="size-3.5" />}
                </span>
                <span className="min-w-0 flex-1">{i.nombre}</span>
                <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                  {FORMATO[i.formato_del_paquete].nombre}
                </span>
              </label>
            </li>
          );
        })}
      </ul>

      <button
        type="button"
        disabled={orden.length === 0 || bajando}
        onClick={descargar}
        className="mt-3 inline-flex h-10 items-center justify-center gap-2 rounded-full border bg-card px-4 text-sm hover:bg-muted disabled:opacity-40"
      >
        <Archive className="size-4" aria-hidden="true" />
        {bajando ? "Generando…" : "Descargar ZIP"}
      </button>

      <form
        className="mt-5 flex flex-col gap-3 rounded-[16px] bg-muted p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!confirmando) setConfirmando(true);
          else enviar.mutate();
        }}
      >
        <p className="flex items-center gap-2 text-[13px] font-medium">
          <Mail className="size-4" aria-hidden="true" />
          Enviar al contador
        </p>
        <label className="grid gap-1 text-xs text-muted-foreground">
          Correo del contador
          <input
            type="email"
            value={destino}
            placeholder="contador@estudio.co"
            onChange={(e) => {
              setPara(e.target.value);
              setConfirmando(false);
            }}
            className="h-9 w-full min-w-0 rounded-lg border bg-card px-3 text-sm text-foreground outline-none focus:border-primary"
          />
        </label>
        <label className="grid gap-1 text-xs text-muted-foreground">
          Mensaje (opcional)
          <textarea
            value={mensaje}
            maxLength={500}
            rows={2}
            onChange={(e) => {
              setMensaje(e.target.value);
            }}
            className="resize-none rounded-lg border bg-card px-3 py-2 text-sm text-foreground outline-none focus:border-primary"
          />
        </label>
        {puedeConfigurar && correoValido && destino.trim() !== guardado && (
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={recordar}
              onChange={(e) => {
                setRecordar(e.target.checked);
              }}
            />
            Guardar como correo del contador
          </label>
        )}
        {confirmando && (
          <p role="status" className="rounded-[12px] bg-card px-3 py-2 text-xs">
            Se enviarán {orden.length} informes de {periodoLargo(mes)} a{" "}
            <span className="font-medium">{destino.trim()}</span>. El envío queda registrado en el
            historial.
          </p>
        )}
        <div className="flex gap-2">
          {confirmando && (
            <button
              type="button"
              onClick={() => {
                setConfirmando(false);
              }}
              className="h-10 rounded-full border bg-card px-4 text-sm"
            >
              Cancelar
            </button>
          )}
          <button
            type="submit"
            disabled={!correoValido || orden.length === 0 || enviar.isPending}
            className="inline-flex h-10 flex-1 items-center justify-center gap-2 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white hover:opacity-90 disabled:opacity-40 dark:bg-white dark:text-[#0e0f11]"
          >
            <Send className="size-4" aria-hidden="true" />
            {enviar.isPending ? "Enviando…" : confirmando ? "Confirmar envío" : "Enviar paquete"}
          </button>
        </div>
      </form>
    </Tarjeta>
  );
}
