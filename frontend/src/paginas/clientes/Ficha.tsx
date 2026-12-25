import { useQueryClient } from "@tanstack/react-query";
import { Pencil, Send } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  useClientesAgregarNota,
  useClientesFichaDelCliente,
  useClientesHistorialDeCompras,
  useClientesListarNotas,
} from "@/api/generado/clientes/clientes";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { EditarCliente } from "./EditarCliente";

const fecha = (iso: string) =>
  new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" });

function Dato({
  titulo,
  valor,
  nota,
  tono,
}: {
  titulo: string;
  valor: string;
  nota?: string;
  tono?: "bueno" | "malo";
}) {
  return (
    <div className="min-w-0 rounded-[14px] bg-muted px-3.5 py-3">
      <dt className="truncate text-[10px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
        {titulo}
      </dt>
      <dd
        className={cn(
          "mt-1 truncate text-[17px] font-light",
          tono === "bueno" && "text-[#1f7a45] dark:text-exito",
          tono === "malo" && "text-[#c23030] dark:text-destructive",
        )}
      >
        {valor}
      </dd>
      {nota && <dd className="mt-0.5 truncate text-[11px] text-muted-foreground">{nota}</dd>}
    </div>
  );
}

/** La ficha completa al desplegar un cliente: cómo compra, cómo paga, qué le gusta y notas. */
export function Ficha({
  clienteId,
  puedeEditar,
  puedeCupo,
}: {
  clienteId: string;
  puedeEditar: boolean;
  puedeCupo: boolean;
}) {
  const { data: f, isPending } = useClientesFichaDelCliente(clienteId);
  const compras = useClientesHistorialDeCompras(clienteId, { limite: 5 });
  const notas = useClientesListarNotas(clienteId);
  const [nota, setNota] = useState("");
  const [editando, setEditando] = useState(false);
  const consultas = useQueryClient();
  const agregar = useClientesAgregarNota();
  const p = paleta(useTema());
  const meses = f?.facturacion_mensual;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const ejes = { color: p.texto, fontSize: 10, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 40, right: 4, top: 10, bottom: 20 },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: number) => pesos(v),
      },
      xAxis: {
        type: "category",
        data: (meses ?? []).map((m) => mesCorto(m.mes)),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: p.reticula } },
        axisLabel: ejes,
      },
      yAxis: {
        type: "value",
        splitNumber: 2,
        axisLabel: { ...ejes, formatter: pesosCortos },
        splitLine: { lineStyle: { color: p.reticula } },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 14,
          data: (meses ?? []).map((m) => ({
            value: aNumero(m.total),
            itemStyle: { color: p.azul, borderRadius: [4, 4, 0, 0] },
          })),
        },
      ],
    };
  }, [meses, p]);

  if (isPending || !f)
    return <div className="h-48 animate-pulse rounded-[14px] bg-muted" aria-busy="true" />;
  const { cliente, compras: c, cartera } = f;
  const deuda = aNumero(cartera.deuda);

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-muted-foreground">
        <span>
          {[
            cliente.numero_documento && `${cliente.tipo_documento} ${cliente.numero_documento}`,
            cliente.correo,
            cliente.direccion,
            c.primera_compra && `cliente desde ${fecha(c.primera_compra)}`,
          ]
            .filter(Boolean)
            .join(" · ") || "Sin otros datos de contacto"}
          {!cliente.autoriza_tratamiento_datos && (
            <span className="text-[#a25e0b] dark:text-alerta"> · sin autorización de mensajes</span>
          )}
        </span>
        {puedeEditar && (
          <button
            type="button"
            onClick={() => {
              setEditando(true);
            }}
            className="inline-flex h-8 items-center gap-1.5 rounded-full border bg-card px-3 text-xs text-foreground hover:bg-muted"
          >
            <Pencil className="size-3.5" aria-hidden="true" />
            Editar
          </button>
        )}
      </div>

      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
        <Dato
          titulo="Valor de compras"
          valor={pesos(c.total_comprado)}
          nota={`${String(c.numero_compras)} ${c.numero_compras === 1 ? "compra" : "compras"}`}
        />
        <Dato
          titulo="Ticket promedio"
          valor={c.ticket_promedio === null ? "—" : pesos(c.ticket_promedio)}
        />
        <Dato
          titulo="Frecuencia de compra"
          valor={c.cada_cuantos_dias === null ? "—" : `${String(c.cada_cuantos_dias)} días`}
          nota={
            c.dias_desde_ultima === null
              ? undefined
              : `última compra hace ${String(c.dias_desde_ultima)} días`
          }
        />
        {c.ganancia !== null ? (
          <Dato
            titulo="Utilidad generada"
            valor={pesos(c.ganancia)}
            nota={c.margen_pct === null ? undefined : `${porcentaje(c.margen_pct)} de margen`}
            tono="bueno"
          />
        ) : (
          <Dato titulo="Saldo a favor" valor={pesos(cartera.saldo_a_favor)} />
        )}
        <Dato
          titulo="Saldo pendiente"
          valor={deuda ? pesos(cartera.deuda) : "Sin saldo"}
          nota={
            cartera.cuentas_vencidas
              ? `${String(cartera.cuentas_vencidas)} vencida · ${String(cartera.mayor_mora_dias)} días`
              : undefined
          }
          tono={cartera.cuentas_vencidas ? "malo" : undefined}
        />
        <Dato
          titulo="Cupo disponible"
          valor={cartera.cupo_disponible === null ? "Sin cupo" : pesos(cartera.cupo_disponible)}
          nota={
            cartera.puntualidad_pct === null
              ? undefined
              : `puntualidad de pago: ${String(cartera.puntualidad_pct)} %`
          }
        />
      </dl>

      <div className="grid gap-3 lg:grid-cols-3">
        <section className="rounded-[14px] border bg-card p-4">
          <h3 className="text-sm font-medium">Compras por mes</h3>
          {meses?.some((m) => aNumero(m.total) > 0) ? (
            <Grafica
              opciones={opciones}
              etiqueta={`Compras mensuales de ${cliente.nombre}`}
              className="mt-2 h-36"
            />
          ) : (
            <p className="mt-3 text-[13px] text-muted-foreground">Sin compras registradas.</p>
          )}
        </section>
        <section className="rounded-[14px] border bg-card p-4">
          <h3 className="text-sm font-medium">Productos más comprados</h3>
          {f.productos_favoritos.length ? (
            <ul className="mt-2">
              {f.productos_favoritos.slice(0, 5).map((x) => (
                <li
                  key={x.sku}
                  className="flex justify-between gap-3 border-t py-2 text-[13px] first:border-t-0"
                >
                  <span className="truncate">{x.descripcion}</span>
                  <span className="shrink-0 text-muted-foreground">{x.unidades} u.</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-[13px] text-muted-foreground">Sin compras registradas.</p>
          )}
        </section>
        <section className="rounded-[14px] border bg-card p-4">
          <h3 className="text-sm font-medium">Últimas compras</h3>
          {compras.data?.elementos.length ? (
            <ul className="mt-2">
              {compras.data.elementos.map((x) => (
                <li
                  key={x.venta_id}
                  className="flex items-center justify-between gap-3 border-t py-2 text-[13px] first:border-t-0"
                >
                  <span>
                    <span className="block">{x.numero}</span>
                    <span className="block text-xs text-muted-foreground">
                      {fecha(x.fecha)} · {x.forma_pago === "CREDITO" ? "crédito" : "contado"}
                    </span>
                  </span>
                  <span className="text-right">
                    <span
                      className={cn(
                        "block",
                        x.estado === "ANULADA" && "text-muted-foreground line-through",
                      )}
                    >
                      {pesos(x.total)}
                    </span>
                    {aNumero(x.saldo_pendiente) > 0 && (
                      <span className="block text-xs text-[#a25e0b] dark:text-alerta">
                        saldo {pesos(x.saldo_pendiente)}
                      </span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-[13px] text-muted-foreground">Sin compras registradas.</p>
          )}
        </section>
      </div>

      <section className="rounded-[14px] border bg-card p-4">
        <h3 className="text-sm font-medium">Notas</h3>
        {notas.data?.length ? (
          <ul className="mt-2">
            {notas.data.map((n) => (
              <li key={n.id} className="border-t py-2 text-[13px] first:border-t-0">
                <p>{n.texto}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {n.autor_nombre} · {fecha(n.creado_en)}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-[13px] text-muted-foreground">
            Preferencias, tallas y datos útiles para la atención del cliente.
          </p>
        )}
        {puedeEditar && (
          <form
            className="mt-3 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (nota.trim().length < 2) return;
              agregar.mutate(
                { clienteId, data: { texto: nota.trim() } },
                {
                  onSuccess: () => {
                    setNota("");
                    void consultas.invalidateQueries({
                      queryKey: [`/api/clientes/${clienteId}/notas`],
                    });
                  },
                  onError: (er) => {
                    toast.error(
                      er instanceof ErrorApi ? er.message : "No fue posible guardar la nota",
                    );
                  },
                },
              );
            }}
          >
            <label className="sr-only" htmlFor={`nota-${clienteId}`}>
              Nueva nota
            </label>
            <input
              id={`nota-${clienteId}`}
              value={nota}
              maxLength={500}
              onChange={(e) => {
                setNota(e.target.value);
              }}
              placeholder="Nueva nota…"
              className="h-10 min-w-0 flex-1 rounded-full border bg-background px-4 text-[13px] outline-none focus:border-primary"
            />
            <button
              type="submit"
              aria-label="Guardar nota"
              disabled={nota.trim().length < 2 || agregar.isPending}
              className="inline-flex size-10 items-center justify-center rounded-full bg-[#0e0f11] text-white disabled:opacity-40 dark:bg-white dark:text-[#0e0f11]"
            >
              <Send className="size-4" aria-hidden="true" />
            </button>
          </form>
        )}
      </section>
      {editando && (
        <EditarCliente
          cliente={cliente}
          puedeCupo={puedeCupo}
          alCerrar={() => {
            setEditando(false);
          }}
        />
      )}
    </div>
  );
}
