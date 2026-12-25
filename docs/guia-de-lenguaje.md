# Guía de lenguaje de Everest ERP

Cómo se escriben los textos que ve quien usa el sistema: títulos, botones, mensajes,
estados vacíos, errores del API y textos que genera el backend. Aplica al frontend y al
backend por igual.

## Principios

1. **Impersonal.** El sistema no le habla a nadie de tú ni de usted: describe el dato o
   la acción. «Utilidad del mes», no «Te quedó». «Registrar abono», no «Registra el abono».
2. **Terminología contable y comercial estándar en Colombia.** Cuentas por cobrar, cartera
   vencida, margen bruto, utilidad operacional, rotación de inventario. Si existe el
   término técnico, se usa el término técnico.
3. **Preciso y breve.** Un título nombra el dato; un subtítulo dice el alcance o el
   período. Nada de frases de ánimo, chistes ni exclamaciones.
4. **Neutro en género.** «Clientes», nunca «clientas». «El propietario» o «la gerencia»
   solo cuando haga falta un sujeto.
5. **Cifras con su referencia.** Un porcentaje dice de qué es: «18 % de las ventas»,
   «+2,1 pp frente al período anterior».

## Glosario

| Se usa | En lugar de |
|---|---|
| Cuentas por cobrar · Cartera | Lo que te deben |
| Cartera vencida · Días de mora | Deudas atrasadas · Lleva X días sin pagar |
| Ventas a crédito | Fiado |
| Recaudo · Abono | Lo que entró · Lo que pagó |
| Cuentas por pagar | Lo que se le debe al proveedor |
| Ingresos · Egresos · Flujo de caja | Entró · Salió · Cómo se mueve la plata |
| Costo de la mercancía vendida | Lo que costó lo vendido |
| Margen bruto · Utilidad bruta | Lo que deja |
| Utilidad operacional · Margen neto | Te quedó · Lo que queda en el bolsillo |
| Gastos fijos · Gastos operacionales | Lo que se paga todos los meses · En qué se va la plata |
| Punto de equilibrio | Para no perder |
| Ticket promedio | Lo que compra cada cliente en promedio |
| Rotación de inventario · Días de inventario | Qué tan rápido sale · Alcanza para |
| Inventario inmovilizado (más de 90 días) | Plata quieta |
| Quiebre de inventario · Producto agotado | Se acabó |
| Clientes inactivos · Reactivación | Dormidas · Se están enfriando · Recuperar |
| Frecuencia de compra | Cada cuánto vuelve |
| Retención · Tasa de recompra | Vuelven a comprar · Siguen comprando |
| Concentración de ventas | Dependes de pocos clientes |
| Segmentación RFM (Campeones, Leales…) | — (los nombres de segmento se conservan) |
| Escenario · Simulación | Qué pasaría si |
| Orden de compra · Recepción | Lo que se pidió · Lo que llegó |
| Anular (con motivo) | Borrar |
| Período anterior | Antes · El mes pasado (en comparaciones) |

## Patrones por tipo de texto

| Tipo | Forma | Ejemplo |
|---|---|---|
| Título de tarjeta | Sustantivo: el dato | «Flujo de caja», «Gasto por categoría» |
| Subtítulo | Alcance y período | «Ingresos y egresos de los últimos seis meses» |
| Botón | Verbo en infinitivo + objeto | «Registrar abono», «Exportar PDF», «Ver cartera» |
| Indicador | Nombre corto + referencia | «Margen bruto · 41,0 % de las ventas netas» |
| Estado vacío | Hecho + condición | «Sin ventas en el período seleccionado.» |
| Aviso | Hecho + acción posible | «3 gastos fijos vencidos sin registrar. Revisar en Gastos fijos.» |
| Error | Qué falló + qué hacer | «No fue posible cargar la información. Verifique la conexión e intente de nuevo.» |
| Confirmación (toast) | Hecho en participio | «Abono registrado: $120.000», «Gasto anulado» |
| Recomendación del sistema | Hallazgo + dato que lo sustenta | «Concentración de compras en Samytex: 82 % del año» |

Los errores y confirmaciones que piden una acción del usuario usan infinitivo o la forma
impersonal con «se»: «Verifique» solo en mensajes de error, que son el único lugar donde
la convención de software en español admite el imperativo de usted.

## Excepciones

- **Mensajes a los clientes de Everest** (cobros y reactivación por WhatsApp): conservan
  un tono cordial y cercano, porque los lee el cliente y no el usuario del sistema.
- **Nombres propios del negocio** (Everest, productos, proveedores) se escriben como los
  registra el usuario.
- **Saludo del tablero:** «Buenos días, Lidia» se conserva como única fórmula de cortesía.

## Antes y después

| Antes | Después |
|---|---|
| Te quedó $1.540.000 | Utilidad operacional: $1.540.000 |
| En qué se va la plata | Gasto por categoría |
| Nadie te debe. Buen trabajo. | Sin cuentas por cobrar pendientes. |
| Dependes casi solo de Samytex | Concentración de compras en Samytex: 82 % del año |
| Escribirle a 6 clientas que se están enfriando | 6 clientes superaron su frecuencia habitual de compra |
| Plata quieta | Inventario inmovilizado |
| Cómo te pagaron este mes | Recaudo por medio de pago |
| No se pudo cargar. Revisa tu conexión. | No fue posible cargar la información. Verifique la conexión. |
| ¿Me conviene pedir prestado? | Escenarios de financiación |
