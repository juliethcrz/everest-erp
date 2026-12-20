# ADR 014. Componentes de pantalla con shadcn/ui sobre Tailwind

**Estado:** aceptada · diciembre de 2026

## Contexto

Las 12 pantallas aprobadas tienen un estilo propio (barra azul noche, azul #2E7CF6, verde menta, coral y ámbar) y deben verse igual en celular, tablet y computador. Los componentes interactivos (menús, ventanas, selectores) tienen que funcionar con teclado y lectores de pantalla.

## Decisión

shadcn/ui: componentes de Radix copiados dentro del proyecto (`frontend/src/componentes/ui`) y pintados con Tailwind CSS. Los colores de los mockups viven como variables en `src/index.css` y todos los componentes los toman de ahí.

## Consecuencias

El código de cada componente es nuestro: se ajusta a los mockups sin pelear con un tema ajeno. Radix resuelve la accesibilidad (foco, teclado, ARIA). Actualizar un componente es copiar su nueva versión, no subir una dependencia.

## Alternativas descartadas

Mantine: kit completo y rápido, pero con estilo propio difícil de igualar a los mockups y fuera de Tailwind. Componentes hechos a mano: más tiempo y riesgo en accesibilidad.
