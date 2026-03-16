#!/usr/bin/env python3
"""
🎨 CATÁLOGO DE GRÁFICOS DE FARMAMIA
Total: 17 gráficos en 9 categorías
"""

from typing import Dict, Any, List, Optional
from enum import Enum

class ChartType(Enum):
    """Tipos de gráficos disponibles"""
    BAR = "bar"
    LINE = "line" 
    PIE = "pie"
    DONUT = "donut"
    AREA = "area"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    HEATMAP = "heatmap"
    RADIALBAR = "radialBar"
    POLARAREA = "polarArea"
    TREEMAP = "treemap"
    WORDCLOUD = "wordcloud"
    SANKEY = "sankey"
    DENSITY = "density"
    BOXPLOT = "boxplot"

class ChartCategory(Enum):
    """Categorías de análisis de Farmamia"""
    PRODUCT_AVAILABILITY = "product_availability"
    NEED_RESOLUTION = "need_resolution"
    INTERACTION_TYPE = "interaction_type"
    LOST_SALES = "lost_sales"
    CROSS_SELLING = "cross_selling"
    PROMOTIONS = "promotions"
    CUSTOMER_SATISFACTION = "customer_satisfaction"
    COMPLAINTS = "complaints"
    PROTOCOL_COMPLIANCE = "protocol_compliance"

# ===============================================================
# CONFIGURACIÓN DE COLORES FARMAMIA
# ===============================================================

FARMAMIA_COLORS = {
    'primary': '#00a651',      # Verde Farmacia
    'secondary': '#0066cc',    # Azul Médico
    'success': '#28a745',      # Verde Éxito
    'danger': '#dc3545',       # Rojo Alerta
    'warning': '#ffc107',      # Amarillo Advertencia
    'info': '#17a2b8',         # Cyan Info
    'neutral': '#6c757d',      # Gris
    'dark': '#343a40',
    'light': '#f8f9fa',
    # Colores adicionales
    'purple': '#6f42c1',
    'teal': '#20c997',
    'pink': '#e83e8c',
    'orange': '#fd7e14',
    'yellow': '#ffc107',
    'green': '#28a745',
    'blue': '#007bff',
    'indigo': '#6610f2',
    'cyan': '#17a2b8',
    'gray': '#6c757d',
    # Paleta extendida para wordclouds
    'wordcloud_1': '#00a651',
    'wordcloud_2': '#0066cc',
    'wordcloud_3': '#28a745',
    'wordcloud_4': '#dc3545',
    'wordcloud_5': '#6f42c1',
    'wordcloud_6': '#20c997',
    'wordcloud_7': '#e83e8c',
    'wordcloud_8': '#fd7e14',
    'wordcloud_9': '#ffc107',
    'wordcloud_10': '#17a2b8'
}

# ===============================================================
# CONFIGURACIÓN ESTÁNDAR DE DATA LABELS
# ===============================================================

STANDARD_DATA_LABELS = {
    "enabled": True,
    "style": {
        "fontSize": "16px",      # Fuente más grande para mejor legibilidad
        "fontWeight": "600",     # Negrita
        "colors": ["#000000"]    # Negro puro para máximo contraste
    }
}

# ===============================================================
# CATÁLOGO DE GRÁFICOS DE FARMAMIA (18 GRÁFICOS)
# ===============================================================

CHART_CATALOG_FIXED = {
    
    # ===============================================================
    # CATEGORÍA 1: DISPONIBILIDAD DE PRODUCTOS (2 GRÁFICOS)
    # ===============================================================
    "product_availability": {
        "category": ChartCategory.PRODUCT_AVAILABILITY,
        "charts": {
            
            "pie_disponibilidad_productos": {
                "type": ChartType.PIE,
                "title": "Disponibilidad de Productos",
                "description": "Distribución de productos solicitados: disponibles vs. no disponibles",
                "data_source": "productos.productos_solicitados",
                "aggregation": "product_availability_distribution",
                "config": {
                    "chart": {"type": "pie", "height": 400},
                    "colors": [FARMAMIA_COLORS['success'], FARMAMIA_COLORS['danger']],  # Verde, Rojo
                    "legend": {"position": "bottom"},
                    "dataLabels": STANDARD_DATA_LABELS,
                    "labels": ["Disponible", "No Disponible"]  # Solo 2 categorías
                }
            },
            
            "bar_top_productos_solicitados": {
                "type": ChartType.BAR,
                "title": "Top 10 Productos Más Solicitados",
                "description": "Productos farmacéuticos más frecuentemente solicitados por los clientes",
                "data_source": "productos.productos_solicitados",
                "aggregation": "product_frequency_top10",
                "config": {
                    "chart": {"type": "bar", "height": 500},
                    "plotOptions": {"bar": {"horizontal": True}},
                    "xaxis": {"title": {"text": "Número de Solicitudes"}},
                    "yaxis": {"title": {"text": "Producto"}},
                    "colors": [FARMAMIA_COLORS['primary']],
                    "dataLabels": STANDARD_DATA_LABELS
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 2: RESOLUCIÓN DE NECESIDADES (2 GRÁFICOS)
    # ===============================================================
    "need_resolution": {
        "category": ChartCategory.NEED_RESOLUTION,
        "charts": {
            
            "donut_resolucion_necesidades": {
                "type": ChartType.DONUT,
                "title": "Distribución de Resolución de Necesidades",
                "description": "Proporción de necesidades resueltas vs. no resueltas durante la interacción",
                "data_source": "need_resolution.necesidad_resuelta.valor",
                "aggregation": "need_resolution_distribution",
                "config": {
                    "chart": {"type": "donut", "height": 400},
                    "plotOptions": {"pie": {"donut": {"size": "50%"}}},
                    "colors": [FARMAMIA_COLORS['success'], FARMAMIA_COLORS['danger']],  # Verde, Rojo
                    "legend": {"position": "bottom"},
                    "dataLabels": STANDARD_DATA_LABELS,
                    "labels": ["Resuelta", "No Resuelta"]  # Solo 2 categorías
                }
            },
            
            "wordcloud_razones_no_resolucion": {
                "type": ChartType.WORDCLOUD,
                "title": "WordCloud: Razones de No Resolución",
                "description": "Motivos más frecuentes por los que no se resolvió la necesidad del cliente",
                "data_source": "need_resolution.necesidad_resuelta.razon_no_resolucion",
                "aggregation": "list_frequency_wordcloud",
                "config": {
                    "wordcloud": {
                        "rotateRatio": 0,
                        "colors": [FARMAMIA_COLORS['danger'], FARMAMIA_COLORS['warning'], FARMAMIA_COLORS['orange']]
                    }
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 3: TIPO DE INTERACCIÓN (2 GRÁFICOS)
    # ===============================================================
    "interaction_type": {
        "category": ChartCategory.INTERACTION_TYPE,
        "charts": {
            
            "pie_tipo_interaccion": {
                "type": ChartType.PIE,
                "title": "Distribución de Tipos de Interacción",
                "description": "Clasificación: venta efectiva, solo consulta, mixta o venta perdida",
                "data_source": "sale_consultation.tipo_interaccion.valor",
                "aggregation": "interaction_type_distribution",
                "config": {
                    "chart": {"type": "pie", "height": 400},
                    "colors": [
                        FARMAMIA_COLORS['success'],   # Venta efectiva
                        FARMAMIA_COLORS['info'],       # Solo consulta
                        FARMAMIA_COLORS['warning'],    # Mixta
                        FARMAMIA_COLORS['danger']      # Venta perdida
                    ],
                    "legend": {"position": "bottom"},
                    "dataLabels": STANDARD_DATA_LABELS,
                    "labels": ["Venta Efectiva", "Solo Consulta", "Mixta", "Venta Perdida"]
                }
            },
            
            "line_tasa_conversion_diaria": {
                "type": ChartType.LINE,
                "title": "Tasa de Conversión Diaria",
                "description": "Evolución temporal del porcentaje de conversaciones que resultaron en venta",
                "data_source": "sale_consultation.tipo_interaccion.intencion_compra_detectada",
                "aggregation": "daily_conversion_rate",
                "config": {
                    "chart": {"type": "line", "height": 400, "toolbar": {"show": True}},
                    "stroke": {"curve": "smooth", "width": 3},
                    "markers": {"size": 6},
                    "xaxis": {"title": {"text": "Fecha"}, "type": "datetime"},
                    "yaxis": {"title": {"text": "Tasa de Conversión (%)"}, "max": 100},
                    "colors": [FARMAMIA_COLORS['primary']]
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 4: VENTAS PERDIDAS (2 GRÁFICOS)
    # ===============================================================
    "lost_sales": {
        "category": ChartCategory.LOST_SALES,
        "charts": {
            
            "line_ventas_perdidas_tiempo": {
                "type": ChartType.LINE,
                "title": "Serie Temporal de Ventas Perdidas",
                "description": "Evolución diaria del número de conversaciones con venta perdida",
                "data_source": "sale_consultation.tipo_interaccion.venta_perdida",
                "aggregation": "daily_lost_sales",
                "config": {
                    "chart": {"type": "line", "height": 400, "toolbar": {"show": True}},
                    "stroke": {"curve": "smooth", "width": 3},
                    "markers": {"size": 6},
                    "xaxis": {"title": {"text": "Fecha"}, "type": "datetime"},
                    "yaxis": {"title": {"text": "Ventas Perdidas"}},
                    "colors": [FARMAMIA_COLORS['danger']]
                }
            },
            
            "bar_top_productos_venta_perdida": {
                "type": ChartType.BAR,
                "title": "Top 10 Productos con Venta Perdida",
                "description": "Productos más mencionados en conversaciones donde no se concretó la venta",
                "data_source": "no_purchase_reason.no_compra.product_refs",
                "aggregation": "lost_sales_product_frequency",
                "config": {
                    "chart": {"type": "bar", "height": 550},
                    "plotOptions": {"bar": {"horizontal": True}},
                    "xaxis": {"title": {"text": "Cantidad de Ventas Perdidas"}},
                    "yaxis": {"title": {"text": "Producto"}},
                    "colors": [FARMAMIA_COLORS['danger']],
                    "dataLabels": STANDARD_DATA_LABELS
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 5: CROSS-SELLING (2 GRÁFICOS)
    # ===============================================================
    "cross_selling": {
        "category": ChartCategory.CROSS_SELLING,
        "charts": {
            
            "donut_cross_selling": {
                "type": ChartType.DONUT,
                "title": "Efectividad de Cross-Selling",
                "description": "Proporción de conversaciones donde se ofreció y aceptó un producto adicional",
                "data_source": "cross_selling.cross_selling.ocurrio",
                "aggregation": "boolean_distribution",
                "config": {
                    "chart": {"type": "donut", "height": 400},
                    "plotOptions": {"pie": {"donut": {"size": "50%"}}},
                    "colors": [FARMAMIA_COLORS['success'], FARMAMIA_COLORS['danger']],  # Verde, Rojo
                    "legend": {"position": "bottom"},
                    "dataLabels": STANDARD_DATA_LABELS,
                    "labels": ["Efectivo", "No Efectivo"]  # Labels actualizados
                }
            },
            
            "wordcloud_productos_cross_selling": {
                "type": ChartType.WORDCLOUD,
                "title": "WordCloud: Productos de Cross-Selling",
                "description": "Productos más frecuentemente ofrecidos como venta cruzada",
                "data_source": "cross_selling.cross_selling.producto_ofrecido",
                "aggregation": "string_frequency_wordcloud",
                "config": {
                    "wordcloud": {
                        "rotateRatio": 0,
                        "colors": [
                            FARMAMIA_COLORS['wordcloud_1'], FARMAMIA_COLORS['wordcloud_2'], 
                            FARMAMIA_COLORS['wordcloud_3'], FARMAMIA_COLORS['wordcloud_4']
                        ]
                    }
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 6: PROMOCIONES Y OFERTAS (2 GRÁFICOS)
    # ===============================================================
    "promotions": {
        "category": ChartCategory.PROMOTIONS,
        "charts": {
            
            "pie_iniciativa_promociones": {
                "type": ChartType.PIE,
                "title": "Iniciativa de Mención de Promociones",
                "description": "Clasificación: proactiva (farmacéutico) vs. reactiva (cliente) vs. sin mención",
                "data_source": "promotions",  # ← Cambio: apunta al objeto completo
                "aggregation": "promotion_initiative",  # ← Cambio: método específico
                "config": {
                    "chart": {"type": "pie", "height": 400},
                    "colors": [FARMAMIA_COLORS['primary'], FARMAMIA_COLORS['secondary'], FARMAMIA_COLORS['neutral']],
                    "legend": {"position": "bottom"},
                    "dataLabels": STANDARD_DATA_LABELS,
                    "labels": ["Asesor Proactivo", "Cliente Pregunta", "No Aplica"]
                }
            },
            
            "bar_tipo_promociones": {
                "type": ChartType.BAR,
                "title": "Tipos de Promociones Mencionadas",
                "description": "Distribución de tipos de promociones mencionadas durante la conversación",
                "data_source": "promotions",  # ← Cambio: apunta al objeto completo
                "aggregation": "promotion_types",  # ← Cambio: método específico
                "config": {
                    "chart": {"type": "bar", "height": 500},
                    "plotOptions": {"bar": {"horizontal": True}},
                    "xaxis": {"title": {"text": "Frecuencia"}},
                    "yaxis": {"title": {"text": "Tipo de Promoción"}},
                    "colors": [FARMAMIA_COLORS['primary']],
                    "dataLabels": STANDARD_DATA_LABELS
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 7: SATISFACCIÓN DEL CLIENTE (3 GRÁFICOS)
    # ===============================================================
    "customer_satisfaction": {
        "category": ChartCategory.CUSTOMER_SATISFACTION,
        "charts": {
            
            "donut_satisfaccion_cliente": {
                "type": ChartType.DONUT,
                "title": "Frecuencia de Satisfacción del Cliente",
                "description": "Distribución de sentimientos predominantes del cliente (positivo, neutral, negativo)",
                "data_source": "sentimientos_speakers.sentimiento_cliente.sentimiento",
                "aggregation": "sentiment_distribution",
                "config": {
                    "chart": {"type": "donut", "height": 400},
                    "plotOptions": {"pie": {"donut": {"size": "50%"}}},
                    "colors": [FARMAMIA_COLORS['success'], FARMAMIA_COLORS['warning'], FARMAMIA_COLORS['danger']],
                    "legend": {"position": "bottom"},
                    "dataLabels": STANDARD_DATA_LABELS,
                    "labels": ["Positivo", "Neutral", "Negativo"]
                }
            },
            
            "wordcloud_keywords_satisfaccion": {
                "type": ChartType.WORDCLOUD,
                "title": "WordCloud: Términos de Satisfacción Positiva",
                "description": "Palabras clave y frases más frecuentes extraídas de evidencias con sentimiento positivo",
                "data_source": "sentimientos_speakers.sentimiento_cliente",
                "aggregation": "wordcloud_positive_sentiment_evidences",
                "config": {
                    "wordcloud": {
                        "rotateRatio": 0,
                        "colors": [FARMAMIA_COLORS['success'], FARMAMIA_COLORS['primary'], FARMAMIA_COLORS['info']]
                    }
                }
            },
            
            "wordcloud_keywords_insatisfaccion": {
                "type": ChartType.WORDCLOUD,
                "title": "WordCloud: Términos de Insatisfacción",
                "description": "Palabras clave más frecuentes extraídas de evidencias con sentimiento negativo",
                "data_source": "sentimientos_speakers.sentimiento_cliente",
                "aggregation": "wordcloud_negative_sentiment_evidences",
                "config": {
                    "wordcloud": {
                        "rotateRatio": 0,
                        "colors": [FARMAMIA_COLORS['danger'], FARMAMIA_COLORS['warning'], FARMAMIA_COLORS['orange']]
                    }
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 8: QUEJAS Y RECLAMOS (2 GRÁFICOS)
    # ===============================================================
    "complaints": {
        "category": ChartCategory.COMPLAINTS,
        "charts": {
            
            "bar_stacked_severidad_quejas": {
                "type": ChartType.BAR,
                "title": "Severidad de Quejas por Categoría",
                "description": "Distribución porcentual de severidad (leve, moderada, severa) por categoría de queja",
                "data_source": "complaints.queja",
                "aggregation": "complaints_severity_stacked",
                "config": {
                    "chart": {"type": "bar", "height": 500, "stacked": True},
                    "plotOptions": {"bar": {"horizontal": True}},
                    "xaxis": {
                        "title": {"text": "Porcentaje (%)"},
                        "max": 100
                    },
                    "yaxis": {"title": {"text": "Categoría"}},
                    "colors": [
                        FARMAMIA_COLORS['warning'],   # Amarillo para "leve"
                        FARMAMIA_COLORS['orange'],    # Naranja para "moderada"
                        FARMAMIA_COLORS['danger']     # Rojo para "severa"
                    ],
                    "legend": {"position": "top"},
                    "dataLabels": {
                        "enabled": True,
                        "style": {
                            "fontSize": "16px",
                            "fontWeight": "600",
                            "colors": ["#000000"]
                        }
                    }
                }
            }
        }
    },
    
    # ===============================================================
    # CATEGORÍA 9: CUMPLIMIENTO DE PROTOCOLO (1 GRÁFICO)
    # ===============================================================
    "protocol_compliance": {
        "category": ChartCategory.PROTOCOL_COMPLIANCE,
        "charts": {
            
            "bar_cumplimiento_por_parametro": {
                "type": ChartType.BAR,
                "title": "Desglose de Parámetros del Protocolo",
                "description": "Cumplimiento promedio por cada parámetro del protocolo con sistema de colores tipo semáforo",
                "data_source": "protocolo.evaluacion",
                "aggregation": "protocol_parameters_breakdown",
                "config": {
                    "chart": {
                        "type": "bar",
                        "height": 500,
                        "toolbar": {
                            "show": True,
                            "tools": {
                                "download": True,
                                "selection": False,
                                "zoom": False,
                                "zoomin": False,
                                "zoomout": False,
                                "pan": False,
                                "reset": False
                            }
                        }
                    },
                    "plotOptions": {
                        "bar": {
                            "horizontal": True,
                            "distributed": True,  # Permite colores individuales por barra
                            "barHeight": "70%",
                            "dataLabels": {
                                "position": "top"
                            }
                        }
                    },
                    "xaxis": {
                        "title": {"text": "Score (%)"},
                        "max": 100,
                        "tickAmount": 5,
                        "labels": {
                            "formatter": "function(val) { return val.toFixed(0) + '%'; }"
                        }
                    },
                    "yaxis": {"title": {"text": "Parámetro del Protocolo"}},
                    "legend": {"show": False},  # Ocultar leyenda
                    "grid": {
                        "xaxis": {"lines": {"show": True}},  # Líneas verticales
                        "yaxis": {"lines": {"show": False}}  # Sin líneas horizontales
                    },
                    "dataLabels": {
                        "enabled": True,
                        "style": {
                            "fontSize": "14px",
                            "fontWeight": "bold",
                            "colors": ["#fff"]
                        }
                    },
                    "annotations": {
                        "xaxis": [
                            {
                                "x": 80,
                                "borderColor": FARMAMIA_COLORS['success'],
                                "strokeDashArray": 4,
                                "label": {
                                    "borderColor": FARMAMIA_COLORS['success'],
                                    "style": {
                                        "color": "#fff",
                                        "background": FARMAMIA_COLORS['success'],
                                        "fontSize": "12px",
                                        "fontWeight": "bold"
                                    },
                                    "text": "Objetivo (80%)",
                                    "position": "top"
                                }
                            },
                            {
                                "x": "calculated",
                                "borderColor": FARMAMIA_COLORS['purple'],
                                "strokeDashArray": 2,
                                "label": {
                                    "borderColor": FARMAMIA_COLORS['purple'],
                                    "style": {
                                        "color": "#fff",
                                        "background": FARMAMIA_COLORS['purple'],
                                        "fontSize": "12px",
                                        "fontWeight": "bold"
                                    },
                                    "text": "Promedio",
                                    "position": "bottom"
                                }
                            }
                        ]
                    },
                    "legend": {"show": False},
                    "grid": {"xaxis": {"lines": {"show": True}}},
                    "tooltip": {
                        "y": {
                            "formatter": "function(val) { var pct = val.toFixed(1) + '%'; var status = ''; if (val >= 80) { status = ' ✓ Supera objetivo'; } else if (val >= 60) { status = ' ⚠ Cerca del objetivo'; } else { status = ' ✗ Por debajo del objetivo'; } return pct + status; }"
                        }
                    },
                    "color_rules": {
                        "success": {"threshold": 80, "color": FARMAMIA_COLORS['success']},
                        "warning": {"threshold": 60, "color": FARMAMIA_COLORS['warning']},
                        "danger": {"threshold": 0, "color": FARMAMIA_COLORS['danger']}
                    }
                }
            }
        }
    }
}

# ===============================================================
# FUNCIONES DE UTILIDAD
# ===============================================================

def get_chart_categories() -> List[ChartCategory]:
    """Obtiene todas las categorías disponibles"""
    return list(ChartCategory)

# ===============================================================
# MAPEO DE SCORES A LABELS DESCRIPTIVOS
# ===============================================================

SCORE_LABELS = {
    1: "Deficiente",
    2: "Insuficiente",
    3: "Regular",
    4: "Bueno",
    5: "Excelente"
}

def get_charts_by_category(category: ChartCategory) -> Dict[str, Dict[str, Any]]:
    """Obtiene todos los gráficos de una categoría específica"""
    for cat_key, cat_data in CHART_CATALOG_FIXED.items():
        if cat_data["category"] == category:
            return cat_data["charts"]
    return {}

def get_score_label(score: int) -> str:
    """Convierte score numérico (1-5) a etiqueta descriptiva"""
    return SCORE_LABELS.get(score, f"Score {score}")


def get_available_charts() -> List[Dict[str, Any]]:
    """Obtiene todos los gráficos disponibles como lista con metadata completa"""
    all_charts = []
    for category_key, cat_data in CHART_CATALOG_FIXED.items():
        for chart_id, chart_config in cat_data["charts"].items():
            chart_info = {
                "chart_id": chart_id,
                "category": category_key,
                **chart_config
            }
            all_charts.append(chart_info)
    return all_charts

def get_chart_config(chart_id: str) -> Dict[str, Any]:
    """Obtiene la configuración de un gráfico específico"""
    all_charts = get_available_charts()
    for chart in all_charts:
        if chart.get("chart_id") == chart_id:
            return chart
    return {}

# ===============================================================
# VALIDACIÓN DEL CATÁLOGO
# ===============================================================

def validate_catalog():
    """Valida la integridad del catálogo"""
    errors = []
    
    # Verificar que todas las categorías tienen gráficos
    for cat_key, cat_data in CHART_CATALOG_FIXED.items():
        if not cat_data.get("charts"):
            errors.append(f"Categoría {cat_key} no tiene gráficos")
        
        # Verificar que todos los gráficos tienen configuración válida
        for chart_id, chart_config in cat_data["charts"].items():
            required_fields = ["type", "title", "description", "data_source"]
            for field in required_fields:
                if field not in chart_config:
                    errors.append(f"Gráfico {chart_id} no tiene campo {field}")
    
    return errors

if __name__ == "__main__":
    # Ejecutar validación
    validation_errors = validate_catalog()
    if validation_errors:
        print("ERROR - Errores en el catalogo:")
        for error in validation_errors:
            print(f"   - {error}")
    else:
        print("OK - Catalogo validado correctamente")
        
    # Mostrar estadísticas
    total_charts = len(get_available_charts())
    total_categories = len(get_chart_categories())
    
    print(f"\nESTADISTICAS DEL CATALOGO DE FARMAMIA:")
    print(f"   Total categorias: {total_categories}")
    print(f"   Total graficos: {total_charts}")
    
    # Mostrar distribución por categoría
    print(f"\nDISTRIBUCION POR CATEGORIA:")
    for cat_key, cat_data in CHART_CATALOG_FIXED.items():
        chart_count = len(cat_data["charts"])
        print(f"   {cat_key}: {chart_count} graficos")
