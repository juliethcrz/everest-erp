import { TriangleAlert, Search, UserPlus } from "lucide-react";
import { useState } from "react";

import {
  useClientesFichaDelCliente,
  useClientesListarClientes,
} from "@/api/generado/clientes/clientes";
import type { ClienteListado } from "@/api/generado/modelos";
import { aNumero, pesos } from "@/lib/formato";
import { iniciales } from "@/lib/texto";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";

import { ClienteNuevo } from "./ClienteNuevo";
import { Aviso, Paso } from "./Paso";
import { useListaConTeclado } from "./useListaConTeclado";

interface Props {
  clienteId: string | null;
  alElegir: (id: string | null) => void;
  puedeCrear: boolean;
}

const fecha = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T12:00:00`).toLocaleDateString("es-CO", {
    day: "numeric",
    month: "short",
  });

export function PasoCliente({ clienteId, alElegir, puedeCrear }: Props) {
  return (
    <Paso numero={1} titulo="Cliente" subtitulo="Búsqueda por nombre, documento o celular">
      {clienteId ? (
        <ClienteElegido
          id={clienteId}
          alCambiar={() => {
            alElegir(null);
          }}
        />
      ) : (
        <BuscarCliente alElegir={alElegir} puedeCrear={puedeCrear} />
      )}
    </Paso>
  );
}

function BuscarCliente({
  alElegir,
  puedeCrear,
}: {
  alElegir: (id: string) => void;
  puedeCrear: boolean;
}) {
  const [texto, setTexto] = useState("");
  const [creando, setCreando] = useState(false);
  const buscar = useDemorado(texto.trim(), 250);
  const { data, isFetching } = useClientesListarClientes(
    { buscar, limite: 6 },
    { query: { enabled: buscar.length >= 2, placeholderData: (p) => p } },
  );
  const abierta = buscar.length >= 2;
  const opciones: (ClienteListado | "nuevo")[] = [
    ...(abierta ? (data?.elementos ?? []) : []),
    ...(abierta && puedeCrear ? ["nuevo" as const] : []),
  ];
  const elegir = (i: number) => {
    const o = opciones[i];
    if (o === "nuevo") setCreando(true);
    else if (o) alElegir(o.id);
  };
  const { activo, setActivo, alTeclear } = useListaConTeclado(opciones.length, elegir, () => {
    setTexto("");
  });

  return (
    <div className="relative">
      <label className="flex h-[46px] items-center gap-2.5 rounded-full border bg-card px-[18px] text-sm focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
        <Search className="size-[17px] text-muted-foreground" aria-hidden="true" />
        <span className="sr-only">Buscar cliente</span>
        <input
          role="combobox"
          aria-expanded={abierta}
          aria-controls="clientes-encontrados"
          aria-activedescendant={abierta && activo >= 0 ? `cliente-${String(activo)}` : undefined}
          autoComplete="off"
          autoFocus
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value);
          }}
          onKeyDown={alTeclear}
          placeholder="Nombre, documento o celular…"
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
        />
      </label>
      {abierta && (
        <ul
          id="clientes-encontrados"
          role="listbox"
          aria-label="Clientes encontrados"
          aria-busy={isFetching}
          className="absolute inset-x-0 top-full z-20 mt-1.5 rounded-[18px] border bg-card p-1.5 shadow-[0_22px_44px_-24px_rgb(19_37_74/0.55)]"
        >
          {opciones.map((o, i) => (
            <li
              key={o === "nuevo" ? "nuevo" : o.id}
              id={`cliente-${String(i)}`}
              role="option"
              aria-selected={i === activo}
              onMouseEnter={() => {
                setActivo(i);
              }}
              onMouseDown={(e) => {
                e.preventDefault();
                elegir(i);
              }}
              className={cn(
                "flex cursor-pointer items-center gap-3 rounded-xl px-3.5 py-2.5",
                i === activo && "bg-[#eef3fd] dark:bg-white/[0.06]",
              )}
            >
              {o === "nuevo" ? (
                <>
                  <span
                    aria-hidden="true"
                    className="flex size-9 items-center justify-center rounded-full bg-[#e8effd] text-[#2563d9]"
                  >
                    <UserPlus className="size-4" />
                  </span>
                  <span className="text-sm font-medium text-[#2563d9] dark:text-[#8db6fa]">
                    Crear cliente nuevo «{texto.trim()}»
                  </span>
                </>
              ) : (
                <>
                  <span
                    aria-hidden="true"
                    className="flex size-9 items-center justify-center rounded-full bg-[#13254a] text-xs font-semibold text-white"
                  >
                    {iniciales(o.nombre)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{o.nombre}</span>
                    <span className="block text-xs text-muted-foreground">
                      {o.celular ?? "Sin celular"} ·{" "}
                      {o.numero_compras === 1 ? "1 compra" : `${String(o.numero_compras)} compras`}
                    </span>
                  </span>
                </>
              )}
            </li>
          ))}
          {!isFetching && data?.elementos.length === 0 && (
            <li className="px-3.5 py-2 text-xs text-muted-foreground">
              Ningún cliente coincide con la búsqueda.
            </li>
          )}
        </ul>
      )}
      {creando && (
        <ClienteNuevo
          nombreInicial={/\d/.test(texto) ? "" : texto.trim()}
          celularInicial={/^\d{10}$/.test(texto.trim()) ? texto.trim() : ""}
          alCerrar={() => {
            setCreando(false);
          }}
          alCrear={(id) => {
            setCreando(false);
            alElegir(id);
          }}
        />
      )}
    </div>
  );
}

function ClienteElegido({ id, alCambiar }: { id: string; alCambiar: () => void }) {
  const { data: ficha, isPending } = useClientesFichaDelCliente(id);
  if (isPending || !ficha)
    return <div className="h-[168px] animate-pulse rounded-2xl bg-muted" aria-busy="true" />;
  const { cliente, cartera, compras } = ficha;
  const fichas = [
    {
      titulo: "Cupo disponible",
      corto: "Cupo",
      valor: cartera.cupo_disponible === null ? "Sin cupo" : pesos(cartera.cupo_disponible),
      nota:
        cartera.cupo_credito === null
          ? "solo ventas de contado"
          : `de ${pesos(cartera.cupo_credito)}`,
    },
    {
      titulo: "Saldo a favor",
      corto: "Saldo",
      valor: pesos(cartera.saldo_a_favor),
      nota: aNumero(cartera.saldo_a_favor) > 0 ? "lo puede usar hoy" : "no tiene",
      bueno: aNumero(cartera.saldo_a_favor) > 0,
    },
    {
      titulo: "Última compra",
      corto: "Última",
      valor: compras.ultima_compra ? fecha(compras.ultima_compra) : "—",
      nota: compras.numero_compras === 1 ? "1 compra" : `${String(compras.numero_compras)} compras`,
    },
  ];
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-3.5 rounded-2xl border border-[#d6e2f8] bg-[#f7f9fe] px-4 py-3.5 dark:border-white/10 dark:bg-white/[0.04]">
        <span
          aria-hidden="true"
          className="flex size-11 shrink-0 items-center justify-center rounded-full bg-[#1f7a72] text-sm font-semibold text-white"
        >
          {iniciales(cliente.nombre)}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-[15px] font-medium">{cliente.nombre}</p>
          <p className="mt-0.5 truncate text-xs text-muted-foreground">
            {[cliente.celular, cliente.ubicacion?.municipio].filter(Boolean).join(" · ")}
          </p>
        </div>
        <button
          type="button"
          onClick={alCambiar}
          className="h-[34px] shrink-0 rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
        >
          Cambiar
        </button>
      </div>
      <dl className="grid grid-cols-3 gap-1.5 md:gap-2">
        {fichas.map((f) => (
          <div key={f.titulo} className="min-w-0 rounded-[14px] bg-muted px-2.5 py-2.5 md:px-3.5">
            <dt className="truncate text-[10px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
              <span className="sm:hidden">{f.corto}</span>
              <span className="hidden sm:inline">{f.titulo}</span>
            </dt>
            <dd
              className={cn(
                "mt-1 truncate text-[15px] font-light md:text-[17px]",
                f.bueno && "text-[#1f7a45] dark:text-exito",
              )}
            >
              {f.valor}
            </dd>
            <dd className="mt-0.5 truncate text-[11px] text-muted-foreground">{f.nota}</dd>
          </div>
        ))}
      </dl>
      {cartera.cuentas_vencidas > 0 && (
        <Aviso icono={<TriangleAlert />}>
          Tiene{" "}
          <b>
            {cartera.cuentas_vencidas === 1
              ? "1 cuenta vencida"
              : `${String(cartera.cuentas_vencidas)} cuentas vencidas`}
          </b>
          ; mayor mora: {cartera.mayor_mora_dias} días. Se recomienda vender de contado hasta
          normalizar la cartera.
        </Aviso>
      )}
    </div>
  );
}
