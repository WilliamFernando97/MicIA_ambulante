"""
Chat Router

Expone un chat controlado sobre sesiones multimodales y Neo4j sin permitir
Cypher libre desde el frontend.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.neo4j.router import NEO4J_ENABLED, run_neo4j_query
from app.shared.db.nosql.mongo.mongo_client import get_mongo_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatGraphRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    comparison_session_ids: List[str] = Field(default_factory=list)
    timestamp_ms: Optional[int] = None
    product_query: Optional[str] = None
    include_debug: bool = False


class ChatGraphResponse(BaseModel):
    intent: str
    answer: str
    session_id: Optional[str] = None
    comparison_session_ids: List[str] = Field(default_factory=list)
    data: Dict[str, Any] = Field(default_factory=dict)
    suggestions: List[str] = Field(default_factory=list)
    debug: Optional[Dict[str, Any]] = None


SESSION_SUMMARY_QUERY = """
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
"""

PRODUCTS_QUERY = """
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
"""

CORRELATIONS_QUERY = """
MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:MATCH_CONFIRMED]->(p:Product)
RETURN seg.segment_id as segment_id,
       seg.timestamp_start_ms as start_ms,
       seg.timestamp_end_ms as end_ms,
       coalesce(r.match_type, "unknown") as match_type,
       coalesce(r.confidence, "baja") as confidence,
       coalesce(p.nombre, "Sin nombre") as product_name,
       coalesce(p.sku, "") as product_sku
ORDER BY seg.timestamp_start_ms ASC
LIMIT 15
"""

TIMESTAMP_QUERY = """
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
"""

COMPARISON_QUERY = """
UNWIND $session_ids as requested_session_id
MATCH (s:Session {session_id: requested_session_id})
OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(:TimelineSegment)-[mc:MATCH_CONFIRMED]->(:Product)
OPTIONAL MATCH (s)-[:TOTAL_PRODUCTS]->(p:Product)
RETURN requested_session_id as session_id,
       l.id as location,
       s.session_type as session_type,
       count(DISTINCT seg) as total_segments,
       count(DISTINCT mc) as total_correlations,
       count(DISTINCT p) as unique_products,
       coalesce(s.cobertura_audio_video, 0) as cobertura
ORDER BY session_id
"""

INTENT_COMPARE = "compare_sessions"
INTENT_SUMMARY = "session_summary"
INTENT_PRODUCTS = "products_detected"
INTENT_CORRELATIONS = "correlations"
INTENT_TIMESTAMP = "timestamp_detail"
INTENT_OPPORTUNITIES = "opportunities"


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def parse_session_ids_from_message(message: str) -> List[str]:
    session_ids = re.findall(r"session_[a-zA-Z0-9_]+", message or "")
    return list(dict.fromkeys(session_ids))


def parse_timestamp_ms(message: str) -> Optional[int]:
    text = normalize_text(message)
    mmss = re.search(r"\b(\d{1,2}):(\d{2})\b", text)
    if mmss:
        minutes = int(mmss.group(1))
        seconds = int(mmss.group(2))
        return (minutes * 60 + seconds) * 1000

    seconds_match = re.search(r"\b(\d+)\s*(s|seg|segundo|segundos)\b", text)
    if seconds_match:
        return int(seconds_match.group(1)) * 1000

    minutes_match = re.search(r"\b(\d+)\s*(m|min|minuto|minutos)\b", text)
    if minutes_match:
        return int(minutes_match.group(1)) * 60 * 1000

    return None


def choose_intent(payload: ChatGraphRequest) -> str:
    text = normalize_text(payload.message)

    if len(parse_session_ids_from_message(payload.message)) >= 2:
        return INTENT_COMPARE
    if any(keyword in text for keyword in ["compar", "vs", "versus", "diferencia", "frente a"]):
        return INTENT_COMPARE
    if payload.timestamp_ms is not None or parse_timestamp_ms(payload.message) is not None:
        return INTENT_TIMESTAMP
    if any(keyword in text for keyword in ["timestamp", "minuto", "segundo", "momento", "instante", "qué pasó", "que paso"]):
        return INTENT_TIMESTAMP
    if payload.product_query or any(keyword in text for keyword in ["producto", "productos", "sku", "mención", "mencion", "detectado", "detectados"]):
        return INTENT_PRODUCTS
    if any(keyword in text for keyword in ["correl", "match", "audio-video", "audio video", "confirmado"]):
        return INTENT_CORRELATIONS
    if any(keyword in text for keyword in ["incidencia", "oportunidad", "problema", "defecto", "stock", "agotado", "rechazo", "promoción", "promocion", "cross", "venta perdida"]):
        return INTENT_OPPORTUNITIES
    return INTENT_SUMMARY


def get_mongo_context(session_id: str) -> Dict[str, Any]:
    db = get_mongo_db()
    session = db["sessions"].find_one({"_id": session_id}) or {}
    analysis = db["analyses"].find_one({"session_id": session_id}) or {}
    return {"session": session, "analysis": analysis}


def get_nested(source: Dict[str, Any], *paths: str) -> Any:
    for path in paths:
        current: Any = source
        found = True
        for part in path.split("."):
            if not isinstance(current, dict) or part not in current:
                found = False
                break
            current = current[part]
        if found and current not in (None, "", []):
            return current
    return None


def build_suggestions(session_id: Optional[str], comparison_session_ids: List[str]) -> List[str]:
    suggestions = [
        "Qué pidió el cliente y cómo terminó la interacción",
        "Qué productos pidió por audio y cuáles se vieron en video",
        "Hubo venta efectiva, rechazo o venta perdida",
        "Qué discrepancias hay entre audio y video",
    ]
    if session_id:
        suggestions.append("Qué pasó en el minuto 0:10")
    if comparison_session_ids:
        suggestions.append("Compárame las sesiones seleccionadas")
    return suggestions[:4]


def format_ms(value: Optional[int]) -> str:
    if value is None:
        return "n/d"
    total_seconds = max(int(value / 1000), 0)
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes:02d}:{seconds:02d}"


def coerce_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "si", "sí", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    if value is None:
        return None
    return bool(value)


def dedupe_strings(values: List[str], limit: int = 4) -> List[str]:
    output: List[str] = []
    seen = set()
    for value in values:
        cleaned = str(value or "").strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        output.append(cleaned)
        if len(output) >= limit:
            break
    return output


def format_list(values: List[str]) -> str:
    items = dedupe_strings(values)
    if not items:
        return "sin detalle claro"
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} y {items[1]}"
    return f"{', '.join(items[:-1])} y {items[-1]}"


def extract_requested_products(analysis_doc: Dict[str, Any]) -> List[str]:
    products = get_nested(analysis_doc, "audio_analysis.productos.productos_solicitados") or []
    return dedupe_strings([item.get("nombre_detectado") for item in products if isinstance(item, dict)])


def extract_visible_products(analysis_doc: Dict[str, Any]) -> List[str]:
    timeline = analysis_doc.get("unified_timeline", [])
    collected: List[str] = []
    for segment in timeline:
        parsed = get_nested(segment, "gemini_context.parsed") or {}
        for product in parsed.get("productos_visibles", []) or []:
            if isinstance(product, dict):
                collected.append(product.get("nombre"))
    return dedupe_strings(collected)


def extract_audio_text(analysis_doc: Dict[str, Any]) -> str:
    timeline = analysis_doc.get("unified_timeline", [])
    texts = [
        segment.get("audio", {}).get("text", "").strip()
        for segment in timeline
        if isinstance(segment, dict) and segment.get("audio")
    ]
    joined = " ".join(part for part in texts if part)
    return joined.strip()


def extract_price_reference(text: str) -> Optional[str]:
    if not text:
        return None
    match = re.search(r"(\d+(?:[\.,]\d+)?)\s*d[oó]lares?", text, flags=re.IGNORECASE)
    if match:
        return f"{match.group(1)} dólares"
    return None


def has_useful_product_mentions(mentions: List[Dict[str, Any]]) -> bool:
    for item in mentions:
        name = str(item.get("nombre") or "").strip().lower()
        sku = str(item.get("sku") or "").strip().upper()
        if name and "desconocido" not in name and name != "sin nombre":
            return True
        if sku and sku != "UNKNOWN":
            return True
    return False


def extract_semantic_products(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = get_nested(analysis_doc, "final_analysis.productos_identificados") or []
    return [item for item in items if isinstance(item, dict)]


def extract_semantic_correlations(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    correlations = get_nested(analysis_doc, "final_analysis.gemini_correlation.productos_correlacionados") or []
    return [item for item in correlations if isinstance(item, dict)]


def summarize_semantic_product_labels(analysis_doc: Dict[str, Any], limit: int = 4) -> List[str]:
    labels = []
    for item in extract_semantic_products(analysis_doc):
        labels.append(item.get("nombre") or item.get("sku_nombre"))
    return dedupe_strings(labels, limit=limit)


def summarize_session(session_id: str, include_debug: bool) -> ChatGraphResponse:
    mongo_context = get_mongo_context(session_id)
    session_doc = mongo_context["session"]
    analysis_doc = mongo_context["analysis"]
    result = run_neo4j_query(SESSION_SUMMARY_QUERY, {"session_id": session_id}) if NEO4J_ENABLED else []
    summary = result[0] if result else {}

    total_segments = summary.get("total_segments") or len(analysis_doc.get("unified_timeline", []))
    semantic_correlations = extract_semantic_correlations(analysis_doc)
    semantic_products = summarize_semantic_product_labels(analysis_doc)
    semantic_coverage = 0.0
    if semantic_correlations and total_segments:
        semantic_coverage = round(min(len(semantic_correlations), total_segments) / total_segments * 100, 1)
    total_correlations = max(
        int(summary.get("total_correlations") or 0),
        int(get_nested(analysis_doc, "correlation_metrics.correlaciones_encontradas") or 0),
        len(semantic_correlations),
    )
    unique_products = max(
        int(summary.get("unique_products") or 0),
        int(get_nested(analysis_doc, "correlation_metrics.productos_unicos") or 0),
        len(semantic_products),
    )
    cobertura = max(
        float(summary.get("cobertura") or 0),
        float(get_nested(analysis_doc, "correlation_metrics.cobertura_audio_video") or 0),
        semantic_coverage,
    )

    status = session_doc.get("status", "unknown")
    current_stage = session_doc.get("current_stage")
    location = summary.get("location") or get_nested(session_doc, "location.id")
    session_type = summary.get("session_type") or session_doc.get("session_type")
    requested_products = extract_requested_products(analysis_doc)
    visible_products = extract_visible_products(analysis_doc)
    audio_text = extract_audio_text(analysis_doc)
    price_reference = extract_price_reference(audio_text)
    interaction_type = get_nested(
        analysis_doc,
        "audio_analysis.sale_consultation.tipo_interaccion.valor",
        "audio_analysis.sale_consultation.tipo_interaccion",
        "audio_analysis.tipo_interaccion",
    ) or "desconocido"
    need_resolved = coerce_bool(
        get_nested(analysis_doc, "audio_analysis.need_resolution.necesidad_resuelta.valor")
    )
    sentiment = get_nested(
        analysis_doc,
        "audio_analysis.sentimientos_speakers.sentimiento_cliente.sentimiento",
    )
    sentiment_intensity = get_nested(
        analysis_doc,
        "audio_analysis.sentimientos_speakers.sentimiento_cliente.intensidad",
    )
    cross_selling = coerce_bool(get_nested(analysis_doc, "audio_analysis.cross_selling.cross_selling.ocurrio"))
    promotion = coerce_bool(get_nested(analysis_doc, "audio_analysis.promotions.mencion_promocion.hay_mencion"))

    answer_parts = [
        f"La sesión `{session_id}` está en estado `{status}`"
        f"{f' y etapa `{current_stage}`' if current_stage else ''}.",
    ]
    if requested_products:
        answer_parts.append(
            f"En la conversación el cliente pidió {format_list(requested_products)}."
        )
    if price_reference:
        answer_parts.append(f"También aparece una referencia de precio de {price_reference}.")
    answer_parts.append(
        f"El análisis la clasifica como `{interaction_type}`"
        f"{' y la necesidad queda resuelta' if need_resolved else ''}."
    )
    if sentiment:
        answer_parts.append(
            f"El sentimiento del cliente se estimó como `{sentiment}`"
            f"{f' ({sentiment_intensity})' if sentiment_intensity else ''}."
        )
    if visible_products:
        answer_parts.append(f"En video, Gemini reconoce {format_list(visible_products)}.")
    if semantic_correlations:
        answer_parts.append(
            f"El consolidado semántico confirmó {len(semantic_correlations)} correlaciones, destacando {format_list(semantic_products)}."
        )
    answer_parts.append(
        f"A nivel estructurado registra {total_segments} segmentos, {unique_products} productos únicos y "
        f"{total_correlations} correlaciones confirmadas, con cobertura audio-video de {round(float(cobertura), 1)}%."
    )
    if cross_selling is False:
        answer_parts.append("No se observó cross-selling en esta interacción.")
    if promotion is False:
        answer_parts.append("Tampoco hubo mención clara de promoción.")
    if location or session_type:
        answer_parts.append(f"Contexto: ubicación `{location or 'n/d'}` y tipo `{session_type or 'n/d'}`.")
    answer = " ".join(answer_parts)

    return ChatGraphResponse(
        intent=INTENT_SUMMARY,
        answer=answer,
        session_id=session_id,
        data={
            "status": status,
            "current_stage": current_stage,
            "location": location,
            "session_type": session_type,
            "total_segments": total_segments,
            "unique_products": unique_products,
            "total_correlations": total_correlations,
            "cobertura": round(float(cobertura), 2),
            "interaction_type": interaction_type,
            "need_resolved": need_resolved,
            "requested_products": requested_products,
            "visible_products": visible_products,
            "semantic_correlations": semantic_correlations,
            "semantic_products": semantic_products,
        },
        suggestions=build_suggestions(session_id, []),
        debug={
            "cypher": SESSION_SUMMARY_QUERY.strip(),
            "params": {"session_id": session_id},
            "source": "neo4j+mongo",
        } if include_debug else None,
    )


def summarize_products(session_id: str, product_query: Optional[str], include_debug: bool) -> ChatGraphResponse:
    params = {"session_id": session_id, "product_query": product_query}
    mentions = run_neo4j_query(PRODUCTS_QUERY, params) if NEO4J_ENABLED else []
    mongo_context = get_mongo_context(session_id)
    analysis_doc = mongo_context["analysis"]
    requested_products = extract_requested_products(analysis_doc)
    visible_products = extract_visible_products(analysis_doc)
    semantic_products = summarize_semantic_product_labels(analysis_doc, limit=6)

    if not mentions or not has_useful_product_mentions(mentions):
        fallback_products = get_nested(analysis_doc, "correlation_metrics.productos_unicos") or len(semantic_products) or 0
        if semantic_products:
            answer = (
                f"En `{session_id}` los productos consolidados más relevantes son {format_list(semantic_products)}. "
                f"Esto coincide con lo pedido por audio ({format_list(requested_products)}) "
                f"y con lo observado en video ({format_list(visible_products)})."
            )
        else:
            answer = (
                f"En `{session_id}` el audio apunta a {format_list(requested_products)}. "
                f"En video, Gemini reconoce {format_list(visible_products)}. "
                f"El consolidado reporta {fallback_products} productos únicos."
            )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={
                "mentions": [],
                "fallback_unique_products": fallback_products,
                "requested_products": requested_products,
                "visible_products": visible_products,
                "semantic_products": semantic_products,
            },
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-fallback",
            } if include_debug else None,
        )

    top_items = mentions[:3]
    top_labels = ", ".join(
        f"{item.get('nombre')} ({item.get('mentions')} menciones)"
        for item in top_items
    )
    answer = f"En `{session_id}` los productos más visibles o mencionados fueron: {top_labels}."

    if product_query:
        answer += f" Apliqué el filtro `{product_query}`."

    return ChatGraphResponse(
        intent=INTENT_PRODUCTS,
        answer=answer,
        session_id=session_id,
        data={"mentions": mentions},
        suggestions=build_suggestions(session_id, []),
        debug={
            "cypher": PRODUCTS_QUERY.strip(),
            "params": params,
            "source": "neo4j",
        } if include_debug else None,
    )


def summarize_correlations(session_id: str, include_debug: bool) -> ChatGraphResponse:
    correlations = run_neo4j_query(CORRELATIONS_QUERY, {"session_id": session_id}) if NEO4J_ENABLED else []

    if not correlations:
        mongo_context = get_mongo_context(session_id)
        analysis_doc = mongo_context["analysis"]
        semantic_correlations = extract_semantic_correlations(analysis_doc)
        total = get_nested(analysis_doc, "correlation_metrics.correlaciones_encontradas") or len(semantic_correlations) or 0
        requested_products = extract_requested_products(analysis_doc)
        visible_products = extract_visible_products(analysis_doc)
        if semantic_correlations:
            top = semantic_correlations[:3]
            top_summary = ", ".join(
                f"{item.get('nombre_producto')} ({item.get('confianza_correlacion', 'media')})"
                for item in top
            )
            answer = (
                f"En `{session_id}` el consolidado semántico confirmó {total} correlaciones entre audio y video. "
                f"Las más relevantes son: {top_summary}. "
                f"Esto conecta lo pedido por audio ({format_list(requested_products)}) "
                f"con lo observado en video ({format_list(visible_products)})."
            )
        else:
            answer = (
                f"No encontré correlaciones confirmadas en `{session_id}`. "
                f"El audio habla de {format_list(requested_products)} y Gemini ve {format_list(visible_products)}. "
                f"El consolidado de Mongo reporta {total} correlaciones encontradas."
            )
        return ChatGraphResponse(
            intent=INTENT_CORRELATIONS,
            answer=answer,
            session_id=session_id,
            data={
                "correlations": semantic_correlations,
                "fallback_total": total,
                "requested_products": requested_products,
                "visible_products": visible_products,
            },
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": CORRELATIONS_QUERY.strip(),
                "params": {"session_id": session_id},
                "source": "mongo-fallback",
            } if include_debug else None,
        )

    by_confidence: Dict[str, int] = {}
    for item in correlations:
        level = item.get("confidence", "baja")
        by_confidence[level] = by_confidence.get(level, 0) + 1

    top = correlations[:3]
    top_summary = ", ".join(
        f"{item.get('product_name')} ({item.get('match_type')}, {item.get('confidence')})"
        for item in top
    )
    answer = (
        f"Encontré {len(correlations)} correlaciones confirmadas en `{session_id}`. "
        f"Las más destacadas son: {top_summary}."
    )

    return ChatGraphResponse(
        intent=INTENT_CORRELATIONS,
        answer=answer,
        session_id=session_id,
        data={"correlations": correlations, "by_confidence": by_confidence},
        suggestions=build_suggestions(session_id, []),
        debug={
            "cypher": CORRELATIONS_QUERY.strip(),
            "params": {"session_id": session_id},
            "source": "neo4j",
        } if include_debug else None,
    )


def summarize_timestamp(session_id: str, timestamp_ms: int, include_debug: bool) -> ChatGraphResponse:
    data = run_neo4j_query(TIMESTAMP_QUERY, {"session_id": session_id, "timestamp_ms": timestamp_ms}) if NEO4J_ENABLED else []
    row = data[0] if data else {}

    if not row:
        answer = f"No encontré un segmento exacto para `{session_id}` en {format_ms(timestamp_ms)}."
        return ChatGraphResponse(
            intent=INTENT_TIMESTAMP,
            answer=answer,
            session_id=session_id,
            data={"found": False, "timestamp_ms": timestamp_ms},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": TIMESTAMP_QUERY.strip(),
                "params": {"session_id": session_id, "timestamp_ms": timestamp_ms},
                "source": "neo4j",
            } if include_debug else None,
        )

    audio = row.get("audio") or {}
    seen_products = [item for item in row.get("seen_products", []) if item]
    heard_products = [item for item in row.get("heard_products", []) if item]
    matches = [item for item in row.get("confirmed_matches", []) if item]
    audio_snippet = f'Se escucha: "{audio.get("text", "")}". ' if audio.get("text") else ""

    answer = (
        f"En `{session_id}` alrededor de {format_ms(timestamp_ms)} "
        f"el segmento va de {format_ms(row.get('segment', {}).get('timestamp_start_ms'))} "
        f"a {format_ms(row.get('segment', {}).get('timestamp_end_ms'))}. "
        f"{audio_snippet}"
        f"Productos vistos: {len(seen_products)}, oídos: {len(heard_products)}, matches confirmados: {len(matches)}."
    )

    return ChatGraphResponse(
        intent=INTENT_TIMESTAMP,
        answer=answer,
        session_id=session_id,
        data={
            "found": True,
            "timestamp_ms": timestamp_ms,
            "segment": row.get("segment"),
            "audio": audio,
            "seen_products": seen_products,
            "heard_products": heard_products,
            "confirmed_matches": matches,
        },
        suggestions=build_suggestions(session_id, []),
        debug={
            "cypher": TIMESTAMP_QUERY.strip(),
            "params": {"session_id": session_id, "timestamp_ms": timestamp_ms},
            "source": "neo4j",
        } if include_debug else None,
    )


def summarize_opportunities(session_id: str, include_debug: bool) -> ChatGraphResponse:
    context = get_mongo_context(session_id)
    analysis = context["analysis"]
    session_doc = context["session"]
    timeline = analysis.get("unified_timeline", [])
    audio_text = " ".join(
        segment.get("audio", {}).get("text", "")
        for segment in timeline
        if segment.get("audio")
    ).lower()
    gemini_text = str(get_nested(analysis, "gemini_analysis.summary", "gemini_analysis.resumen", "gemini_analysis.response") or "").lower()
    combined_text = f"{audio_text} {gemini_text}".strip()

    findings: List[Dict[str, str]] = []
    interaction_type = str(
        get_nested(
            analysis,
            "audio_analysis.tipo_interaccion",
            "audio_analysis.interaction_type",
            "audio_analysis.interaction_type.type",
        )
        or session_doc.get("session_type")
        or "desconocido"
    )

    if "defect" in combined_text:
        findings.append({"type": "incidencia", "label": "Se detectó una mención de producto defectuoso."})
    if "sin stock" in combined_text or "agotad" in combined_text:
        findings.append({"type": "incidencia", "label": "Hay señales de disponibilidad limitada o falta de stock."})
    if "promoc" in combined_text:
        findings.append({"type": "oportunidad", "label": "La conversación incluyó una promoción o campaña comercial."})
    if "cross" in combined_text or "complement" in combined_text:
        findings.append({"type": "oportunidad", "label": "Se observó oportunidad de cross-selling o venta complementaria."})
    if interaction_type.lower() == "mixta":
        findings.append({"type": "incidencia", "label": "La interacción fue mixta, con venta parcial o rechazo de algunas recomendaciones."})
    if interaction_type.lower() == "venta_efectiva":
        findings.append({"type": "fortaleza", "label": "La necesidad parece cerrarse con una venta efectiva."})

    total_correlations = get_nested(analysis, "correlation_metrics.correlaciones_encontradas") or 0
    cobertura = get_nested(analysis, "correlation_metrics.cobertura_audio_video") or 0
    sentiment = get_nested(
        analysis,
        "audio_analysis.sentimientos_speakers.sentimiento_cliente.sentimiento",
    )
    sentiment_intensity = get_nested(
        analysis,
        "audio_analysis.sentimientos_speakers.sentimiento_cliente.intensidad",
    )
    requested_products = extract_requested_products(analysis)

    if not findings:
        findings.append({"type": "observacion", "label": "No aparecieron incidencias claras en el consolidado; conviene revisar el timeline segmentado."})

    labels = "; ".join(item["label"] for item in findings[:4])
    answer = (
        f"Para `{session_id}` detecté estos hallazgos: {labels} "
        f"Los productos involucrados fueron {format_list(requested_products)} y la interacción quedó clasificada como `{interaction_type}`"
        f"{f' con sentimiento {sentiment} ({sentiment_intensity})' if sentiment else ''}. "
        f"Además, el consolidado reporta {total_correlations} correlaciones y {round(float(cobertura), 1)}% de cobertura."
    )

    return ChatGraphResponse(
        intent=INTENT_OPPORTUNITIES,
        answer=answer,
        session_id=session_id,
        data={
            "interaction_type": interaction_type,
            "findings": findings,
            "total_correlations": total_correlations,
            "cobertura": round(float(cobertura), 2),
        },
        suggestions=build_suggestions(session_id, []),
        debug={"source": "mongo-analysis"} if include_debug else None,
    )


def summarize_comparison(session_ids: List[str], include_debug: bool) -> ChatGraphResponse:
    unique_session_ids = list(dict.fromkeys(session_ids))[:2]
    if len(unique_session_ids) < 2:
        raise HTTPException(status_code=400, detail="Se requieren al menos dos sesiones para comparar")

    rows = run_neo4j_query(COMPARISON_QUERY, {"session_ids": unique_session_ids}) if NEO4J_ENABLED else []
    comparison_rows = rows

    if not comparison_rows:
        comparison_rows = []
        for session_id in unique_session_ids:
            context = get_mongo_context(session_id)
            analysis = context["analysis"]
            comparison_rows.append({
                "session_id": session_id,
                "location": get_nested(context["session"], "location.id"),
                "session_type": context["session"].get("session_type"),
                "total_segments": len(analysis.get("unified_timeline", [])),
                "total_correlations": get_nested(analysis, "correlation_metrics.correlaciones_encontradas") or 0,
                "unique_products": get_nested(analysis, "correlation_metrics.productos_unicos") or 0,
                "cobertura": get_nested(analysis, "correlation_metrics.cobertura_audio_video") or 0,
            })

    first, second = comparison_rows[0], comparison_rows[1]
    answer = (
        f"Comparando `{first.get('session_id')}` vs `{second.get('session_id')}`: "
        f"la primera tiene {first.get('unique_products', 0)} productos únicos y {first.get('total_correlations', 0)} correlaciones; "
        f"la segunda tiene {second.get('unique_products', 0)} productos únicos y {second.get('total_correlations', 0)} correlaciones. "
        f"La cobertura es {round(float(first.get('cobertura') or 0), 1)}% vs {round(float(second.get('cobertura') or 0), 1)}%."
    )

    return ChatGraphResponse(
        intent=INTENT_COMPARE,
        answer=answer,
        comparison_session_ids=unique_session_ids,
        data={"sessions": comparison_rows},
        suggestions=build_suggestions(None, unique_session_ids),
        debug={
            "cypher": COMPARISON_QUERY.strip(),
            "params": {"session_ids": unique_session_ids},
            "source": "neo4j+mongo-fallback",
        } if include_debug else None,
    )


@router.post("/graph", response_model=ChatGraphResponse)
async def chat_graph(payload: ChatGraphRequest):
    """
    Chat funcional sobre sesiones y grafo.

    No acepta Cypher libre. Selecciona una intención acotada y ejecuta una
    plantilla segura.
    """
    try:
        if not payload.message.strip():
            raise HTTPException(status_code=400, detail="El mensaje no puede estar vacío")

        detected_intent = choose_intent(payload)
        inferred_session_ids = parse_session_ids_from_message(payload.message)
        session_id = payload.session_id or (inferred_session_ids[0] if inferred_session_ids else None)
        comparison_ids = payload.comparison_session_ids or inferred_session_ids

        if detected_intent == INTENT_COMPARE:
            return summarize_comparison(comparison_ids, payload.include_debug)

        if not session_id:
            raise HTTPException(
                status_code=400,
                detail="Debe enviar session_id para consultas de sesión individual",
            )

        if detected_intent == INTENT_PRODUCTS:
            return summarize_products(session_id, payload.product_query, payload.include_debug)
        if detected_intent == INTENT_CORRELATIONS:
            return summarize_correlations(session_id, payload.include_debug)
        if detected_intent == INTENT_TIMESTAMP:
            timestamp_ms = payload.timestamp_ms if payload.timestamp_ms is not None else parse_timestamp_ms(payload.message)
            if timestamp_ms is None:
                raise HTTPException(status_code=400, detail="No se pudo inferir el timestamp solicitado")
            return summarize_timestamp(session_id, timestamp_ms, payload.include_debug)
        if detected_intent == INTENT_OPPORTUNITIES:
            return summarize_opportunities(session_id, payload.include_debug)
        return summarize_session(session_id, payload.include_debug)

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error in graph chat endpoint: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error procesando chat: {exc}")
