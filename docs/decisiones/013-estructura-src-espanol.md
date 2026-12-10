# ADR 013. Estructura src y código en español

**Estado:** aceptada · diciembre de 2026

## Contexto

`uv init` propone la estructura `src/`. El negocio y sus usuarios hablan español.

## Decisión

El paquete vive en `backend/src/everest_api`. Nombres de módulos, funciones y tablas en español (`crear_venta`, `ventas`); lo que imponen las librerías queda en inglés.

## Consecuencias

Las pruebas importan siempre el paquete instalado y no la carpeta por accidente. El código se lee igual que el negocio.

## Alternativas descartadas

Carpeta `app/` en la raíz del backend: más propensa a importaciones accidentales. Código en inglés: estándar de la industria, pero aleja el código del vocabulario del negocio.
