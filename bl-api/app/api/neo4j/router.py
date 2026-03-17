"""
Neo4j Router - FASE 5: Dashboard y Gráficos

Endpoints para consultas temporales y de grafo usando Neo4j.

Proporciona:
- Consultas temporales ("¿qué pasó en el minuto X?")
- Búsqueda de productos por tiempo
- Resumen de sesiones desde el grafo
- Estadísticas agregadas
"""

import os
import logging
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import APIRouter, Query, HTTPException, Depends
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/neo4j", tags=["neo4j"])

# Configuración
NEO4J_ENABLED = os.getenv("NEO4J_ENABLED", "true").lower() == "true"


# ============================================================================
# MODELS
# ============================================================================

class SessionSummary(BaseModel):
    """Resumen de sesión desde Neo4j"""
    session_id: str
    location: Optional[str] = None
    session_type: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    total_segments: int = 0
    audio_segments: int = 0
    video_segments: int = 0
    correlation_segments: int = 0
    unique_products: int = 0
    cobertura: float = 0.0
    business_event_count: int = 0
    scenario_count: int = 0
    business_event_ids: List[str] = []
    scenario_ids: List[str] = []


class TimestampQueryResult(BaseModel):
    """Resultado de consulta por timestamp"""
    session_id: str
    query_timestamp_ms: int
    segment_found: bool
    segment: Optional[dict] = None
    audio: Optional[dict] = None
    seen_products: List[dict] = []
    heard_products: List[dict] = []
    confirmed_matches: List[dict] = []
    product_evidence: List[dict] = []
    business_events: List[dict] = []
    scenarios: List[dict] = []


class ProductMention(BaseModel):
    """Mención de producto en el grafo"""
    segment_id: str
    start_ms: int
    end_ms: int
    sku: str
    nombre: str
    interaction_type: str = "SEEN"
    audio_text: Optional[str] = None
    sources: List[str] = []


class CorrelationRecord(BaseModel):
    """Registro de correlación confirmada (MATCH_CONFIRMED)"""
    segment_id: str
    start_ms: int
    end_ms: int
    match_type: str
    confidence: str
    product_name: Optional[str] = None
    product_sku: Optional[str] = None


# ============================================================================
# NEO4J SERVICE
# ============================================================================

_neo4j_service = None


def get_neo4j_service():
    """Obtiene el servicio Neo4j (lazy loading)"""
    global _neo4j_service
    
    if not NEO4J_ENABLED:
        return None
    
    if _neo4j_service is None:
        try:
            from neo4j import GraphDatabase
            
            uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
            user = os.getenv("NEO4J_USER", "neo4j")
            password = os.getenv("NEO4J_PASSWORD", "neo4jpassword123")
            
            driver = GraphDatabase.driver(uri, auth=(user, password), encrypted=False)
            
            # Verificar conexión
            with driver.session() as session:
                session.run("RETURN 1")
            
            _neo4j_service = driver
            logger.info(f"Neo4j connected: {uri}")
            
        except ImportError:
            logger.warning("Neo4j package not installed")
            return None
        except Exception as e:
            logger.warning(f"Neo4j not available: {e}")
            return None
    
    return _neo4j_service


def run_neo4j_query(query: str, params: dict = None) -> List[dict]:
    """Ejecuta una consulta en Neo4j"""
    driver = get_neo4j_service()
    
    if not driver:
        return []
    
    try:
        with driver.session() as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]
    except Exception as e:
        logger.error(f"Neo4j query error: {e}")
        return []


# ============================================================================
# HEALTH CHECK
# ============================================================================

@router.get("/health")
async def neo4j_health():
    """
    Verifica el estado de conexión con Neo4j.
    
    Returns:
        Estado de conexión y estadísticas básicas
    """
    if not NEO4J_ENABLED:
        return {
            "enabled": False,
            "status": "disabled",
            "message": "Neo4j is disabled via NEO4J_ENABLED env var",
        }
    
    driver = get_neo4j_service()
    
    if not driver:
        return {
            "enabled": True,
            "status": "disconnected",
            "message": "Could not connect to Neo4j",
        }
    
    try:
        # Obtener estadísticas básicas
        stats_query = """
        MATCH (s:Session) 
        RETURN count(s) as sessions
        """
        result = run_neo4j_query(stats_query)
        sessions_count = result[0]["sessions"] if result else 0
        
        segments_query = """
        MATCH (seg:TimelineSegment) 
        RETURN count(seg) as segments
        """
        result = run_neo4j_query(segments_query)
        segments_count = result[0]["segments"] if result else 0
        
        return {
            "enabled": True,
            "status": "connected",
            "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            "stats": {
                "total_sessions": sessions_count,
                "total_segments": segments_count,
            }
        }
        
    except Exception as e:
        return {
            "enabled": True,
            "status": "error",
            "message": str(e),
        }


# ============================================================================
# SESSION ENDPOINTS
# ============================================================================

@router.get("/sessions/{session_id}/summary", response_model=SessionSummary)
async def get_session_summary_from_graph(session_id: str):
    """
    Obtiene el resumen de una sesión desde Neo4j.
    
    Args:
        session_id: ID de la sesión
        
    Returns:
        Resumen con estadísticas de la sesión
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    query = """
    MATCH (s:Session {session_id: $session_id})
    OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
    CALL {
        WITH s
        OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
        RETURN count(seg) as total_segments,
               sum(CASE WHEN seg.has_audio THEN 1 ELSE 0 END) as audio_segments,
               sum(CASE WHEN seg.has_video THEN 1 ELSE 0 END) as video_segments,
               sum(CASE WHEN seg.has_correlation THEN 1 ELSE 0 END) as correlation_segments
    }
    CALL {
        WITH s
        OPTIONAL MATCH (s)-[:TOTAL_PRODUCTS]->(p:Product)
        RETURN count(DISTINCT p) as unique_products
    }
    CALL {
        WITH s
        OPTIONAL MATCH (s)-[:HAS_BUSINESS_EVENT]->(e:BusinessEvent)
        RETURN count(DISTINCT e) as business_event_count,
               collect(DISTINCT e.event_type)[0..8] as business_event_ids
    }
    CALL {
        WITH s
        OPTIONAL MATCH (s)-[:HAS_SCENARIO]->(sc:Scenario)
        RETURN count(DISTINCT sc) as scenario_count,
               collect(DISTINCT sc.id)[0..8] as scenario_ids
    }
    RETURN s.session_id as session_id,
           l.id as location,
           s.session_type as session_type,
           s.started_at as started_at,
           s.completed_at as completed_at,
           total_segments,
           audio_segments,
           video_segments,
           correlation_segments,
           unique_products,
           s.cobertura_audio_video as cobertura,
           business_event_count,
           scenario_count,
           business_event_ids,
           scenario_ids
    """
    
    result = run_neo4j_query(query, {"session_id": session_id})
    
    if not result:
        raise HTTPException(status_code=404, detail="Session not found in Neo4j")
    
    data = result[0]
    
    return SessionSummary(
        session_id=data.get("session_id", session_id),
        location=data.get("location"),
        session_type=data.get("session_type"),
        started_at=str(data.get("started_at")) if data.get("started_at") else None,
        completed_at=str(data.get("completed_at")) if data.get("completed_at") else None,
        total_segments=data.get("total_segments", 0),
        audio_segments=data.get("audio_segments", 0),
        video_segments=data.get("video_segments", 0),
        correlation_segments=data.get("correlation_segments", 0),
        unique_products=data.get("unique_products", 0),
        cobertura=float(data.get("cobertura") or 0),
        business_event_count=data.get("business_event_count", 0),
        scenario_count=data.get("scenario_count", 0),
        business_event_ids=data.get("business_event_ids", []),
        scenario_ids=data.get("scenario_ids", []),
    )


@router.get("/sessions")
async def list_sessions_from_graph(
    limit: int = Query(50, description="Número máximo de sesiones"),
    offset: int = Query(0, description="Offset para paginación"),
    location_id: Optional[str] = Query(None, description="Filtrar por ubicación"),
):
    """
    Lista sesiones almacenadas en Neo4j.
    
    Args:
        limit: Máximo de sesiones a retornar
        offset: Offset para paginación
        location_id: Filtrar por ubicación
        
    Returns:
        Lista de sesiones con resumen
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    where_clause = ""
    params = {"limit": limit, "offset": offset}
    
    if location_id:
        where_clause = "WHERE l.id = $location_id"
        params["location_id"] = location_id
    
    query = f"""
    MATCH (s:Session)
    OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
    {where_clause}
    OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
    WITH s, l, count(seg) as segments
    RETURN s.session_id as session_id,
           l.id as location,
           s.session_type as session_type,
           s.created_at as created_at,
           segments
    ORDER BY s.created_at DESC
    SKIP $offset
    LIMIT $limit
    """
    
    result = run_neo4j_query(query, params)
    
    count_query = f"""
    MATCH (s:Session)
    OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
    {where_clause}
    RETURN count(s) as total
    """
    count_result = run_neo4j_query(count_query, params)
    total = count_result[0]["total"] if count_result else 0
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "sessions": [
            {
                "session_id": r.get("session_id"),
                "location": r.get("location"),
                "session_type": r.get("session_type"),
                "created_at": str(r.get("created_at")) if r.get("created_at") else None,
                "segments": r.get("segments", 0),
            }
            for r in result
        ]
    }


# ============================================================================
# TEMPORAL QUERY ENDPOINTS
# ============================================================================

@router.get("/sessions/{session_id}/at/{timestamp_ms}", response_model=TimestampQueryResult)
async def query_at_timestamp(
    session_id: str,
    timestamp_ms: int,
):
    """
    Consulta qué estaba pasando en un timestamp específico.
    
    Args:
        session_id: ID de la sesión
        timestamp_ms: Timestamp en milisegundos
        
    Returns:
        Datos del segmento que contiene ese timestamp
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    query = """
    MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)
    WHERE seg.timestamp_start_ms <= $timestamp_ms AND seg.timestamp_end_ms >= $timestamp_ms
    OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
    OPTIONAL MATCH (seg)-[:SEEN]->(seen_p:Product)
    WHERE coalesce(seen_p.sku, '') <> ''
    OPTIONAL MATCH (seg)-[:HEARD]->(heard_p:Product)
    WHERE coalesce(heard_p.sku, '') <> ''
    OPTIONAL MATCH (seg)-[mc:MATCH_CONFIRMED]->(match_p:Product)
    WHERE coalesce(match_p.sku, '') <> ''
    OPTIONAL MATCH (seg)-[pe:PRODUCT_EVIDENCE]->(evidence_p:Product)
    WHERE coalesce(evidence_p.sku, '') <> ''
    OPTIONAL MATCH (seg)-[:TRIGGERED_EVENT]->(evt:BusinessEvent)
    OPTIONAL MATCH (seg)-[sc_rel:IN_SCENARIO]->(sc:Scenario)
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
    collect(DISTINCT {sku: match_p.sku, nombre: match_p.nombre, match_type: mc.match_type, confidence: mc.confidence}) as confirmed_matches,
    collect(DISTINCT {
        sku: evidence_p.sku,
        nombre: evidence_p.nombre,
        sources: pe.sources,
        mentioned_audio: pe.mentioned_audio,
        seen_video: pe.seen_video,
        matched_correlation: pe.matched_correlation
    }) as product_evidence,
    collect(DISTINCT {
        id: evt.id,
        event_type: evt.event_type,
        title: evt.title,
        confidence: evt.confidence
    }) as business_events,
    collect(DISTINCT {
        id: sc.id,
        title: sc.title,
        note: sc_rel.note
    }) as scenarios
    LIMIT 1
    """
    
    result = run_neo4j_query(query, {
        "session_id": session_id,
        "timestamp_ms": timestamp_ms
    })
    
    if not result:
        return TimestampQueryResult(
            session_id=session_id,
            query_timestamp_ms=timestamp_ms,
            segment_found=False,
        )
    
    data = result[0]
    
    return TimestampQueryResult(
        session_id=session_id,
        query_timestamp_ms=timestamp_ms,
        segment_found=True,
        segment=data.get("segment"),
        audio=data.get("audio"),
        seen_products=data.get("seen_products", []),
        heard_products=data.get("heard_products", []),
        confirmed_matches=data.get("confirmed_matches", []),
        product_evidence=data.get("product_evidence", []),
        business_events=data.get("business_events", []),
        scenarios=data.get("scenarios", []),
    )


@router.get("/sessions/{session_id}/products")
async def get_products_from_graph(
    session_id: str,
    sku: Optional[str] = Query(None, description="Filtrar por SKU"),
    nombre: Optional[str] = Query(None, description="Buscar por nombre"),
):
    """
    Obtiene productos detectados en una sesión desde Neo4j.
    
    Args:
        session_id: ID de la sesión
        sku: SKU específico a buscar
        nombre: Nombre del producto (búsqueda parcial)
        
    Returns:
        Lista de productos con sus apariciones en el timeline
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    where_clauses = ["s.session_id = $session_id"]
    params = {"session_id": session_id}
    
    if sku:
        where_clauses.append("p.sku = $sku")
        params["sku"] = sku
    
    if nombre:
        where_clauses.append("toLower(p.nombre) CONTAINS toLower($nombre)")
        params["nombre"] = nombre
    
    where_clause = " AND ".join(where_clauses)
    
    query = f"""
    MATCH (s:Session)-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
    WHERE {where_clause} AND coalesce(p.sku, '') <> ''
    OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
    OPTIONAL MATCH (seg)-[pe:PRODUCT_EVIDENCE]->(p)
    RETURN seg.segment_id as segment_id,
           seg.timestamp_start_ms as start_ms,
           seg.timestamp_end_ms as end_ms,
           type(r) as interaction_type,
           p.sku as sku,
           p.nombre as nombre,
           audio.text as audio_text,
           coalesce(pe.sources, []) as sources
    ORDER BY seg.timestamp_start_ms
    """
    
    result = run_neo4j_query(query, params)
    
    return {
        "session_id": session_id,
        "total_mentions": len(result),
        "mentions": [
            ProductMention(
                segment_id=r.get("segment_id", ""),
                start_ms=r.get("start_ms", 0),
                end_ms=r.get("end_ms", 0),
                sku=r.get("sku", ""),
                nombre=r.get("nombre", ""),
                interaction_type=r.get("interaction_type", "SEEN"),
                audio_text=r.get("audio_text"),
                sources=r.get("sources", []),
            ).dict()
            for r in result
        ]
    }


@router.get("/sessions/{session_id}/correlations")
async def get_correlations_from_graph(session_id: str):
    """
    Obtiene todas las correlaciones de una sesión desde Neo4j.
    
    Args:
        session_id: ID de la sesión
        
    Returns:
        Lista de correlaciones audio-video
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    query = """
    MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:MATCH_CONFIRMED]->(p:Product)
    RETURN seg.segment_id as segment_id,
           seg.timestamp_start_ms as start_ms,
           seg.timestamp_end_ms as end_ms,
           r.match_type as match_type,
           r.confidence as confidence,
           p.nombre as product_name,
           p.sku as product_sku
    ORDER BY seg.timestamp_start_ms
    """
    
    result = run_neo4j_query(query, {"session_id": session_id})
    
    return {
        "session_id": session_id,
        "total_correlations": len(result),
        "correlations": [
            CorrelationRecord(
                segment_id=r.get("segment_id", ""),
                start_ms=r.get("start_ms", 0),
                end_ms=r.get("end_ms", 0),
                match_type=r.get("match_type", "unknown"),
                confidence=r.get("confidence", "low"),
                product_name=r.get("product_name"),
                product_sku=r.get("product_sku"),
            ).dict()
            for r in result
        ]
    }


@router.get("/sessions/{session_id}/events")
async def get_events_from_graph(session_id: str):
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")

    query = """
    MATCH (s:Session {session_id: $session_id})-[:HAS_BUSINESS_EVENT]->(evt:BusinessEvent)
    OPTIONAL MATCH (seg:TimelineSegment)-[:TRIGGERED_EVENT]->(evt)
    RETURN evt.id as id,
           evt.event_type as event_type,
           evt.title as title,
           evt.description as description,
           evt.confidence as confidence,
           evt.related_products as related_products,
           collect(DISTINCT seg.segment_id) as segments
    ORDER BY evt.title ASC
    """

    result = run_neo4j_query(query, {"session_id": session_id})
    return {
        "session_id": session_id,
        "total_events": len(result),
        "events": result,
    }


@router.get("/sessions/{session_id}/scenarios")
async def get_scenarios_from_graph(session_id: str):
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")

    query = """
    MATCH (s:Session {session_id: $session_id})-[:HAS_SCENARIO]->(sc:Scenario)
    OPTIONAL MATCH (seg:TimelineSegment)-[rel:IN_SCENARIO]->(sc)
    RETURN sc.id as id,
           sc.title as title,
           sc.description as description,
           collect(DISTINCT seg.segment_id) as segments,
           collect(DISTINCT rel.note) as notes
    ORDER BY sc.title ASC
    """

    result = run_neo4j_query(query, {"session_id": session_id})
    return {
        "session_id": session_id,
        "total_scenarios": len(result),
        "scenarios": result,
    }


# ============================================================================
# ANALYTICS ENDPOINTS
# ============================================================================

@router.get("/analytics/products/top")
async def get_top_products_global(
    limit: int = Query(10, description="Número de productos"),
    days: int = Query(30, description="Últimos N días"),
):
    """
    Obtiene los productos más detectados globalmente.
    
    Args:
        limit: Número de productos a retornar
        days: Período en días a analizar
        
    Returns:
        Top productos con frecuencia de aparición
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    query = """
    MATCH (s:Session)-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
    WHERE s.created_at >= datetime() - duration({days: $days})
    OPTIONAL MATCH (p)-[:BELONGS_TO]->(c:Category)
    RETURN p.sku as sku,
           p.nombre as nombre,
           c.name as categoria,
           count(r) as detections,
           count(DISTINCT s) as sessions
    ORDER BY detections DESC
    LIMIT $limit
    """
    
    result = run_neo4j_query(query, {"limit": limit, "days": days})
    
    return {
        "period_days": days,
        "top_products": [
            {
                "sku": r.get("sku"),
                "nombre": r.get("nombre"),
                "categoria": r.get("categoria"),
                "detections": r.get("detections", 0),
                "sessions": r.get("sessions", 0),
            }
            for r in result
        ]
    }


@router.get("/analytics/correlations/summary")
async def get_correlations_summary_global(
    days: int = Query(30, description="Últimos N días"),
):
    """
    Obtiene un resumen global de correlaciones.
    
    Args:
        days: Período en días a analizar
        
    Returns:
        Estadísticas agregadas de correlaciones
    """
    if not NEO4J_ENABLED:
        raise HTTPException(status_code=503, detail="Neo4j is disabled")
    
    query = """
    MATCH (s:Session)-[:HAS_SEGMENT]->(seg:TimelineSegment)-[r:MATCH_CONFIRMED]->(p:Product)
    WHERE s.created_at >= datetime() - duration({days: $days})
    RETURN r.match_type as match_type,
           r.confidence as confidence,
           count(*) as count
    """
    
    result = run_neo4j_query(query, {"days": days})
    
    by_type = {}
    by_confidence = {}
    total = 0
    
    for r in result:
        match_type = r.get("match_type", "unknown")
        conf = r.get("confidence", "low")
        count = r.get("count", 0)
        
        by_type[match_type] = by_type.get(match_type, 0) + count
        by_confidence[conf] = by_confidence.get(conf, 0) + count
        total += count
    
    return {
        "period_days": days,
        "total_correlations": total,
        "by_type": by_type,
        "by_confidence": by_confidence,
    }
