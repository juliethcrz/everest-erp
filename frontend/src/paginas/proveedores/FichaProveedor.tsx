import { useMutation, useQueryClient } from "@tanstack/react-query";
import { MapPin, MessageCircle, Pencil, Phone, AtSign } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useComprasListarCompras } from "@/api/generado/compras/compras";
import type { ComprasDeProveedor, ProveedorSalida } from "@/api/generado/modelos";
import {
  tercerosAgregarNota,
  useTercerosListarNotas,
  useTercerosObtenerProveedor,
} from "@/api/generado/proveedores/proveedores";
import { EnlacePildora, Mosaicos } from "@/componentes/tarjetas/Tarjeta";
import { BOTON_SECUNDARIO, Ventana } from "@/componentes/ui/Ventana";
import { pesos, pesosCortos, porcentaje } from "@/lib/formato";

import { FormularioProveedor } from "./FormularioProveedor";
import { lugar } from "./textos";

const dia = (f: string) =>
  new Date(f).toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" });

/** La ficha de un proveedor: contacto, relación comercial, últimas compras y notas. */
export function FichaProveedor({
  proveedor: inicial,
  resumen,
  verCompras,
  puedeEditar,
  alCerrar,
}: {
  proveedor: ProveedorSalida;
  resumen: ComprasDeProveedor | undefined;
  verCompras: boolean;
  puedeEditar: boolean;
  alCerrar: () => void;
}) {
  const detalle = useTercerosObtenerProveedor(inicial.id);
  const p = detalle.data ?? inicial;
  const [editando, setEditando] = useState(false);
  const [nota, setNota] = useState("");
  const notas = useTercerosListarNotas(p.id);
  const compras = useComprasListarCompras(
    { proveedor_id: p.id, limite: 6 },
    { query: { enabled: verCompras } },
  );
  const consultas = useQueryClient();
  const agregar = useMutation({
    mutationFn: () => tercerosAgregarNota(p.id, { texto: nota.trim() }),
    onSuccess: () => {
      setNota("");
      void consultas.invalidateQueries({ queryKey: [`/api/proveedores/${p.id}/notas`] });
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible guardar la nota");
    },
  });

  if (editando)
    return (
      <FormularioProveedor
        proveedor={p}
        alCerrar={() => {
          setEditando(false);
        }}
      />
    );

  return (
    <Ventana
      titulo={p.nombre}
      descripcion={`${p.numero_documento ? `${p.tipo_documento} ${p.numero_documento}` : "Sin documento"} · ${p.dias_credito ? `${String(p.dias_credito)} días de crédito` : "compras de contado"}${verCompras && resumen ? ` · flete ${porcentaje(resumen.flete_pct)}` : ""}`}
      ancho="lg"
      alCerrar={alCerrar}
      pie={
        puedeEditar ? (
          <button
            type="button"
            onClick={() => {
              setEditando(true);
            }}
            className={BOTON_SECUNDARIO}
          >
            <Pencil className="size-4" aria-hidden="true" />
            Editar datos
          </button>
        ) : undefined
      }
    >
      <div className="flex flex-col gap-5">
        <ul className="grid gap-2 text-[13px] sm:grid-cols-2">
          <li className="flex items-center gap-2">
            <Phone className="size-4 text-muted-foreground" aria-hidden="true" />
            {p.celular ? (
              <a
                href={`https://wa.me/57${p.celular}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-[#1f7a45] hover:underline dark:text-[#7fd6a4]"
              >
                {p.celular}
                <MessageCircle className="size-3.5" aria-hidden="true" />
              </a>
            ) : (
              <span className="text-muted-foreground">Sin celular</span>
            )}
          </li>
          <li className="flex items-center gap-2">
            <AtSign className="size-4 text-muted-foreground" aria-hidden="true" />
            {p.correo ?? <span className="text-muted-foreground">Sin correo</span>}
          </li>
          <li className="flex items-center gap-2 sm:col-span-2">
            <MapPin className="size-4 text-muted-foreground" aria-hidden="true" />
            {[p.direccion, p.ubicacion && lugar(p.ubicacion)].filter(Boolean).join(" · ") || (
              <span className="text-muted-foreground">Sin dirección</span>
            )}
          </li>
        </ul>

        {verCompras && (
          <Mosaicos
            items={[
              {
                titulo: "Comprado 12 meses",
                valor: pesos(resumen?.comprado_12_meses ?? 0),
                valorCorto: pesosCortos(resumen?.comprado_12_meses ?? 0),
              },
              {
                titulo: "Por pagar",
                valor: pesos(resumen?.por_pagar ?? 0),
                valorCorto: pesosCortos(resumen?.por_pagar ?? 0),
                ...(Number(resumen?.vencido ?? 0) > 0 && { valorTono: "malo" as const }),
              },
              {
                titulo: "Saldo a favor",
                valor: pesos(resumen?.saldo_a_favor ?? 0),
                valorCorto: pesosCortos(resumen?.saldo_a_favor ?? 0),
              },
            ]}
          />
        )}

        {verCompras && (
          <section>
            <div className="flex items-center justify-between">
              <h3 className="text-[13px] font-medium">Últimas compras</h3>
              <EnlacePildora to="/compras">Ir a Compras</EnlacePildora>
            </div>
            {(compras.data?.elementos.length ?? 0) === 0 ? (
              <p className="mt-2 text-xs text-muted-foreground">Sin compras registradas.</p>
            ) : (
              <ul className="mt-2">
                {compras.data?.elementos.map((c) => (
                  <li
                    key={c.id}
                    className="flex items-center justify-between gap-3 border-t py-2 text-[13px]"
                  >
                    <span>
                      {c.numero}
                      <span className="block text-[11px] text-muted-foreground">
                        {dia(c.fecha)} · {c.forma_pago === "CREDITO" ? "Crédito" : "Contado"}
                        {c.factura_proveedor && ` · factura ${c.factura_proveedor}`}
                        {c.estado === "ANULADA" && " · anulada"}
                      </span>
                    </span>
                    <span className="font-medium whitespace-nowrap">{pesos(c.total)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        <section>
          <h3 className="text-[13px] font-medium">Notas</h3>
          {puedeEditar && (
            <form
              className="mt-2 flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (nota.trim().length >= 2) agregar.mutate();
              }}
            >
              <input
                value={nota}
                maxLength={1000}
                placeholder="Condiciones pactadas, contacto de despacho, observaciones…"
                onChange={(e) => {
                  setNota(e.target.value);
                }}
                className="h-9 min-w-0 flex-1 rounded-lg border bg-background px-3 text-sm outline-none focus:border-primary"
              />
              <button
                type="submit"
                disabled={nota.trim().length < 2 || agregar.isPending}
                className="h-9 rounded-full bg-[#0e0f11] px-4 text-[13px] font-medium text-white disabled:opacity-40 dark:bg-white dark:text-[#0e0f11]"
              >
                Agregar
              </button>
            </form>
          )}
          {(notas.data?.length ?? 0) === 0 ? (
            <p className="mt-2 text-xs text-muted-foreground">Sin notas.</p>
          ) : (
            <ul className="mt-2">
              {notas.data?.map((n) => (
                <li key={n.id} className="border-t py-2 text-[13px]">
                  {n.texto}
                  <span className="block text-[11px] text-muted-foreground">
                    {n.autor_nombre} · {dia(n.creado_en)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </Ventana>
  );
}
