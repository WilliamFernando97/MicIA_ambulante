#!/usr/bin/env python3
"""
🎨 APEX CHARTS GENERATOR - FARMAMIA API
Generador de configuraciones ApexCharts usando el patrón correcto de NETLIFE
"""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from .chart_catalog import (
    CHART_CATALOG_FIXED, ChartType, ChartCategory, 
    get_available_charts, get_chart_config, get_score_label
)
from .data_processor import FixedApexChartsDataProcessor

logger = logging.getLogger(__name__)

class ApexChartsGenerator:
    """Generador de gráficos ApexCharts con el patrón correcto."""
    
    def __init__(self, data: List[Dict[str, Any]]):
        """
        Inicializar el generador con datos.
        
        Args:
            data: Lista de documentos de análisis de MongoDB
        """
        self.data = data
        self.processor = FixedApexChartsDataProcessor(data)
        logger.info(f"ApexChartsGenerator inicializado con {len(data)} registros")
    
    def generate_chart_config(
        self, 
        chart_id: str,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generar configuración completa de ApexCharts para un gráfico específico.
        
        Args:
            chart_id: ID del gráfico del catálogo
            filters: Filtros adicionales a aplicar
            
        Returns:
            Configuración completa de ApexCharts
        """
        try:
            # Obtener configuración del catálogo
            chart_config = get_chart_config(chart_id)
            if not chart_config:
                logger.error(f"Gráfico no encontrado: {chart_id}")
                return {"error": f"Gráfico no encontrado: {chart_id}"}
            
            # Procesar datos según la agregación especificada
            aggregation_method = chart_config.get("aggregation", "")
            data_source = chart_config.get("data_source", "")
            
            # El método siempre tiene el prefijo _process_
            method_name = f"_process_{aggregation_method}" if not aggregation_method.startswith("_process_") else aggregation_method
            
            if hasattr(self.processor, method_name):
                result = getattr(self.processor, method_name)(data_source)
                
                # El método puede retornar:
                # 1. Una lista directa: [{"label": ..., "value": ...}]
                # 2. Un dict con "processed_data": [...]
                if isinstance(result, dict) and "processed_data" in result:
                    processed_data = result["processed_data"]
                elif isinstance(result, list):
                    processed_data = result
                else:
                    processed_data = []
            else:
                logger.error(f"Método de agregación no encontrado: {method_name}")
                return {"error": f"Método de agregación no encontrado: {method_name}"}
            
            if not processed_data:
                logger.warning(f"No hay datos procesados para {chart_id}")
                return {"error": "No hay datos disponibles"}
            
            # Generar configuración de ApexCharts
            apex_config = self._generate_apex_config(chart_config, processed_data)
            
            # Agregar metadatos
            apex_config.update({
                "chart_id": chart_id,
                "title": chart_config.get("title", ""),
                "description": chart_config.get("description", ""),
                "type": chart_config.get("type", ChartType.BAR).value,
                "category": self._get_chart_category(chart_id),
                "data_points": len(processed_data),
                "generated_at": datetime.utcnow().isoformat()
            })
            
            logger.info(f"Configuración generada exitosamente para {chart_id}")
            return apex_config
            
        except Exception as e:
            logger.error(f"Error generando configuración para {chart_id}: {str(e)}")
            return {"error": f"Error interno: {str(e)}"}
    
    def _generate_apex_config(
        self, 
        chart_config: Dict[str, Any], 
        processed_data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración específica de ApexCharts según el tipo de gráfico."""
        
        chart_type = chart_config.get("type", ChartType.BAR)
        base_config = chart_config.get("config", {})
        
        if chart_type == ChartType.BAR:
            return self._generate_bar_config(base_config, processed_data)
        elif chart_type == ChartType.LINE:
            return self._generate_line_config(base_config, processed_data)
        elif chart_type == ChartType.PIE:
            return self._generate_pie_config(base_config, processed_data)
        elif chart_type == ChartType.DONUT:
            return self._generate_donut_config(base_config, processed_data)
        elif chart_type == ChartType.WORDCLOUD:
            return self._generate_wordcloud_config(base_config, processed_data)
        elif chart_type == ChartType.SANKEY:
            return self._generate_sankey_config(base_config, processed_data)
        elif chart_type == ChartType.BOXPLOT:
            return self._generate_boxplot_config(base_config, processed_data)
        else:
            logger.warning(f"Tipo de gráfico no soportado: {chart_type}")
            return self._generate_default_config(base_config, processed_data)
    
    def _generate_bar_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para gráfico de barras."""
        
        # Detectar si es stacked bar chart
        is_stacked = (
            len(data) > 0 and 
            isinstance(data[0], dict) and 
            "name" in data[0] and 
            "data" in data[0] and 
            "categories" in data[0]
        )
        
        if is_stacked:
            # Configuración para stacked bar chart
            categories = data[0]["categories"] if data else []
            series = []
            
            for item in data:
                series.append({
                    "name": item.get("name", ""),
                    "data": item.get("data", [])
                })
            
            config = {
                "chart": {
                    "type": "bar",
                    "height": base_config.get("chart", {}).get("height", 350),
                    "stacked": True
                },
                "plotOptions": {
                    "bar": {
                        "horizontal": True
                    }
                },
                "series": series,
                "xaxis": {
                    "categories": categories
                }
            }
            
            # Solo añadir propiedades simples del base_config
            if "colors" in base_config and isinstance(base_config["colors"], list):
                config["colors"] = base_config["colors"]
        else:
            # Configuración normal para bar chart
            categories = [item.get("label", str(i)) for i, item in enumerate(data)]
            series_data = [item.get("value", 0) for item in data]
            
            config = {
                "chart": {
                    "type": "bar",
                    "height": base_config.get("chart", {}).get("height", 350)
                },
                "series": [{"name": "Datos", "data": series_data}],
                "xaxis": {
                    "categories": categories
                }
            }
            
            # Aplicar colores dinámicos si hay reglas
            if "colors" in base_config and base_config["colors"] == "dynamic":
                color_rules = base_config.get("color_rules", {})
                if color_rules:
                    # Aplicar colores tipo semáforo según reglas
                    colors = []
                    for value in series_data:
                        success = color_rules.get("success", {})
                        warning = color_rules.get("warning", {})
                        danger = color_rules.get("danger", {})
                        
                        if value >= success.get("threshold", 80):
                            colors.append(success.get("color", "#28a745"))
                        elif value >= warning.get("threshold", 60):
                            colors.append(warning.get("color", "#ffc107"))
                        else:
                            colors.append(danger.get("color", "#dc3545"))
                    
                    config["colors"] = colors
            elif "colors" in base_config and isinstance(base_config["colors"], list):
                config["colors"] = base_config["colors"]
            
            # Copiar plotOptions si existe
            if "plotOptions" in base_config:
                config["plotOptions"] = base_config["plotOptions"]
            
            # Copiar dataLabels si existe
            if "dataLabels" in base_config:
                # Filtrar formatter (no se puede serializar)
                data_labels = {}
                for key, value in base_config["dataLabels"].items():
                    if key != "formatter" and not callable(value):
                        data_labels[key] = value
                if data_labels:
                    config["dataLabels"] = data_labels
            
            # Copiar xaxis y yaxis completos si existen
            if "xaxis" in base_config:
                config["xaxis"].update(base_config["xaxis"])
            if "yaxis" in base_config:
                config["yaxis"] = base_config["yaxis"]
            
            # Procesar anotaciones (calcular promedio si es necesario)
            if "annotations" in base_config:
                annotations = base_config["annotations"].copy()
                
                # Si hay anotaciones en xaxis, calcular promedio si es necesario
                if "xaxis" in annotations:
                    xaxis_annotations = []
                    promedio = sum(series_data) / len(series_data) if series_data else 0
                    
                    for annotation in annotations["xaxis"]:
                        ann_copy = annotation.copy()
                        
                        # Si x es "calculated", usar el promedio
                        if ann_copy.get("x") == "calculated":
                            ann_copy["x"] = round(promedio, 1)
                            
                            # Actualizar el texto del label si existe
                            if "label" in ann_copy and "text" in ann_copy["label"]:
                                if "Promedio" in ann_copy["label"]["text"]:
                                    ann_copy["label"]["text"] = f"Promedio: {promedio:.1f}%"
                        
                        xaxis_annotations.append(ann_copy)
                    
                    annotations["xaxis"] = xaxis_annotations
                
                config["annotations"] = annotations
            
            # Copiar legend, grid, tooltip si existen
            if "legend" in base_config:
                config["legend"] = base_config["legend"]
            if "grid" in base_config:
                config["grid"] = base_config["grid"]
            if "tooltip" in base_config:
                # Filtrar formatter (no se puede serializar)
                tooltip = {}
                for key, value in base_config["tooltip"].items():
                    if key != "formatter" and not callable(value):
                        tooltip[key] = value
                if tooltip:
                    config["tooltip"] = tooltip
            
            # Copiar toolbar si existe en chart
            if "chart" in base_config and "toolbar" in base_config["chart"]:
                config["chart"]["toolbar"] = base_config["chart"]["toolbar"]
        
        return config
    
    def _generate_line_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para gráfico de líneas."""
        
        # Detectar si son datos de tiempo
        if len(data) > 0 and "x" in data[0] and "y" in data[0]:
            # Datos de tiempo
            series_data = [{"x": item.get("x", ""), "y": item.get("y", 0)} for item in data]
            
            config = {
                "chart": {
                    "type": "line",
                    "height": base_config.get("chart", {}).get("height", 350)
                },
                "series": [{"name": "Datos", "data": series_data}],
                "xaxis": {
                    "type": "datetime"
                }
            }
        else:
            # Datos normales
            categories = [item.get("label", str(i)) for i, item in enumerate(data)]
            series_data = [item.get("value", 0) for item in data]
            
            config = {
                "chart": {
                    "type": "line",
                    "height": base_config.get("chart", {}).get("height", 350)
                },
                "series": [{"name": "Datos", "data": series_data}],
                "xaxis": {
                    "categories": categories
                }
            }
        
        # Solo añadir propiedades simples del base_config
        if "colors" in base_config:
            config["colors"] = base_config["colors"]
        
        return config
    
    def _generate_pie_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para gráfico de torta."""
        
        labels = [item.get("label", str(i)) for i, item in enumerate(data)]
        series = [item.get("value", 0) for item in data]
        
        # Configuración mínima segura
        config = {
            "chart": {
                "type": "pie",
                "height": base_config.get("chart", {}).get("height", 350)
            },
            "series": series,
            "labels": labels
        }
        
        # Solo añadir propiedades simples (no objetos) del base_config
        if "colors" in base_config:
            config["colors"] = base_config["colors"]
        
        return config
    
    def _generate_donut_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para gráfico de donut."""
        
        labels = [item.get("label", str(i)) for i, item in enumerate(data)]
        series = [item.get("value", 0) for item in data]
        
        # Configuración mínima segura
        config = {
            "chart": {
                "type": "donut",
                "height": base_config.get("chart", {}).get("height", 350)
            },
            "series": series,
            "labels": labels
        }
        
        # Solo añadir propiedades simples del base_config
        if "colors" in base_config:
            config["colors"] = base_config["colors"]
        
        return config
    
    def _generate_wordcloud_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para WordCloud (usar WordCloud.js)."""
        
        # Para WordClouds, devolvemos datos en formato WordCloud.js
        wordcloud_data = [
            {"text": item.get("word", ""), "weight": item.get("frequency", 1)}
            for item in data
        ]
        
        config = {
            "type": "wordcloud",
            "data": wordcloud_data,
            "options": {
                "gridSize": 16,
                "weightFactor": 5,
                "fontFamily": 'Arial, sans-serif',
                "color": 'random-dark',
                "backgroundColor": '#ffffff',
                "rotateRatio": 0.5,
                "rotationSteps": 2,
                "minSize": '12px',
                "drawOutOfBound": False,
                "shrinkToFit": True,
                **base_config.get("wordcloud_options", {})
            }
        }
        
        return config
    
    def _generate_sankey_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para Sankey (usar D3.js)."""
        
        # Para Sankey, devolvemos datos en formato D3.js
        config = {
            "type": "sankey",
            "data": {
                "nodes": data.get("nodes", []),
                "links": data.get("links", [])
            } if isinstance(data, dict) else {"nodes": [], "links": []},
            "options": {
                "width": 800,
                "height": 400,
                "margin": {"top": 20, "right": 20, "bottom": 20, "left": 20},
                **base_config.get("sankey_options", {})
            }
        }
        
        return config
    
    def _generate_boxplot_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generar configuración para Boxplot."""
        
        categories = [item.get("x", item.get("fecha", str(i))) for i, item in enumerate(data)]
        series_data = []
        
        for item in data:
            y_values = item.get("y", [])
            if isinstance(y_values, list) and len(y_values) == 5:
                series_data.append({
                    "x": item.get("x", item.get("fecha", "")),
                    "y": y_values
                })
        
        config = {
            "chart": {
                "type": "boxPlot",
                "height": base_config.get("chart", {}).get("height", 350)
            },
            "series": [{"name": "Datos", "data": series_data}],
            "xaxis": {
                "categories": categories
            }
        }
        
        # Solo añadir propiedades simples del base_config
        if "colors" in base_config:
            config["colors"] = base_config["colors"]
        
        return config
    
    def _generate_default_config(
        self, 
        base_config: Dict[str, Any], 
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Configuración por defecto para tipos no especificados."""
        
        categories = [item.get("label", str(i)) for i, item in enumerate(data)]
        series_data = [item.get("value", 0) for item in data]
        
        config = {
            "chart": {
                "type": "bar",
                "height": base_config.get("chart", {}).get("height", 350)
            },
            "series": [{"name": "Datos", "data": series_data}],
            "xaxis": {
                "categories": categories
            }
        }
        
        # Solo añadir propiedades simples del base_config
        if "colors" in base_config:
            config["colors"] = base_config["colors"]
        
        return config
    
    def _get_chart_category(self, chart_id: str) -> str:
        """Obtener la categoría de un gráfico."""
        for category_key, category_data in CHART_CATALOG_FIXED.items():
            if "charts" in category_data:
                if chart_id in category_data["charts"]:
                    category = category_data.get("category", ChartCategory.PRODUCT_AVAILABILITY)
                    return category.value if hasattr(category, 'value') else str(category)
        return "unknown"
    
    def get_available_chart_types(self) -> List[str]:
        """Obtener lista de tipos de gráficos disponibles."""
        return [chart_type.value for chart_type in ChartType]
    
    def get_available_categories(self) -> List[str]:
        """Obtener lista de categorías disponibles."""
        return [category.value for category in ChartCategory]
    
    def get_charts_by_category(self, category: str) -> Dict[str, Dict[str, Any]]:
        """Obtener gráficos por categoría."""
        from .chart_catalog import get_charts_by_category
        try:
            cat_enum = ChartCategory(category)
            return get_charts_by_category(cat_enum)
        except ValueError:
            logger.error(f"Categoría no válida: {category}")
            return {}

# Función de conveniencia para usar desde los servicios
def generate_chart(data: List[Dict[str, Any]], chart_id: str, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Función de conveniencia para generar un gráfico.
    
    Args:
        data: Datos de análisis
        chart_id: ID del gráfico
        filters: Filtros adicionales
        
    Returns:
        Configuración de ApexCharts
    """
    generator = ApexChartsGenerator(data)
    return generator.generate_chart_config(chart_id, filters)
