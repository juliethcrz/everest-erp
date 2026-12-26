# Registro de cambios

Todos los cambios importantes del proyecto quedan aquí. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Versionado Semántico](https://semver.org/lang/es/). Los códigos RF y RNF remiten al
catálogo de requisitos del proyecto.

## [Sin publicar]

### Agregado
- Base del frontend: React 19, TypeScript estricto, Vite, Tailwind CSS v4 y shadcn/ui con
  los colores de los mockups.
- Cliente de la API generado con Orval desde el contrato OpenAPI, con hooks de TanStack
  Query y validaciones Zod. El CI falla si el cliente no coincide con el backend.
- Ingreso, recuperación y restablecimiento de contraseña, y cambio obligatorio de la
  contraseña temporal (RF-005, RF-007, RF-010).
- Sesión con el token solo en memoria y una única renovación para las peticiones que vencen
  a la vez.
- Marco de la aplicación con menú lateral según permisos y módulos activos (RF-004).
- La API sirve el frontend compilado desde el mismo dominio, con su propia CSP y caché.
- Pantalla de ingreso rediseñada: vidrio sobre la montaña, modo claro y oscuro, «Recordarme»
  (la sesión sobrevive al navegador solo si se marca), ayuda con el contacto de la empresa y
  botones de Google, Microsoft y Apple marcados como próximamente.
- Logo propio de la empresa: se sube en Configuración y se ve en el ingreso, el menú y los PDF.
- Tablero (pantalla 1) con datos reales: cinco indicadores (ventas, flujo de caja, margen,
  cartera y punto de equilibrio), meta del mes con ritmo diario, historial de ventas y margen,
  mix de categorías, territorio, flujo de caja, productos que más mueven, segmentación de
  clientes, alertas y los cobros más antiguos con enlace de WhatsApp. Filtro por periodo y
  exportación a PDF con la impresión del navegador.
- Gráficas con ECharts (ADR 015): solo los módulos que se usan, en un archivo aparte que se
  descarga al abrir la primera pantalla con gráficas.
- Marco adaptable: barra lateral de vidrio en computador, franja de íconos en tablet y menú
  inferior con «Más» en celular, sobre un fondo propio que acompaña al del ingreso (niebla de
  montaña en claro, azul noche en oscuro).
- Pantalla de Compras: comprado en el mes, por recibir, por pagar y flete; qué pedir según
  lo que se vende, agrupado por proveedor para crear la orden con un clic; órdenes con su
  avance y registro de cada llegada (también lo que no estaba en la orden); compras con el
  costo real de cada producto con el flete repartido por valor o por unidades, que se ve
  antes de guardar; anulación con motivo; facturas por pagar y pagos a proveedores.
- La lista de compras trae el nombre del proveedor y el detalle, el nombre de cada producto.
- Pantalla de Clientes: activos, valor por cliente, retención y en riesgo; directorio con
  búsqueda y pestañas por segmento; ficha de cada cliente con lo que ha comprado, cada cuánto
  vuelve, lo que le ha dejado, su deuda y cupo, compras por mes, productos favoritos, últimas
  compras y notas; edición de sus datos; segmentos y los 10 que más compran.
- Filtro `segmento` en `GET /api/clientes`.
- Pantalla de Gastos: gastado en el mes contra el presupuesto, gastos fijos, gasto sobre
  ventas y punto de equilibrio; aviso de los fijos que pasaron su día sin registrarse; de la
  venta al bolsillo (ventas, costo, ganancia bruta, gastos y lo que quedó, con lo fiado
  aparte); gasto por categoría contra el presupuesto, que se edita o se copia del mes
  anterior; movimientos con búsqueda, filtros y anulación con motivo; gastos fijos que se
  crean, editan, pausan y registran con un clic; el año mes a mes.
- Pantalla de Estadísticas por mes, trimestre, año o toda la historia, contra el período
  anterior: ventas, ganancia, ticket y resultado; mes a mes contra la meta y cómo cerraría
  el año; temporadas por categoría con el mes para pedir; productos y categorías por
  ganancia, ventas, unidades o margen y lo que se va en descuentos; rotación del inventario
  y plata quieta; qué se lleva junto y qué primera compra trae de vuelta; clientes que
  llegan, vuelven y se van, grupos con qué hacer, permanencia por mes de llegada y valor de
  cada cliente; dónde se vende y pueblos cercanos sin ventas; medios de pago, fiado y qué
  tan rápido pagan.
- Pantalla de Usuarios: alta con contraseña temporal generada, edición de nombre, sede y
  roles, restablecimiento de contraseña, desactivación y reactivación del acceso, y consulta
  de los permisos de cada rol por módulo.
- Pantalla de Proveedores: directorio con lo comprado en 12 meses, cuentas por pagar y flete;
  indicadores de concentración; ficha con contacto, últimas compras y notas; alta y edición.
- Pantalla de Bitácora: consulta paginada por usuario, módulo, acción y fechas, detalle de
  cada registro con los campos que cambiaron y reversión con motivo cuando aplica.
- Configuración completa: datos de la empresa y parámetros del negocio (meta mensual,
  margen y ticket objetivo, descuento máximo), además del logo y el correo del contador.
- Sugerencia de llenado en compras (RF-107): al agregar un producto, el costo se llena con
  el último costo pagado a ese proveedor, sin flete; si nunca se le compró, con el costo
  promedio del inventario. La línea indica de dónde salió el valor.
- Pantalla de Reportes: indicadores del período con la evolución de seis meses, los once
  informes agrupados por tipo con vista previa en pantalla y descarga en PDF o Excel, paquete
  contable en ZIP con selección de informes y registro de descargas y envíos.
- Envío del paquete contable al correo del contador con el ZIP adjunto: queda en el registro
  con su destino solo si el correo salió. El correo del contador se guarda en Configuración.
- Pantalla de Proyecciones: modelo por impulsores (clientes compradores, compras por cliente,
  ticket promedio, margen y tendencia) con su rango observado; ajustes con justificación
  auditada; escenarios conservador y optimista del intervalo de predicción (percentiles 10 y
  90); prueba histórica y registro mensual de la precisión del modelo (ADR 017).
- Estados financieros con estructura NIIF para las Pymes: estado de resultados por función
  con detalle por mes, estado de situación financiera con partidas corrientes y no corrientes,
  e indicadores de liquidez; estado de flujos de efectivo por el método directo, con meses
  reales y proyectados.
- Pantalla de Inteligencia de negocio: plan de acción con recomendaciones priorizadas,
  gestión de cobro ordenada por probabilidad de pago, reactivación de clientes inactivos y
  seguimiento de cambios de precio; simulación de escenarios con ocho simuladores (clientes
  requeridos para la meta, reactivación, proveedor alternativo, quiebre de inventario, cupos
  de crédito, capacidad de retiro, sensibilidad a costos y financiación), en lista y panel.
- Las alertas y recomendaciones abren la pantalla en la sección o el filtro al que apuntan
  (`?vista=`, `?seccion=`, `?simulador=`, `?buscar=`, `?segmento=`).
- Mapa de Colombia por municipios con los límites del DANE (MGN 2022), en Estadísticas y
  en el tablero: cada municipio se pinta según lo vendido, los pueblos cercanos sin ventas
  se marcan aparte, abre ampliado donde se vende y se puede ver el país completo, arrastrar
  y acercar. La geometría (1,2 MB, 270 KB comprimida) se descarga solo al abrir el mapa.
- Pantalla de Cartera: por cobrar, vencido, lo que vence esta semana y lo recaudado en el
  mes; quién debe con pestañas por estado (en mora, por vencer, al día) y su estado de cuenta;
  cobro por WhatsApp; abonos que se reparten solos desde la deuda más antigua, con recibo en
  PDF y por WhatsApp; antigüedad por tramos, recaudo de 30 días, próximos vencimientos y
  abonos recientes, que se pueden eliminar con motivo.
- API `GET /api/cartera/panorama` y `GET /api/cartera/clientes`.
- Pantalla de Inventario: valor en bodega (a costo PEPS para quien ve costos), unidades,
  productos por reponer y plata quieta sin ventas en 90 días; existencias con pestañas por
  estado, nivel frente al mínimo y detalle con los lotes en orden PEPS y los últimos
  movimientos; ajustes de entrada o salida con motivo; valor por categoría y lista de qué
  reponer primero.
- API `GET /api/inventario/productos`, `GET /api/inventario/productos/{variante_id}` y
  `GET /api/inventario/panorama`.
- Pantalla de Nueva venta en tres pasos: cliente (con su cupo, saldo a favor y cuentas
  vencidas, o uno nuevo sin salir de la venta), productos con el stock de la sede y
  descuento en porcentaje o en pesos, y pago de contado, repartido en dos medios o a crédito
  con abono. Los totales y la ganancia los calcula el servidor; Ctrl + Enter confirma.
- API `GET /api/ventas/productos` (buscador con stock de la sede) y `POST /api/ventas/cotizacion`
  (los cálculos de la venta sin registrar nada).
- La venta a crédito acepta un abono el mismo día: solo el resto pasa a Cartera y cuenta
  contra el cupo.
- Pantalla de Ventas: cuatro indicadores del mes, historial con pestañas por situación de
  cobro (cobrada, pendiente, crédito, anulada), búsqueda sin tildes, filtro por medio de pago
  y paginación; el detalle de cada venta abre el comprobante PDF, lo envía por WhatsApp o la
  anula con su motivo. Abajo: ventas por día frente a la meta, medios de pago, mejores
  clientes y avisos. El vendedor ve todas las ventas, sin costos ni ganancias.
- API `GET /api/ventas/panorama` y filtros `situacion` y `buscar` en `GET /api/ventas`.
- Buscador del sistema en la barra superior (Ctrl + K): lleva a cualquier pantalla por su
  nombre o por otras palabras, como «deudores» para Cartera.
- Datos de demostración: `python -m everest_api.demostracion` carga en una base vacía
  catorce meses de un negocio de textiles en el norte de Boyacá (unas 700 ventas, 110
  clientes, compras, abonos, gastos, presupuestos, devoluciones y cambios de precio). La
  historia se simula con los servicios reales y queda guardada en un archivo comprimido, así
  que la carga en Neon tarda segundos. Pide el correo y la contraseña de administración y
  la contraseña de los usuarios de prueba; nunca se ejecuta sobre una base con datos.

### Cambiado
- Tablero: con la meta cumplida, la tarjeta muestra el excedente en lugar de «0 ventas»;
  el mejor mes ya no se corta y las alertas no dejan huecos.
- Inteligencia: valores de las recomendaciones en pesos enteros, una sola lectura de precio
  por producto, «Reducir existencias» para lo que rota despacio (distinto de «Liquidar», que
  queda para lo que no se vende) y la gestión de cobro distingue los saldos al día.
- Lenguaje profesional en toda la aplicación según la nueva guía (`docs/guia-de-lenguaje.md`):
  trato impersonal, terminología contable y comercial estándar y «clientes» en lugar de
  «clientas». Aplica a pantallas, mensajes de error del API, recomendaciones, alertas,
  simuladores, plantillas de importación, informes, comprobantes y correos.
- API de Estadísticas e Inteligencia con nombres técnicos: `/clientes` (antes `/clientas`),
  `/recaudo` (antes `/plata`), simuladores `reactivacion`, `proveedor-alternativo`,
  `quiebre-inventario`, `cupos-credito`, `capacidad-retiro`, `sensibilidad-costos` y
  `financiacion`, y `cobro-prioritario` y `clientes-inactivos`; campos y enumeraciones
  equivalentes (`inventario_inmovilizado`, `vendido_a_credito`, `credito_pendiente`,
  `VIABLE`, `PerfilDeRiesgo`, `EstadoRotacion` ALTA/MEDIA/BAJA/SIN_ROTACION…).
- Los informes de flujo de caja y balance pasan a llamarse estado de flujos de efectivo
  (método directo) y estado de situación financiera; el resumen del mes usa nombres contables
  (`utilidad_bruta`, `utilidad_operacional`, `flujo_neto_de_caja`).
- Los escenarios de proyección dejan de ser porcentajes fijos de crecimiento: los campos
  `crecimiento_*_pct` se eliminan de los supuestos.
- Nombres contables en la API de proyecciones, el tablero y la capacidad de retiro:
  `punto_de_equilibrio`, `ventas_objetivo`, `utilidad_operacional`, `margen_de_seguridad`.
- Los enlaces de alertas y recomendaciones apuntan a pantallas existentes (antes algunos
  llevaban a rutas sin pantalla, como `/catalogo` o `/clientes/{id}`).
- El menú muestra Estadísticas, Inteligencia y Proyecciones solo a quien además puede ver
  costos, como ya exigía el API.
- Guardar el presupuesto de un mes lo reemplaza completo: la categoría que no se envía
  queda sin presupuesto (antes solo se agregaban o actualizaban líneas).
- Paleta neutra en el modo claro (fondo gris muy claro, texto casi negro) para seguir el
  diseño aprobado del tablero.

### Seguridad
- Un gasto fijo no se puede registrar dos veces en el mismo mes (doble clic o dos
  personas a la vez); anulado el primero, sí se puede volver a registrar.
- El cupo y el plazo de crédito de un cliente solo los asigna quien tiene
  `cartera.exceder_cupo`; el vendedor sigue registrando y editando los demás datos.
- Pillow solo decodifica JPEG, PNG y WEBP al limpiar adjuntos, como defensa adicional a la
  revisión de la firma. El ERP no usa ImageMath, la parte afectada por CVE-2026-137940.

### Por hacer
- Las 12 pantallas del diseño, cierre de sesión por inactividad (RF-105) y sugerencia de
  llenado (RF-107).
- Despliegue en Google Cloud Run con Secret Manager, Cloud Storage y respaldos diarios.
- Envíos automáticos por correo: paquete mensual al contador y resúmenes.

## [0.5.0] - 2026-12-19

Primera versión publicada: el backend completo. 161 rutas de API, 20 migraciones y
390 pruebas automáticas sobre PostgreSQL.

### Agregado

**Seguridad y acceso**
- Ingreso con JWT de 15 minutos y sesión renovable por cookie protegida. Cada renovación
  entrega un token nuevo, y reutilizar uno viejo cierra todas las sesiones (RF-005, RF-006).
- Contraseñas con Argon2id, mínimo 10 caracteres, rechazo de las más comunes y de los datos
  personales (RF-008, RNF-09).
- Bloqueo por intentos fallidos por cuenta y límite por dirección IP contra ataques a
  muchas cuentas.
- Recuperación de contraseña por correo con Brevo: enlace de un solo uso que vence a los
  15 minutos, sin revelar qué correos existen (RF-007).
- Usuarios y roles creados por el administrador, con contraseña temporal obligatoria de
  cambiar y cierre inmediato de sesiones al cambiar permisos (RF-010).

**Operación**
- Catálogo de productos y variantes con historial de precios (RF-032).
- Inventario por sede con lotes PEPS, kardex y ajustes.
- Ventas de contado y a crédito con costo PEPS, pago dividido, tope de descuento,
  idempotencia y control de concurrencia.
- Cartera: cupo de crédito, abonos desde la deuda más antigua, devoluciones y anulaciones.
- Compras, órdenes de compra con recepciones parciales, devoluciones a proveedor y cuentas
  por pagar.
- Gastos fijos y variables, presupuesto y punto de equilibrio.
- Clientes con ficha CRM, notas con autor, métricas RFM y municipio del catálogo DANE.

**Análisis y decisiones**
- Tablero con indicadores del mes, meta, flujo de caja, mapa por territorio y alertas.
- Estadísticas en 13 bloques con período comparable.
- Proyecciones: estado de resultados, balance, flujo de caja y punto de equilibrio.
- Inteligencia de negocio: 8 simuladores con datos reales y panel de recomendaciones.

**Documentos y datos**
- Comprobantes y recibos en PDF con el logo de la empresa y mensaje listo para
  WhatsApp.
- 11 informes en PDF y Excel, paquete para el contador e historial inalterable.
- Importación de productos, clientes y ventas desde Excel o CSV con vista previa y carga de
  todo o nada (RF-062).
- Bitácora de auditoría con filtros y reversión de operaciones (RF-066, RF-067).
- Adjuntos: soportes de compras y gastos y logo de la empresa, con revisión del contenido,
  limpieza de metadatos y huella SHA-256 (RF-003, RF-056).
- Módulos activables: Cartera, Analítica, Planeación, Documentos e Inteligencia (RF-004).
- Reinicio del sistema con confirmación, contraseña y respaldo previo descargable (RF-068).

### Seguridad
- Permisos verificados en el servidor en todas las rutas (RNF-10).
- Auditoría de todo cambio con usuario, IP y estado antes y después. La base rechaza
  modificarla, borrarla o vaciarla (RNF-12).
- Encabezados de seguridad (HSTS, CSP, nosniff, anti-iframe), límite de 6 MB por petición
  y documentación de la API apagada en producción.
- Dinero en decimal exacto, nunca en punto flotante (RNF-06).
- CI en cada push: estilo y formato (Ruff), tipos estrictos (mypy), migraciones sin
  diferencias, pruebas e imagen Docker.

[Sin publicar]: https://github.com/juliethcrz/everest-erp/compare/v0.5.0...develop
[0.5.0]: https://github.com/juliethcrz/everest-erp/releases/tag/v0.5.0
