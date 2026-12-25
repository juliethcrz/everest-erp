import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, FileText, MessageCircle, Search } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { carteraRegistrarAbono, useCarteraClientesConDeuda } from "@/api/generado/cartera/cartera";
import {
  getDocumentosReciboUrl,
  useDocumentosWhatsappRecibo,
} from "@/api/generado/documentos/documentos";
import type { DeudorCartera, MedioPago, ReciboSalida } from "@/api/generado/modelos";
import { abrirArchivo } from "@/lib/archivos";
import { aNumero, pesos } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";

const MEDIOS: MedioPago[] = ["EFECTIVO", "NEQUI", "DAVIPLATA", "TRANSFERENCIA", "TARJETA"];
const CAMPO =
  "h-11 w-full rounded-xl border bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-4 focus:ring-primary/15";

interface Props {
  inicial: DeudorCartera | null;
  alCerrar: () => void;
}

/** Registrar un abono: se reparte solo entre las deudas, de la más antigua a la más nueva. */
export function Abono({ inicial, alCerrar }: Props) {
  const [deudor, setDeudor] = useState<DeudorCartera | null>(inicial);
  const [texto, setTexto] = useState("");
  const [valor, setValor] = useState(0);
  const [medio, setMedio] = useState<MedioPago>("NEQUI");
  const [referencia, setReferencia] = useState("");
  const [recibo, setRecibo] = useState<ReciboSalida | null>(null);
  // Un identificador por intento: un reintento por mala señal no cobra dos veces
  const [clave] = useState(() => crypto.randomUUID());
  const buscar = useDemorado(texto.trim(), 250);
  const opciones = useCarteraClientesConDeuda(
    { buscar, limite: 6 },
    { query: { enabled: !deudor && buscar.length >= 2 } },
  );
  const consultas = useQueryClient();
  const deuda = deudor ? aNumero(deudor.deuda) : 0;
  const registrar = useMutation({
    mutationFn: () =>
      carteraRegistrarAbono(
        {
          cliente_id: deudor?.cliente_id ?? "",
          valor,
          medio_pago: medio,
          ...(referencia.trim() && { referencia: referencia.trim() }),
        },
        { headers: { "Idempotency-Key": clave } },
      ),
    onSuccess: (r) => {
      setRecibo(r);
      void consultas.invalidateQueries();
    },
    onError: (error) => {
      toast.error(error instanceof ErrorApi ? error.message : "No fue posible registrar el abono");
    },
  });
  const falta = !deudor
    ? "Seleccione el cliente"
    : valor <= 0
      ? "Indique el valor"
      : valor > deuda
        ? `El valor supera el saldo de ${pesos(deuda)}`
        : null;

  return (
    <Dialog.Root
      open
      onOpenChange={(abierto) => {
        if (!abierto) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92dvh] w-[min(92vw,480px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-[20px] bg-card p-6 shadow-3">
          {recibo && deudor ? (
            <ReciboListo recibo={recibo} nombre={deudor.nombre} alCerrar={alCerrar} />
          ) : (
            <>
              <Dialog.Title className="text-lg font-medium">Registrar abono</Dialog.Title>
              <Dialog.Description className="mt-1 text-sm text-muted-foreground">
                Se aplica primero a la deuda más antigua y genera un recibo para el cliente.
              </Dialog.Description>
              <form
                className="mt-5 grid gap-4"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!falta) registrar.mutate();
                }}
              >
                {deudor ? (
                  <div className="flex items-center gap-3 rounded-2xl border border-[#d6e2f8] bg-[#f7f9fe] px-4 py-3 dark:border-white/10 dark:bg-white/[0.04]">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{deudor.nombre}</p>
                      <p className="text-xs text-muted-foreground">
                        Saldo: {pesos(deudor.deuda)}
                        {aNumero(deudor.vencido) > 0 && (
                          <span className="text-[#c23030] dark:text-destructive">
                            {" "}
                            · {pesos(deudor.vencido)} vencidos
                          </span>
                        )}
                      </p>
                    </div>
                    {!inicial && (
                      <button
                        type="button"
                        onClick={() => {
                          setDeudor(null);
                          setValor(0);
                        }}
                        className="h-8 rounded-full border bg-card px-3 text-xs"
                      >
                        Cambiar
                      </button>
                    )}
                  </div>
                ) : (
                  <div className="relative">
                    <label className="flex h-11 items-center gap-2.5 rounded-xl border bg-background px-3.5 text-sm focus-within:border-primary">
                      <Search className="size-4 text-muted-foreground" aria-hidden="true" />
                      <span className="sr-only">Buscar cliente</span>
                      <input
                        value={texto}
                        onChange={(e) => {
                          setTexto(e.target.value);
                        }}
                        placeholder="Nombre o celular del cliente…"
                        autoFocus
                        className="min-w-0 flex-1 bg-transparent outline-none"
                      />
                    </label>
                    {(opciones.data?.elementos.length ?? 0) > 0 && (
                      <ul className="absolute inset-x-0 top-full z-10 mt-1 rounded-xl border bg-card p-1 shadow-3">
                        {opciones.data?.elementos.map((d) => (
                          <li key={d.cliente_id}>
                            <button
                              type="button"
                              onClick={() => {
                                setDeudor(d);
                              }}
                              className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-muted"
                            >
                              <span className="truncate">{d.nombre}</span>
                              <span className="shrink-0 text-xs text-muted-foreground">
                                saldo {pesos(d.deuda)}
                              </span>
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                    {opciones.data?.elementos.length === 0 && (
                      <p className="mt-2 text-xs text-muted-foreground">
                        Ningún cliente con saldo coincide con la búsqueda.
                      </p>
                    )}
                  </div>
                )}

                <div className="grid gap-1.5">
                  <label htmlFor="valor-abono" className="text-sm font-medium">
                    Valor
                  </label>
                  <span className="flex h-[50px] items-center gap-1 rounded-[14px] border bg-background px-4 text-lg focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
                    <span className="text-muted-foreground">$</span>
                    <input
                      id="valor-abono"
                      inputMode="numeric"
                      value={valor ? valor.toLocaleString("es-CO") : ""}
                      placeholder="0"
                      onChange={(e) => {
                        setValor(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
                      }}
                      className="min-w-0 flex-1 bg-transparent outline-none"
                    />
                  </span>
                  {deudor && (
                    <div className="flex flex-wrap gap-1.5">
                      {aNumero(deudor.vencido) > 0 && aNumero(deudor.vencido) < deuda && (
                        <button
                          type="button"
                          onClick={() => {
                            setValor(Math.round(aNumero(deudor.vencido)));
                          }}
                          className="rounded-full border bg-card px-3 py-1 text-xs hover:bg-muted"
                        >
                          Saldo vencido · {pesos(deudor.vencido)}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setValor(Math.round(deuda));
                        }}
                        className="rounded-full border bg-card px-3 py-1 text-xs hover:bg-muted"
                      >
                        Saldo total · {pesos(deuda)}
                      </button>
                    </div>
                  )}
                </div>

                <div className="grid gap-1.5">
                  <p className="text-sm font-medium">Medio de pago</p>
                  <div role="group" aria-label="Medio de pago" className="flex flex-wrap gap-2">
                    {MEDIOS.map((m) => (
                      <button
                        key={m}
                        type="button"
                        aria-pressed={medio === m}
                        onClick={() => {
                          setMedio(m);
                        }}
                        className={cn(
                          "h-9 rounded-full px-3.5 text-[13px]",
                          medio === m
                            ? "bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
                            : "border bg-card hover:bg-muted",
                        )}
                      >
                        {nombreDelMedio(m)}
                      </button>
                    ))}
                  </div>
                </div>

                {medio !== "EFECTIVO" && (
                  <label className="grid gap-1.5 text-sm font-medium">
                    <span>
                      Referencia{" "}
                      <span className="font-normal text-muted-foreground">(opcional)</span>
                    </span>
                    <input
                      value={referencia}
                      maxLength={60}
                      onChange={(e) => {
                        setReferencia(e.target.value);
                      }}
                      placeholder="Número de la transacción"
                      className={CAMPO}
                    />
                  </label>
                )}

                {deudor && valor > 0 && valor <= deuda && (
                  <p className="rounded-xl bg-muted px-3.5 py-2.5 text-[13px]">
                    {valor === deuda ? (
                      <>
                        La cuenta queda <b>a paz y salvo</b>.
                      </>
                    ) : (
                      <>
                        Saldo pendiente después del abono: <b>{pesos(deuda - valor)}</b>.
                      </>
                    )}
                  </p>
                )}

                <div className="flex items-center justify-end gap-2">
                  {falta && <span className="mr-auto text-xs text-muted-foreground">{falta}</span>}
                  <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                    Cancelar
                  </Dialog.Close>
                  <button
                    type="submit"
                    disabled={Boolean(falta) || registrar.isPending}
                    className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
                  >
                    {registrar.isPending ? "Registrando…" : "Registrar abono"}
                  </button>
                </div>
              </form>
            </>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function ReciboListo({
  recibo,
  nombre,
  alCerrar,
}: {
  recibo: ReciboSalida;
  nombre: string;
  alCerrar: () => void;
}) {
  const whatsapp = useDocumentosWhatsappRecibo(recibo.id);
  return (
    <div className="flex flex-col items-center text-center">
      <span
        aria-hidden="true"
        className="flex size-14 items-center justify-center rounded-full bg-[#3dbe8b] text-white shadow-[0_0_0_8px_rgb(61_190_139/0.2)]"
      >
        <Check className="size-7" />
      </span>
      <Dialog.Title className="mt-4 text-xl font-normal">Abono registrado</Dialog.Title>
      <Dialog.Description className="mt-1 text-sm text-muted-foreground">
        {recibo.numero} · {nombre} · {nombreDelMedio(recibo.medio_pago)}
      </Dialog.Description>
      <p className="mt-3 text-[34px] font-light">{pesos(recibo.valor)}</p>
      <ul className="mt-3 w-full text-left text-[13px]">
        {recibo.aplicado_a.map((a) => (
          <li key={a.venta_numero} className="flex justify-between gap-3 border-t py-2">
            <span>{a.venta_numero}</span>
            <span className="text-muted-foreground">
              −{pesos(a.valor)} ·{" "}
              {aNumero(a.saldo_restante) > 0 ? `queda ${pesos(a.saldo_restante)}` : "pagada"}
            </span>
          </li>
        ))}
        <li className="flex justify-between gap-3 border-t py-2.5 text-sm font-medium">
          <span>Saldo pendiente</span>
          <span>
            {aNumero(recibo.deuda_restante) > 0 ? pesos(recibo.deuda_restante) : "A paz y salvo"}
          </span>
        </li>
      </ul>
      <div className="mt-4 grid w-full grid-cols-2 gap-2">
        <button
          type="button"
          onClick={() => {
            abrirArchivo(getDocumentosReciboUrl(recibo.id)).catch(() => {
              toast.error("No fue posible abrir el recibo");
            });
          }}
          className="inline-flex h-11 items-center justify-center gap-2 rounded-full border bg-card text-sm hover:bg-muted"
        >
          <FileText className="size-4" aria-hidden="true" />
          Recibo PDF
        </button>
        {whatsapp.data?.autoriza_tratamiento_datos ? (
          <a
            href={whatsapp.data.url_whatsapp}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex h-11 items-center justify-center gap-2 rounded-full bg-[#e8effd] text-sm text-[#2563d9] dark:bg-primary/15 dark:text-[#8db6fa]"
          >
            <MessageCircle className="size-4" aria-hidden="true" />
            Enviar por WhatsApp
          </a>
        ) : (
          <span className="inline-flex h-11 items-center justify-center rounded-full bg-muted px-3 text-xs text-muted-foreground">
            {whatsapp.data ? "Sin autorización de WhatsApp" : "Preparando mensaje…"}
          </span>
        )}
      </div>
      <button
        type="button"
        onClick={alCerrar}
        className="mt-3 h-11 w-full rounded-full bg-[#0e0f11] text-sm font-medium text-white dark:bg-white dark:text-[#0e0f11]"
      >
        Listo
      </button>
    </div>
  );
}
