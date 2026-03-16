# Guia De Video Mockup Micia Ambulante

## Objetivo

Esta guia acompana la demo temporal integrada servida desde `micia_multimodal` para grabar un video coherente del sistema `Micia Ambulante`.

La narrativa sugerida es:

1. evidencia de sesion
2. procesamiento backend
3. resultados persistidos
4. lectura en dashboard
5. consulta asistida por chat

## Dataset De Demo

Usar hasta 3 sesiones del inventario que aparezcan en `/dashboard` al cargar la vista.

### Sesion Ancla

- Preferir una sesion `completed`.
- Debe mostrar timeline, correlaciones y productos.
- Sera la sesion principal para:
  - detalle de timeline
  - panel de productos
  - panel de correlaciones
  - preguntas del chat

### Sesion De Respaldo

- Segunda sesion `completed` o persistida en Neo4j.
- Se usa si la sesion ancla tiene pocos datos o si se quiere grabar una toma alternativa.

### Sesion Operativa

- Opcionalmente una sesion `processing` o `uploading`.
- Sirve para mencionar que el backend soporta flujo operativo y estados de procesamiento.

## Guion De Grabacion

### Escena 1. Apertura

- Abrir `/dashboard`.
- Mostrar el bloque superior con branding `Micia Ambulante`.
- Decir que esta es una vista previa integrada montada sobre el backend operativo de `micia_multimodal`.

### Escena 2. Panorama Ejecutivo

- Mostrar KPIs, graficos y tarjetas de estado.
- Explicar que el dashboard toma datos reales del backend donde ya existe soporte operativo.
- Mencionar Mongo y Neo4j como capas de persistencia y consulta.

### Escena 3. Sesion Activa

- Ir a `Sesion activa`.
- Seleccionar la `sesion ancla`.
- Mostrar el resumen narrativo, las metricas y la ubicacion.

### Escena 4. Timeline Y Evidencia

- Abrir 1 o 2 segmentos del timeline.
- Mostrar transcripcion resumida, productos detectados y badge de correlacion.
- Abrir el detalle tecnico de un segmento.
- Reforzar que esto proviene del pipeline multimodal.

### Escena 5. Productos Y Correlaciones

- Mostrar productos destacados.
- Mostrar correlaciones destacadas.
- Relacionar verbalmente estos paneles con la sesion activa.

### Escena 6. Chat Analitico

- Ir a `Chat analitico`.
- Mantener la misma sesion activa.
- Ejecutar 3 a 5 preguntas guiadas.

Preguntas recomendadas:

- `Que ocurrio en esta sesion?`
- `Que productos destacaron en esta interaccion?`
- `Que correlaciones o anomalías vale la pena mostrar?`
- `Como explico el flujo backend de esta sesion?`
- `Que evidencia puedo destacar en el video?`

### Escena 7. Cierre

- Volver al panorama general.
- Cerrar con el mensaje: el dashboard operativo y el modulo conversacional convergeran en el sistema integrado `Micia Ambulante`.

## Recomendaciones De Presentacion

- Hablar del chat como `asistente conversacional de analitica`.
- No usar la expresion `data quemada`.
- Si una respuesta esta guiada, presentarla como `vista previa funcional del modulo conversacional`.
- Mantener el recorrido siempre sobre la misma sesion para que dashboard y chat sean consistentes.

## Checklist Tecnico Antes De Grabar

- Verificar que `/dashboard` cargue sin errores visuales.
- Verificar que aparezcan sesiones en el inventario.
- Confirmar que al menos una sesion tenga timeline y productos.
- Probar las preguntas guiadas del chat antes de grabar.
- Tener una segunda sesion lista como respaldo.

## Tomas De Respaldo

- Una toma completa del panorama ejecutivo.
- Una toma corta de la sesion activa.
- Una toma corta solo del chat con 2 preguntas.
