# ADR 017. Proyección por impulsores con escenarios estadísticos

**Estado:** aceptada · diciembre de 2026

## Contexto

La primera versión de Proyecciones pedía tres porcentajes de crecimiento escritos a mano
(conservador, base y optimista). Eran suposiciones sin respaldo: el modelo no decía de dónde
salían ni si acertaba. La administración necesita proyecciones que se puedan defender ante un
banco o un socio y que mejoren con el uso.

## Decisión

1. **Impulsores.** La venta de un mes normal se descompone en clientes compradores (sin
   temporada) × compras por cliente × ticket promedio, más el margen bruto. Cada impulsor vale
   la mediana de los últimos 6 meses usados y muestra su rango observado (mínimo, mediana y
   máximo).
2. **Ajustes con evidencia.** La administración puede fijar un impulsor, pero con una
   justificación de al menos 10 caracteres. El ajuste queda en `ajustes_impulsor` con usuario y
   fecha; al reemplazarlo o restablecerlo se marca como retirado, nunca se borra. Si el valor
   queda fuera del rango observado, la pantalla lo señala.
3. **Tendencia y escenarios.** La tendencia sale de una recta de mínimos cuadrados sobre el
   logaritmo de la venta sin temporada. Los escenarios son el intervalo de predicción de esa
   recta: el conservador es el percentil 10 y el optimista el 90 (t de Student con n − 2 grados
   de libertad). El rango se abre a medida que el mes se aleja y cuando la historia es corta.
4. **Precisión medida.** Una prueba histórica proyecta cada uno de los últimos meses solo con
   los meses anteriores y reporta el error medio y cuántos meses cayeron dentro del rango.
   Además, la proyección de cada mes queda fijada en `proyecciones_registradas` la primera vez
   que se consulta y se evalúa al cierre.

## Consecuencias

Cada cifra proyectada tiene un origen trazable y una medida de confianza. Con menos de 3 meses
representativos no hay tendencia ni rango, y la pantalla lo dice. El retiro, la
reinversión, los gastos adicionales y la caja contada siguen siendo decisiones de la
administración, no estimaciones.

## Alternativas descartadas

- **Holt-Winters o SARIMA con statsmodels:** técnicas sólidas, pero necesitan unos 24 meses
  de historia para estimar la temporada, agregan una dependencia pesada a la imagen de Cloud
  Run y son más difíciles de explicar a quien usa la pantalla.
- **Porcentajes fijos por escenario:** simples, pero sin respaldo ni forma de medir su acierto.
