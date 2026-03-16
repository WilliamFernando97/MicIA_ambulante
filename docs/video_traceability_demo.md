# Sesion Trazable Para Video

## Sesion protagonista

- `session_1773172511153_bfwni0`
- Ubicacion visible: `Agencia Centro`
- Tipo: `bodycam`

## Comando para preparar la sesion

Ejecuta este comando desde `micia_multimodal`:

```powershell
docker exec micia_bl_api python /app/scripts/prepare_traceability_video_session.py
```

El script deja la sesion coherente en:

- Mongo `sessions`
- Mongo `analyses`
- Mongo `pipeline_results`
- Neo4j

## Historia exacta que quedara visible

La sesion cuenta esta secuencia:

1. El cliente llega buscando alivio para la gripe.
2. El primer producto presentado presenta una incidencia: esta defectuoso y ademas no hay stock.
3. El asesor resuelve la situacion ofreciendo `Lemon Flu` como alternativa.
4. Luego recomienda `Kufer Q` para el higado y lo presenta como promocion.
5. Como venta complementaria, muestra `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat`.
6. El cliente acepta el bloqueador y el hidratante, y se cierra una venta efectiva de cuatro productos.

## Lo que se inserta y debe verse en el front

### Productos principales

- `Lemon Flu`
- `Kufer Q`
- `La Roche-Posay Anthelios`
- `La Roche-Posay Effaclar Mat`

### Hallazgos que deben verse

- Incidencia por producto defectuoso.
- Resolucion por alternativa ofrecida.
- Promocion de `Kufer Q`.
- Cross-selling dermocosmetico con `Anthelios` y `Effaclar Mat`.
- Venta efectiva al cierre.
- Correlaciones audio-video en `Lemon Flu`, `Kufer Q`, `Anthelios` y `Effaclar Mat`.

### Segmentos clave del timeline

1. `00:00 - 00:22`: necesidad de gripe y primera oferta.
2. `00:28 - 00:58`: incidencia por producto defectuoso y recomendacion de `Lemon Flu`.
3. `00:58 - 01:23`: recomendacion y promocion de `Kufer Q`.
4. `01:24 - 01:53`: recomendacion de `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat`.
5. `01:54 - 02:08`: aceptacion del cliente y cierre comercial.

## Dónde ver cada parte durante el video

### Dashboard

- Sesion activa: `session_1773172511153_bfwni0`
- Timeline: debe mostrar la incidencia, la alternativa, la promocion y el cierre.
- Productos: deben aparecer `Lemon Flu`, `Kufer Q`, `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat`.
- Correlaciones: deben aparecer relaciones de alta confianza en los segmentos de recomendacion y cierre.

### Chat analitico

En el panel `Traza Cypher` se ve:

- La pregunta en lenguaje natural.
- El query Cypher usado por el backend.
- Los parametros enviados.

### Neo4j Browser

Usa [http://localhost:7474](http://localhost:7474) con:

- Usuario: `neo4j`
- Password: `neo4jpassword123`

## Preguntas naturales y Cypher del chat

### 1. Resumen de la sesion

Pregunta natural:

`Que pidio el cliente y como termino la interaccion`

Cypher del chat:

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})
OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(:TimelineSegment)-[mc:MATCH_CONFIRMED]->(:Product)
OPTIONAL MATCH (s)-[:TOTAL_PRODUCTS]->(p:Product)
RETURN s.session_id as session_id,
       l.id as location,
       s.session_type as session_type,
       s.started_at as started_at,
       s.completed_at as completed_at,
       count(DISTINCT seg) as total_segments,
       count(DISTINCT mc) as total_correlations,
       count(DISTINCT p) as unique_products,
       coalesce(s.cobertura_audio_video, 0) as cobertura
LIMIT 1
```

### 2. Productos mencionados y vistos

Pregunta natural:

`Que productos pidio el cliente y cuales aparecen en video`

Cypher del chat:

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE NULL IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower(NULL)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower(NULL)
RETURN coalesce(p.sku, "") as sku,
       coalesce(p.nombre, "Sin nombre") as nombre,
       count(*) as mentions,
       sum(CASE WHEN type(r) = "SEEN" THEN 1 ELSE 0 END) as seen_mentions,
       sum(CASE WHEN type(r) = "HEARD" THEN 1 ELSE 0 END) as heard_mentions,
       sum(CASE WHEN type(r) = "MATCH_CONFIRMED" THEN 1 ELSE 0 END) as matched_mentions,
       min(seg.timestamp_start_ms) as first_seen_ms,
       max(seg.timestamp_end_ms) as last_seen_ms
ORDER BY mentions DESC, nombre ASC
LIMIT 12
```

### 3. Correlaciones audio-video

Pregunta natural:

`Que correlacion destaca en esta sesion`

Cypher del chat:

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:MATCH_CONFIRMED]->(p:Product)
RETURN seg.segment_id as segment_id,
       seg.timestamp_start_ms as start_ms,
       seg.timestamp_end_ms as end_ms,
       coalesce(r.match_type, "unknown") as match_type,
       coalesce(r.confidence, "baja") as confidence,
       coalesce(p.nombre, "Sin nombre") as product_name,
       coalesce(p.sku, "") as product_sku
ORDER BY seg.timestamp_start_ms ASC
LIMIT 15
```

### 4. Momento puntual del timeline

Pregunta natural:

`Que paso en el minuto 01:30`

Cypher del chat:

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})-[:HAS_SEGMENT]->(seg:TimelineSegment)
WHERE seg.timestamp_start_ms <= 90000 AND seg.timestamp_end_ms >= 90000
OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
OPTIONAL MATCH (seg)-[:SEEN]->(seen_p:Product)
OPTIONAL MATCH (seg)-[:HEARD]->(heard_p:Product)
OPTIONAL MATCH (seg)-[mc:MATCH_CONFIRMED]->(match_p:Product)
RETURN seg {
    .segment_id,
    .timestamp_start_ms,
    .timestamp_end_ms,
    .duration_ms,
    .has_audio,
    .has_video,
    .has_correlation
} as segment,
audio {.text, .speaker, .word_count} as audio,
collect(DISTINCT seen_p {.sku, .nombre}) as seen_products,
collect(DISTINCT heard_p {.sku, .nombre}) as heard_products,
collect(DISTINCT {
    sku: match_p.sku,
    nombre: match_p.nombre,
    match_type: mc.match_type,
    confidence: mc.confidence
}) as confirmed_matches
LIMIT 1
```

## Queries graficos para Neo4j Browser

### Query grafico 1: vista completa de la sesion

Contraparte natural:

`Muéstrame toda la traza de la sesion desde la ubicacion hasta productos y audio`

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})
OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
OPTIONAL MATCH (seg)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(prod:Product)
RETURN s, l, seg, audio, r, prod
ORDER BY seg.timestamp_start_ms
```

### Query grafico 2: productos clave de la historia

Contraparte natural:

`Muéstrame solo los productos que sostienen la historia comercial`

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})-[:HAS_SEGMENT]->(seg:TimelineSegment)
MATCH (seg)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE p.nombre IN [
  'Lemon Flu',
  'Kufer Q',
  'La Roche-Posay Anthelios',
  'La Roche-Posay Effaclar Mat'
]
RETURN s, seg, r, p
ORDER BY seg.timestamp_start_ms
```

### Query grafico 3: momento dermocosmetico

Contraparte natural:

`Muéstrame el momento donde se recomienda Anthelios y Effaclar Mat`

```cypher
MATCH (s:Session {session_id: 'session_1773172511153_bfwni0'})-[:HAS_SEGMENT]->(seg:TimelineSegment)
WHERE seg.timestamp_start_ms <= 90000 AND seg.timestamp_end_ms >= 90000
OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
OPTIONAL MATCH (seg)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
RETURN s, seg, audio, r, p
```

## Orden de grabacion sugerido

1. Mostrar el fragmento de interaccion real.
2. Entrar al dashboard y seleccionar `session_1773172511153_bfwni0`.
3. Recorrer timeline, productos y correlaciones.
4. Abrir el chat y lanzar 3 preguntas:
   - `Que pidio el cliente y como termino la interaccion`
   - `Que productos pidio el cliente y cuales aparecen en video`
   - `Que paso en el minuto 01:30`
5. Abrir `Traza Cypher` y mostrar el query correspondiente a cada pregunta.
6. Ir a Neo4j Browser y ejecutar:
   - `Query grafico 1`
   - `Query grafico 2`
   - `Query grafico 3`
7. Cerrar con el valor de la trazabilidad completa.

## Guion completo del video

### Apertura

`En esta version vamos a mostrar la trazabilidad completa de una sesion real, desde lo que ocurre en la interaccion hasta la forma en que ese mismo caso queda disponible en el dashboard, en el chat analitico y en la capa de grafo para su consulta.`

### Mientras muestras la interaccion

`En esta sesion, el cliente llega buscando alivio para la gripe. Durante la atencion aparece una incidencia importante: el primer producto ofrecido esta defectuoso y ademas no hay stock. A partir de ese punto, el asesor reencamina la venta ofreciendo Lemon Flu como alternativa, luego presenta Kufer Q para el higado y finalmente realiza una recomendacion complementaria con Anthelios y Effaclar Mat de La Roche-Posay.`

### Entrada al dashboard

`Una vez finalizado el procesamiento, la sesion queda consolidada en el dashboard con su timeline, productos, correlaciones y hallazgos operativos. Aqui ya podemos seguir exactamente la historia de la interaccion, ver en que momento aparece la incidencia, donde se resuelve, y como evoluciona hasta una venta efectiva.`

### Timeline y hallazgos

`En el timeline vemos primero la necesidad por gripe, despues la incidencia por producto defectuoso, luego la recomendacion de Lemon Flu, la promocion de Kufer Q y finalmente el bloque dermocosmetico con Anthelios y Effaclar Mat. Esto permite leer la sesion no solo como una conversacion, sino como una secuencia operativa completa.`

### Productos y correlaciones

`En la vista de productos y correlaciones observamos que los productos mas importantes de la historia quedan trazados tanto por audio como por video. Esto es clave porque ya no solo sabemos que se mencionaron, sino tambien que hubo evidencia visual consistente en la misma sesion.`

### Chat analitico

`Ademas del dashboard, podemos consultar la sesion con lenguaje natural. Por ejemplo, podemos pedir un resumen de la interaccion, preguntar que productos fueron mencionados y cuales se vieron en video, o revisar un momento puntual del timeline. Y algo importante es que, junto a cada respuesta, tambien podemos ver la traza Cypher que se genero para consultar esa misma sesion.`

### Neo4j Browser

`Esa misma trazabilidad la podemos abrir en Neo4j Browser para visualizar el grafo. Aqui vemos la sesion conectada con sus segmentos, el audio, los productos vistos, los productos oidos y las correlaciones confirmadas. De esta forma, el analisis conversacional y el analisis estructurado quedan alineados sobre una misma evidencia.`

### Cierre

`Con esta trazabilidad completa, la plataforma no solo registra una interaccion, sino que la convierte en un caso explorable de punta a punta. Podemos entender que ocurrio, validar la evidencia, consultar los hallazgos en lenguaje natural y navegar el grafo subyacente sin perder el contexto comercial y operativo de la sesion.`
