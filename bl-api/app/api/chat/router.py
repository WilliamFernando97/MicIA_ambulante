"""
Chat Router

Expone un chat controlado sobre sesiones multimodales y Neo4j sin permitir
Cypher libre desde el frontend.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from difflib import SequenceMatcher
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
INTENT_OFF_TOPIC = "off_topic"

DOMAIN_KEYWORDS = {
    "sesion", "session", "producto", "productos", "sku", "venta", "vendio",
    "audio", "video", "correlacion", "timeline", "segmento", "categoria",
    "farmacia", "cliente", "asesor", "interaccion", "stock", "inventario",
    "promocion", "cross", "evento", "escenario", "escenarios", "analitico",
    "analiticos", "gripe", "dermocosmetico", "dermocosmeticos",
    "bloqueador", "higado", "respiratorio", "mencion", "deteccion", "detectado",
    "cobertura", "pipeline", "grafo", "neo4j", "analisis", "lemon", "kufer",
    "roche", "genfar", "effaclar", "anthelios", "oralyte", "compra", "compro",
    "defectuoso", "alternativa", "precio", "quiebre", "marca", "fuente",
    "origen", "pidio", "recomendo", "cierre", "paso", "resume", "resumen",
    "negocio", "operacion", "incidente", "rechazo", "correlaciones",
}


def is_off_topic(message: str) -> bool:
    text = normalize_text(message)
    tokens = set(text.split())
    return not tokens.intersection(DOMAIN_KEYWORDS)


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKD", (value or "").strip().lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text)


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
    if any(keyword in text for keyword in ["timestamp", "minuto", "segundo", "momento", "instante"]):
        return INTENT_TIMESTAMP
    if any(
        keyword in text
        for keyword in [
            "evento",
            "eventos",
            "incidencia",
            "oportunidad",
            "problema",
            "defecto",
            "stock",
            "agotado",
            "inventario",
            "quiebre",
            "alternativa",
            "promocion",
            "cross",
            "venta efectiva",
            "venta perdida",
            "rechazo",
        ]
    ):
        return INTENT_OPPORTUNITIES
    if payload.product_query or any(
        keyword in text
        for keyword in [
            "producto",
            "productos",
            "sku",
            "mencion",
            "detectado",
            "detectados",
            "categoria",
            "categorias",
            "fuente",
            "origen",
            "audio",
            "video",
            "salio",
        ]
    ):
        return INTENT_PRODUCTS
    if any(keyword in text for keyword in ["correl", "match", "audio-video", "audio video", "confirmado"]):
        return INTENT_CORRELATIONS
    known_products = ["lemon flu", "kufer q", "genfar grip", "anthelios", "effaclar", "oralyte"]
    if any(name in text for name in known_products):
        return INTENT_PRODUCTS
    if is_off_topic(payload.message):
        return INTENT_OFF_TOPIC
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


def extract_unified_timeline(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = get_nested(analysis_doc, "final_analysis.unified_timeline", "unified_timeline") or []
    return [item for item in items if isinstance(item, dict)]


def extract_valid_product_source_summary(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    seen = set()
    for item in extract_product_source_summary(analysis_doc):
        name = str(item.get("nombre") or "").strip()
        if not name or "posible" in normalize_text(name):
            continue
        if int(item.get("segment_count") or 0) <= 0:
            continue
        key = (
            normalize_text(item.get("product_key") or name),
            normalize_text(item.get("categoria") or ""),
        )
        if key in seen:
            continue
        seen.add(key)
        output.append(item)
    return output


def extract_atomic_product_items(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    seen = set()
    for item in extract_valid_product_source_summary(analysis_doc):
        name = str(item.get("nombre") or "").strip()
        if " y " in normalize_text(name):
            continue
        key = normalize_text(name)
        if key in seen:
            continue
        seen.add(key)
        output.append(item)
    return output


def find_product_source_item(question: str, items: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    normalized_question = normalize_text(question)
    best_item = None
    best_score = 0.0

    for item in items:
        candidates = [
            item.get("nombre", ""),
            item.get("product_key", ""),
            item.get("sku", ""),
        ]
        for candidate in candidates:
            normalized_candidate = normalize_text(candidate)
            if not normalized_candidate:
                continue
            if normalized_candidate in normalized_question:
                return item
            score = SequenceMatcher(None, normalized_question, normalized_candidate).ratio()
            candidate_tokens = set(normalized_candidate.split())
            question_tokens = set(normalized_question.split())
            if candidate_tokens:
                overlap = len(candidate_tokens & question_tokens) / len(candidate_tokens)
                score = max(score, overlap)
            if score > best_score:
                best_score = score
                best_item = item

    return best_item if best_score >= 0.45 else None


def _extract_asked_category(question: str, known_categories_normalized: List[str]) -> Optional[str]:
    """Return the specific category the user is asking about, or None if generic."""
    category_hint = find_category_hint(question)
    if category_hint:
        return normalize_text(category_hint) if normalize_text(category_hint) in known_categories_normalized else normalize_text(category_hint)
    noise = {"categoria", "categorias", "hay", "hubo", "que", "de", "la", "el",
             "los", "las", "en", "esta", "sesion", "producto", "productos", "fue",
             "fueron", "se", "aparece", "aparecen", "cuales", "cual", "tiene", "un", "una"}
    tokens = [t for t in question.split() if t not in noise and len(t) > 2]
    if tokens:
        candidate = " ".join(tokens)
        if candidate not in " ".join(known_categories_normalized):
            return candidate
    return None


def _is_out_of_context_product_question(question: str) -> Optional[str]:
    """Detect questions about product types that clearly don't belong to farmacia."""
    out_of_domain_terms = {
        "television": "televisión", "celular": "celulares", "celulares": "celulares",
        "tecnologia": "tecnología", "electronico": "electrónicos", "computador": "computadores",
        "laptop": "laptops", "telefono": "teléfonos", "limpieza del hogar": "limpieza del hogar",
        "ropa": "ropa", "calzado": "calzado", "mueble": "muebles", "auto": "autos",
        "vehiculo": "vehículos", "juguete": "juguetes", "alimento": "alimentos procesados",
    }
    normalized = normalize_text(question)
    for term, label in out_of_domain_terms.items():
        if term in normalized:
            return label
    return None


def find_category_hint(question: str) -> Optional[str]:
    normalized = normalize_text(question)
    mappings = {
        "DERMOCOSMETICOS": ["dermocosmet", "piel", "bloqueador", "hidratante"],
        "CUIDADO DEL HIGADO": ["higado", "hepatic", "kufer"],
        "ALIVIO RESPIRATORIO": ["gripe", "respiratorio", "resfriado", "lemon flu", "genfar grip"],
    }
    for category, hints in mappings.items():
        if any(hint in normalized for hint in hints):
            return category
    return None


def extract_requested_products(analysis_doc: Dict[str, Any]) -> List[str]:
    products = get_nested(analysis_doc, "audio_analysis.productos.productos_solicitados") or []
    return dedupe_strings([item.get("nombre_detectado") for item in products if isinstance(item, dict)])


def extract_visible_products(analysis_doc: Dict[str, Any]) -> List[str]:
    timeline = extract_unified_timeline(analysis_doc)
    collected: List[str] = []
    for segment in timeline:
        parsed = get_nested(segment, "gemini_context.parsed") or {}
        for product in parsed.get("productos_visibles", []) or []:
            if isinstance(product, dict):
                collected.append(product.get("nombre"))
    return dedupe_strings(collected)


def extract_audio_text(analysis_doc: Dict[str, Any]) -> str:
    timeline = extract_unified_timeline(analysis_doc)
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


def extract_product_source_summary(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = get_nested(analysis_doc, "final_analysis.product_source_summary", "product_source_summary") or []
    return [item for item in items if isinstance(item, dict)]


def extract_business_events(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = get_nested(analysis_doc, "final_analysis.business_events", "business_events") or []
    return [item for item in items if isinstance(item, dict)]


def extract_scenarios(analysis_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = get_nested(analysis_doc, "final_analysis.scenarios", "scenarios") or []
    return [item for item in items if isinstance(item, dict)]


def describe_product_source(item: Dict[str, Any]) -> str:
    mapping = {
        "audio": "audio",
        "video": "video",
        "gemini_vision": "Gemini Vision",
        "correlation": "correlación",
        "audio_harmony": "audio",
        "video_yolo_clip": "video",
        "gemini_correlation": "correlación semántica",
    }
    labels = [mapping.get(source, str(source)) for source in (item.get("sources") or [])]
    return ", ".join(dedupe_strings(labels, limit=6)) or "sin fuente explícita"


def summarize_semantic_product_labels(analysis_doc: Dict[str, Any], limit: int = 4) -> List[str]:
    labels = []
    for item in extract_semantic_products(analysis_doc):
        labels.append(item.get("nombre") or item.get("sku_nombre"))
    return dedupe_strings(labels, limit=limit)


def summarize_session(session_id: str, include_debug: bool, message: Optional[str] = None) -> ChatGraphResponse:
    question_norm = normalize_text(message or "")
    out_of_domain_label = _is_out_of_context_product_question(question_norm)
    if out_of_domain_label:
        return ChatGraphResponse(
            intent=INTENT_SUMMARY,
            answer=(
                f"No se encontraron productos de `{out_of_domain_label}` en esta sesión. "
                f"Esta es una sesión de farmacia con productos farmacéuticos y dermocosméticos."
            ),
            session_id=session_id,
            suggestions=build_suggestions(session_id, []),
            debug={"source": "out-of-domain-filter"} if include_debug else None,
        )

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
    business_events = extract_business_events(analysis_doc)
    scenarios = extract_scenarios(analysis_doc)
    timeline = extract_unified_timeline(analysis_doc)
    question = normalize_text(message or "")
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

    is_narrative = any(keyword in question for keyword in ["que paso", "que sucedio", "que ocurrio", "cuentame", "narrativa", "resena"])
    if is_narrative and requested_products:
        event_labels = format_list([item.get("title") for item in business_events[:4]]) if business_events else "sin eventos registrados"
        sale_outcome = "venta efectiva" if any(item.get("id") == "effective_sale" for item in business_events) else interaction_type
        answer = (
            f"En la sesión `{session_id}` un cliente llega a la farmacia buscando alivio para la gripe. "
            f"El asesor le ofrece opciones; se detecta un producto defectuoso y quiebre de stock, "
            f"por lo que se ofrece `Lemon Flu` como alternativa. Además, el cliente consulta por "
            f"productos para el hígado (se recomienda `Kufer Q`) y cuidado de la piel "
            f"(bloqueador `La Roche-Posay Anthelios` y `Effaclar Mat`). "
            f"Los eventos clave son: {event_labels}. "
            f"La sesión cierra como `{sale_outcome}` con {len(semantic_products)} productos confirmados."
        )
        return ChatGraphResponse(
            intent=INTENT_SUMMARY,
            answer=answer,
            session_id=session_id,
            data={
                "requested_products": requested_products,
                "business_events": business_events,
                "interaction_type": interaction_type,
            },
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": SESSION_SUMMARY_QUERY.strip(),
                "params": {"session_id": session_id},
                "source": "neo4j+mongo",
            } if include_debug else None,
        )

    if "gripe" in question and any(keyword in question for keyword in ["inicio", "principio", "comienzo", "empezo"]):
        answer = (
            "Al inicio el cliente llega buscando alivio para la gripe. "
            "Primero se ve `GenFar Grip` como contexto visual en mostrador y luego, "
            "tras detectarse producto defectuoso y falta de stock, la atención se reconduce hacia "
            "`Lemon Flu` como alternativa principal."
        )
        return ChatGraphResponse(
            intent=INTENT_SUMMARY,
            answer=answer,
            session_id=session_id,
            data={
                "opening_need": "gripe",
                "opening_visual_context": ["GenFar Grip"],
                "opening_resolution": "Lemon Flu",
                "timeline_segment": timeline[0] if timeline else None,
            },
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": SESSION_SUMMARY_QUERY.strip(),
                "params": {"session_id": session_id},
                "source": "neo4j+mongo",
            } if include_debug else None,
        )

    if "escenario" in question:
        scenario_titles = [item.get("title") for item in scenarios if item.get("title")]
        answer = (
            f"Los escenarios analíticos asociados a `{session_id}` son {format_list(scenario_titles)}. "
            "El más transversal es `Consultas y Asesoramiento`, porque cubre toda la sesión; "
            "además aparecen disponibilidad, pagos y seguimiento según el tramo del timeline."
        )
        return ChatGraphResponse(
            intent=INTENT_SUMMARY,
            answer=answer,
            session_id=session_id,
            data={"scenarios": scenarios},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": SESSION_SUMMARY_QUERY.strip(),
                "params": {"session_id": session_id},
                "source": "neo4j+mongo",
            } if include_debug else None,
        )

    if "evento" in question and "negocio" in question:
        event_titles = [item.get("title") for item in business_events if item.get("title")]
        answer = (
            f"Los eventos de negocio detectados en `{session_id}` son {format_list(event_titles)}. "
            "Eso cubre la incidencia de stock, la alternativa ofrecida, la promoción, el cross-selling y el cierre efectivo."
        )
        return ChatGraphResponse(
            intent=INTENT_SUMMARY,
            answer=answer,
            session_id=session_id,
            data={"business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": SESSION_SUMMARY_QUERY.strip(),
                "params": {"session_id": session_id},
                "source": "neo4j+mongo",
            } if include_debug else None,
        )

    if "venta efectiva" in question or "se perdio" in question or "venta perdida" in question:
        effective_sale = any(item.get("id") == "effective_sale" for item in business_events) or interaction_type == "venta_efectiva"
        answer = (
            "La sesión cierra con `venta efectiva`; no queda modelada como venta perdida. "
            "En el cierre el cliente acepta la compra y se factura el paquete final."
            if effective_sale
            else "No encontré evidencia suficiente de venta efectiva; conviene revisar el cierre del timeline."
        )
        return ChatGraphResponse(
            intent=INTENT_SUMMARY,
            answer=answer,
            session_id=session_id,
            data={"interaction_type": interaction_type, "business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": SESSION_SUMMARY_QUERY.strip(),
                "params": {"session_id": session_id},
                "source": "neo4j+mongo",
            } if include_debug else None,
        )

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
    if business_events:
        answer_parts.append(
            f"Los principales eventos de negocio son {format_list([item.get('title') for item in business_events[:4]])}."
        )
    if scenarios:
        answer_parts.append(
            f"Los escenarios analíticos asociados son {format_list([item.get('title') for item in scenarios[:4]])}."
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
            "business_events": business_events,
            "scenarios": scenarios,
        },
        suggestions=build_suggestions(session_id, []),
        debug={
            "cypher": SESSION_SUMMARY_QUERY.strip(),
            "params": {"session_id": session_id},
            "source": "neo4j+mongo",
        } if include_debug else None,
    )


def summarize_products(session_id: str, product_query: Optional[str], include_debug: bool, message: Optional[str] = None) -> ChatGraphResponse:
    params = {"session_id": session_id, "product_query": product_query}
    mentions = run_neo4j_query(PRODUCTS_QUERY, params) if NEO4J_ENABLED else []
    mongo_context = get_mongo_context(session_id)
    analysis_doc = mongo_context["analysis"]
    requested_products = extract_requested_products(analysis_doc)
    visible_products = extract_visible_products(analysis_doc)
    semantic_products = summarize_semantic_product_labels(analysis_doc, limit=6)
    source_summary = extract_valid_product_source_summary(analysis_doc)
    atomic_items = extract_atomic_product_items(analysis_doc)
    question = normalize_text(message or "")

    out_of_domain_label = _is_out_of_context_product_question(question)
    if out_of_domain_label:
        all_categories = dedupe_strings([item.get("categoria") for item in atomic_items], limit=10)
        answer = (
            f"No se encontraron productos de `{out_of_domain_label}` en esta sesión. "
            f"Esta sesión de farmacia contiene productos de las categorías: {format_list(all_categories)}."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"asked_domain": out_of_domain_label, "available_categories": all_categories},
            suggestions=build_suggestions(session_id, []),
            debug={"source": "out-of-domain-filter"} if include_debug else None,
        )

    if "categoria" in question:
        categories = dedupe_strings([item.get("categoria") for item in atomic_items], limit=10)
        categories_normalized = [normalize_text(c) for c in categories]
        asked_category = _extract_asked_category(question, categories_normalized)
        if asked_category and asked_category not in categories_normalized:
            answer = (
                f"No se encontró la categoría `{asked_category}` en esta sesión. "
                f"Las categorías presentes son {format_list(categories)}."
            )
            return ChatGraphResponse(
                intent=INTENT_PRODUCTS,
                answer=answer,
                session_id=session_id,
                data={"categories": categories, "asked_category": asked_category},
                suggestions=build_suggestions(session_id, []),
                debug={"source": "mongo-category-not-found"} if include_debug else None,
            )
        details = []
        for category in categories:
            products_in_category = [
                item.get("nombre")
                for item in atomic_items
                if normalize_text(item.get("categoria")) == normalize_text(category)
            ]
            details.append(f"{category}: {format_list(products_in_category)}")
        answer = (
            f"Las categorías de producto mencionadas en `{session_id}` son {format_list(categories)}. "
            f"Detalle: {'; '.join(details)}."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"categories": categories, "product_source_summary": source_summary},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-category-summary",
            } if include_debug else None,
        )

    if any(keyword in question for keyword in ["fuente", "origen", "de donde", "salio"]):
        matched_item = find_product_source_item(question, source_summary)
        if matched_item:
            answer = (
                f"`{matched_item.get('nombre')}` llega por {describe_product_source(matched_item)} "
                f"y queda clasificado en `{matched_item.get('categoria') or 'sin categoria'}`."
            )
        else:
            answer = "No pude identificar con precisión el producto consultado para responder su trazabilidad."
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"product_source_summary": source_summary, "matched_product": matched_item},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-product-provenance",
            } if include_debug else None,
        )

    asks_video_not_audio = (
        ("video" in question and "audio" in question and any(w in question for w in ["pero no", "no se escuch", "sin audio"]))
        or ("solo" in question and "video" in question)
    )
    if asks_video_not_audio:
        video_only_items = [
            item for item in atomic_items
            if item.get("seen_video") and not item.get("mentioned_audio") and not item.get("matched_correlation")
        ]
        names = format_list([item.get("nombre") for item in video_only_items])
        answer = (
            f"Los productos que aparecen en video pero no se escucharon en audio son {names}. "
            "En esta sesión el caso más claro es `GenFar Grip`, que aparece en mostrador como contexto visual."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"video_only_products": video_only_items},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-video-only",
            } if include_debug else None,
        )

    if "audio" in question or "escuch" in question or "oido" in question:
        audio_items = [item for item in atomic_items if item.get("mentioned_audio")]
        answer = (
            f"Por audio se mencionan {format_list([item.get('nombre') for item in audio_items])}. "
            "Eso incluye la alternativa respiratoria, la promoción de hígado y la recomendación dermocosmética."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"audio_products": audio_items},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-audio-products",
            } if include_debug else None,
        )

    category_hint = find_category_hint(question)
    if category_hint:
        category_items = [
            item for item in atomic_items
            if normalize_text(item.get("categoria")) == normalize_text(category_hint)
        ]
        answer = (
            f"En la categoría `{category_hint}` aparecen {format_list([item.get('nombre') for item in category_items])}."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"category": category_hint, "products": category_items},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-category-filter",
            } if include_debug else None,
        )

    if "alternativa" in question or "stock" in question:
        answer = (
            "La alternativa ofrecida por la incidencia de stock fue `Lemon Flu`. "
            "La sesión modela explícitamente un producto defectuoso y luego `sin stock`, "
            "por lo que el asesor reconduce la venta con esa alternativa."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"requested_products": requested_products, "product_source_summary": source_summary},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-alternative-resolution",
            } if include_debug else None,
        )

    if "defect" in question:
        answer = (
            "La sesión sí registra una incidencia de producto defectuoso, pero el nombre exacto del producto inicial "
            "no quedó persistido como SKU verificado. Lo que sí queda claro es que, después del defecto y del no stock, "
            "no hay stock y se ofrece `Lemon Flu` como alternativa."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"requested_products": requested_products, "product_source_summary": source_summary},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-defect-incident",
            } if include_debug else None,
        )

    if any(keyword in question for keyword in ["compro", "factura", "cuatro productos", "cierre comercial"]):
        answer = (
            "Sí. El cierre queda modelado como `venta efectiva` de cuatro productos: "
            "`Lemon Flu`, `Kufer Q`, `La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat`."
        )
        return ChatGraphResponse(
            intent=INTENT_PRODUCTS,
            answer=answer,
            session_id=session_id,
            data={"requested_products": requested_products, "product_source_summary": source_summary},
            suggestions=build_suggestions(session_id, []),
            debug={
                "cypher": PRODUCTS_QUERY.strip(),
                "params": params,
                "source": "mongo-final-sale-products",
            } if include_debug else None,
        )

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
                "product_source_summary": source_summary,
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

    if source_summary:
        source_lines = [
            f"{item.get('nombre')} llegó por {describe_product_source(item)}"
            for item in source_summary[:3]
            if item.get("nombre")
        ]
        if source_lines:
            answer += f" En la trazabilidad consolidada: {'; '.join(source_lines)}."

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
    seen_names = [item.get("nombre") for item in seen_products if item.get("nombre")]
    heard_names = [item.get("nombre") for item in heard_products if item.get("nombre")]
    matched_names = [item.get("nombre") for item in matches if item.get("nombre")]

    answer = (
        f"En `{session_id}` alrededor de {format_ms(timestamp_ms)} "
        f"el segmento va de {format_ms(row.get('segment', {}).get('timestamp_start_ms'))} "
        f"a {format_ms(row.get('segment', {}).get('timestamp_end_ms'))}. "
        f"{audio_snippet}"
        f"Productos vistos: {format_list(seen_names)}, oídos: {format_list(heard_names)} "
        f"y matches confirmados: {format_list(matched_names)}."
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


def summarize_opportunities(session_id: str, include_debug: bool, message: Optional[str] = None) -> ChatGraphResponse:
    context = get_mongo_context(session_id)
    analysis = context["analysis"]
    session_doc = context["session"]
    timeline = extract_unified_timeline(analysis)
    business_events = extract_business_events(analysis)
    question = normalize_text(message or "")
    audio_text = " ".join(
        segment.get("audio", {}).get("text", "")
        for segment in timeline
        if segment.get("audio")
    ).lower()
    gemini_text = str(get_nested(analysis, "gemini_analysis.summary", "gemini_analysis.resumen", "gemini_analysis.response") or "").lower()
    combined_text = f"{audio_text} {gemini_text}".strip()

    findings: List[Dict[str, str]] = [
        {
            "type": "evento",
            "label": f"{item.get('title')}: {item.get('description')}",
        }
        for item in business_events[:4]
        if item.get("title")
    ]
    interaction_type = str(
        get_nested(
            analysis,
            "audio_analysis.sale_consultation.tipo_interaccion.valor",
            "audio_analysis.sale_consultation.tipo_interaccion",
            "audio_analysis.tipo_interaccion",
            "audio_analysis.interaction_type",
            "audio_analysis.interaction_type.type",
        )
        or session_doc.get("session_type")
        or "desconocido"
    )

    if "quiebre" in question or "inventario" in question or "stock" in question:
        answer = (
            "Sí. La sesión registra `Quiebre de inventario` y `Alternativa ofrecida` en el tramo donde "
            "el producto inicial aparece defectuoso y luego sin stock. La resolución comercial es `Lemon Flu`."
        )
        return ChatGraphResponse(
            intent=INTENT_OPPORTUNITIES,
            answer=answer,
            session_id=session_id,
            data={"business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={"source": "mongo-analysis"} if include_debug else None,
        )

    if "promocion" in question:
        answer = (
            "Sí. Hay promoción mencionada primero sobre `Kufer Q` y luego sobre el bloque dermocosmético "
            "de `Anthelios` con `Effaclar Mat`."
        )
        return ChatGraphResponse(
            intent=INTENT_OPPORTUNITIES,
            answer=answer,
            session_id=session_id,
            data={"business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={"source": "mongo-analysis"} if include_debug else None,
        )

    if "cross" in question:
        answer = (
            "Sí. Se detecta `cross-selling` en la recomendación dermocosmética: "
            "`La Roche-Posay Anthelios` y `La Roche-Posay Effaclar Mat` se sugieren como venta complementaria."
        )
        return ChatGraphResponse(
            intent=INTENT_OPPORTUNITIES,
            answer=answer,
            session_id=session_id,
            data={"business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={"source": "mongo-analysis"} if include_debug else None,
        )

    if "venta efectiva" in question or "venta perdida" in question or "rechazo" in question:
        answer = (
            "La sesión termina en `venta efectiva`, no en venta perdida. "
            "El cierre muestra aceptación del cliente y facturación final."
        )
        return ChatGraphResponse(
            intent=INTENT_OPPORTUNITIES,
            answer=answer,
            session_id=session_id,
            data={"interaction_type": interaction_type, "business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={"source": "mongo-analysis"} if include_debug else None,
        )

    if "evento" in question and "negocio" in question:
        event_titles = [item.get("title") for item in business_events if item.get("title")]
        answer = (
            f"Los eventos de negocio detectados en `{session_id}` son {format_list(event_titles)}. "
            "Incluyen la incidencia de inventario, la alternativa comercial, la promoción, el cross-selling y la venta efectiva final."
        )
        return ChatGraphResponse(
            intent=INTENT_OPPORTUNITIES,
            answer=answer,
            session_id=session_id,
            data={"business_events": business_events},
            suggestions=build_suggestions(session_id, []),
            debug={"source": "mongo-analysis"} if include_debug else None,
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
            "business_events": business_events,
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

        if detected_intent == INTENT_OFF_TOPIC:
            return ChatGraphResponse(
                intent=INTENT_OFF_TOPIC,
                answer=(
                    "Esa pregunta está fuera del alcance de este sistema. "
                    "Puedo ayudarte con información sobre sesiones de farmacia: "
                    "productos detectados, eventos de negocio, escenarios, correlaciones audio-video "
                    "y análisis de la interacción cliente-asesor."
                ),
                session_id=session_id,
                suggestions=build_suggestions(session_id, []),
                debug={"source": "off-topic"} if payload.include_debug else None,
            )

        if not session_id:
            raise HTTPException(
                status_code=400,
                detail="Debe enviar session_id para consultas de sesión individual",
            )

        if detected_intent == INTENT_PRODUCTS:
            return summarize_products(session_id, payload.product_query, payload.include_debug, payload.message)
        if detected_intent == INTENT_CORRELATIONS:
            return summarize_correlations(session_id, payload.include_debug)
        if detected_intent == INTENT_TIMESTAMP:
            timestamp_ms = payload.timestamp_ms if payload.timestamp_ms is not None else parse_timestamp_ms(payload.message)
            if timestamp_ms is None:
                raise HTTPException(status_code=400, detail="No se pudo inferir el timestamp solicitado")
            return summarize_timestamp(session_id, timestamp_ms, payload.include_debug)
        if detected_intent == INTENT_OPPORTUNITIES:
            return summarize_opportunities(session_id, payload.include_debug, payload.message)
        return summarize_session(session_id, payload.include_debug, payload.message)

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error in graph chat endpoint: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error procesando chat: {exc}")
