import type * as React from "react";

import imagenFondo from "@/assets/fondo-ingreso.webp";
import imagenFondoMovil from "@/assets/fondo-ingreso-movil.webp";
import { LogoCuadro, LogoMarca, MarcaEverest } from "@/componentes/marca/LogoEmpresa";
import { SelectorTema } from "@/componentes/marca/SelectorTema";
import { useTema } from "@/lib/tema";
import { Ayuda } from "@/paginas/acceso/Ayuda";
import { LEMA } from "@/paginas/acceso/lema";

interface Props {
  titulo: string;
  descripcion: string;
  children: React.ReactNode;
}

/** Marco de las pantallas sin sesión: ingreso, recuperación y cambio de contraseña. */
export function PantallaDeAcceso({ titulo, descripcion, children }: Props) {
  const fondo = useTema() === "oscuro" ? "oscuro" : "claro";
  return (
    <div className="relative isolate min-h-dvh overflow-hidden bg-[#dce5f3] text-marca dark:bg-background">
      <picture>
        <source media="(max-width: 767px)" srcSet={imagenFondoMovil} />
        <img
          src={imagenFondo}
          alt=""
          className="absolute inset-0 -z-10 size-full object-cover object-[35%_center]"
        />
      </picture>
      {/* De noche, la misma montaña bajo un velo azul plano */}
      <div className="absolute inset-0 -z-10 hidden bg-[#0b1426]/78 dark:block" />

      <SelectorTema className="absolute top-5 right-5 z-10 md:top-8 md:right-14" />

      <div className="mx-auto grid min-h-dvh w-full max-w-[1440px] grid-cols-1 items-center gap-10 px-5 py-20 md:px-10 lg:grid-cols-[minmax(0,1fr)_529px] lg:px-20 lg:py-24">
        <section className="hidden h-full flex-col justify-between lg:flex">
          <LogoMarca
            fondo={fondo}
            className="max-h-44 max-w-[320px] self-start"
            respaldo={<MarcaEverest />}
          />
          {/* El lema queda sobre el cielo, por encima de la montaña */}
          <div className="-mt-24 max-w-[600px]">
            <h1 className="font-titulo leading-[1.08] tracking-tight whitespace-nowrap">
              <span className="block text-[44px] font-light xl:text-[52px]">{LEMA.suave}</span>
              <span className="block text-[46px] font-bold xl:text-[56px]">{LEMA.fuerte}</span>
            </h1>
            <div aria-hidden="true" className="mt-6 h-[3px] w-[58px] rounded-full bg-enlace" />
            <p className="mt-6 max-w-[300px] text-[17px] leading-relaxed text-marca-texto">
              {LEMA.detalle}
            </p>
          </div>
          <Ayuda />
        </section>

        <main className="mx-auto w-full max-w-[529px] rounded-[42px] border-[1.5px] border-white/90 bg-[#f0f4fb]/62 px-6 pt-8 pb-9 shadow-[0_30px_70px_-30px_rgb(19_37_74/0.45)] backdrop-blur-[26px] backdrop-saturate-[1.3] sm:px-12 dark:border-white/12 dark:bg-[#101a2e]/70 dark:shadow-[0_30px_70px_-30px_rgb(0_0_0/0.8)]">
          <div className="flex flex-col items-center text-center">
            <LogoMarca
              fondo={fondo}
              className="max-h-36 max-w-[300px]"
              respaldo={<LogoCuadro className="size-24" />}
            />
            <h2 className="mt-5 font-titulo text-[27px] leading-tight font-bold sm:text-[31px]">
              {titulo}
            </h2>
            <p className="mt-2.5 text-[17px] text-marca-texto">{descripcion}</p>
            <div aria-hidden="true" className="mt-4 h-[3px] w-[73px] rounded-full bg-enlace" />
          </div>
          <div className="mt-7">{children}</div>
        </main>

        <div className="flex justify-center lg:hidden">
          <Ayuda />
        </div>
      </div>
    </div>
  );
}
