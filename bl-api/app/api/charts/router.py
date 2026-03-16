"""
Charts API Router (ACTUALIZADO FASE 5)

Endpoints para obtener datos de gráficos del dashboard de fusión.

FASE 5: Agregados endpoints para:
- Correlación audio-video
- Timeline metrics
- Product detections por video
"""

from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional, List
from datetime import datetime, timedelta
import logging

from app.services.client_service.chart_service import ChartService, get_chart_service
from app.shared.db.nosql.mongo.mongo_client import get_mongo_client

router = APIRouter(prefix="/api/charts", tags=["charts"])
logger = logging.getLogger(__name__)


def get_chart_service_dependency():
    """Dependency para obtener ChartService con DB"""
    db_client = get_mongo_client()
    db = db_client.get_database()
    return get_chart_service(db)


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.get("/")
async def list_available_charts(
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Lista todos los gráficos disponibles.
    
    Returns:
        Lista de definiciones de gráficos con id, nombre, tipo y descripción.
    """
    return {
        "charts": chart_service.get_available_charts(),
        "count": len(chart_service.get_available_charts()),
    }


@router.get("/data/{chart_id}")
async def get_chart_data(
    chart_id: str,
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    start_date: Optional[str] = Query(None, description="Fecha inicio (ISO format)"),
    end_date: Optional[str] = Query(None, description="Fecha fin (ISO format)"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene datos para un gráfico específico.
    
    Args:
        chart_id: ID del gráfico (ej: purchase_type_distribution)
        location_id: Filtrar por ubicación
        start_date: Fecha inicio en formato ISO
        end_date: Fecha fin en formato ISO
        
    Returns:
        Datos del gráfico transformados para visualización.
    """
    try:
        # Parsear fechas
        parsed_start = datetime.fromisoformat(start_date) if start_date else None
        parsed_end = datetime.fromisoformat(end_date) if end_date else None
        
        return chart_service.get_chart_data(
            chart_id=chart_id,
            location_id=location_id,
            start_date=parsed_start,
            end_date=parsed_end,
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting chart data: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating chart: {str(e)}")


@router.get("/dashboard")
async def get_dashboard_data(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    start_date: Optional[str] = Query(None, description="Fecha inicio (ISO format)"),
    end_date: Optional[str] = Query(None, description="Fecha fin (ISO format)"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene todos los datos del dashboard de fusión.
    
    Args:
        location_id: Filtrar por ubicación
        start_date: Fecha inicio en formato ISO
        end_date: Fecha fin en formato ISO
        
    Returns:
        Diccionario con todos los gráficos del dashboard.
    """
    try:
        parsed_start = datetime.fromisoformat(start_date) if start_date else None
        parsed_end = datetime.fromisoformat(end_date) if end_date else None
        
        return chart_service.get_dashboard_data(
            location_id=location_id,
            start_date=parsed_start,
            end_date=parsed_end,
        )
        
    except Exception as e:
        logger.error(f"Error getting dashboard data: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating dashboard: {str(e)}")


@router.get("/summary")
async def get_fusion_summary(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días para análisis"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene resumen ejecutivo de métricas de fusión.
    
    Incluye KPIs actuales y comparación con período anterior.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Resumen con KPIs y comparaciones.
    """
    try:
        return chart_service.get_fusion_summary(
            location_id=location_id,
            period_days=period_days,
        )
        
    except Exception as e:
        logger.error(f"Error getting fusion summary: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating summary: {str(e)}")


@router.get("/kpis")
async def get_fusion_kpis(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene solo los KPIs de fusión (tarjetas).
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Lista de KPIs formateados para tarjetas.
    """
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        result = chart_service.get_chart_data(
            chart_id="fusion_kpis",
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
        )
        
        return {
            "kpis": result.get("data", []),
            "period": result.get("period"),
            "generated_at": result.get("generated_at"),
        }
        
    except Exception as e:
        logger.error(f"Error getting KPIs: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating KPIs: {str(e)}")


@router.get("/opportunities")
async def get_opportunities_chart(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene datos específicos del gráfico de oportunidades.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Datos del gráfico de oportunidades perdidas.
    """
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        return chart_service.get_chart_data(
            chart_id="opportunities_by_type",
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
        )
        
    except Exception as e:
        logger.error(f"Error getting opportunities chart: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating chart: {str(e)}")


@router.get("/impulse-products")
async def get_impulse_products_chart(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
    limit: int = Query(10, description="Número de productos a mostrar"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene top productos de compra impulsiva.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        limit: Número de productos en el ranking
        
    Returns:
        Datos del gráfico de productos impulso.
    """
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        return chart_service.get_chart_data(
            chart_id="top_impulse_products",
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
        )
        
    except Exception as e:
        logger.error(f"Error getting impulse products chart: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating chart: {str(e)}")


@router.get("/trend/lost-value")
async def get_lost_value_trend(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(90, description="Período en días"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene tendencia de valor perdido en el tiempo.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar (default 90)
        
    Returns:
        Datos del gráfico de línea de tendencia.
    """
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        return chart_service.get_chart_data(
            chart_id="lost_value_trend",
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
        )
        
    except Exception as e:
        logger.error(f"Error getting lost value trend: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating chart: {str(e)}")


@router.get("/comparison/audio-video")
async def get_audio_video_comparison(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
    chart_service: ChartService = Depends(get_chart_service_dependency),
):
    """
    Obtiene comparación entre detección de audio vs video.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Datos del gráfico embudo audio vs video.
    """
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        return chart_service.get_chart_data(
            chart_id="audio_video_gap",
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
        )
        
    except Exception as e:
        logger.error(f"Error getting audio/video comparison: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating chart: {str(e)}")


# ============================================================================
# FASE 5: NUEVOS ENDPOINTS DE CORRELACIÓN Y TIMESTAMPING
# ============================================================================

async def get_mongo_db_for_charts():
    """Obtiene conexión a MongoDB para gráficos de FASE 5"""
    from app.shared.db.nosql.mongo.mongo_client import get_database
    return get_database()


@router.get("/correlation/distribution")
async def get_correlation_distribution(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
):
    """
    FASE 5: Obtiene la distribución de correlaciones por tipo.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Distribución de correlaciones para gráfico de pastel/barras
    """
    try:
        db = await get_mongo_db_for_charts()
        
        # Calcular rango de fechas
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        # Query para obtener correlation_metrics de analyses
        match_filter = {
            "created_at": {"$gte": start_date, "$lte": end_date}
        }
        
        if location_id:
            match_filter["location_id"] = location_id
        
        analyses_collection = db["analyses"]
        
        pipeline = [
            {"$match": match_filter},
            {"$project": {
                "correlation_types": "$correlation_metrics.correlation_types",
                "confidence_dist": "$correlation_metrics.confidence_distribution"
            }},
        ]
        
        analyses = list(analyses_collection.aggregate(pipeline))
        
        # Agregar tipos de correlación
        types_total = {}
        confidence_total = {"alta": 0, "media": 0, "baja": 0, "muy_baja": 0}
        
        for analysis in analyses:
            types = analysis.get("correlation_types", {})
            for t, count in types.items():
                types_total[t] = types_total.get(t, 0) + count
            
            conf = analysis.get("confidence_dist", {})
            for c, count in conf.items():
                if c in confidence_total:
                    confidence_total[c] += count
        
        return {
            "chart_id": "correlation_distribution",
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "generated_at": datetime.utcnow().isoformat(),
            "data": {
                "by_type": [
                    {"name": k, "value": v}
                    for k, v in sorted(types_total.items(), key=lambda x: x[1], reverse=True)
                ],
                "by_confidence": [
                    {"name": k, "value": v}
                    for k, v in confidence_total.items()
                ],
                "total_correlations": sum(types_total.values()),
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting correlation distribution: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/correlation/scores")
async def get_correlation_scores(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
):
    """
    FASE 5: Obtiene estadísticas de scores de correlación.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Estadísticas de scores para gráficos
    """
    try:
        db = await get_mongo_db_for_charts()
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        match_filter = {
            "created_at": {"$gte": start_date, "$lte": end_date}
        }
        
        if location_id:
            match_filter["location_id"] = location_id
        
        analyses_collection = db["analyses"]
        
        pipeline = [
            {"$match": match_filter},
            {"$project": {
                "session_id": 1,
                "score_avg": "$correlation_metrics.correlation_score_avg",
                "score_max": "$correlation_metrics.correlation_score_max",
                "cobertura": "$correlation_metrics.cobertura_audio_video",
                "total_segmentos": "$correlation_metrics.total_segmentos",
                "created_at": 1
            }},
            {"$sort": {"created_at": -1}},
            {"$limit": 100}
        ]
        
        analyses = list(analyses_collection.aggregate(pipeline))
        
        # Calcular promedios generales
        scores = [a.get("score_avg", 0) for a in analyses if a.get("score_avg")]
        coberturas = [a.get("cobertura", 0) for a in analyses if a.get("cobertura")]
        
        avg_score = sum(scores) / len(scores) if scores else 0
        avg_cobertura = sum(coberturas) / len(coberturas) if coberturas else 0
        
        return {
            "chart_id": "correlation_scores",
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "generated_at": datetime.utcnow().isoformat(),
            "summary": {
                "avg_score": round(avg_score, 3),
                "avg_cobertura": round(avg_cobertura, 2),
                "total_sessions": len(analyses),
            },
            "data": [
                {
                    "session_id": a.get("session_id"),
                    "score_avg": round(a.get("score_avg", 0), 3),
                    "score_max": round(a.get("score_max", 0), 3),
                    "cobertura": round(a.get("cobertura", 0), 2),
                    "segments": a.get("total_segmentos", 0),
                    "date": a.get("created_at").isoformat() if a.get("created_at") else None,
                }
                for a in analyses
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting correlation scores: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/products/video-detected")
async def get_video_detected_products(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
    limit: int = Query(20, description="Número de productos a mostrar"),
):
    """
    FASE 5: Obtiene los productos más detectados por video/YOLO.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        limit: Número de productos top
        
    Returns:
        Top productos detectados visualmente
    """
    try:
        db = await get_mongo_db_for_charts()
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        match_filter = {
            "created_at": {"$gte": start_date, "$lte": end_date}
        }
        
        if location_id:
            match_filter["location_id"] = location_id
        
        analyses_collection = db["analyses"]
        
        # Obtener detected_products de cada análisis
        pipeline = [
            {"$match": match_filter},
            {"$unwind": "$detected_products"},
            {"$group": {
                "_id": {
                    "sku": "$detected_products.sku",
                    "nombre": "$detected_products.nombre"
                },
                "count": {"$sum": 1},
                "avg_confidence": {"$avg": "$detected_products.confidence"},
                "sessions": {"$addToSet": "$session_id"}
            }},
            {"$sort": {"count": -1}},
            {"$limit": limit}
        ]
        
        results = list(analyses_collection.aggregate(pipeline))
        
        return {
            "chart_id": "video_detected_products",
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "generated_at": datetime.utcnow().isoformat(),
            "data": [
                {
                    "sku": r["_id"].get("sku", ""),
                    "nombre": r["_id"].get("nombre", "Unknown"),
                    "detections": r.get("count", 0),
                    "avg_confidence": round(r.get("avg_confidence", 0), 3),
                    "unique_sessions": len(r.get("sessions", [])),
                }
                for r in results
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting video detected products: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/timeline/coverage")
async def get_timeline_coverage(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
):
    """
    FASE 5: Obtiene métricas de cobertura del timeline.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Métricas de cobertura audio/video/correlación
    """
    try:
        db = await get_mongo_db_for_charts()
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        match_filter = {
            "created_at": {"$gte": start_date, "$lte": end_date}
        }
        
        if location_id:
            match_filter["location_id"] = location_id
        
        analyses_collection = db["analyses"]
        
        pipeline = [
            {"$match": match_filter},
            {"$group": {
                "_id": None,
                "total_sessions": {"$sum": 1},
                "avg_segments": {"$avg": "$correlation_metrics.total_segmentos"},
                "avg_audio_segments": {"$avg": "$correlation_metrics.segmentos_con_audio"},
                "avg_video_segments": {"$avg": "$correlation_metrics.segmentos_con_video"},
                "avg_correlation_segments": {"$avg": "$correlation_metrics.segmentos_con_correlacion"},
                "avg_cobertura": {"$avg": "$correlation_metrics.cobertura_audio_video"},
                "total_products": {"$sum": "$correlation_metrics.productos_totales_video"},
                "total_unique_products": {"$sum": "$correlation_metrics.productos_unicos"},
            }}
        ]
        
        results = list(analyses_collection.aggregate(pipeline))
        
        if not results:
            return {
                "chart_id": "timeline_coverage",
                "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
                "generated_at": datetime.utcnow().isoformat(),
                "message": "No data found for the specified period",
                "data": {}
            }
        
        r = results[0]
        
        return {
            "chart_id": "timeline_coverage",
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "generated_at": datetime.utcnow().isoformat(),
            "data": {
                "total_sessions": r.get("total_sessions", 0),
                "avg_segments_per_session": round(r.get("avg_segments", 0), 1),
                "coverage": {
                    "audio": round(r.get("avg_audio_segments", 0), 1),
                    "video": round(r.get("avg_video_segments", 0), 1),
                    "correlation": round(r.get("avg_correlation_segments", 0), 1),
                },
                "avg_cobertura_percent": round(r.get("avg_cobertura", 0), 2),
                "products": {
                    "total_detected": r.get("total_products", 0),
                    "unique_detected": r.get("total_unique_products", 0),
                }
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting timeline coverage: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/multimodal/summary")
async def get_multimodal_summary(
    location_id: Optional[str] = Query(None, description="ID de ubicación para filtrar"),
    period_days: int = Query(30, description="Período en días"),
):
    """
    FASE 5: Obtiene resumen multimodal completo para el dashboard.
    
    Combina métricas de audio, video y correlación en un solo endpoint.
    
    Args:
        location_id: Filtrar por ubicación
        period_days: Número de días a analizar
        
    Returns:
        Resumen completo para KPIs del dashboard
    """
    try:
        db = await get_mongo_db_for_charts()
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        match_filter = {
            "created_at": {"$gte": start_date, "$lte": end_date}
        }
        
        if location_id:
            match_filter["location_id"] = location_id
        
        # Obtener sesiones y analyses
        sessions_collection = db["sessions"]
        analyses_collection = db["analyses"]
        
        # Contar sesiones por status
        session_stats = list(sessions_collection.aggregate([
            {"$match": {"created_at": {"$gte": start_date, "$lte": end_date}}},
            {"$group": {
                "_id": "$status",
                "count": {"$sum": 1}
            }}
        ]))
        
        status_counts = {s["_id"]: s["count"] for s in session_stats}
        
        # Obtener métricas de análisis
        analysis_metrics = list(analyses_collection.aggregate([
            {"$match": match_filter},
            {"$group": {
                "_id": None,
                "total": {"$sum": 1},
                "avg_score": {"$avg": "$correlation_metrics.correlation_score_avg"},
                "avg_cobertura": {"$avg": "$correlation_metrics.cobertura_audio_video"},
                "total_products": {"$sum": "$correlation_metrics.productos_totales_video"},
                "total_correlations": {"$sum": "$correlation_metrics.correlaciones_encontradas"},
            }}
        ]))
        
        metrics = analysis_metrics[0] if analysis_metrics else {}
        
        return {
            "chart_id": "multimodal_summary",
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": period_days
            },
            "generated_at": datetime.utcnow().isoformat(),
            "kpis": [
                {
                    "id": "total_sessions",
                    "name": "Sesiones Analizadas",
                    "value": metrics.get("total", 0),
                    "icon": "video",
                },
                {
                    "id": "avg_correlation_score",
                    "name": "Score Correlación Promedio",
                    "value": round(metrics.get("avg_score", 0) * 100, 1),
                    "unit": "%",
                    "icon": "link",
                },
                {
                    "id": "avg_cobertura",
                    "name": "Cobertura Audio-Video",
                    "value": round(metrics.get("avg_cobertura", 0), 1),
                    "unit": "%",
                    "icon": "layers",
                },
                {
                    "id": "total_products",
                    "name": "Productos Detectados (Video)",
                    "value": metrics.get("total_products", 0),
                    "icon": "package",
                },
                {
                    "id": "total_correlations",
                    "name": "Correlaciones Audio-Video",
                    "value": metrics.get("total_correlations", 0),
                    "icon": "git-merge",
                },
            ],
            "session_status": status_counts,
        }
        
    except Exception as e:
        logger.error(f"Error getting multimodal summary: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

