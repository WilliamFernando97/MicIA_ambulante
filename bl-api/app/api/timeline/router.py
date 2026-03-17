"""
Timeline Router - FASE 5: Dashboard y Gráficos

Endpoints para acceder al timeline unificado de audio y video.

Proporciona:
- Timeline completo de una sesión
- Segmentos específicos por timestamp
- Correlaciones audio-video
- Búsqueda de productos en timeline
- Métricas de timestamping
"""

import os
import logging
from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, Query, HTTPException, Depends
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


# ============================================================================
# MODELS
# ============================================================================

class AudioSegment(BaseModel):
    """Segmento de audio en el timeline"""
    text: str
    speaker: str
    word_count: int = 0


class VideoProduct(BaseModel):
    """Producto detectado en video"""
    sku: Optional[str] = None
    nombre: str
    categoria: Optional[str] = None
    confidence: float = 0.0
    timestamp: int = 0


class Correlation(BaseModel):
    """Correlación audio-video (MATCH_CONFIRMED relationship data)"""
    tipo: str
    producto_audio: Optional[str] = None
    producto_video: Optional[str] = None
    producto_sku: Optional[str] = None
    score: float = 0.0
    confianza: str = "low"
    match_details: List[str] = []


class TimelineSegment(BaseModel):
    """Segmento del timeline unificado"""
    segment_idx: int
    timestamp_start_ms: int
    timestamp_end_ms: int
    duration_ms: int
    audio: Optional[AudioSegment] = None
    video: dict = Field(default_factory=dict)
    gemini_context: Optional[dict] = None
    correlacion: Optional[Correlation] = None
    product_evidence: List[dict] = Field(default_factory=list)
    source_breakdown: dict = Field(default_factory=dict)
    business_events: List[dict] = Field(default_factory=list)
    scenario_ids: List[str] = Field(default_factory=list)
    scenario_note: Optional[str] = None


class TimelineResponse(BaseModel):
    """Respuesta completa del timeline"""
    session_id: str
    status: str
    total_segments: int
    total_duration_ms: int
    timeline: List[TimelineSegment]
    correlation_metrics: Optional[dict] = None
    timestamping_stats: Optional[dict] = None
    business_events: List[dict] = Field(default_factory=list)
    scenarios: List[dict] = Field(default_factory=list)


class CorrelationSummary(BaseModel):
    """Resumen de correlaciones"""
    session_id: str
    total_correlations: int
    correlations_by_type: dict
    confidence_distribution: dict
    average_score: float
    correlations: List[dict]


class ProductMentionsResponse(BaseModel):
    """Respuesta de menciones de producto"""
    session_id: str
    product_query: str
    total_mentions: int
    mentions: List[dict]


# ============================================================================
# DEPENDENCIES
# ============================================================================

async def get_mongo_db():
    """Obtiene conexión a MongoDB"""
    from app.shared.db.nosql.mongo.mongo_client import get_database
    return get_database()


# ============================================================================
# TIMELINE ENDPOINTS
# ============================================================================

@router.get("/{session_id}", response_model=TimelineResponse)
async def get_session_timeline(
    session_id: str,
    include_gemini_context: bool = Query(False, description="Incluir contexto de Gemini"),
    include_raw_products: bool = Query(False, description="Incluir productos raw"),
):
    """
    Obtiene el timeline unificado completo de una sesión.
    
    Args:
        session_id: ID de la sesión
        include_gemini_context: Si incluir el análisis de Gemini
        include_raw_products: Si incluir los productos detectados sin procesar
        
    Returns:
        Timeline completo con segmentos de audio y video
    """
    try:
        db = await get_mongo_db()
        
        # Buscar análisis
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            # Buscar en sesiones por si aún está procesando
            sessions_collection = db["sessions"]
            session = sessions_collection.find_one({"_id": session_id})
            
            if not session:
                raise HTTPException(status_code=404, detail="Session not found")
            
            status = session.get("status", "unknown")
            if status != "completed":
                return TimelineResponse(
                    session_id=session_id,
                    status=status,
                    total_segments=0,
                    total_duration_ms=0,
                    timeline=[],
                    correlation_metrics=None,
                )
        
        # Obtener timeline unificado
        unified_timeline = analysis.get("unified_timeline", [])
        correlation_metrics = analysis.get("correlation_metrics", {})
        timestamping_stats = analysis.get("timestamping_stats", {})
        business_events = analysis.get("business_events", []) or []
        scenarios = analysis.get("scenarios", []) or []
        
        # Procesar segmentos
        segments = []
        total_duration = 0
        
        for seg in unified_timeline:
            # Filtrar campos según parámetros
            segment_data = {
                "segment_idx": seg.get("segment_idx", 0),
                "timestamp_start_ms": seg.get("timestamp_start_ms", 0),
                "timestamp_end_ms": seg.get("timestamp_end_ms", 0),
                "duration_ms": seg.get("duration_ms", 0),
            }
            
            # Audio
            if seg.get("audio"):
                segment_data["audio"] = seg["audio"]
            
            # Video (simplificar si no se quieren productos raw)
            video = seg.get("video", {})
            if include_raw_products:
                segment_data["video"] = video
            else:
                segment_data["video"] = {
                    "productos_count": video.get("productos_count", 0),
                    "productos_unicos": video.get("productos_unicos", 0),
                }
            
            # Gemini context
            if include_gemini_context and seg.get("gemini_context"):
                segment_data["gemini_context"] = seg["gemini_context"]
            
            # Correlación
            if seg.get("correlacion"):
                segment_data["correlacion"] = seg["correlacion"]
            if seg.get("product_evidence"):
                segment_data["product_evidence"] = seg.get("product_evidence", [])
            if seg.get("source_breakdown"):
                segment_data["source_breakdown"] = seg.get("source_breakdown", {})
            if seg.get("business_events"):
                segment_data["business_events"] = seg.get("business_events", [])
            if seg.get("scenario_ids"):
                segment_data["scenario_ids"] = seg.get("scenario_ids", [])
            if seg.get("scenario_note"):
                segment_data["scenario_note"] = seg.get("scenario_note")
            
            segments.append(segment_data)
            total_duration += seg.get("duration_ms", 0)
        
        return TimelineResponse(
            session_id=session_id,
            status="completed",
            total_segments=len(segments),
            total_duration_ms=total_duration,
            timeline=segments,
            correlation_metrics=correlation_metrics,
            timestamping_stats=timestamping_stats,
            business_events=business_events,
            scenarios=scenarios,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting timeline: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/{session_id}/segment/{segment_idx}")
async def get_timeline_segment(
    session_id: str,
    segment_idx: int,
):
    """
    Obtiene un segmento específico del timeline.
    
    Args:
        session_id: ID de la sesión
        segment_idx: Índice del segmento
        
    Returns:
        Segmento con todos los detalles
    """
    try:
        db = await get_mongo_db()
        
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        unified_timeline = analysis.get("unified_timeline", [])
        
        if segment_idx < 0 or segment_idx >= len(unified_timeline):
            raise HTTPException(
                status_code=404,
                detail=f"Segment {segment_idx} not found. Total segments: {len(unified_timeline)}"
            )
        
        segment = unified_timeline[segment_idx]
        
        return {
            "session_id": session_id,
            "segment": segment,
            "next_segment": segment_idx + 1 if segment_idx + 1 < len(unified_timeline) else None,
            "prev_segment": segment_idx - 1 if segment_idx > 0 else None,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting segment: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/{session_id}/at/{timestamp_ms}")
async def get_timeline_at_timestamp(
    session_id: str,
    timestamp_ms: int,
):
    """
    Obtiene qué estaba pasando en un timestamp específico.
    
    Args:
        session_id: ID de la sesión
        timestamp_ms: Timestamp en milisegundos
        
    Returns:
        Segmento que contiene ese timestamp
    """
    try:
        db = await get_mongo_db()
        
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        unified_timeline = analysis.get("unified_timeline", [])
        
        # Buscar segmento que contenga este timestamp
        for i, segment in enumerate(unified_timeline):
            start = segment.get("timestamp_start_ms", 0)
            end = segment.get("timestamp_end_ms", 0)
            
            if start <= timestamp_ms <= end:
                return {
                    "session_id": session_id,
                    "query_timestamp_ms": timestamp_ms,
                    "found": True,
                    "segment_idx": i,
                    "segment": segment,
                }
        
        # No encontrado - buscar el más cercano
        closest_idx = 0
        min_distance = float('inf')
        
        for i, segment in enumerate(unified_timeline):
            start = segment.get("timestamp_start_ms", 0)
            end = segment.get("timestamp_end_ms", 0)
            mid = (start + end) // 2
            distance = abs(timestamp_ms - mid)
            
            if distance < min_distance:
                min_distance = distance
                closest_idx = i
        
        return {
            "session_id": session_id,
            "query_timestamp_ms": timestamp_ms,
            "found": False,
            "closest_segment_idx": closest_idx,
            "closest_segment": unified_timeline[closest_idx] if unified_timeline else None,
            "distance_ms": min_distance,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error querying timestamp: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# CORRELATION ENDPOINTS
# ============================================================================

@router.get("/{session_id}/correlations", response_model=CorrelationSummary)
async def get_session_correlations(
    session_id: str,
    min_score: float = Query(0.0, description="Score mínimo de correlación"),
    confianza: Optional[str] = Query(None, description="Filtrar por nivel de confianza"),
):
    """
    Obtiene todas las correlaciones audio-video de una sesión.
    
    Args:
        session_id: ID de la sesión
        min_score: Score mínimo para filtrar
        confianza: Nivel de confianza (alta, media, baja)
        
    Returns:
        Resumen de correlaciones con estadísticas
    """
    try:
        db = await get_mongo_db()
        
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        unified_timeline = analysis.get("unified_timeline", [])
        correlation_metrics = analysis.get("correlation_metrics", {})
        
        # Extraer correlaciones
        correlations = []
        correlations_by_type = {}
        confidence_dist = {"alta": 0, "media": 0, "baja": 0, "muy_baja": 0}
        total_score = 0.0
        
        for segment in unified_timeline:
            corr = segment.get("correlacion")
            if not corr:
                continue
            
            score = corr.get("score", 0)
            conf = corr.get("confianza", "baja")
            
            # Aplicar filtros
            if score < min_score:
                continue
            if confianza and conf != confianza:
                continue
            
            correlations.append({
                "segment_idx": segment.get("segment_idx", 0),
                "timestamp_start_ms": segment.get("timestamp_start_ms", 0),
                "timestamp_end_ms": segment.get("timestamp_end_ms", 0),
                "audio_text": segment.get("audio", {}).get("text", "")[:100] if segment.get("audio") else "",
                **corr,
            })
            
            # Estadísticas
            tipo = corr.get("tipo", "unknown")
            correlations_by_type[tipo] = correlations_by_type.get(tipo, 0) + 1
            confidence_dist[conf] = confidence_dist.get(conf, 0) + 1
            total_score += score
        
        avg_score = total_score / len(correlations) if correlations else 0.0
        
        return CorrelationSummary(
            session_id=session_id,
            total_correlations=len(correlations),
            correlations_by_type=correlations_by_type,
            confidence_distribution=confidence_dist,
            average_score=round(avg_score, 3),
            correlations=correlations,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting correlations: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# PRODUCT SEARCH ENDPOINTS
# ============================================================================

@router.get("/{session_id}/products/search")
async def search_products_in_timeline(
    session_id: str,
    product_name: Optional[str] = Query(None, description="Buscar por nombre de producto"),
    product_sku: Optional[str] = Query(None, description="Buscar por SKU"),
    categoria: Optional[str] = Query(None, description="Filtrar por categoría"),
):
    """
    Busca productos en el timeline de una sesión.
    
    Args:
        session_id: ID de la sesión
        product_name: Nombre del producto (búsqueda parcial)
        product_sku: SKU exacto del producto
        categoria: Categoría del producto
        
    Returns:
        Lista de menciones/detecciones del producto
    """
    try:
        if not product_name and not product_sku and not categoria:
            raise HTTPException(
                status_code=400,
                detail="Debe especificar al menos un criterio de búsqueda"
            )
        
        db = await get_mongo_db()
        
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        unified_timeline = analysis.get("unified_timeline", [])
        
        mentions = []
        search_query = product_name or product_sku or categoria
        
        for segment in unified_timeline:
            video = segment.get("video", {})
            productos = video.get("productos_vistos", [])
            
            for producto in productos:
                match = False
                
                # Buscar por nombre
                if product_name:
                    nombre = producto.get("nombre", producto.get("name", "")).lower()
                    if product_name.lower() in nombre:
                        match = True
                
                # Buscar por SKU
                if product_sku:
                    sku = producto.get("sku", "")
                    if sku == product_sku:
                        match = True
                
                # Buscar por categoría
                if categoria:
                    cat = producto.get("categoria", "").lower()
                    if categoria.lower() in cat:
                        match = True
                
                if match:
                    mentions.append({
                        "segment_idx": segment.get("segment_idx", 0),
                        "timestamp_start_ms": segment.get("timestamp_start_ms", 0),
                        "timestamp_end_ms": segment.get("timestamp_end_ms", 0),
                        "product": producto,
                        "audio_text": segment.get("audio", {}).get("text", "") if segment.get("audio") else None,
                        "has_correlation": segment.get("correlacion") is not None,
                    })
        
        return ProductMentionsResponse(
            session_id=session_id,
            product_query=search_query,
            total_mentions=len(mentions),
            mentions=mentions,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error searching products: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/{session_id}/products/summary")
async def get_products_summary(
    session_id: str,
):
    """
    Obtiene un resumen de todos los productos detectados en la sesión.
    
    Args:
        session_id: ID de la sesión
        
    Returns:
        Resumen con productos únicos, más frecuentes, etc.
    """
    try:
        db = await get_mongo_db()
        
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        unified_timeline = analysis.get("unified_timeline", [])
        detected_products = analysis.get("detected_products", [])
        
        # Contar productos
        product_counts = {}
        category_counts = {}
        total_detections = 0
        
        for segment in unified_timeline:
            video = segment.get("video", {})
            productos = video.get("productos_vistos", [])
            
            for producto in productos:
                total_detections += 1
                
                # Por producto
                nombre = producto.get("nombre", producto.get("name", "unknown"))
                sku = producto.get("sku", "")
                key = sku or nombre
                
                if key not in product_counts:
                    product_counts[key] = {
                        "sku": sku,
                        "nombre": nombre,
                        "count": 0,
                        "first_seen_ms": segment.get("timestamp_start_ms", 0),
                        "last_seen_ms": segment.get("timestamp_end_ms", 0),
                    }
                
                product_counts[key]["count"] += 1
                product_counts[key]["last_seen_ms"] = max(
                    product_counts[key]["last_seen_ms"],
                    segment.get("timestamp_end_ms", 0)
                )
                
                # Por categoría
                categoria = producto.get("categoria", "Sin categoría")
                category_counts[categoria] = category_counts.get(categoria, 0) + 1
        
        # Ordenar por frecuencia
        sorted_products = sorted(
            product_counts.values(),
            key=lambda x: x["count"],
            reverse=True
        )
        
        return {
            "session_id": session_id,
            "total_detections": total_detections,
            "unique_products": len(product_counts),
            "top_products": sorted_products[:10],
            "by_category": category_counts,
            "products": sorted_products,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting products summary: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# METRICS ENDPOINTS
# ============================================================================

@router.get("/{session_id}/metrics")
async def get_timestamping_metrics(
    session_id: str,
):
    """
    Obtiene métricas detalladas del timestamping de una sesión.
    
    Args:
        session_id: ID de la sesión
        
    Returns:
        Métricas completas de correlación y cobertura
    """
    try:
        db = await get_mongo_db()
        
        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        return {
            "session_id": session_id,
            "correlation_metrics": analysis.get("correlation_metrics", {}),
            "timestamping_stats": analysis.get("timestamping_stats", {}),
            "video_pipeline_metrics": analysis.get("video_pipeline_metrics", {}),
            "neo4j_persist_stats": analysis.get("neo4j_persist_stats", {}),
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
