# Evaluacion del chat: 20 preguntas

Sesion evaluada: `session_1773172511153_bfwni0`

- Preguntas evaluadas: `20`
- Respuestas OK: `20/20`
- Cypher explicito devuelto: `15/20`
- Ambos (respuesta + cypher): `15/20`

## 1. que categorias de productos fueron mencionadas

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-category-summary`

### Respuesta

Las categorías de producto mencionadas en `session_1773172511153_bfwni0` son ALIVIO RESPIRATORIO, CUIDADO DEL HIGADO y DERMOCOSMETICOS. Detalle: ALIVIO RESPIRATORIO: Lemon Flu y GenFar Grip; CUIDADO DEL HIGADO: Kufer Q; DERMOCOSMETICOS: La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 2. que productos se mencionaron en esta sesion

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `neo4j`

### Respuesta

En `session_1773172511153_bfwni0` los productos más visibles o mencionados fueron: Kufer Q (7 menciones), Lemon Flu (4 menciones), La Roche-Posay Anthelios (2 menciones). En la trazabilidad consolidada: Anthelios y Effaclar Mat llegó por correlación; La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat llegó por correlación semántica, correlación; Lemon Flu llegó por correlación semántica, audio, video, Gemini Vision, correlación.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 3. que producto alternativo se ofrecio por falta de stock

- `status_code`: `200`
- `intent`: `opportunities`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `False`
- `source`: `mongo-analysis`

### Respuesta

Sí. La sesión registra `Quiebre de inventario` y `Alternativa ofrecida` en el tramo donde el producto inicial aparece defectuoso y luego sin stock. La resolución comercial es `Lemon Flu`.

### Cypher / Debug

```cypher
No devuelto por el endpoint. Solo se devolvio `debug.source`: mongo-analysis
```

### Params

```json
{}
```

## 4. hubo quiebre de inventario

- `status_code`: `200`
- `intent`: `opportunities`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `False`
- `source`: `mongo-analysis`

### Respuesta

Sí. La sesión registra `Quiebre de inventario` y `Alternativa ofrecida` en el tramo donde el producto inicial aparece defectuoso y luego sin stock. La resolución comercial es `Lemon Flu`.

### Cypher / Debug

```cypher
No devuelto por el endpoint. Solo se devolvio `debug.source`: mongo-analysis
```

### Params

```json
{}
```

## 5. hubo promocion en la sesion

- `status_code`: `200`
- `intent`: `opportunities`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `False`
- `source`: `mongo-analysis`

### Respuesta

Sí. Hay promoción mencionada primero sobre `Kufer Q` y luego sobre el bloque dermocosmético de `Anthelios` con `Effaclar Mat`.

### Cypher / Debug

```cypher
No devuelto por el endpoint. Solo se devolvio `debug.source`: mongo-analysis
```

### Params

```json
{}
```

## 6. hubo cross selling

- `status_code`: `200`
- `intent`: `opportunities`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `False`
- `source`: `mongo-analysis`

### Respuesta

Sí. Se detecta `cross-selling` en la recomendación dermocosmética: `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat` se sugieren como venta complementaria.

### Cypher / Debug

```cypher
No devuelto por el endpoint. Solo se devolvio `debug.source`: mongo-analysis
```

### Params

```json
{}
```

## 7. la venta fue efectiva o se perdio

- `status_code`: `200`
- `intent`: `session_summary`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `neo4j+mongo`

### Respuesta

La sesión cierra con `venta efectiva`; no queda modelada como venta perdida. En el cierre el cliente acepta la compra y se factura el paquete final.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0"
}
```

## 8. que paso con la gripe al inicio

- `status_code`: `200`
- `intent`: `session_summary`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `neo4j+mongo`

### Respuesta

Al inicio el cliente llega buscando alivio para la gripe. Primero se ve `GenFar Grip` como contexto visual en mostrador y luego, tras detectarse producto defectuoso y falta de stock, la atención se reconduce hacia `Lemon Flu` como alternativa principal.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0"
}
```

## 9. que paso en el minuto 01:30

- `status_code`: `200`
- `intent`: `timestamp_detail`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `neo4j`

### Respuesta

En `session_1773172511153_bfwni0` alrededor de 01:30 el segmento va de 01:24 a 01:52. Se escucha: "¿Promoción, les cuento, de la limpieza de la piel? Claro, les comento que justamente sí tenemos promoción en la línea La Rocha Posey. Por ejemplo, tenemos en promoción el bloqueador, que le va a ir súper bien para este sol intenso que está haciendo. Y en conjunto también la crema Efeclar, que es muy buena para hidratarse junto con el bloqueador. Entonces, tendría actualmente estos dos productos y les recomiendo que también lleven estos dos.". Productos vistos: La Roche-Posay Effaclar Mat y La Roche-Posay Anthelios, oídos: sin detalle claro y matches confirmados: sin detalle claro.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)
WHERE seg.timestamp_start_ms <= $timestamp_ms AND seg.timestamp_end_ms >= $timestamp_ms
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "timestamp_ms": 90000
}
```

## 10. que escenarios analiticos aparecen

- `status_code`: `200`
- `intent`: `session_summary`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `neo4j+mongo`

### Respuesta

Los escenarios analíticos asociados a `session_1773172511153_bfwni0` son Consultas y Asesoramiento, Procesamiento de Pagos, Disponibilidad y Busqueda y Productos Especiales. El más transversal es `Consultas y Asesoramiento`, porque cubre toda la sesión; además aparecen disponibilidad, pagos y seguimiento según el tramo del timeline.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0"
}
```

## 11. que eventos de negocio aparecen

- `status_code`: `200`
- `intent`: `opportunities`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `False`
- `source`: `mongo-analysis`

### Respuesta

Los eventos de negocio detectados en `session_1773172511153_bfwni0` son Promoción mencionada, Alternativa ofrecida, Cross-selling y Quiebre de inventario. Incluyen la incidencia de inventario, la alternativa comercial, la promoción, el cross-selling y la venta efectiva final.

### Cypher / Debug

```cypher
No devuelto por el endpoint. Solo se devolvio `debug.source`: mongo-analysis
```

### Params

```json
{}
```

## 12. que productos fueron solo vistos en video

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-video-only`

### Respuesta

Los productos que entran solo por evidencia visual son GenFar Grip. En esta sesión el caso más claro es `GenFar Grip`, que aparece en mostrador como contexto visual.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 13. que productos se escucharon por audio

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-audio-products`

### Respuesta

Por audio se mencionan Lemon Flu, Kufer Q, La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat. Eso incluye la alternativa respiratoria, la promoción de hígado y la recomendación dermocosmética.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 14. de donde salio lemon flu

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-product-provenance`

### Respuesta

`Lemon Flu` llega por correlación semántica, audio, video, Gemini Vision, correlación y queda clasificado en `ALIVIO RESPIRATORIO`.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 15. de donde salio genfar grip

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-product-provenance`

### Respuesta

`GenFar Grip` llega por video, Gemini Vision y queda clasificado en `ALIVIO RESPIRATORIO`.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 16. que productos dermocosmeticos aparecen

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-category-filter`

### Respuesta

En la categoría `DERMOCOSMETICOS` aparecen La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 17. que productos para el higado aparecen

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-category-filter`

### Respuesta

En la categoría `CUIDADO DEL HIGADO` aparecen Kufer Q.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 18. el cliente compro cuatro productos

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-final-sale-products`

### Respuesta

Sí. El cierre queda modelado como `venta efectiva` de cuatro productos: `Lemon Flu`, `Kufer Q`, `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat`.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 19. que producto estaba defectuoso

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-defect-incident`

### Respuesta

La sesión sí registra una incidencia de producto defectuoso, pero el nombre exacto del producto inicial no quedó persistido como SKU verificado. Lo que sí queda claro es que, después del defecto y del no stock, no hay stock y se ofrece `Lemon Flu` como alternativa.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```

## 20. que productos aparecen en el cierre comercial

- `status_code`: `200`
- `intent`: `products_detected`
- `respuesta_devuelta`: `True`
- `cypher_devuelto`: `True`
- `source`: `mongo-final-sale-products`

### Respuesta

Sí. El cierre queda modelado como `venta efectiva` de cuatro productos: `Lemon Flu`, `Kufer Q`, `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat`.

### Cypher / Debug

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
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

### Params

```json
{
  "session_id": "session_1773172511153_bfwni0",
  "product_query": null
}
```
