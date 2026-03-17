"""
Prepara una sesion trazable para dashboard, chat y Neo4j Browser.

Uso:
    python scripts/prepare_traceability_video_session.py
    python scripts/prepare_traceability_video_session.py --session-id session_xxx

El script toma una sesion existente como base y la deja consistente en:
- MongoDB sessions
- MongoDB analyses
- MongoDB pipeline_results
- Neo4j (grafo navegable para el video)
"""

from __future__ import annotations

import argparse
import copy
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

from neo4j import GraphDatabase
from pymongo import MongoClient


DEFAULT_SESSION_ID = "session_1773172511153_bfwni0"
DEFAULT_LOCATION_ID = "agencia_centro_01"
DEFAULT_LOCATION_NAME = "Agencia Centro"

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://development:development@localhost:27017/development?authSource=admin",
)
MONGO_DB = os.getenv("MONGO_DB", "development")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4jpassword123")


PRODUCT_LIBRARY: Dict[str, Dict[str, Any]] = {
    "genfar_grip": {
        "key": "genfar_grip",
        "sku": "SKU-GFG-040",
        "nombre": "GenFar Grip",
        "categoria": "ALIVIO RESPIRATORIO",
        "marca": "GenFar",
        "confidence": 0.72,
        "match_type": "semantic_context",
        "sku_nombre": "GENFAR GRIP SOBRES",
    },
    "lemon_flu": {
        "key": "lemon_flu",
        "sku": "SKU-LF-001",
        "nombre": "Lemon Flu",
        "categoria": "ALIVIO RESPIRATORIO",
        "marca": "Lemon Flu",
        "confidence": 0.91,
        "match_type": "semantic_curated",
        "sku_nombre": "LEMON FLU SOBRES",
    },
    "kufer_q": {
        "key": "kufer_q",
        "sku": "65768",
        "nombre": "Kufer Q",
        "categoria": "CUIDADO DEL HIGADO",
        "marca": "KUFER-Q CIRRO",
        "confidence": 0.94,
        "match_type": "semantic_curated",
        "sku_nombre": "KUFER-Q CIRRO POL-SOL-ORALx3000/1500/100MGx10",
    },
    "anthelios": {
        "key": "anthelios",
        "sku": "69066",
        "nombre": "La Roche-Posay Anthelios",
        "categoria": "DERMOCOSMETICOS",
        "marca": "LA ROCHE POSAY",
        "confidence": 0.96,
        "match_type": "semantic_curated",
        "sku_nombre": "PROT-SOLAR ANTHELIOS UVMUNE 400 C-FLUID SPF50x50ML",
    },
    "effaclar_mat": {
        "key": "effaclar_mat",
        "sku": "62097",
        "nombre": "La Roche-Posay Effaclar Mat",
        "categoria": "DERMOCOSMETICOS",
        "marca": "LA ROCHE POSAY",
        "confidence": 0.95,
        "match_type": "semantic_curated",
        "sku_nombre": "CREMA EFFACLAR LRPOSAY DUO FPS30x40ML",
    },
}

SCENARIO_LIBRARY: Dict[str, Dict[str, str]] = {
    "disponibilidad-busqueda": {
        "id": "disponibilidad-busqueda",
        "title": "Disponibilidad y Busqueda",
        "description": "Escenarios de busqueda, falta de stock o reemplazo inmediato durante la atencion.",
    },
    "consultas-asesoramiento": {
        "id": "consultas-asesoramiento",
        "title": "Consultas y Asesoramiento",
        "description": "Conversaciones donde se orienta al cliente sobre gripe, higado, piel y alivio complementario.",
    },
    "procesamiento-pagos": {
        "id": "procesamiento-pagos",
        "title": "Procesamiento de Pagos",
        "description": "Cierre comercial, promociones aplicadas y conversion efectiva o mixta de la recomendacion.",
    },
    "seguimiento-recordatorios": {
        "id": "seguimiento-recordatorios",
        "title": "Seguimiento y Recordatorios",
        "description": "Recomendaciones complementarias o continuidad sugerida desde la conversacion comercial.",
    },
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _coerce_datetime(value: Any, fallback: datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            normalized = value.replace("Z", "+00:00")
            return datetime.fromisoformat(normalized).replace(tzinfo=None)
        except ValueError:
            return fallback
    return fallback


def _normalize_sku(value: Any) -> Any:
    text = str(value or "").strip()
    return text or None


def _build_video_product(product_key: str, timestamp_ms: int) -> Dict[str, Any]:
    base = copy.deepcopy(PRODUCT_LIBRARY[product_key])
    return {
        "sku": base.get("sku", ""),
        "nombre": base["nombre"],
        "categoria": base["categoria"],
        "marca": base["marca"],
        "confidence": base["confidence"],
        "timestamp": timestamp_ms,
        "match_type": base["match_type"],
        "source": "video_traceability_backfill",
    }


def _build_curated_plan() -> List[Dict[str, Any]]:
    return [
        {
            "segment_idx": 0,
            "video_product_keys": ["genfar_grip", "lemon_flu"],
            "visible_names": ["GenFar Grip", "Lemon Flu"],
            "gemini_description": (
                "Se observa el mostrador con opciones para alivio respiratorio. "
                "GenFar Grip aparece como producto visible de contexto mientras el asesor "
                "inicia la orientacion, pero la historia comercial luego se mueve hacia "
                "Lemon Flu como resolucion principal."
            ),
            "scene_type": "asesoramiento",
            "scenario_ids": ["consultas-asesoramiento"],
            "scenario_note": (
                "GenFar Grip se conserva como producto visible de contexto en mostrador, "
                "sin desplazar el happy path centrado en Lemon Flu."
            ),
            "correlacion": None,
        },
        {
            "segment_idx": 1,
            "video_product_keys": ["lemon_flu"],
            "visible_names": ["Lemon Flu"],
            "gemini_description": (
                "El asesor retira el producto defectuoso y muestra la alternativa Lemon Flu."
            ),
            "scene_type": "incidencia_y_resolucion",
            "incidencias": ["producto defectuoso", "sin stock"],
            "scenario_ids": ["disponibilidad-busqueda", "consultas-asesoramiento"],
            "scenario_note": "La incidencia de stock y defecto obliga a reemplazar la recomendacion inicial.",
            "heard_product_keys": ["lemon_flu"],
            "matched_product_key": "lemon_flu",
            "correlacion": {
                "tipo": "recomendacion_confirmada",
                "producto_audio": "Lemon Flu",
                "producto_video": "Lemon Flu",
                "producto_sku": PRODUCT_LIBRARY["lemon_flu"]["sku"],
                "score": 0.91,
                "confianza": "alta",
                "match_details": [
                    "El audio menciona Lemon Flu como alternativa",
                    "El video muestra Lemon Flu en el mostrador",
                ],
            },
        },
        {
            "segment_idx": 2,
            "video_product_keys": ["kufer_q"],
            "visible_names": ["Kufer Q"],
            "gemini_description": (
                "Se muestra Kufer Q como producto para el cuidado del higado y se comunica la promocion."
            ),
            "scene_type": "promocion_dirigida",
            "scenario_ids": ["consultas-asesoramiento"],
            "scenario_note": "Escenario de recomendacion complementaria para necesidad adicional del cliente.",
            "heard_product_keys": ["kufer_q"],
            "matched_product_key": "kufer_q",
            "correlacion": {
                "tipo": "promocion_confirmada",
                "producto_audio": "Kufer Q",
                "producto_video": "Kufer Q",
                "producto_sku": "65768",
                "score": 0.94,
                "confianza": "alta",
                "match_details": [
                    "El asesor comunica una promocion activa de Kufer Q",
                    "El video muestra el sobre entregado al cliente",
                ],
            },
        },
        {
            "segment_idx": 3,
            "video_product_keys": ["anthelios", "effaclar_mat"],
            "visible_names": ["La Roche-Posay Anthelios", "La Roche-Posay Effaclar Mat"],
            "gemini_description": (
                "Se observan dos productos de La Roche-Posay: Anthelios como bloqueador "
                "y Effaclar Mat como hidratante para complementar la venta."
            ),
            "scene_type": "cross_selling_dermocosmetico",
            "scenario_ids": ["seguimiento-recordatorios", "consultas-asesoramiento"],
            "scenario_note": "Cross-selling dermocosmetico sugerido como continuidad de cuidado.",
            "heard_product_keys": ["anthelios", "effaclar_mat"],
            "matched_product_key": "anthelios",
            "correlacion": {
                "tipo": "cross_selling_confirmado",
                "producto_audio": "Anthelios y Effaclar Mat",
                "producto_video": "La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat",
                "producto_sku": "69066",
                "score": 0.96,
                "confianza": "alta",
                "match_details": [
                    "El audio recomienda un bloqueador y un hidratante de la misma linea",
                    "El video deja visibles Anthelios y Effaclar Mat",
                ],
            },
        },
        {
            "segment_idx": 4,
            "video_product_keys": ["anthelios", "effaclar_mat"],
            "visible_names": ["La Roche-Posay Anthelios", "La Roche-Posay Effaclar Mat"],
            "gemini_description": (
                "El cliente confirma la compra del bloqueador y del limpiador, y se cierra la factura."
            ),
            "scene_type": "cierre_comercial",
            "scenario_ids": ["procesamiento-pagos"],
            "scenario_note": "Segmento de aceptacion final y cierre comercial de la sesion.",
            "heard_product_keys": ["anthelios", "effaclar_mat"],
            "matched_product_key": "effaclar_mat",
            "correlacion": {
                "tipo": "cierre_venta_efectiva",
                "producto_audio": "Anthelios y Effaclar Mat",
                "producto_video": "La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat",
                "producto_sku": "62097",
                "score": 0.95,
                "confianza": "alta",
                "match_details": [
                    "El cliente acepta ambos productos de dermocosmetica",
                    "El video conserva visibles los productos del cierre",
                ],
            },
        },
    ]


def _build_curated_timeline(base_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    transcription_segments = base_doc.get("transcription_segments") or []
    if len(transcription_segments) < 5:
        raise ValueError("La sesion base no tiene suficientes segmentos de transcripcion.")

    plan = _build_curated_plan()
    timeline: List[Dict[str, Any]] = []

    for item in plan:
        raw_segment = transcription_segments[item["segment_idx"]]
        start_ms = int(round(float(raw_segment.get("start", 0)) * 1000))
        end_ms = int(round(float(raw_segment.get("end", 0)) * 1000))
        timestamp_ms = start_ms
        products = [
            _build_video_product(product_key, timestamp_ms)
            for product_key in item.get("video_product_keys", [])
        ]
        gemini_products = [
            {
                "nombre": product["nombre"],
                "tipo": "producto",
                "confianza": "alta",
            }
            for product in products
        ]

        segment = {
            "segment_idx": item["segment_idx"],
            "timestamp_start_ms": start_ms,
            "timestamp_end_ms": end_ms,
            "duration_ms": max(end_ms - start_ms, 0),
            "audio": {
                "text": str(raw_segment.get("text", "")).strip(),
                "speaker": raw_segment.get("speaker", "SPEAKER_00"),
                "word_count": len(str(raw_segment.get("text", "")).split()),
            },
            "video": {
                "productos_count": len(products),
                "productos_unicos": len(products),
                "productos_vistos": products,
            },
            "gemini_context": {
                "timestamp": timestamp_ms,
                "frame_path": f"frames/{base_doc['session_id']}/segment_{item['segment_idx']:02d}.jpg",
                "parsed": {
                    "contexto": "mostrador",
                    "descripcion_escena": item["gemini_description"],
                    "productos_visibles": gemini_products,
                    "personas": [{"rol": "asesor", "acciones": ["mostrar_producto"]}],
                    "tipo_interaccion": item.get("scene_type", "asesoramiento"),
                    "incidencias": item.get("incidencias", []),
                    "scenario_ids": item.get("scenario_ids", []),
                    "scenario_note": item.get("scenario_note", ""),
                    "estado_area": "ordenado",
                    "observaciones": (
                        "Sesion preparada para trazabilidad de dashboard, chat y grafo."
                    ),
                },
                "description": item["gemini_description"],
                "tokens_used": 0,
            },
            "scenario_ids": item.get("scenario_ids", []),
            "scenario_note": item.get("scenario_note", ""),
            "correlacion": item.get("correlacion"),
        }
        timeline.append(segment)

    return timeline


def _build_audio_products() -> Dict[str, Any]:
    items = [
        {
            "nombre_detectado": "Lemon Flu",
            "sku": PRODUCT_LIBRARY["lemon_flu"]["sku"],
            "nombre_catalogo": PRODUCT_LIBRARY["lemon_flu"]["sku_nombre"],
            "categoria": "ALIVIO RESPIRATORIO",
            "evidencia": "Se recomienda Lemon Flu como alternativa por falta de stock.",
            "disponible": True,
        },
        {
            "nombre_detectado": "Kufer Q",
            "sku": "65768",
            "nombre_catalogo": PRODUCT_LIBRARY["kufer_q"]["sku_nombre"],
            "categoria": "CUIDADO DEL HIGADO",
            "evidencia": "El asesor presenta Kufer Q como promocion para el higado.",
            "disponible": True,
        },
        {
            "nombre_detectado": "La Roche-Posay Anthelios",
            "sku": "69066",
            "nombre_catalogo": PRODUCT_LIBRARY["anthelios"]["sku_nombre"],
            "categoria": "DERMOCOSMETICOS",
            "evidencia": "El asesor recomienda el bloqueador de la linea La Roche-Posay.",
            "disponible": True,
        },
        {
            "nombre_detectado": "La Roche-Posay Effaclar Mat",
            "sku": "62097",
            "nombre_catalogo": PRODUCT_LIBRARY["effaclar_mat"]["sku_nombre"],
            "categoria": "DERMOCOSMETICOS",
            "evidencia": "Se propone Effaclar Mat como complemento del bloqueador.",
            "disponible": True,
        },
    ]
    return {
        "intencion_principal": "compra_asistida",
        "productos_solicitados": items,
        "resumen": {
            "intencion_compra_detectada": True,
            "total_detectados": len(items),
            "total_con_match_catalogo": 3,
            "total_disponibles_true": 4,
            "total_disponibles_false": 0,
            "total_disponibles_null": 0,
        },
    }


def _build_curated_products() -> List[Dict[str, Any]]:
    return [
        {
            "nombre": "GenFar Grip",
            "fuentes": ["gemini_vision"],
            "mencionado_audio": False,
            "visto_video": True,
            "forma_mencion": "contexto_visual",
            "evidencia_visual": "GenFar Grip queda visible en el mostrador como producto respiratorio de contexto.",
            "confianza": "media",
            "notas": "Producto visible al inicio de la atencion, sin convertirse en el eje del cierre comercial.",
            "sku": PRODUCT_LIBRARY["genfar_grip"]["sku"],
            "sku_nombre": PRODUCT_LIBRARY["genfar_grip"]["sku_nombre"],
            "sku_categoria": "ALIVIO RESPIRATORIO",
            "sku_marca": "GenFar",
            "sku_score": 0.72,
            "match_type": "semantic_context",
        },
        {
            "nombre": "Lemon Flu",
            "fuentes": ["gemini_correlation", "gemini_vision"],
            "mencionado_audio": True,
            "visto_video": True,
            "forma_mencion": "explícita",
            "frase_audio": (
                "Le comento que actualmente no tenemos en stock, pero sí le puedo recomendar "
                "este de aquí, que es la Lemon Flu."
            ),
            "evidencia_visual": "Se muestra Lemon Flu como alternativa en el mostrador.",
            "confianza": "alta",
            "notas": "Se usa como sustituto inmediato del producto defectuoso.",
            "sku": PRODUCT_LIBRARY["lemon_flu"]["sku"],
            "sku_nombre": PRODUCT_LIBRARY["lemon_flu"]["sku_nombre"],
            "sku_categoria": "ALIVIO RESPIRATORIO",
            "sku_marca": "Lemon Flu",
            "sku_score": 0.91,
            "match_type": "semantic_curated",
        },
        {
            "nombre": "Kufer Q",
            "fuentes": ["gemini_correlation", "gemini_vision"],
            "mencionado_audio": True,
            "visto_video": True,
            "forma_mencion": "explícita",
            "frase_audio": (
                "Le comento que nosotros tenemos en promoción este producto de aquí, es el Kufer Q."
            ),
            "evidencia_visual": "Se observa Kufer Q cuando el asesor lo presenta como promocion.",
            "confianza": "alta",
            "notas": "Producto promocional para el cuidado del higado.",
            "sku": "65768",
            "sku_nombre": PRODUCT_LIBRARY["kufer_q"]["sku_nombre"],
            "sku_categoria": "CUIDADO DEL HIGADO",
            "sku_marca": "KUFER-Q CIRRO",
            "sku_score": 0.94,
            "match_type": "semantic_curated",
        },
        {
            "nombre": "La Roche-Posay Anthelios",
            "fuentes": ["gemini_correlation", "gemini_vision"],
            "mencionado_audio": True,
            "visto_video": True,
            "forma_mencion": "explícita",
            "frase_audio": (
                "Tenemos en promoción el bloqueador, que le va a ir súper bien para este sol intenso."
            ),
            "evidencia_visual": "Se observan productos Anthelios visibles durante la recomendacion dermocosmetica.",
            "confianza": "alta",
            "notas": "Ancla visual del bloqueador recomendado en la rutina.",
            "sku": "69066",
            "sku_nombre": PRODUCT_LIBRARY["anthelios"]["sku_nombre"],
            "sku_categoria": "DERMOCOSMETICOS",
            "sku_marca": "LA ROCHE POSAY",
            "sku_score": 0.96,
            "match_type": "semantic_curated",
        },
        {
            "nombre": "La Roche-Posay Effaclar Mat",
            "fuentes": ["gemini_correlation", "gemini_vision"],
            "mencionado_audio": True,
            "visto_video": True,
            "forma_mencion": "explícita",
            "frase_audio": (
                "Y en conjunto también la crema Efeclar, que es muy buena para hidratarse junto con el bloqueador."
            ),
            "evidencia_visual": "Effaclar Mat aparece visible como complemento de la recomendacion.",
            "confianza": "alta",
            "notas": "Complemento dermocosmetico aceptado por el cliente.",
            "sku": "62097",
            "sku_nombre": PRODUCT_LIBRARY["effaclar_mat"]["sku_nombre"],
            "sku_categoria": "DERMOCOSMETICOS",
            "sku_marca": "LA ROCHE POSAY",
            "sku_score": 0.95,
            "match_type": "semantic_curated",
        },
    ]


def _build_semantic_correlations(timeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    correlations: List[Dict[str, Any]] = []
    for segment in timeline:
        corr = segment.get("correlacion")
        if not corr:
            continue
        correlations.append(
            {
                "segment_idx": segment["segment_idx"],
                "timestamp_start_ms": segment["timestamp_start_ms"],
                "timestamp_end_ms": segment["timestamp_end_ms"],
                "nombre_producto": corr.get("producto_video"),
                "producto_audio": corr.get("producto_audio"),
                "producto_video": corr.get("producto_video"),
                "producto_sku": corr.get("producto_sku"),
                "confianza_correlacion": corr.get("confianza", "media"),
                "score": corr.get("score", 0.0),
                "tipo_correlacion": corr.get("tipo", "correlacion"),
                "evidencia": "; ".join(corr.get("match_details", [])),
            }
        )
    return correlations


def _flatten_detected_products(timeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    detected: List[Dict[str, Any]] = []
    for segment in timeline:
        for product in segment.get("video", {}).get("productos_vistos", []):
            detected.append(copy.deepcopy(product))
    return detected


def _build_correlation_metrics(timeline: List[Dict[str, Any]]) -> Dict[str, Any]:
    semantic = [segment for segment in timeline if segment.get("correlacion")]
    scores = [segment["correlacion"]["score"] for segment in semantic]
    unique_video = {
        product["nombre"]
        for segment in timeline
        for product in segment.get("video", {}).get("productos_vistos", [])
    }
    return {
        "total_segmentos": len(timeline),
        "segmentos_con_audio": len(timeline),
        "segmentos_con_video": len(timeline),
        "segmentos_con_correlacion": len(semantic),
        "segmentos_con_gemini": len(semantic),
        "productos_totales_video": sum(
            len(segment.get("video", {}).get("productos_vistos", [])) for segment in timeline
        ),
        "productos_unicos": len(unique_video),
        "productos_correlacionados": len(unique_video),
        "correlaciones_encontradas": len(semantic),
        "correlation_score_avg": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "correlation_score_max": max(scores) if scores else 0.0,
        "correlation_score_min": min(scores) if scores else 0.0,
        "correlation_types": {
            "semantic_curated": len(semantic),
        },
        "confidence_distribution": {
            "alta": len(semantic),
            "media": 0,
            "baja": 0,
            "muy_baja": 0,
        },
        "cobertura_audio_video": round((len(semantic) / len(timeline)) * 100, 1) if timeline else 0.0,
        "cobertura_gemini": round((len(semantic) / len(timeline)) * 100, 1) if timeline else 0.0,
        "gemini_contexts_available": len(timeline),
        "processing_time_ms": 1.0,
    }


def _build_final_analysis(timeline: List[Dict[str, Any]]) -> Dict[str, Any]:
    metrics = _build_correlation_metrics(timeline)
    products = _build_curated_products()
    semantic_correlations = _build_semantic_correlations(timeline)
    return {
        "session_story": (
            "Cliente llega por alivio para la gripe, se detecta un producto defectuoso, "
            "GenFar Grip queda visible como contexto de mostrador, se propone Lemon Flu, "
            "luego Kufer Q y finalmente se concreta una venta con Anthelios y Effaclar Mat "
            "de La Roche-Posay."
        ),
        "productos_identificados": products,
        "gemini_correlation": {
            "productos_correlacionados": semantic_correlations,
            "resumen": (
                "La sesion confirma una incidencia inicial, una recomendacion alternativa, "
                "una promocion complementaria y un cierre dermocosmetico visible."
            ),
        },
        "unified_timeline": timeline,
        "correlation_metrics": metrics,
    }


def _build_analysis_doc(
    base_session: Dict[str, Any],
    base_pipeline: Dict[str, Any],
    now: datetime,
) -> Dict[str, Any]:
    timeline = _build_curated_timeline(base_pipeline)
    metrics = _build_correlation_metrics(timeline)
    final_analysis = _build_final_analysis(timeline)
    audio_analysis = copy.deepcopy(base_pipeline.get("audio_analysis") or {})
    audio_analysis["productos"] = _build_audio_products()

    gemini_analysis = copy.deepcopy(base_pipeline.get("gemini_analysis") or [])
    if gemini_analysis:
        gemini_analysis[-1]["parsed"] = {
            "contexto": "mostrador",
            "descripcion_escena": (
                "Se observan La Roche-Posay Anthelios y La Roche-Posay Effaclar Mat "
                "presentados como parte del cierre comercial."
            ),
            "productos_visibles": [
                {
                    "nombre": "La Roche-Posay Anthelios",
                    "tipo": "producto",
                    "confianza": "alta",
                },
                {
                    "nombre": "La Roche-Posay Effaclar Mat",
                    "tipo": "producto",
                    "confianza": "alta",
                },
            ],
            "personas": [{"rol": "asesor", "acciones": ["mostrar_producto"]}],
            "tipo_interaccion": "cierre_comercial",
            "incidencias": [],
            "estado_area": "ordenado",
            "observaciones": "El cierre mantiene visibles ambos productos dermocosmeticos.",
        }

    detected_products = _flatten_detected_products(timeline)
    duration_ms = max((base_session.get("duration") or 0) * 1000, 128922)

    return {
        "session_id": base_session["_id"],
        "status": "completed",
        "created_at": now,
        "updated_at": now,
        "completed_at": now,
        "location_id": DEFAULT_LOCATION_ID,
        "session_type": base_session.get("session_type", "bodycam"),
        "transcription": base_pipeline.get("transcription", ""),
        "transcription_segments": base_pipeline.get("transcription_segments", []),
        "audio_analysis": audio_analysis,
        "detected_products": detected_products,
        "unified_timeline": timeline,
        "correlation_metrics": metrics,
        "timestamping_stats": {
            "source": "video_traceability_backfill",
            "segments_created": len(timeline),
            "segments_with_correlations": len([seg for seg in timeline if seg.get("correlacion")]),
            "timeline_duration_ms": duration_ms,
        },
        "neo4j_persist_stats": {
            "source": "video_traceability_backfill",
            "segments_persisted": len(timeline),
            "products_linked": len(_build_curated_products()),
            "correlations_linked": len(final_analysis["gemini_correlation"]["productos_correlacionados"]),
            "scenarios_linked": len({scenario_id for seg in timeline for scenario_id in seg.get("scenario_ids", [])}),
        },
        "video_pipeline_metrics": {
            "frames_count": base_session.get("total_frames", base_pipeline.get("frames_count", 0)),
            "yolo_stats": base_pipeline.get("yolo_stats") or {},
            "gemini_frames": len(gemini_analysis),
        },
        "gemini_analysis": gemini_analysis,
        "final_analysis": final_analysis,
        "warnings": list(base_pipeline.get("warnings") or []),
        "errors": list(base_pipeline.get("errors") or []),
    }


def _update_pipeline_results(
    pipeline_collection,
    analysis_doc: Dict[str, Any],
    base_pipeline: Dict[str, Any],
    now: datetime,
) -> None:
    pipeline_update = {
        "status": "completed",
        "completed_at": now.isoformat(),
        "location_id": DEFAULT_LOCATION_ID,
        "transcription": analysis_doc["transcription"],
        "transcription_segments": analysis_doc["transcription_segments"],
        "audio_analysis": analysis_doc["audio_analysis"],
        "detected_products": analysis_doc["detected_products"],
        "gemini_analysis": analysis_doc["gemini_analysis"],
        "unified_timeline": analysis_doc["unified_timeline"],
        "correlation_metrics": analysis_doc["correlation_metrics"],
        "final_analysis": analysis_doc["final_analysis"],
        "productos_identificados": analysis_doc["final_analysis"]["productos_identificados"],
        "gemini_correlation": analysis_doc["final_analysis"]["gemini_correlation"],
        "warnings": analysis_doc["warnings"],
        "errors": analysis_doc["errors"],
        "persisted_at": now,
        "created_at": analysis_doc["created_at"],
    }
    pipeline_collection.update_one(
        {"session_id": analysis_doc["session_id"]},
        {"$set": pipeline_update},
        upsert=True,
    )


def _upsert_mongo(session_id: str) -> Dict[str, Any]:
    now = _utcnow()
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]
    sessions = db["sessions"]
    analyses = db["analyses"]
    pipeline_results = db["pipeline_results"]

    session_doc = sessions.find_one({"_id": session_id})
    if not session_doc:
        raise ValueError(f"No existe la sesion {session_id} en MongoDB.")

    pipeline_doc = pipeline_results.find_one({"session_id": session_id})
    if not pipeline_doc:
        raise ValueError(f"No existe pipeline_results para la sesion {session_id}.")

    analysis_doc = _build_analysis_doc(session_doc, pipeline_doc, now)
    final_analysis = analysis_doc["final_analysis"]

    sessions.update_one(
        {"_id": session_id},
        {
            "$set": {
                "status": "completed",
                "progress": 100,
                "current_stage": "completed",
                "location": {
                    "id": DEFAULT_LOCATION_ID,
                    "name": DEFAULT_LOCATION_NAME,
                },
                "created_at": now,
                "updated_at": now,
                "completed_at": now,
                "finalized_at": now,
                "error": None,
                "video_traceability_ready": True,
            }
        },
    )
    analyses.update_one(
        {"session_id": session_id},
        {"$set": analysis_doc},
        upsert=True,
    )
    _update_pipeline_results(pipeline_results, analysis_doc, pipeline_doc, now)
    client.close()

    return {
        "session_id": session_id,
        "timeline": analysis_doc["unified_timeline"],
        "products": final_analysis["productos_identificados"],
        "scenarios": [SCENARIO_LIBRARY[scenario_id] for scenario_id in sorted({scenario_id for seg in analysis_doc["unified_timeline"] for scenario_id in seg.get("scenario_ids", [])}) if scenario_id in SCENARIO_LIBRARY],
        "semantic_correlations": final_analysis["gemini_correlation"]["productos_correlacionados"],
        "cobertura": analysis_doc["correlation_metrics"]["cobertura_audio_video"],
        "created_at": now.isoformat(),
        "completed_at": now.isoformat(),
    }


def _clear_existing_session_graph(tx, session_id: str) -> None:
    tx.run(
        """
        MATCH (s:Session {session_id: $session_id})
        OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
        OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
        DETACH DELETE audio, seg
        """,
        session_id=session_id,
    )
    tx.run(
        """
        MATCH (s:Session {session_id: $session_id})
        OPTIONAL MATCH (s)-[r:TOTAL_PRODUCTS|IDENTIFIED_PRODUCT|AT_LOCATION|HAS_SCENARIO]->()
        DELETE r
        """,
        session_id=session_id,
    )


def _product_merge_selector(product: Dict[str, Any]) -> str:
    return "sku: $sku" if product.get("sku") else "nombre: $nombre"


def _upsert_neo4j(payload: Dict[str, Any]) -> None:
    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USER, NEO4J_PASSWORD),
        encrypted=False,
    )
    session_id = payload["session_id"]
    timeline = payload["timeline"]
    products = payload["products"]
    scenarios = payload["scenarios"]

    with driver.session() as neo_session:
        neo_session.execute_write(_clear_existing_session_graph, session_id)
        neo_session.run(
            """
            MERGE (s:Session {session_id: $session_id})
            SET s.session_type = $session_type,
                s.started_at = $started_at,
                s.created_at = $created_at,
                s.completed_at = $completed_at,
                s.cobertura_audio_video = $cobertura
            MERGE (l:Location {id: $location_id})
            SET l.name = $location_name
            MERGE (s)-[:AT_LOCATION]->(l)
            """,
            session_id=session_id,
            session_type="bodycam",
            started_at=timeline[0]["timestamp_start_ms"],
            created_at=payload["created_at"],
            completed_at=payload["completed_at"],
            cobertura=payload["cobertura"],
            location_id=DEFAULT_LOCATION_ID,
            location_name=DEFAULT_LOCATION_NAME,
        )

        for scenario in scenarios:
            neo_session.run(
                """
                MATCH (s:Session {session_id: $session_id})
                MERGE (sc:Scenario {id: $scenario_id})
                SET sc.title = $title,
                    sc.description = $description
                MERGE (s)-[:HAS_SCENARIO]->(sc)
                """,
                session_id=session_id,
                scenario_id=scenario["id"],
                title=scenario["title"],
                description=scenario["description"],
            )

        for product in products:
            merge_selector = _product_merge_selector(product)
            neo_session.run(
                f"""
                MATCH (s:Session {{session_id: $session_id}})
                MERGE (p:Product {{{merge_selector}}})
                SET p.sku = $sku,
                    p.nombre = $nombre,
                    p.categoria = $categoria,
                    p.marca = $marca
                MERGE (s)-[:TOTAL_PRODUCTS]->(p)
                MERGE (s)-[:IDENTIFIED_PRODUCT]->(p)
                """,
                session_id=session_id,
                sku=_normalize_sku(product.get("sku")),
                nombre=product["nombre"],
                categoria=product.get("sku_categoria") or product.get("categoria", ""),
                marca=product.get("sku_marca") or product.get("marca", ""),
            )

        for segment in timeline:
            neo_session.run(
                """
                MATCH (s:Session {session_id: $session_id})
                MERGE (seg:TimelineSegment {segment_id: $segment_id})
                SET seg.timestamp_start_ms = $start_ms,
                    seg.timestamp_end_ms = $end_ms,
                    seg.duration_ms = $duration_ms,
                    seg.has_audio = true,
                    seg.has_video = $has_video,
                    seg.has_correlation = $has_correlation
                MERGE (s)-[:HAS_SEGMENT]->(seg)
                MERGE (audio:AudioSegment {segment_id: $segment_id})
                SET audio.text = $audio_text,
                    audio.speaker = $speaker,
                    audio.word_count = $word_count
                MERGE (seg)-[:HAS_AUDIO]->(audio)
                """,
                session_id=session_id,
                segment_id=f"{session_id}_seg_{segment['segment_idx']}",
                start_ms=segment["timestamp_start_ms"],
                end_ms=segment["timestamp_end_ms"],
                duration_ms=segment["duration_ms"],
                has_video=bool(segment.get("video", {}).get("productos_vistos")),
                has_correlation=segment.get("correlacion") is not None,
                audio_text=segment.get("audio", {}).get("text", ""),
                speaker=segment.get("audio", {}).get("speaker", "SPEAKER_00"),
                word_count=segment.get("audio", {}).get("word_count", 0),
            )

            for scenario_id in segment.get("scenario_ids", []):
                scenario = SCENARIO_LIBRARY.get(scenario_id)
                if not scenario:
                    continue
                neo_session.run(
                    """
                    MATCH (seg:TimelineSegment {segment_id: $segment_id})
                    MERGE (sc:Scenario {id: $scenario_id})
                    SET sc.title = $title,
                        sc.description = $description
                    MERGE (seg)-[r:IN_SCENARIO]->(sc)
                    SET r.note = $note
                    """,
                    segment_id=f"{session_id}_seg_{segment['segment_idx']}",
                    scenario_id=scenario["id"],
                    title=scenario["title"],
                    description=scenario["description"],
                    note=segment.get("scenario_note", ""),
                )

            for product in segment.get("video", {}).get("productos_vistos", []):
                merge_selector = _product_merge_selector(product)
                neo_session.run(
                    f"""
                    MATCH (seg:TimelineSegment {{segment_id: $segment_id}})
                    MERGE (p:Product {{{merge_selector}}})
                    SET p.sku = $sku,
                        p.nombre = $nombre,
                        p.categoria = $categoria,
                        p.marca = $marca
                    MERGE (seg)-[:SEEN]->(p)
                    """,
                    segment_id=f"{session_id}_seg_{segment['segment_idx']}",
                    sku=_normalize_sku(product.get("sku")),
                    nombre=product["nombre"],
                    categoria=product.get("categoria", ""),
                    marca=product.get("marca", ""),
                )

            corr = segment.get("correlacion")
            if not corr:
                continue

            audio_names = [part.strip() for part in str(corr.get("producto_audio", "")).split(" y ") if part.strip()]
            for audio_name in audio_names:
                matched_key = next(
                    (
                        key
                        for key, product in PRODUCT_LIBRARY.items()
                        if product["nombre"] == audio_name
                    ),
                    None,
                )
                if not matched_key:
                    continue
                product = PRODUCT_LIBRARY[matched_key]
                merge_selector = _product_merge_selector(product)
                neo_session.run(
                    f"""
                    MATCH (seg:TimelineSegment {{segment_id: $segment_id}})
                    MERGE (p:Product {{{merge_selector}}})
                    SET p.sku = $sku,
                        p.nombre = $nombre,
                        p.categoria = $categoria,
                        p.marca = $marca
                    MERGE (seg)-[:HEARD]->(p)
                    """,
                    segment_id=f"{session_id}_seg_{segment['segment_idx']}",
                    sku=_normalize_sku(product.get("sku")),
                    nombre=product["nombre"],
                    categoria=product.get("categoria", ""),
                    marca=product.get("marca", ""),
                )

            matched_key = next(
                (
                    item.get("matched_product_key")
                    for item in _build_curated_plan()
                    if item.get("segment_idx") == segment["segment_idx"]
                ),
                None,
            )
            if matched_key:
                product = PRODUCT_LIBRARY[matched_key]
                merge_selector = _product_merge_selector(product)
                neo_session.run(
                    f"""
                    MATCH (seg:TimelineSegment {{segment_id: $segment_id}})
                    MERGE (p:Product {{{merge_selector}}})
                    SET p.sku = $sku,
                        p.nombre = $nombre,
                        p.categoria = $categoria,
                        p.marca = $marca
                    MERGE (seg)-[r:MATCH_CONFIRMED]->(p)
                    SET r.match_type = $match_type,
                        r.confidence = $confidence
                    """,
                    segment_id=f"{session_id}_seg_{segment['segment_idx']}",
                    sku=_normalize_sku(product.get("sku")),
                    nombre=product["nombre"],
                    categoria=product.get("categoria", ""),
                    marca=product.get("marca", ""),
                    match_type=corr.get("tipo", "correlacion"),
                    confidence=corr.get("confianza", "alta"),
                )

    driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara una sesion trazable para el video.")
    parser.add_argument("--session-id", default=DEFAULT_SESSION_ID, help="Sesion base a preparar.")
    args = parser.parse_args()

    payload = _upsert_mongo(args.session_id)
    _upsert_neo4j(payload)

    print("Sesion preparada para trazabilidad:")
    print(f"- session_id: {payload['session_id']}")
    print(f"- correlaciones: {len(payload['semantic_correlations'])}")
    print(f"- productos: {len(payload['products'])}")
    print(f"- cobertura: {payload['cobertura']}%")


if __name__ == "__main__":
    main()
