"""
Chart Catalog - Fusion Analytics

Catálogo de gráficos para el dashboard de fusión Audio-Video.
Define los gráficos disponibles, sus queries de MongoDB y transformaciones.

Gráficos disponibles:
- Distribución Tipo de Compra (donut)
- Valor por Tipo de Venta (bar)
- Fuente de Detección (stacked bar)
- Oportunidades de Mejora (horizontal bar)
- Top 10 Productos Impulso (bar)
- Tendencia Valor Perdido (line)
- Gap Audio vs Video (funnel)
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum


class ChartType(str, Enum):
    """Tipos de gráficos disponibles"""
    DONUT = "donut"
    BAR = "bar"
    HORIZONTAL_BAR = "horizontal_bar"
    STACKED_BAR = "stacked_bar"
    LINE = "line"
    FUNNEL = "funnel"
    KPI = "kpi"


@dataclass
class ChartDefinition:
    """Definición de un gráfico"""
    id: str
    name: str
    description: str
    chart_type: ChartType
    category: str
    default_period_days: int = 30


# ============================================================================
# DEFINICIONES DE GRÁFICOS
# ============================================================================

FUSION_CHARTS: Dict[str, ChartDefinition] = {
    "purchase_type_distribution": ChartDefinition(
        id="purchase_type_distribution",
        name="Distribución por Tipo de Compra",
        description="Distribución de productos por tipo de compra (verbal, impulsiva, sin ver)",
        chart_type=ChartType.DONUT,
        category="fusion",
    ),
    
    "sales_by_type": ChartDefinition(
        id="sales_by_type",
        name="Ventas por Tipo",
        description="Cantidad de ventas por tipo (consultiva, directa, cross-selling, etc.)",
        chart_type=ChartType.BAR,
        category="fusion",
    ),
    
    "detection_source": ChartDefinition(
        id="detection_source",
        name="Fuente de Detección",
        description="Productos detectados por fuente (audio, video, ambos)",
        chart_type=ChartType.STACKED_BAR,
        category="fusion",
    ),
    
    "opportunities_by_type": ChartDefinition(
        id="opportunities_by_type",
        name="Oportunidades de Mejora",
        description="Oportunidades perdidas clasificadas por tipo",
        chart_type=ChartType.HORIZONTAL_BAR,
        category="fusion",
    ),
    
    "top_impulse_products": ChartDefinition(
        id="top_impulse_products",
        name="Top 10 Productos Impulso",
        description="Productos más comprados por impulso (solo video)",
        chart_type=ChartType.BAR,
        category="fusion",
    ),
    
    "lost_value_trend": ChartDefinition(
        id="lost_value_trend",
        name="Tendencia Valor Perdido",
        description="Evolución del valor perdido por oportunidades no aprovechadas",
        chart_type=ChartType.LINE,
        category="fusion",
        default_period_days=90,
    ),
    
    "audio_video_gap": ChartDefinition(
        id="audio_video_gap",
        name="Gap Audio vs Video",
        description="Embudo de detección: productos en audio vs video",
        chart_type=ChartType.FUNNEL,
        category="fusion",
    ),
    
    "fusion_kpis": ChartDefinition(
        id="fusion_kpis",
        name="KPIs de Fusión",
        description="Indicadores clave de la fusión audio-video",
        chart_type=ChartType.KPI,
        category="fusion",
    ),
}


# ============================================================================
# QUERIES DE MONGODB
# ============================================================================

def get_purchase_type_distribution_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para distribución por tipo de compra.
    Returns: [{_id: "tipo_compra", count: N}, ...]
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {"$unwind": "$fusion_analysis.productos_fusionados"},
        {
            "$group": {
                "_id": "$fusion_analysis.productos_fusionados.tipo_compra",
                "count": {"$sum": 1}
            }
        },
        {"$sort": {"count": -1}}
    ])
    
    return pipeline


def get_sales_by_type_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para ventas por tipo.
    Returns: [{_id: "tipo_venta", count: N}, ...]
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {"$unwind": "$fusion_analysis.purchase_classification"},
        {
            "$group": {
                "_id": "$fusion_analysis.purchase_classification.tipo_venta",
                "count": {"$sum": 1}
            }
        },
        {"$sort": {"count": -1}}
    ])
    
    return pipeline


def get_detection_source_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para fuente de detección.
    Returns: [{_id: {date: "2026-01-22", source: "solo_audio"}, count: N}, ...]
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {"$unwind": "$fusion_analysis.productos_fusionados"},
        {
            "$group": {
                "_id": {
                    "date": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
                    "source": "$fusion_analysis.productos_fusionados.fuente"
                },
                "count": {"$sum": 1}
            }
        },
        {"$sort": {"_id.date": 1}}
    ])
    
    return pipeline


def get_opportunities_by_type_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para oportunidades por tipo.
    Returns: [{_id: "cross_selling_perdido", count: N, total_value: X}, ...]
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {
            "$group": {
                "_id": "$tipo",
                "count": {"$sum": 1},
                "total_value": {"$sum": "$impacto_estimado_usd"},
                "avg_value": {"$avg": "$impacto_estimado_usd"}
            }
        },
        {"$sort": {"total_value": -1}}
    ])
    
    return pipeline


def get_top_impulse_products_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 10,
) -> List[Dict]:
    """
    Query para top productos impulso.
    Returns: [{_id: "Agua Mineral", count: N}, ...]
    """
    match_stage = {
        "fusion_analysis.productos_fusionados.tipo_compra": "compra_impulsiva"
    }
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = [
        {"$match": match_stage},
        {"$unwind": "$fusion_analysis.productos_fusionados"},
        {"$match": {"fusion_analysis.productos_fusionados.tipo_compra": "compra_impulsiva"}},
        {
            "$group": {
                "_id": "$fusion_analysis.productos_fusionados.nombre",
                "count": {"$sum": 1}
            }
        },
        {"$sort": {"count": -1}},
        {"$limit": limit}
    ]
    
    return pipeline


def get_lost_value_trend_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para tendencia de valor perdido.
    Returns: [{_id: "2026-01-22", total_value: X, count: N}, ...]
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {
            "$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
                "total_value": {"$sum": "$impacto_estimado_usd"},
                "count": {"$sum": 1}
            }
        },
        {"$sort": {"_id": 1}}
    ])
    
    return pipeline


def get_audio_video_gap_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para gap audio vs video (funnel).
    Returns: Totales por fuente para construir embudo.
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {
            "$group": {
                "_id": None,
                "total_audio": {"$sum": "$metrics.productos_audio"},
                "total_video": {"$sum": "$metrics.productos_video"},
                "total_ambos": {"$sum": "$metrics.productos_ambos"},
                "total_sesiones": {"$sum": 1}
            }
        }
    ])
    
    return pipeline


def get_fusion_kpis_query(
    location_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[Dict]:
    """
    Query para KPIs de fusión.
    Returns: Métricas agregadas.
    """
    match_stage = {}
    
    if location_id:
        match_stage["location_id"] = location_id
    
    if start_date or end_date:
        match_stage["created_at"] = {}
        if start_date:
            match_stage["created_at"]["$gte"] = start_date
        if end_date:
            match_stage["created_at"]["$lte"] = end_date
    
    pipeline = []
    
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {
            "$group": {
                "_id": None,
                "total_sesiones": {"$sum": 1},
                "total_productos": {"$sum": "$metrics.total_productos"},
                "compras_impulsivas": {"$sum": "$metrics.compras_impulsivas"},
                "ventas_consultivas": {"$sum": "$metrics.ventas_consultivas"},
                "oportunidades_perdidas": {"$sum": "$metrics.oportunidades_perdidas"},
                "valor_perdido_total": {"$sum": "$metrics.valor_perdido_estimado"},
                "score_protocolo_promedio": {"$avg": "$metrics.score_protocolo"},
                "productos_audio_total": {"$sum": "$metrics.productos_audio"},
                "productos_video_total": {"$sum": "$metrics.productos_video"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "total_sesiones": 1,
                "total_productos": 1,
                "compras_impulsivas": 1,
                "ventas_consultivas": 1,
                "oportunidades_perdidas": 1,
                "valor_perdido_total": {"$round": ["$valor_perdido_total", 2]},
                "score_protocolo_promedio": {"$round": ["$score_protocolo_promedio", 1]},
                "productos_audio_total": 1,
                "productos_video_total": 1,
                "tasa_impulso_pct": {
                    "$cond": {
                        "if": {"$gt": ["$total_productos", 0]},
                        "then": {
                            "$round": [
                                {"$multiply": [
                                    {"$divide": ["$compras_impulsivas", "$total_productos"]},
                                    100
                                ]},
                                1
                            ]
                        },
                        "else": 0
                    }
                }
            }
        }
    ])
    
    return pipeline


# ============================================================================
# TRANSFORMACIONES DE DATOS
# ============================================================================

def transform_to_donut_chart(data: List[Dict], label_field: str = "_id", value_field: str = "count") -> Dict:
    """Transforma datos a formato de gráfico donut"""
    labels = []
    values = []
    colors = {
        "solicitado_verbalmente": "#4CAF50",
        "compra_impulsiva": "#FF9800",
        "solicitado_sin_ver": "#2196F3",
        "venta_consultiva": "#9C27B0",
        "venta_directa": "#00BCD4",
        "cross_selling": "#8BC34A",
        "upselling": "#FFC107",
    }
    
    chart_colors = []
    
    for item in data:
        label = item.get(label_field, "unknown")
        value = item.get(value_field, 0)
        
        # Traducir labels
        label_translations = {
            "solicitado_verbalmente": "Solicitud Verbal",
            "compra_impulsiva": "Compra Impulsiva",
            "solicitado_sin_ver": "Sin Ver (Audio)",
            "venta_consultiva": "Venta Consultiva",
            "venta_directa": "Venta Directa",
            "cross_selling": "Cross-Selling",
            "upselling": "Upselling",
        }
        
        labels.append(label_translations.get(label, label))
        values.append(value)
        chart_colors.append(colors.get(label, "#607D8B"))
    
    return {
        "labels": labels,
        "datasets": [{
            "data": values,
            "backgroundColor": chart_colors,
        }]
    }


def transform_to_bar_chart(
    data: List[Dict],
    label_field: str = "_id",
    value_field: str = "count",
    color: str = "#3b82f6",
) -> Dict:
    """Transforma datos a formato de gráfico de barras"""
    labels = [item.get(label_field, "unknown") for item in data]
    values = [item.get(value_field, 0) for item in data]
    
    return {
        "labels": labels,
        "datasets": [{
            "label": "Cantidad",
            "data": values,
            "backgroundColor": color,
        }]
    }


def transform_to_stacked_bar_chart(data: List[Dict]) -> Dict:
    """Transforma datos a formato de gráfico de barras apiladas"""
    # Agrupar por fecha
    dates = sorted(set(item["_id"]["date"] for item in data))
    sources = ["solo_audio", "solo_video", "ambos"]
    
    source_colors = {
        "solo_audio": "#2196F3",
        "solo_video": "#FF9800",
        "ambos": "#4CAF50",
    }
    
    source_labels = {
        "solo_audio": "Solo Audio",
        "solo_video": "Solo Video",
        "ambos": "Ambos",
    }
    
    datasets = []
    for source in sources:
        values = []
        for date in dates:
            value = next(
                (item["count"] for item in data 
                 if item["_id"]["date"] == date and item["_id"]["source"] == source),
                0
            )
            values.append(value)
        
        datasets.append({
            "label": source_labels.get(source, source),
            "data": values,
            "backgroundColor": source_colors.get(source, "#607D8B"),
        })
    
    return {
        "labels": dates,
        "datasets": datasets,
    }


def transform_to_horizontal_bar_chart(data: List[Dict]) -> Dict:
    """Transforma datos a formato de gráfico de barras horizontales"""
    labels = []
    values = []
    colors = []
    
    type_colors = {
        "cross_selling_perdido": "#f44336",
        "producto_sin_oferta": "#ff9800",
        "cierre_incompleto": "#ffeb3b",
        "upselling_perdido": "#9c27b0",
    }
    
    type_labels = {
        "cross_selling_perdido": "Cross-Selling Perdido",
        "producto_sin_oferta": "Producto Sin Oferta",
        "cierre_incompleto": "Cierre Incompleto",
        "upselling_perdido": "Upselling Perdido",
    }
    
    for item in data:
        tipo = item.get("_id", "unknown")
        labels.append(type_labels.get(tipo, tipo))
        values.append(item.get("total_value", 0))
        colors.append(type_colors.get(tipo, "#607D8B"))
    
    return {
        "labels": labels,
        "datasets": [{
            "label": "Valor Perdido (USD)",
            "data": values,
            "backgroundColor": colors,
        }]
    }


def transform_to_line_chart(data: List[Dict]) -> Dict:
    """Transforma datos a formato de gráfico de línea"""
    labels = [item.get("_id", "") for item in data]
    values = [item.get("total_value", 0) for item in data]
    
    return {
        "labels": labels,
        "datasets": [{
            "label": "Valor Perdido (USD)",
            "data": values,
            "borderColor": "#f44336",
            "backgroundColor": "rgba(244, 67, 54, 0.1)",
            "fill": True,
        }]
    }


def transform_to_funnel_chart(data: List[Dict]) -> Dict:
    """Transforma datos a formato de gráfico embudo"""
    if not data:
        return {"labels": [], "datasets": []}
    
    item = data[0]
    
    return {
        "labels": ["Productos Audio", "Productos Video", "Coincidentes"],
        "datasets": [{
            "label": "Productos Detectados",
            "data": [
                item.get("total_audio", 0),
                item.get("total_video", 0),
                item.get("total_ambos", 0),
            ],
            "backgroundColor": ["#2196F3", "#FF9800", "#4CAF50"],
        }]
    }


def transform_to_kpi_cards(data: List[Dict]) -> List[Dict]:
    """Transforma datos a formato de tarjetas KPI"""
    if not data:
        return []
    
    item = data[0]
    
    return [
        {
            "title": "Sesiones Analizadas",
            "value": item.get("total_sesiones", 0),
            "icon": "📊",
            "color": "#3b82f6",
        },
        {
            "title": "Productos Detectados",
            "value": item.get("total_productos", 0),
            "icon": "📦",
            "color": "#10b981",
        },
        {
            "title": "Compras Impulsivas",
            "value": item.get("compras_impulsivas", 0),
            "suffix": f" ({item.get('tasa_impulso_pct', 0)}%)",
            "icon": "⚡",
            "color": "#f59e0b",
        },
        {
            "title": "Oportunidades Perdidas",
            "value": item.get("oportunidades_perdidas", 0),
            "icon": "❌",
            "color": "#ef4444",
        },
        {
            "title": "Valor Perdido",
            "value": f"${item.get('valor_perdido_total', 0):.2f}",
            "icon": "💸",
            "color": "#ec4899",
        },
        {
            "title": "Score Protocolo",
            "value": f"{item.get('score_protocolo_promedio', 0):.1f}%",
            "icon": "✅",
            "color": "#8b5cf6",
        },
    ]


# ============================================================================
# CATÁLOGO DE FUNCIONES
# ============================================================================

CHART_QUERY_MAP = {
    "purchase_type_distribution": get_purchase_type_distribution_query,
    "sales_by_type": get_sales_by_type_query,
    "detection_source": get_detection_source_query,
    "opportunities_by_type": get_opportunities_by_type_query,
    "top_impulse_products": get_top_impulse_products_query,
    "lost_value_trend": get_lost_value_trend_query,
    "audio_video_gap": get_audio_video_gap_query,
    "fusion_kpis": get_fusion_kpis_query,
}

CHART_TRANSFORM_MAP = {
    "purchase_type_distribution": transform_to_donut_chart,
    "sales_by_type": lambda data: transform_to_bar_chart(data, color="#9c27b0"),
    "detection_source": transform_to_stacked_bar_chart,
    "opportunities_by_type": transform_to_horizontal_bar_chart,
    "top_impulse_products": lambda data: transform_to_bar_chart(data, color="#ff9800"),
    "lost_value_trend": transform_to_line_chart,
    "audio_video_gap": transform_to_funnel_chart,
    "fusion_kpis": transform_to_kpi_cards,
}

# Colección donde ejecutar cada query
CHART_COLLECTION_MAP = {
    "purchase_type_distribution": "analyses",
    "sales_by_type": "analyses",
    "detection_source": "analyses",
    "opportunities_by_type": "opportunities",
    "top_impulse_products": "analyses",
    "lost_value_trend": "opportunities",
    "audio_video_gap": "analyses",
    "fusion_kpis": "analyses",
}

