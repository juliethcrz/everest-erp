# ADR 006. Datos compartidos por consulta periódica, sin WebSockets en la v1

**Estado:** aceptada · diciembre de 2026

## Contexto

Lo que guarda un usuario lo deben ver los demás en segundos. En Cloud Run, un WebSocket abierto mantiene la instancia activa y facturando durante toda la conexión.

## Decisión

TanStack Query refresca los datos al volver a la pestaña y, en la pantalla de inventario visible, cada 10 segundos. Una capa de eventos deja listo el paso a WebSockets.

## Consecuencias

Costo $0 y una pieza menos que mantener. El retraso máximo es de unos segundos.

## Alternativas descartadas

WebSockets desde la v1: estimado en unos 15 USD al mes por la facturación por instancia. Queda para la versión 2.
