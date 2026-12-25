import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Check, ChevronLeft } from "lucide-react";
import { type KeyboardEvent, useReducer, useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useClientesFichaDelCliente } from "@/api/generado/clientes/clientes";
import { useInventarioListarSedes } from "@/api/generado/inventario/inventario";
import type { VentaCrear, VentaSalida } from "@/api/generado/modelos";
import { ventasCotizar, ventasRegistrarVenta } from "@/api/generado/ventas/ventas";
import { aNumero, pesos } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import {
  BORRADOR_VACIO,
  HISTORIAL,
  armarVenta,
  cuentas,
  pedidoDeCotizacion,
  pendientes,
  reducir,
  vencimiento,
} from "./estado";
import { PasoCliente } from "./PasoCliente";
import { PasoPago } from "./PasoPago";
import { PasoProductos } from "./PasoProductos";
import { VentaRegistrada } from "./VentaRegistrada";

interface Registro {
  venta: VentaSalida;
  cupoDisponible: number | null;
  vence: string | null;
}

/** Pantalla 3: registrar una venta en tres pasos. */
export function NuevaVenta() {
  const { usuario } = useSesion();
  const [borrador, despachar] = useReducer(reducir, BORRADOR_VACIO);
  const [sedeElegida, setSedeElegida] = useState<string | null>(null);
  // Un identificador por intento: si la red falla y se reintenta, el servidor no duplica la venta
  const [clave, setClave] = useState(() => crypto.randomUUID());
  const [registro, setRegistro] = useState<Registro | null>(null);
  const consultas = useQueryClient();

  const sedes = useInventarioListarSedes();
  const sedeId = sedeElegida ?? usuario?.sede_id ?? sedes.data?.[0]?.id ?? null;
  const sede = sedes.data?.find((s) => s.id === sedeId);

  const { data: ficha } = useClientesFichaDelCliente(borrador.clienteId ?? "", {
    query: { enabled: borrador.clienteId !== null },
  });
  const fichaActual = ficha && ficha.cliente.id === borrador.clienteId ? ficha : undefined;

  // La cotización espera a que la vendedora deje de teclear; mientras tanto no se confirma
  const pedido = sedeId && borrador.lineas.length ? pedidoDeCotizacion(borrador, sedeId) : null;
  const firma = JSON.stringify(pedido);
  const firmaQuieta = useDemorado(firma, 250);
  const cotizacion = useQuery({
    queryKey: ["/api/ventas/cotizacion", firmaQuieta],
    queryFn: ({ signal }) =>
      ventasCotizar(JSON.parse(firmaQuieta) as NonNullable<typeof pedido>, { signal }),
    enabled: firmaQuieta !== "null",
    placeholderData: keepPreviousData,
  });
  const cotizada = pedido ? cotizacion.data : undefined;
  const alDia = firma === firmaQuieta && !cotizacion.isFetching && !cotizacion.isPlaceholderData;

  const saldo = fichaActual ? aNumero(fichaActual.cartera.saldo_a_favor) : 0;
  const total = cotizada ? aNumero(cotizada.total) : 0;
  const c = cuentas(borrador, total, saldo);
  const falta = pendientes(
    borrador,
    c,
    fichaActual
      ? {
          saldoAFavor: saldo,
          deuda: aNumero(fichaActual.cartera.deuda),
          cupo:
            fichaActual.cartera.cupo_credito === null
              ? null
              : aNumero(fichaActual.cartera.cupo_credito),
          puedeExcederCupo: tienePermiso(usuario, "cartera.exceder_cupo"),
        }
      : null,
    cotizada?.valida ?? true,
  );
  if (pedido && !alDia && !falta.length) falta.push("Calculando los totales…");
  if (!sedeId) falta.unshift("No hay una sede habilitada para ventas");

  const registrar = useMutation({
    mutationFn: (venta: VentaCrear) =>
      ventasRegistrarVenta(venta, { headers: { "Idempotency-Key": clave } }),
    onSuccess: (venta) => {
      const cupo = fichaActual?.cartera.cupo_disponible;
      setRegistro({
        venta,
        cupoDisponible: cupo == null ? null : aNumero(cupo),
        vence:
          venta.forma_pago === "CREDITO" && fichaActual
            ? vencimiento(fichaActual.cliente.dias_credito)
            : null,
      });
      setClave(crypto.randomUUID());
      despachar({ tipo: "reiniciar" });
      void consultas.invalidateQueries();
      window.scrollTo({ top: 0 });
    },
    onError: (error) => {
      toast.error(
        error instanceof ErrorApi
          ? error.message
          : "No fue posible registrar la venta. Intente de nuevo.",
      );
    },
  });

  const confirmar = () => {
    if (!falta.length && sedeId && !registrar.isPending)
      registrar.mutate(armarVenta(borrador, sedeId, c));
  };
  const alTeclear = (e: KeyboardEvent) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      confirmar();
    }
  };

  if (registro) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <VentaRegistrada
          {...registro}
          alNuevaVenta={() => {
            setRegistro(null);
          }}
        />
      </div>
    );
  }

  const fecha = new Date().toLocaleDateString("es-CO", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  const pago = {
    borrador,
    despachar,
    cotizacion: cotizada,
    cuentas: c,
    cliente: fichaActual
      ? {
          saldoAFavor: saldo,
          cupoDisponible:
            fichaActual.cartera.cupo_disponible === null
              ? null
              : aNumero(fichaActual.cartera.cupo_disponible),
          diasCredito: fichaActual.cliente.dias_credito,
        }
      : null,
    pendientes: falta,
    enviando: registrar.isPending,
    alConfirmar: confirmar,
  };

  return (
    <div onKeyDown={alTeclear} className="mx-auto flex max-w-[1400px] flex-col gap-4 pb-24 md:pb-0">
      <div>
        <Link
          to={HISTORIAL}
          className="inline-flex items-center gap-1 text-[13px] text-muted-foreground hover:text-foreground"
        >
          <ChevronLeft className="size-[15px]" aria-hidden="true" />
          Ventas
        </Link>
        <h1 className="mt-2 text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
          Nueva venta
        </h1>
        <p className="mt-2 flex flex-wrap items-center gap-x-1.5 text-sm text-muted-foreground md:text-[15px]">
          {!usuario?.sede_id && (sedes.data?.length ?? 0) > 1 ? (
            <label>
              <span className="sr-only">Sede</span>
              <select
                value={sedeId ?? ""}
                onChange={(e) => {
                  setSedeElegida(e.target.value);
                  despachar({ tipo: "reiniciar" });
                }}
                className="rounded-full border bg-card px-3 py-1 text-foreground"
              >
                {sedes.data?.map((s) => (
                  <option key={s.id} value={s.id}>
                    Sede {s.nombre}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <span>Sede {sede?.nombre ?? "…"}</span>
          )}
          <span aria-hidden="true">·</span>
          <span>{fecha}</span>
          <span aria-hidden="true">·</span>
          <span>la registra {usuario?.nombre.split(" ").slice(0, 2).join(" ")}</span>
        </p>
      </div>

      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-4">
          <PasoCliente
            clienteId={borrador.clienteId}
            alElegir={(id) => {
              despachar({ tipo: "cliente", id });
            }}
            puedeCrear={tienePermiso(usuario, "terceros.gestionar")}
          />
          {sedeId && (
            <PasoProductos
              sedeId={sedeId}
              sede={sede?.nombre ?? ""}
              lineas={borrador.lineas}
              cotizacion={cotizada}
              despachar={despachar}
            />
          )}
        </div>
        <PasoPago {...pago} />
      </div>

      <div className="fixed inset-x-3 bottom-[78px] z-20 flex items-center gap-3 rounded-full vidrio py-2 pr-2 pl-5 shadow-[0_18px_40px_-20px_rgb(19_37_74/0.6)] md:hidden print:hidden">
        <div className="min-w-0">
          <p className="text-[11px] text-muted-foreground">Total</p>
          <p className="text-lg leading-tight whitespace-nowrap">{pesos(total)}</p>
        </div>
        <button
          type="button"
          disabled={falta.length > 0 || registrar.isPending}
          onClick={confirmar}
          aria-describedby={falta.length ? "falta-para-confirmar" : undefined}
          className="flex h-12 flex-1 items-center justify-center gap-2 rounded-full bg-[#0e0f11] text-[15px] font-medium text-white disabled:opacity-45 dark:bg-white dark:text-[#0e0f11]"
        >
          <Check className="size-[17px]" aria-hidden="true" />
          {registrar.isPending ? "Registrando…" : "Confirmar venta"}
        </button>
      </div>
    </div>
  );
}
