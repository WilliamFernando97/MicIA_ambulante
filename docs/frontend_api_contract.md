# Frontend API Contract

Contrato operativo para `frontend-micia`.

## Base

- Proxy recomendado desde Vite o Docker: misma origin del frontend hacia `bl-api`
- Health: `GET /health`

## Overview

### `GET /api/charts/multimodal/summary?period_days=30`

```json
{
  "chart_id": "multimodal_summary",
  "period": { "start": "iso", "end": "iso", "days": 30 },
  "generated_at": "iso",
  "kpis": [
    { "id": "total_sessions", "name": "Sesiones Analizadas", "value": 2, "icon": "video" }
  ],
  "session_status": { "completed": 2, "pending": 1 }
}
```

### `GET /api/charts/correlation/distribution?period_days=30`

```json
{
  "chart_id": "correlation_distribution",
  "data": {
    "by_type": [{ "name": "venta_efectiva", "value": 4 }],
    "by_confidence": [{ "name": "alta", "value": 2 }],
    "total_correlations": 4
  }
}
```

### `GET /api/charts/correlation/scores?period_days=30`

```json
{
  "summary": { "avg_score": 0.74, "avg_cobertura": 42.3, "total_sessions": 2 },
  "data": [
    {
      "session_id": "session_x",
      "score_avg": 0.71,
      "score_max": 0.89,
      "cobertura": 40.5,
      "segments": 8,
      "date": "iso"
    }
  ]
}
```

### `GET /api/charts/timeline/coverage?period_days=30`

```json
{
  "data": {
    "total_sessions": 2,
    "avg_segments_per_session": 8.0,
    "coverage": { "audio": 8.0, "video": 8.0, "correlation": 2.0 },
    "avg_cobertura_percent": 40.5,
    "products": { "total_detected": 12, "unique_detected": 6 }
  }
}
```

### `GET /api/charts/products/video-detected?period_days=30`

```json
{
  "data": [
    {
      "sku": "SKU001",
      "nombre": "Producto",
      "detections": 5,
      "avg_confidence": 0.81,
      "unique_sessions": 2
    }
  ]
}
```

## Sessions

### `GET /api/sessions`

```json
{
  "total": 2,
  "limit": 50,
  "offset": 0,
  "sessions": [
    {
      "session_id": "session_x",
      "status": "completed",
      "created_at": "iso",
      "completed_at": "iso",
      "current_stage": "analitica consolidada",
      "duration": 101200,
      "total_frames": 356,
      "location_id": "farmacia_1",
      "location_name": "Farmacia 1"
    }
  ]
}
```

### `GET /api/sessions/{session_id}/status`

```json
{
  "session_id": "session_x",
  "status": "completed",
  "progress": 100,
  "current_stage": "done",
  "created_at": "iso",
  "completed_at": "iso",
  "error": null
}
```

### `GET /api/sessions/{session_id}/results`

```json
{
  "session_id": "session_x",
  "status": "completed",
  "unified_timeline": [],
  "correlation_metrics": {},
  "audio_analysis": {},
  "detected_products": [],
  "timestamping_stats": {},
  "neo4j_persist_stats": {},
  "video_pipeline_metrics": {},
  "gemini_analysis": {}
}
```

## Timeline

### `GET /api/timeline/{session_id}`

```json
{
  "session_id": "session_x",
  "status": "completed",
  "total_segments": 8,
  "total_duration_ms": 101200,
  "timeline": [
    {
      "segment_idx": 0,
      "timestamp_start_ms": 0,
      "timestamp_end_ms": 12000,
      "duration_ms": 12000,
      "audio": { "text": "texto", "speaker": "CLIENTE", "word_count": 12 },
      "video": { "productos_count": 2, "productos_unicos": 2 },
      "correlacion": { "tipo": "venta_efectiva", "score": 0.89, "confianza": "alta" }
    }
  ]
}
```

### `GET /api/timeline/{session_id}/products/summary`

```json
{
  "session_id": "session_x",
  "total_detections": 10,
  "unique_products": 4,
  "top_products": [
    {
      "sku": "SKU001",
      "nombre": "Producto",
      "count": 3,
      "first_seen_ms": 0,
      "last_seen_ms": 45000
    }
  ],
  "by_category": {},
  "products": []
}
```

### `GET /api/timeline/{session_id}/correlations`

```json
{
  "session_id": "session_x",
  "total_correlations": 2,
  "correlations_by_type": { "venta_efectiva": 1 },
  "confidence_distribution": { "alta": 1, "media": 1 },
  "average_score": 0.82,
  "correlations": [
    {
      "segment_idx": 1,
      "timestamp_start_ms": 10000,
      "timestamp_end_ms": 24000,
      "audio_text": "texto",
      "tipo": "promocion_detectada",
      "confianza": "media"
    }
  ]
}
```

### `GET /api/timeline/{session_id}/metrics`

```json
{
  "session_id": "session_x",
  "correlation_metrics": {},
  "timestamping_stats": {},
  "video_pipeline_metrics": {},
  "neo4j_persist_stats": {}
}
```

## Neo4j

### `GET /api/neo4j/sessions/{session_id}/summary`

```json
{
  "session_id": "session_x",
  "location": "farmacia_1",
  "session_type": "counter",
  "started_at": "iso",
  "completed_at": "iso",
  "total_segments": 8,
  "audio_segments": 8,
  "video_segments": 8,
  "correlation_segments": 2,
  "unique_products": 4,
  "cobertura": 40.5
}
```

## Chat

### `POST /api/chat/graph`

```json
{
  "message": "Que productos se detectaron",
  "session_id": "session_x",
  "comparison_session_ids": ["session_x", "session_y"],
  "timestamp_ms": null,
  "product_query": null,
  "include_debug": false
}
```

```json
{
  "intent": "products_detected",
  "answer": "En `session_x` los productos mas visibles o mencionados fueron...",
  "session_id": "session_x",
  "comparison_session_ids": [],
  "data": { "mentions": [] },
  "suggestions": [
    "Dame el resumen de la sesion activa",
    "Que productos se detectaron y cuales tuvieron match confirmado"
  ],
  "debug": null
}
```
