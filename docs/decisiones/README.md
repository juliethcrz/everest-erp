# Registro de decisiones de arquitectura

Cada archivo documenta una decisión: el contexto, lo que se eligió, sus consecuencias y lo que se descartó.

| ADR | Decisión |
| --- | --- |
| [001](001-alcance-por-cliente.md) | Alcance: un ERP para Everest, instalable por cliente |
| [002](002-python-fastapi.md) | Backend en Python con FastAPI |
| [003](003-fastapi-sincrono.md) | FastAPI síncrono |
| [004](004-cloud-run-un-dominio.md) | Cloud Run sirve pantallas y API en un mismo dominio |
| [005](005-postgresql-neon.md) | PostgreSQL en Neon, con un proyecto aparte para desarrollo |
| [006](006-consulta-periodica.md) | Datos compartidos por consulta periódica, sin WebSockets en la v1 |
| [007](007-sesion-jwt.md) | Sesión con JWT corto, refresh rotativo y permisos leídos de la base |
| [008](008-dinero-y-fechas.md) | Dinero exacto y fechas en UTC |
| [009](009-sede-desde-el-inicio.md) | Sede en el modelo desde el primer día |
| [010](010-facturacion-electronica.md) | Facturación electrónica prevista, construida en la versión 2 |
| [011](011-contrato-openapi.md) | El contrato OpenAPI como fuente única de tipos |
| [012](012-respaldo-cifrado.md) | Respaldo diario cifrado fuera de Neon |
| [013](013-estructura-src-espanol.md) | Estructura src y código en español |
| [014](014-componentes-shadcn.md) | Componentes de pantalla con shadcn/ui sobre Tailwind |
| [015](015-graficas-echarts.md) | Gráficas y mapas con Apache ECharts |
| [016](016-rutas-tanstack-router.md) | Rutas con TanStack Router y datos con TanStack Query |
| [017](017-proyeccion-por-impulsores.md) | Proyección por impulsores con escenarios estadísticos |
