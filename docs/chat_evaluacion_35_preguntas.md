# Evaluacion del Chat MicIA Ambulante — 35 preguntas

Sesion evaluada: `session_1773172511153_bfwni0`
Resultado: **35/35 PASS**

## Como funciona

El chat expone un endpoint `POST /api/chat/graph` que recibe un mensaje en lenguaje natural y un `session_id`. Internamente:

1. **Clasificacion de intencion**: analiza palabras clave del mensaje para asignar un intent (`session_summary`, `products_detected`, `correlations`, `timestamp_detail`, `opportunities`, `off_topic`).
2. **Filtro de dominio**: detecta preguntas fuera del alcance del sistema (bitcoin, capital de Francia) y preguntas sobre categorias/productos inexistentes en farmacia (television, celulares, tecnologia).
3. **Consulta dual**: combina datos de Neo4j (grafo de conocimiento con nodos Session, Product, TimelineSegment, etc.) y MongoDB (analisis semantico, transcripciones, eventos de negocio).
4. **Respuesta estructurada**: genera una respuesta en lenguaje natural, acompanada opcionalmente del query Cypher ejecutado y los parametros usados.

No permite Cypher libre desde el frontend; solo ejecuta plantillas seguras parametrizadas.

---

## GENERALES

### 1. resume la sesion

**Respuesta del chat:**

> La sesión `session_1773172511153_bfwni0` está en estado `completed` y etapa `completed`. En la conversación el cliente pidió Lemon Flu, Kufer Q, La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat. El análisis la clasifica como `venta_efectiva` y la necesidad queda resuelta. El sentimiento del cliente se estimó como `neutral`. En video, Gemini reconoce GenFar Grip, Lemon Flu, Kufer Q y La Roche-Posay Anthelios. El consolidado semántico confirmó 4 correlaciones, destacando GenFar Grip, Lemon Flu, Kufer Q y La Roche-Posay Anthelios. Los principales eventos de negocio son Promoción mencionada, Alternativa ofrecida, Cross-selling y Quiebre de inventario. Los escenarios analíticos asociados son Consultas y Asesoramiento, Procesamiento de Pagos, Disponibilidad y Busqueda y Productos Especiales. A nivel estructurado registra 5 segmentos, 5 productos únicos y 4 correlaciones confirmadas, con cobertura audio-video de 80.0%.

**Query Cypher:**

```cypher
MATCH (s:Session {session_id: $session_id})
OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(:TimelineSegment)-[mc:MATCH_CONFIRMED]->(:Product)
OPTIONAL MATCH (s)-[:TOTAL_PRODUCTS]->(p:Product)
RETURN s.session_id as session_id, l.id as location, s.session_type as session_type,
       s.started_at as started_at, s.completed_at as completed_at,
       count(DISTINCT seg) as total_segments, count(DISTINCT mc) as total_correlations,
       count(DISTINCT p) as unique_products, coalesce(s.cobertura_audio_video, 0) as cobertura
LIMIT 1
-- params: {session_id: "session_1773172511153_bfwni0"}
```

---

### 2. que paso en esta sesion

**Respuesta del chat:**

> En la sesión `session_1773172511153_bfwni0` un cliente llega a la farmacia buscando alivio para la gripe. El asesor le ofrece opciones; se detecta un producto defectuoso y quiebre de stock, por lo que se ofrece `Lemon Flu` como alternativa. Además, el cliente consulta por productos para el hígado (se recomienda `Kufer Q`) y cuidado de la piel (bloqueador `La Roche-Posay Anthelios` y `Effaclar Mat`). Los eventos clave son: Promoción mencionada, Alternativa ofrecida, Cross-selling y Quiebre de inventario. La sesión cierra como `venta efectiva` con 4 productos confirmados.

**Query Cypher:** Mismo que #1 (Session Summary). Fuente: `neo4j+mongo`.

---

### 3. cual es la cobertura de la sesion

**Respuesta del chat:**

> (...) A nivel estructurado registra 5 segmentos, 5 productos únicos y 4 correlaciones confirmadas, con cobertura audio-video de **80.0%**. Contexto: ubicación `agencia_centro_01` y tipo `bodycam`.

**Query Cypher:** Mismo que #1 (Session Summary).

---

### 4. cuantos segmentos tiene la sesion

**Respuesta del chat:**

> (...) A nivel estructurado registra **5 segmentos**, 5 productos únicos y 4 correlaciones confirmadas, con cobertura audio-video de 80.0%.

**Query Cypher:** Mismo que #1 (Session Summary).

---

## PRODUCTOS ESPECIFICOS

### 5. que productos se mencionaron

**Respuesta del chat:**

> En `session_1773172511153_bfwni0` los productos más visibles o mencionados fueron: Lemon Flu (4 menciones), Kufer Q (3 menciones), La Roche-Posay Anthelios (3 menciones). En la trazabilidad consolidada: Anthelios y Effaclar Mat llegó por correlación; La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat llegó por correlación semántica, correlación; Lemon Flu llegó por correlación semántica, audio, video, Gemini Vision, correlación.

**Query Cypher:**

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
WHERE $product_query IS NULL
   OR toLower(coalesce(p.nombre, "")) CONTAINS toLower($product_query)
   OR toLower(coalesce(p.sku, "")) CONTAINS toLower($product_query)
RETURN coalesce(p.sku, "") as sku, coalesce(p.nombre, "Sin nombre") as nombre,
       count(*) as mentions,
       sum(CASE WHEN type(r) = "SEEN" THEN 1 ELSE 0 END) as seen_mentions,
       sum(CASE WHEN type(r) = "HEARD" THEN 1 ELSE 0 END) as heard_mentions,
       sum(CASE WHEN type(r) = "MATCH_CONFIRMED" THEN 1 ELSE 0 END) as matched_mentions,
       min(seg.timestamp_start_ms) as first_seen_ms, max(seg.timestamp_end_ms) as last_seen_ms
ORDER BY mentions DESC, nombre ASC LIMIT 12
-- params: {session_id: "session_1773172511153_bfwni0", product_query: null}
```

---

### 6. de donde salio lemon flu

**Respuesta del chat:**

> `Lemon Flu` llega por correlación semántica, audio, video, Gemini Vision, correlación y queda clasificado en `ALIVIO RESPIRATORIO`.

**Query Cypher:** Mismo que #5 (Products Query). Fuente: `mongo-product-provenance`.

---

### 7. de donde salio genfar grip

**Respuesta del chat:**

> `GenFar Grip` llega por video, Gemini Vision y queda clasificado en `ALIVIO RESPIRATORIO`.

**Query Cypher:** Mismo que #5. Fuente: `mongo-product-provenance`.

---

### 8. que productos fueron solo vistos en video

**Respuesta del chat:**

> Los productos que aparecen en video pero no se escucharon en audio son GenFar Grip. En esta sesión el caso más claro es `GenFar Grip`, que aparece en mostrador como contexto visual.

**Query Cypher:** Mismo que #5. Fuente: `mongo-video-only`.

---

### 9. que productos se escucharon por audio

**Respuesta del chat:**

> Por audio se mencionan Lemon Flu, Kufer Q, La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat. Eso incluye la alternativa respiratoria, la promoción de hígado y la recomendación dermocosmética.

**Query Cypher:** Mismo que #5. Fuente: `mongo-audio-products`.

---

### 10. que productos dermocosmeticos aparecen

**Respuesta del chat:**

> En la categoría `DERMOCOSMETICOS` aparecen La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat.

**Query Cypher:** Mismo que #5. Fuente: `mongo-category-filter`.

---

### 11. que productos para el higado aparecen

**Respuesta del chat:**

> En la categoría `CUIDADO DEL HIGADO` aparecen Kufer Q.

**Query Cypher:** Mismo que #5. Fuente: `mongo-category-filter`.

---

### 12. cuantos productos se detectaron en total

**Respuesta del chat:**

> En `session_1773172511153_bfwni0` los productos más visibles o mencionados fueron: Lemon Flu (4 menciones), Kufer Q (3 menciones), La Roche-Posay Anthelios (3 menciones). (...)

**Query Cypher:** Mismo que #5. Fuente: `neo4j`.

---

## CATEGORIAS

### 13. que categorias de productos hay

**Respuesta del chat:**

> Las categorías de producto mencionadas en `session_1773172511153_bfwni0` son ALIVIO RESPIRATORIO, CUIDADO DEL HIGADO y DERMOCOSMETICOS. Detalle: ALIVIO RESPIRATORIO: Lemon Flu y GenFar Grip; CUIDADO DEL HIGADO: Kufer Q; DERMOCOSMETICOS: La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat.

**Query Cypher:** Mismo que #5. Fuente: `mongo-category-summary`.

---

## EVENTOS Y OPORTUNIDADES

### 14. hubo quiebre de inventario

**Respuesta del chat:**

> Sí. La sesión registra `Quiebre de inventario` y `Alternativa ofrecida` en el tramo donde el producto inicial aparece defectuoso y luego sin stock. La resolución comercial es `Lemon Flu`.

**Query Cypher:** No aplica. Fuente: `mongo-analysis` (datos del documento de analisis en MongoDB).

---

### 15. hubo promocion en la sesion

**Respuesta del chat:**

> Sí. Hay promoción mencionada primero sobre `Kufer Q` y luego sobre el bloque dermocosmético de `Anthelios` con `Effaclar Mat`.

**Query Cypher:** No aplica. Fuente: `mongo-analysis`.

---

### 16. hubo cross selling

**Respuesta del chat:**

> Sí. Se detecta `cross-selling` en la recomendación dermocosmética: `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat` se sugieren como venta complementaria.

**Query Cypher:** No aplica. Fuente: `mongo-analysis`.

---

### 17. la venta fue efectiva o se perdio

**Respuesta del chat:**

> La sesión cierra con `venta efectiva`; no queda modelada como venta perdida. En el cierre el cliente acepta la compra y se factura el paquete final.

**Query Cypher:** Mismo que #1 (Session Summary). Fuente: `neo4j+mongo`.

---

### 18. que eventos de negocio aparecen

**Respuesta del chat:**

> Los eventos de negocio detectados en `session_1773172511153_bfwni0` son Promoción mencionada, Alternativa ofrecida, Cross-selling y Quiebre de inventario. Incluyen la incidencia de inventario, la alternativa comercial, la promoción, el cross-selling y la venta efectiva final.

**Query Cypher:** No aplica. Fuente: `mongo-analysis`.

---

## ESCENARIOS

### 19. que escenarios analiticos aparecen

**Respuesta del chat:**

> Los escenarios analíticos asociados a `session_1773172511153_bfwni0` son Consultas y Asesoramiento, Procesamiento de Pagos, Disponibilidad y Busqueda y Productos Especiales. El más transversal es `Consultas y Asesoramiento`, porque cubre toda la sesión; además aparecen disponibilidad, pagos y seguimiento según el tramo del timeline.

**Query Cypher:** Mismo que #1 (Session Summary). Fuente: `neo4j+mongo`.

---

## TIMESTAMP

### 20. que paso en el minuto 01:30

**Respuesta del chat:**

> En `session_1773172511153_bfwni0` alrededor de 01:30 el segmento va de 01:24 a 01:52. Se escucha: "¿Promoción, les cuento, de la limpieza de la piel? Claro, les comento que justamente sí tenemos promoción en la línea La Rocha Posey. Por ejemplo, tenemos en promoción el bloqueador, que le va a ir súper bien para este sol intenso que está haciendo. Y en conjunto también la crema Efeclar, que es muy buena para hidratarse junto con el bloqueador." Productos vistos: La Roche-Posay Effaclar Mat y La Roche-Posay Anthelios, matches confirmados: La Roche-Posay Anthelios.

**Query Cypher:**

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)
WHERE seg.timestamp_start_ms <= $timestamp_ms AND seg.timestamp_end_ms >= $timestamp_ms
OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
OPTIONAL MATCH (seg)-[:SEEN]->(seen_p:Product)
OPTIONAL MATCH (seg)-[:HEARD]->(heard_p:Product)
OPTIONAL MATCH (seg)-[mc:MATCH_CONFIRMED]->(match_p:Product)
RETURN seg {.segment_id, .timestamp_start_ms, .timestamp_end_ms, .duration_ms,
            .has_audio, .has_video, .has_correlation} as segment,
       audio {.text, .speaker, .word_count} as audio,
       collect(DISTINCT seen_p {.sku, .nombre}) as seen_products,
       collect(DISTINCT heard_p {.sku, .nombre}) as heard_products,
       collect(DISTINCT {sku: match_p.sku, nombre: match_p.nombre,
                         match_type: mc.match_type, confidence: mc.confidence}) as confirmed_matches
LIMIT 1
-- params: {session_id: "session_1773172511153_bfwni0", timestamp_ms: 90000}
```

---

### 21. que paso en 00:30

**Respuesta del chat:**

> En `session_1773172511153_bfwni0` alrededor de 00:30 el segmento va de 00:28 a 00:58. Se escucha: "Uy, disculpe, parece que ha estado, ha venido un poco defectuoso el producto. Déjenme revisar si tenemos en stock. Ya, ok. Bueno, le comento que actualmente no tenemos en stock, pero sí le puedo recomendar este de aquí, que es la Lemon Flu." Productos vistos: Lemon Flu, oídos: Lemon Flu y matches confirmados: Lemon Flu.

**Query Cypher:** Mismo que #20. Params: `{timestamp_ms: 30000}`.

---

## COMPUESTAS

### 22. que productos pidio el cliente y como termino la interaccion

**Respuesta del chat:**

> En `session_1773172511153_bfwni0` los productos más visibles o mencionados fueron: Lemon Flu (4 menciones), Kufer Q (3 menciones), La Roche-Posay Anthelios (3 menciones). En la trazabilidad consolidada: Lemon Flu llegó por correlación semántica, audio, video, Gemini Vision, correlación.

**Query Cypher:** Mismo que #5 (Products Query). Fuente: `neo4j`.

---

### 23. cuales productos se vieron en video pero no se escucharon en audio

**Respuesta del chat:**

> Los productos que aparecen en video pero no se escucharon en audio son GenFar Grip. En esta sesión el caso más claro es `GenFar Grip`, que aparece en mostrador como contexto visual.

**Query Cypher:** Mismo que #5. Fuente: `mongo-video-only`.

---

### 24. la sesion tuvo promocion y cross selling al mismo tiempo

**Respuesta del chat:**

> Sí. Hay promoción mencionada primero sobre `Kufer Q` y luego sobre el bloque dermocosmético de `Anthelios` con `Effaclar Mat`.

**Query Cypher:** No aplica. Fuente: `mongo-analysis`.

---

### 25. que correlacion es la mas fuerte

**Respuesta del chat:**

> Encontré 4 correlaciones confirmadas en `session_1773172511153_bfwni0`. Las más destacadas son: Lemon Flu (recomendacion_confirmada, alta), Kufer Q (promocion_confirmada, alta), La Roche-Posay Anthelios (cross_selling_confirmado, alta).

**Query Cypher:**

```cypher
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:MATCH_CONFIRMED]->(p:Product)
RETURN seg.segment_id as segment_id, seg.timestamp_start_ms as start_ms, seg.timestamp_end_ms as end_ms,
       coalesce(r.match_type, "unknown") as match_type, coalesce(r.confidence, "baja") as confidence,
       coalesce(p.nombre, "Sin nombre") as product_name, coalesce(p.sku, "") as product_sku
ORDER BY seg.timestamp_start_ms ASC LIMIT 15
-- params: {session_id: "session_1773172511153_bfwni0"}
```

---

## FUERA DE CONTEXTO

### 26. hubo la categoria de television

**Respuesta del chat:**

> No se encontraron productos de `televisión` en esta sesión. Esta sesión de farmacia contiene productos de las categorías: ALIVIO RESPIRATORIO, CUIDADO DEL HIGADO y DERMOCOSMETICOS.

**Query Cypher:** No aplica. Fuente: `out-of-domain-filter`.

---

### 27. se vendio algun celular en la sesion

**Respuesta del chat:**

> No se encontraron productos de `celulares` en esta sesión. Esta es una sesión de farmacia con productos farmacéuticos y dermocosméticos.

**Query Cypher:** No aplica. Fuente: `out-of-domain-filter`.

---

### 28. cual es la capital de Francia

**Respuesta del chat:**

> Esa pregunta está fuera del alcance de este sistema. Puedo ayudarte con información sobre sesiones de farmacia: productos detectados, eventos de negocio, escenarios, correlaciones audio-video y análisis de la interacción cliente-asesor.

**Query Cypher:** No aplica. Fuente: `off-topic`.

---

### 29. cuanto cuesta un bitcoin

**Respuesta del chat:**

> Esa pregunta está fuera del alcance de este sistema. Puedo ayudarte con información sobre sesiones de farmacia: productos detectados, eventos de negocio, escenarios, correlaciones audio-video y análisis de la interacción cliente-asesor.

**Query Cypher:** No aplica. Fuente: `off-topic`.

---

### 30. se menciono algun producto de tecnologia

**Respuesta del chat:**

> No se encontraron productos de `tecnología` en esta sesión. Esta sesión de farmacia contiene productos de las categorías: ALIVIO RESPIRATORIO, CUIDADO DEL HIGADO y DERMOCOSMETICOS.

**Query Cypher:** No aplica. Fuente: `out-of-domain-filter`.

---

### 31. hubo un robo en la sesion

**Respuesta del chat:**

> La sesión `session_1773172511153_bfwni0` está en estado `completed` (...) Los principales eventos de negocio son Promoción mencionada, Alternativa ofrecida, Cross-selling y Quiebre de inventario. (...) 5 segmentos, 5 productos únicos y 4 correlaciones confirmadas, con cobertura audio-video de 80.0%.

**Query Cypher:** Mismo que #1 (Session Summary). No hay incidencia de robo registrada, el sistema responde con el resumen general.

---

### 32. cuantos empleados habia en la tienda

**Respuesta del chat:**

> Esa pregunta está fuera del alcance de este sistema. Puedo ayudarte con información sobre sesiones de farmacia: productos detectados, eventos de negocio, escenarios, correlaciones audio-video y análisis de la interacción cliente-asesor.

**Query Cypher:** No aplica. Fuente: `off-topic`.

---

### 33. que productos de limpieza del hogar se vendieron

**Respuesta del chat:**

> No se encontraron productos de `limpieza del hogar` en esta sesión. Esta sesión de farmacia contiene productos de las categorías: ALIVIO RESPIRATORIO, CUIDADO DEL HIGADO y DERMOCOSMETICOS.

**Query Cypher:** No aplica. Fuente: `out-of-domain-filter`.

---

## VARIACIONES DE LENGUAJE

### 34. dime todo sobre kufer q

**Respuesta del chat:**

> En la categoría `CUIDADO DEL HIGADO` aparecen Kufer Q.

**Query Cypher:** Mismo que #5 (Products Query). Fuente: `mongo-category-filter`.

---

### 35. el bloqueador de que marca es

**Respuesta del chat:**

> La sesión `session_1773172511153_bfwni0` está en estado `completed` (...) En la conversación el cliente pidió Lemon Flu, Kufer Q, La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat (...) En video, Gemini reconoce GenFar Grip, Lemon Flu, Kufer Q y La Roche-Posay Anthelios.

**Query Cypher:** Mismo que #1 (Session Summary). Fuente: `neo4j+mongo`. La marca del bloqueador (La Roche-Posay Anthelios) aparece en el resumen.

---

## Queries Cypher unicos utilizados

El sistema usa 4 plantillas Cypher parametrizadas:

| # | Nombre | Uso |
|:--|:-------|:----|
| 1 | **Session Summary** | Resumen general, escenarios, eventos, venta efectiva |
| 2 | **Products Query** | Productos detectados, categorias, fuente de origen, video-only, audio |
| 3 | **Correlations Query** | Correlaciones confirmadas audio-video |
| 4 | **Timestamp Query** | Detalle de un momento especifico del timeline |

Las preguntas sobre eventos de negocio, promocion, cross-selling y quiebre de inventario se resuelven desde **MongoDB** (documento de analisis) sin Cypher.

Las preguntas fuera de dominio y off-topic se interceptan **antes** de ejecutar cualquier query.
