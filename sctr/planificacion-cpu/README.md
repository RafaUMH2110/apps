# Simulador de planificación de CPU

Aplicación web didáctica para comparar algoritmos de planificación de procesos. Es un solo fichero, `index.html`, sin servidor, sin instalación y sin dependencias externas: basta con abrirlo en el navegador o publicarlo con GitHub Pages.

Material de apoyo del Tema 4 (Planificación de procesos) de *Sistemas de Control en Tiempo Real*, 4.º curso del Grado en Ingeniería Electrónica y Automática.

## Qué hace

1. **Procesos.** Se elige uno de los 11 conjuntos de ejemplo, se genera uno al azar o se edita la tabla (nombre, llegada, ráfaga, prioridad y cola; hasta 8 procesos).
2. **Algoritmo.** Se elige uno de los siete y se ajustan sus parámetros.
3. **Simulación.** Se reproduce paso a paso el movimiento de los procesos entre la cola de preparados y la CPU, con el motivo de cada decisión.
4. **Salida.** Diagrama de Gantt, cronograma por proceso, tiempos de retorno, espera y respuesta, utilización, productividad, cambios de contexto, traza de la cola y comparación de los siete algoritmos.

## Algoritmos y parámetros por defecto

| Algoritmo | Parámetros por defecto |
|---|---|
| FCFS | Ninguno |
| SJF | No expulsivo |
| SRTF (SRJF) | Expulsivo |
| Round Robin | Cuanto q = 4 |
| Prioridades | Número menor = más prioritario, no expulsiva, sin envejecimiento |
| Colas multinivel | Sistema (FCFS), tiempo real (prioridades expulsivas), interactivos (RR, q = 4), por lotes (SJF); una cola superior expulsa |
| Colas realimentadas | Q0 (RR, q = 4), Q1 (RR, q = 8), Q2 (FCFS); una cola superior expulsa; sin reinicio periódico |

El coste del cambio de contexto es 0 por defecto y se aplica a todos los algoritmos. Los convenios (empates, orden de llegada, qué ocurre al expulsar) están al final de la propia aplicación.

## Comprobación

`node pruebas.js` compara el motor con los ejemplos resueltos de los apuntes.

## Privacidad

No envía datos. La última configuración se guarda solo en el navegador.

## Autoría

Rafael Puerto. Departamento de Ingeniería de Sistemas y Automática, Universidad Miguel Hernández.
Contenido generado con IA · Revisado por el autor.
