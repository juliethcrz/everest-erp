import { CalendarClock, ChevronRight, Package, Percent, Plus, Search, Wallet } from "lucide-react";
import { useState } from "react";

import { useComprasComprasPorProveedor } from "@/api/generado/compras/compras";
import type { ComprasDeProveedor, ProveedorSalida } from "@/api/generado/modelos";
import { useTercerosListarProveedores } from "@/api/generado/proveedores/proveedores";
import { Cifra, Indicador } from "@/componentes/indicadores/Indicador";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { FichaProveedor } from "./FichaProveedor";
import { FormularioProveedor } from "./FormularioProveedor";
import { lugar } from "./textos";

const fecha = (f: string | null | undefined) =>
  f
    ? new Date(`${f}T12:00:00`).toLocaleDateString("es-CO", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "Sin compras";

/** Proveedores: contacto, condiciones de crédito, lo comprado y lo que se les debe. */
export function Proveedores() {
  const { usuario } = useSesion();
  const puedeEditar = tienePermiso(usuario, "terceros.gestionar");
  const verCompras = tienePermiso(usuario, "compras.registrar");
  const [texto, setTexto] = useState("");
  const [abierto, setAbierto] = useState<ProveedorSalida | null>(null);
  const [creando, setCreando] = useState(false);
  const buscar = useDemorado(texto.trim());
  const lista = useTercerosListarProveedores(
    { ...(buscar && { buscar }), limite: 100 },
    { query: { placeholderData: (p) => p } },
  );
  const resumen = useComprasComprasPorProveedor({ query: { enabled: verCompras } });
  const porProveedor = new Map((resumen.data ?? []).map((r) => [r.proveedor_id, r]));
  const total = (
    campo: keyof Pick<
      ComprasDeProveedor,
      "comprado_12_meses" | "por_pagar" | "vencido" | "saldo_a_favor"
    >,
  ) => (resumen.data ?? []).reduce((s, r) => s + aNumero(r[campo]), 0);
  const comprado = total("comprado_12_meses");
  const principal = resumen.data?.[0];
  const concentracion =
    principal && comprado ? (aNumero(principal.comprado_12_meses) / comprado) * 100 : 0;
  const nombre = (id: string) => lista.data?.elementos.find((p) => p.id === id)?.nombre ?? "—";
  const fletePromedio = (() => {
    const filas = resumen.data ?? [];
    const peso = filas.reduce((s, r) => s + aNumero(r.comprado_12_meses), 0);
    return peso
      ? filas.reduce((s, r) => s + aNumero(r.flete_pct) * aNumero(r.comprado_12_meses), 0) / peso
      : 0;
  })();
  const proveedores = [...(lista.data?.elementos ?? [])].sort(
    (a, b) =>
      aNumero(porProveedor.get(b.id)?.comprado_12_meses) -
        aNumero(porProveedor.get(a.id)?.comprado_12_meses) || a.nombre.localeCompare(b.nombre),
  );

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Proveedores
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {lista.data
              ? `${String(lista.data.total)} proveedores registrados`
              : "Contacto, condiciones de crédito y relación comercial con cada proveedor."}
          </p>
        </div>
        {puedeEditar && (
          <button
            type="button"
            onClick={() => {
              setCreando(true);
            }}
            className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 md:self-auto dark:bg-white dark:text-[#0e0f11]"
          >
            <Plus className="size-4" aria-hidden="true" />
            Nuevo proveedor
          </button>
        )}
      </div>

      {verCompras && resumen.data && (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 md:gap-3 xl:gap-4">
          <Indicador
            titulo="Compras de 12 meses"
            Icono={Package}
            tono="azul"
            valor={<Cifra valor={comprado} />}
            nota={`${String(resumen.data.filter((r) => aNumero(r.comprado_12_meses) > 0).length)} proveedores con compras`}
            pie={{ izquierda: "Proveedores activos", derecha: String(lista.data?.total ?? "—") }}
            avance={100}
          />
          <Indicador
            titulo="Cuentas por pagar"
            Icono={Wallet}
            tono="rojo"
            valor={<Cifra valor={total("por_pagar")} />}
            {...(total("vencido") > 0 && {
              chip: { texto: `${pesosCortos(total("vencido"))} vencido`, tipo: "malo" as const },
            })}
            pie={{ izquierda: "Saldo a favor", derecha: pesosCortos(total("saldo_a_favor")) }}
            avance={total("por_pagar") ? (total("vencido") / total("por_pagar")) * 100 : 0}
          />
          <Indicador
            titulo="Concentración"
            Icono={Percent}
            tono="ambar"
            valor={principal ? porcentaje(concentracion, 0) : "—"}
            nota={
              principal ? `de las compras con ${nombre(principal.proveedor_id)}` : "Sin compras"
            }
            pie={{
              izquierda: "Proveedor principal",
              derecha: principal ? nombre(principal.proveedor_id) : "—",
            }}
            avance={concentracion}
          />
          <Indicador
            titulo="Flete promedio"
            Icono={CalendarClock}
            tono="violeta"
            valor={porcentaje(fletePromedio)}
            nota="sobre el valor de la mercancía"
            pie={{ izquierda: "Ponderado por lo comprado", derecha: "12 meses" }}
            avance={Math.min(100, fletePromedio * 5)}
          />
        </div>
      )}

      <Tarjeta
        titulo="Directorio de proveedores"
        subtitulo="Ordenado por volumen de compras de los últimos 12 meses. Seleccione uno para ver su ficha."
      >
        <label className="mt-4 flex h-10 items-center gap-2 rounded-full border bg-background px-4 text-sm">
          <Search className="size-4 text-muted-foreground" aria-hidden="true" />
          <span className="sr-only">Buscar proveedor</span>
          <input
            value={texto}
            onChange={(e) => {
              setTexto(e.target.value);
            }}
            placeholder="Buscar por nombre o documento…"
            className="min-w-0 flex-1 bg-transparent outline-none"
          />
        </label>
        {lista.isPending ? (
          <Cargando />
        ) : !lista.data ? (
          <ErrorDeCarga error={lista.error} />
        ) : proveedores.length === 0 ? (
          <SinDatos>No hay proveedores con ese criterio.</SinDatos>
        ) : (
          <>
            <div className="mt-4 hidden overflow-x-auto md:block">
              <table className="w-full border-separate border-spacing-0 text-[13px]">
                <thead>
                  <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                    <th scope="col">Proveedor</th>
                    <th scope="col">Ubicación</th>
                    <th scope="col">Crédito</th>
                    {verCompras && (
                      <>
                        <th scope="col" className="text-right">
                          Comprado 12 meses
                        </th>
                        <th scope="col">Última compra</th>
                        <th scope="col" className="text-right">
                          Por pagar
                        </th>
                      </>
                    )}
                    <th scope="col">
                      <span className="sr-only">Ver</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:align-middle">
                  {proveedores.map((p) => {
                    const r = porProveedor.get(p.id);
                    return (
                      <tr
                        key={p.id}
                        tabIndex={0}
                        onClick={() => {
                          setAbierto(p);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") setAbierto(p);
                        }}
                        className="cursor-pointer hover:bg-muted/60 focus-visible:bg-muted/60 focus-visible:outline-none"
                      >
                        <td>
                          {p.nombre}
                          <span className="block text-[11px] text-muted-foreground">
                            {p.numero_documento
                              ? `${p.tipo_documento} ${p.numero_documento}`
                              : "Sin documento"}
                          </span>
                        </td>
                        <td className="text-muted-foreground">
                          {p.ubicacion
                            ? lugar(p.ubicacion)
                            : "—"}
                        </td>
                        <td>{p.dias_credito ? `${String(p.dias_credito)} días` : "Contado"}</td>
                        {verCompras && (
                          <>
                            <td className="text-right whitespace-nowrap">
                              {r ? pesos(r.comprado_12_meses) : "$0"}
                              {r && r.numero_compras > 0 && (
                                <span className="block text-[11px] text-muted-foreground">
                                  {r.numero_compras} compras · flete {porcentaje(r.flete_pct)}
                                </span>
                              )}
                            </td>
                            <td className="whitespace-nowrap text-muted-foreground">
                              {fecha(r?.ultima_compra)}
                            </td>
                            <td className="text-right whitespace-nowrap">
                              {r ? pesos(r.por_pagar) : "$0"}
                              {r && aNumero(r.vencido) > 0 && (
                                <span className="block text-[11px] text-[#c23030] dark:text-destructive">
                                  {pesos(r.vencido)} vencido
                                </span>
                              )}
                            </td>
                          </>
                        )}
                        <td>
                          <ChevronRight
                            className="ml-auto size-4 text-muted-foreground"
                            aria-hidden="true"
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <ul className="mt-3 md:hidden">
              {proveedores.map((p) => {
                const r = porProveedor.get(p.id);
                return (
                  <li key={p.id} className="border-t">
                    <button
                      type="button"
                      onClick={() => {
                        setAbierto(p);
                      }}
                      className="flex w-full items-center gap-3 py-3 text-left text-[13px]"
                    >
                      <span className="min-w-0 flex-1">
                        <span className="font-medium">{p.nombre}</span>
                        <span className="block text-[11px] text-muted-foreground">
                          {p.dias_credito ? `${String(p.dias_credito)} días de crédito` : "Contado"}
                          {verCompras && r && ` · ${pesosCortos(r.comprado_12_meses)} en 12 meses`}
                        </span>
                      </span>
                      {verCompras && r && aNumero(r.por_pagar) > 0 && (
                        <span
                          className={cn(
                            "text-right",
                            aNumero(r.vencido) > 0 && "text-[#c23030] dark:text-destructive",
                          )}
                        >
                          {pesos(r.por_pagar)}
                          <span className="block text-[10px] text-muted-foreground">por pagar</span>
                        </span>
                      )}
                      <ChevronRight className="size-4 text-muted-foreground" aria-hidden="true" />
                    </button>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </Tarjeta>

      {abierto && (
        <FichaProveedor
          proveedor={abierto}
          resumen={porProveedor.get(abierto.id)}
          verCompras={verCompras}
          puedeEditar={puedeEditar}
          alCerrar={() => {
            setAbierto(null);
          }}
        />
      )}
      {creando && (
        <FormularioProveedor
          alCerrar={() => {
            setCreando(false);
          }}
        />
      )}
    </div>
  );
}
