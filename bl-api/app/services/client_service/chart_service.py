"""
Chart Service

Servicio para generar gráficos del dashboard de fusión.
Ejecuta queries de MongoDB y transforma los resultados.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from .chart_catalog_fusion import (
    FUSION_CHARTS,
    CHART_QUERY_MAP,
    CHART_TRANSFORM_MAP,
    CHART_COLLECTION_MAP,
    ChartDefinition,
)

logger = logging.getLogger(__name__)


class ChartService:
    """Servicio para generación de gráficos"""
    
    def __init__(self, db):
        """
        Args:
            db: Instancia de MongoDB database
        """
        self.db = db
    
    def get_available_charts(self) -> List[Dict[str, Any]]:
        """
        Retorna lista de gráficos disponibles.
        
        Returns:
            Lista de definiciones de gráficos
        """
        return [
            {
                "id": chart.id,
                "name": chart.name,
                "description": chart.description,
                "chart_type": chart.chart_type.value,
                "category": chart.category,
            }
            for chart in FUSION_CHARTS.values()
        ]
    
    def get_chart_data(
        self,
        chart_id: str,
        location_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Obtiene datos para un gráfico específico.
        
        Args:
            chart_id: ID del gráfico
            location_id: Filtrar por ubicación
            start_date: Fecha inicio
            end_date: Fecha fin
            **kwargs: Parámetros adicionales específicos del gráfico
            
        Returns:
            Datos transformados para el gráfico
        """
        if chart_id not in FUSION_CHARTS:
            raise ValueError(f"Chart '{chart_id}' not found")
        
        chart_def = FUSION_CHARTS[chart_id]
        
        # Aplicar fechas por defecto si no se especifican
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            start_date = end_date - timedelta(days=chart_def.default_period_days)
        
        # Obtener query
        query_func = CHART_QUERY_MAP.get(chart_id)
        if not query_func:
            raise ValueError(f"No query defined for chart '{chart_id}'")
        
        pipeline = query_func(
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
            **kwargs,
        )
        
        # Ejecutar query
        collection_name = CHART_COLLECTION_MAP.get(chart_id, "analyses")
        collection = self.db[collection_name]
        
        logger.info(f"Executing chart query: {chart_id} on {collection_name}")
        
        try:
            raw_data = list(collection.aggregate(pipeline))
        except Exception as e:
            logger.error(f"Error executing chart query {chart_id}: {e}")
            raw_data = []
        
        # Transformar datos
        transform_func = CHART_TRANSFORM_MAP.get(chart_id)
        if transform_func:
            chart_data = transform_func(raw_data)
        else:
            chart_data = {"raw": raw_data}
        
        return {
            "chart_id": chart_id,
            "chart_type": chart_def.chart_type.value,
            "title": chart_def.name,
            "description": chart_def.description,
            "period": {
                "start": start_date.isoformat() if start_date else None,
                "end": end_date.isoformat() if end_date else None,
            },
            "filters": {
                "location_id": location_id,
            },
            "data": chart_data,
            "generated_at": datetime.utcnow().isoformat(),
        }
    
    def get_dashboard_data(
        self,
        location_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Obtiene todos los datos del dashboard de fusión.
        
        Returns:
            Diccionario con todos los gráficos
        """
        charts = {}
        
        for chart_id in FUSION_CHARTS.keys():
            try:
                charts[chart_id] = self.get_chart_data(
                    chart_id=chart_id,
                    location_id=location_id,
                    start_date=start_date,
                    end_date=end_date,
                )
            except Exception as e:
                logger.error(f"Error getting chart {chart_id}: {e}")
                charts[chart_id] = {"error": str(e)}
        
        return {
            "dashboard": "fusion_analytics",
            "charts": charts,
            "generated_at": datetime.utcnow().isoformat(),
        }
    
    def get_fusion_summary(
        self,
        location_id: Optional[str] = None,
        period_days: int = 30,
    ) -> Dict[str, Any]:
        """
        Obtiene resumen ejecutivo de fusión.
        
        Returns:
            Métricas resumidas
        """
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=period_days)
        
        # Obtener KPIs
        kpi_data = self.get_chart_data(
            "fusion_kpis",
            location_id=location_id,
            start_date=start_date,
            end_date=end_date,
        )
        
        # Obtener período anterior para comparación
        prev_start = start_date - timedelta(days=period_days)
        prev_end = start_date
        
        prev_kpi_data = self.get_chart_data(
            "fusion_kpis",
            location_id=location_id,
            start_date=prev_start,
            end_date=prev_end,
        )
        
        # Calcular variaciones
        current_kpis = kpi_data.get("data", [])
        prev_kpis = prev_kpi_data.get("data", [])
        
        summary = {
            "period": f"Últimos {period_days} días",
            "kpis": current_kpis,
            "comparisons": self._calculate_comparisons(current_kpis, prev_kpis),
            "generated_at": datetime.utcnow().isoformat(),
        }
        
        return summary
    
    def _calculate_comparisons(
        self,
        current: List[Dict],
        previous: List[Dict],
    ) -> List[Dict]:
        """Calcula variaciones entre períodos"""
        if not current or not previous:
            return []
        
        comparisons = []
        
        # Mapear KPIs actuales y anteriores
        current_map = {kpi["title"]: kpi["value"] for kpi in current}
        previous_map = {kpi["title"]: kpi["value"] for kpi in previous}
        
        for title, current_value in current_map.items():
            prev_value = previous_map.get(title)
            
            if prev_value is not None:
                try:
                    # Manejar valores numéricos y strings
                    if isinstance(current_value, str) and current_value.startswith("$"):
                        curr_num = float(current_value.replace("$", ""))
                        prev_num = float(str(prev_value).replace("$", ""))
                    elif isinstance(current_value, str) and current_value.endswith("%"):
                        curr_num = float(current_value.replace("%", ""))
                        prev_num = float(str(prev_value).replace("%", ""))
                    else:
                        curr_num = float(current_value) if not isinstance(current_value, str) else 0
                        prev_num = float(prev_value) if not isinstance(prev_value, str) else 0
                    
                    if prev_num != 0:
                        change_pct = ((curr_num - prev_num) / prev_num) * 100
                    else:
                        change_pct = 100 if curr_num > 0 else 0
                    
                    comparisons.append({
                        "title": title,
                        "current": current_value,
                        "previous": prev_value,
                        "change_pct": round(change_pct, 1),
                        "trend": "up" if change_pct > 0 else "down" if change_pct < 0 else "stable",
                    })
                except (ValueError, TypeError):
                    pass
        
        return comparisons


def get_chart_service(db) -> ChartService:
    """Factory function para ChartService"""
    return ChartService(db)

