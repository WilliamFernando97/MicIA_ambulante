"""
Chart service for handling chart operations.
"""
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from pymongo.database import Database
from bson import ObjectId

from .database import ClientRepository
from .validators import ClientValidator
from .chart_models import (
    ChartResponse, ChartsListResponse, ChartsByCategory, 
    ChartsCategoriesResponse, ChartFiltersAvailable, 
    ChartStatsResponse, ChartErrorResponse
)
from .apex_charts_generator import ApexChartsGenerator, generate_chart
from .chart_catalog import get_available_charts, get_chart_config
from .categorias_models import CODE_TO_NAME, NAME_TO_CODE

logger = logging.getLogger(__name__)


def adjust_percentages_to_100(counts: List[int], decimal_places: int = 1) -> List[float]:
    """
    Convierte conteos a porcentajes redondeados que suman exactamente 100.0%.
    
    Soluciona el problema de redondeo acumulativo donde la suma puede ser 100.1% o 99.9%.
    
    Args:
        counts: Lista de conteos absolutos
        decimal_places: Decimales para redondeo (default: 1)
    
    Returns:
        Lista de porcentajes que suman exactamente 100.0%
    
    Ejemplo:
        counts = [2369, 781, 566, 119]  # Total: 3835
        result = [61.8, 20.4, 14.8, 3.0]  # Suma: 100.0 (último ajustado de 3.1 a 3.0)
    """
    total = sum(counts)
    if total == 0:
        return [0.0] * len(counts)
    
    # Calcular porcentajes con redondeo
    percentages = []
    for count in counts:
        pct = (count / total) * 100
        percentages.append(round(pct, decimal_places))
    
    # Ajustar el último valor para que la suma sea exactamente 100.0
    current_sum = sum(percentages)
    if current_sum != 100.0 and percentages:
        # Calcular el ajuste necesario
        adjustment = round(100.0 - sum(percentages[:-1]), decimal_places)
        percentages[-1] = adjustment
    
    return percentages


class ChartService:
    """Service for chart operations."""
    
    def __init__(self, db: Database):
        """Initialize chart service."""
        self.repository = ClientRepository(db)
        self.db = db
        logger.info(f"ChartService initialized successfully for database: {self.db.name}")
    
    async def get_charts(
        self,
        client_id: str,
        category: Optional[str] = None,
        chart_type: Optional[str] = None,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None,
        periodo: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> ChartsListResponse:
        """Get charts with filters."""
        try:
            # Validate client exists (following DashboardService pattern)
            client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
            ClientValidator.validate_client_exists(client_doc, client_id)
            
            # Access charts collection through repository
            charts_collection = self.db['charts']
            
            # Build MongoDB query
            # NOTE: Solo incluir filtros que están en el documento del chart
            # Los filtros dinámicos (agencia, punto, operador, etc.) se aplican sobre raw_data en memoria
            query = {"filters.client_id": client_id}
            
            if category:
                # ✅ TRADUCCIÓN BIDIRECCIONAL: Español → Inglés para buscar en MongoDB
                # Si viene en español, traducir a inglés; si ya está en inglés, dejar igual
                category_english = NAME_TO_CODE.get(category, category)
                query["category"] = category_english
            if chart_type:
                query["chart_type"] = chart_type
            # NO incluir agencia_id, punto_id, operador, coordinador en el query
            # Estos se filtran dinámicamente sobre raw_data
            if periodo:
                query["filters.periodo"] = periodo
            
            # Date range filter - CORREGIDO para encontrar gráficos que contengan el rango solicitado
            if fecha_inicio or fecha_fin:
                date_conditions = []
                
                # Para encontrar gráficos que se superponen con el rango solicitado:
                # 1. El fin del gráfico debe ser >= inicio solicitado
                # 2. El inicio del gráfico debe ser <= fin solicitado
                
                if fecha_inicio:
                    # Gráficos que terminan después del inicio solicitado
                    date_conditions.append({"filters.fecha_fin": {"$gte": fecha_inicio}})
                
                if fecha_fin:
                    # Gráficos que empiezan antes del fin solicitado
                    date_conditions.append({"filters.fecha_inicio": {"$lte": fecha_fin}})
                
                if date_conditions:
                    # Ambas condiciones deben cumplirse (intersección de rangos)
                    if "$and" not in query:
                        query["$and"] = []
                    query["$and"].extend(date_conditions)
            
            # Get total count
            total_count = charts_collection.count_documents({})

            # Get charts with pagination (base set)
            charts_cursor = charts_collection.find(query).skip(offset).limit(limit)
            charts_data = list(charts_cursor)

            # Detect advanced filters requiring dynamic raw_data filtering
            has_dynamic_filters = any([
                agencia_id,
                punto_id,
                fecha_inicio,
                fecha_fin,
                operador and operador != "TODOS",
                coordinador and coordinador != "TODOS",
            ])

            # Apply dynamic filtering when needed
            if has_dynamic_filters:
                runtime_filters = {
                    "agencia_id": agencia_id,
                    "punto_id": punto_id,
                    "fecha_inicio": fecha_inicio,
                    "fecha_fin": fecha_fin,
                    "operador": operador,
                    "coordinador": coordinador,
                }
                
                dynamically_filtered = []
                for chart_doc in charts_data:
                    filtered_chart = self._apply_filters_to_chart(chart_doc, runtime_filters)
                    if filtered_chart:
                        dynamically_filtered.append(filtered_chart)
                charts_data = dynamically_filtered

            # Compute filtered count
            if has_dynamic_filters:
                filtered_count = len(charts_data)
            else:
                filtered_count = charts_collection.count_documents(query)
            
            # Convert to response models
            charts = []
            for chart_doc in charts_data:
                try:
                    chart_response = self._document_to_chart_response(chart_doc)
                    charts.append(chart_response)
                except Exception as e:
                    logger.warning(f"Error converting chart document: {e}")
            
            # Get available categories and types
            categories_english = list(charts_collection.distinct("category"))
            # ✅ TRADUCIR categorías disponibles de INGLÉS a ESPAÑOL
            categories = [CODE_TO_NAME.get(cat, cat) for cat in categories_english]
            chart_types = list(charts_collection.distinct("chart_type"))
            
            # Prepare applied_filters if dynamic filtering was used
            applied_filters_dict = None
            if has_dynamic_filters:
                applied_filters_dict = {
                    k: v for k, v in runtime_filters.items()
                    if v is not None and v != "TODOS"
                }
            
            return ChartsListResponse(
                charts=charts,
                total_count=total_count,
                filtered_count=filtered_count,
                filtered=has_dynamic_filters,
                applied_filters=applied_filters_dict if has_dynamic_filters else None,
                categories=categories,
                chart_types=chart_types
            )
            
        except Exception as e:
            logger.error(f"Error getting charts: {e}")
            raise Exception(f"Error retrieving charts: {str(e)}")

    def _apply_filters_to_chart(self, chart: Dict[str, Any], filters: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Apply dynamic filters over a chart's raw_data and update apex_config accordingly."""
        try:
            raw_data = chart.get("raw_data", [])
            if not raw_data:
                return chart

            filtered_raw = self._filter_raw_data(raw_data, filters)
            if not filtered_raw:
                return None

            chart_type = chart.get("chart_type", "")
            aggregation_type = chart.get("data_summary", {}).get("aggregation_type", "")

            recalculated = self._recalculate_chart_data(filtered_raw, chart_type, aggregation_type)

            # Build updated chart without raw_data
            updated = dict(chart)
            updated["apex_config"] = self._update_apex_config(chart.get("apex_config", {}), recalculated)
            # propagate special data if present
            if "sankey_flows" in recalculated:
                updated["sankey_flows"] = recalculated["sankey_flows"]

            # update data_summary
            data_summary = dict(updated.get("data_summary", {}))
            data_summary["total_records"] = len(raw_data)  # Total ANTES del filtro
            data_summary["processed_records"] = len(filtered_raw)  # Total DESPUÉS del filtro
            data_summary["filter_applied"] = True
            data_summary["total_records_filtered"] = len(filtered_raw)
            updated["data_summary"] = data_summary

            # do not expose raw_data on response objects
            updated.pop("raw_data", None)
            return updated
        except Exception as ex:
            logger.warning(f"Error applying dynamic filters to chart {chart.get('chart_id')}: {ex}")
            return chart

    def _filter_raw_data(self, raw_data: List[Dict[str, Any]], filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Filter raw_data in-memory based on supported filters."""
        result = raw_data

        if filters.get("agencia_id"):
            result = [r for r in result if r.get("agencia_id") == filters["agencia_id"]]

        if filters.get("punto_id"):
            result = [r for r in result if r.get("punto_id") == filters["punto_id"]]

        fi = filters.get("fecha_inicio")
        ff = filters.get("fecha_fin")
        if fi and ff:
            result = [r for r in result if fi <= r.get("fecha", "") <= ff]
        elif fi:
            result = [r for r in result if r.get("fecha", "") >= fi]
        elif ff:
            result = [r for r in result if r.get("fecha", "") <= ff]

        op = filters.get("operador")
        if op and op != "TODOS":
            result = [r for r in result if r.get("operador") == op]

        coord = filters.get("coordinador")
        if coord and coord != "TODOS":
            result = [r for r in result if r.get("coordinador") == coord]

        return result

    def _recalculate_chart_data(self, filtered_raw_data: List[Dict[str, Any]], chart_type: str, aggregation_type: str) -> Dict[str, Any]:
        """Recalculate series/labels or special data from filtered raw_data."""
        if not filtered_raw_data:
            return {"series": [], "labels": [], "total": 0}

        # collect values
        values = [r.get("value") for r in filtered_raw_data if "value" in r]

        # categorical distributions (default)
        from collections import Counter
        simple_charts = {"pie", "donut", "radialBar", "polarArea"}

        # Promotion initiative - requires special handling to preserve all categories
        if aggregation_type == "promotion_initiative":
            from collections import Counter
            
            # Contar todas las categorías
            counts = Counter(values)
            
            # IMPORTANTE: Preservar TODAS las categorías (como data_visualization_node.py)
            # Orden y labels predefinidos
            categories_order = ['asesor_proactivo', 'cliente_pregunta', 'no_aplica']
            labels_mapping = {
                'asesor_proactivo': 'Asesor Proactivo',
                'cliente_pregunta': 'Cliente Pregunta',
                'no_aplica': 'No Aplica'
            }
            
            labels = [labels_mapping[cat] for cat in categories_order]
            counts_list = [counts.get(cat, 0) for cat in categories_order]
            
            # Para gráficos PIE/DONUT: convertir a porcentajes ajustados que suman 100.0%
            if chart_type in simple_charts:
                series_simple = adjust_percentages_to_100(counts_list, decimal_places=1)
                return {"series": series_simple, "labels": labels, "total": len(filtered_raw_data)}
            
            # Para otros tipos de gráficos: mantener valores absolutos
            return {"series": [{"name": "Distribución", "data": counts_list}], "labels": labels, "total": len(filtered_raw_data)}
        
        if aggregation_type in {
            "score_distribution",
            "score_distribution_with_labels",
            "categorical_count",
            "list_frequency",
            "boolean_count",
            "service_cancellation_frequency_top10",
            # ✅ Agregados para normalización (Fix 3)
            "product_availability_distribution",
            "need_resolution_distribution",
            "boolean_distribution",
            "sentiment_distribution",
        }:
            counts = Counter(values)
            limit = 10 if aggregation_type == "service_cancellation_frequency_top10" else 15
            top = counts.most_common(limit)
            labels = [str(k) for k, _ in top]
            counts_list = [v for _, v in top]
            
            # Para gráficos PIE/DONUT: convertir a porcentajes ajustados que suman 100.0%
            if chart_type in simple_charts:
                series_simple = adjust_percentages_to_100(counts_list, decimal_places=1)
                return {"series": series_simple, "labels": labels, "total": len(filtered_raw_data)}
            
            # Para otros tipos de gráficos: mantener valores absolutos
            return {"series": [{"name": "Distribución", "data": counts_list}], "labels": labels, "total": len(filtered_raw_data)}

        if aggregation_type in {"daily_count", "daily_sum", "daily_count_conversations", "daily_sum_with_dates"}:
            from collections import Counter
            date_counts = Counter([r.get("fecha") for r in filtered_raw_data if r.get("fecha")])
            sorted_items = sorted(date_counts.items(), key=lambda x: x[0])
            return {
                "series": [{"name": "Conteo", "data": [c for _, c in sorted_items]}],
                "labels": [d for d, _ in sorted_items],
                "total": len(filtered_raw_data),
            }
        
        # Daily conversion rate - requires special handling
        if aggregation_type == "daily_conversion_rate":
            from collections import defaultdict
            
            # Agrupar por fecha: contar ventas y total por día
            daily_stats = defaultdict(lambda: {"ventas": 0, "total": 0})
            
            for record in filtered_raw_data:
                fecha = record.get("fecha")
                value = record.get("value", 0)  # 1=venta, 0=no venta
                
                if fecha:
                    daily_stats[fecha]["total"] += 1
                    if value == 1:
                        daily_stats[fecha]["ventas"] += 1
            
            # Calcular tasa de conversión por día
            sorted_dates = sorted(daily_stats.keys())
            conversion_rates = []
            for fecha in sorted_dates:
                stats = daily_stats[fecha]
                rate = (stats["ventas"] / stats["total"]) * 100 if stats["total"] > 0 else 0
                conversion_rates.append(round(rate, 2))
            
            return {
                "series": [{"name": "Tasa de Conversión (%)", "data": conversion_rates}],
                "labels": sorted_dates,
                "total": len(filtered_raw_data)
            }
        
        # Daily lost sales - requires special handling
        if aggregation_type == "daily_lost_sales":
            from collections import Counter
            
            # Agrupar por fecha: contar registros (cada uno es una venta perdida)
            date_counts = Counter([r.get("fecha") for r in filtered_raw_data if r.get("fecha")])
            sorted_items = sorted(date_counts.items(), key=lambda x: x[0])
            
            return {
                "series": [{"name": "Ventas Perdidas", "data": [c for _, c in sorted_items]}],
                "labels": [d for d, _ in sorted_items],
                "total": len(filtered_raw_data)
            }

        if aggregation_type in {"sankey", "protocol_compliance_sankey", "sankey_sentiment_flow"}:
            from collections import Counter
            flows = Counter()
            for rec in filtered_raw_data:
                v = rec.get("value")
                if not v:
                    continue
                steps = [s.strip() for s in str(v).split("→")] if "→" in str(v) else None
                if steps and len(steps) >= 2:
                    # add optional start anchor
                    if steps[0] != "Inicio":
                        flows[("Inicio", steps[0])] += 1
                    for i in range(len(steps) - 1):
                        flows[(steps[i], steps[i + 1])] += 1
            sankey_flows = [{"from": a, "to": b, "weight": w} for (a, b), w in flows.items()]
            nodes = set()
            for f in sankey_flows:
                nodes.add(f["from"]); nodes.add(f["to"])
            return {"series": [], "labels": list(nodes), "total": len(filtered_raw_data), "sankey_flows": sankey_flows}

        if aggregation_type in {"communication_average", "average", "mean", "score_average"}:
            nums = []
            for v in values:
                try:
                    nums.append(float(v))
                except (TypeError, ValueError):
                    pass
            avg = round(sum(nums) / len(nums), 1) if nums else 0
            return {"series": [avg], "labels": [], "total": len(filtered_raw_data)}
        
        # Protocol parameters breakdown - requires special handling
        if aggregation_type == "protocol_parameters_breakdown":
            from collections import defaultdict
            
            # Mapeo de parámetros individuales a categorías principales (igual que data_processor.py)
            PARAMETROS_AGRUPADOS = {
                "apertura_verbal_saludo": "Saludo y Apertura",
                "actitud_respetuosa": "Actitud Profesional",
                "cordialidad_y_empatia_sostenidas": "Actitud Profesional",
                "exploracion_y_confirmacion_necesidad": "Exploración de Necesidades",
                "confirmacion_de_comprension": "Exploración de Necesidades",
                "alternativas_o_transferencia_por_falta_stock": "Gestión de Productos",
                "validacion_productos_y_entrega_cambio": "Gestión de Productos",
                "beneficios_y_promociones_vigentes": "Promociones y Beneficios",
                "comunicacion_de_ahorro": "Promociones y Beneficios",
                "cross_selling_sugerencia_complementos": "Sugerencia de Complementos",
                "cross_selling_complementario": "Sugerencia de Complementos",
                "lenguaje_accesible_sin_tecnicismos": "Comunicación Clara",
                "solicitud_identificacion": "Comunicación Clara",
                "cierre_apropiado_y_despedida": "Cierre y Despedida",
                "despedida_cierre": "Cierre y Despedida",
            }
            
            parametros_ponderado = defaultdict(float)
            
            # Contar conversaciones únicas
            conversaciones_unicas = set()
            for record in filtered_raw_data:
                conv_id = record.get("conversation_id")
                if conv_id:
                    conversaciones_unicas.add(conv_id)
            
            total_conversaciones_filtradas = len(conversaciones_unicas)
            
            # Calcular porcentajes individuales primero
            parametros_individuales = {}
            for record in filtered_raw_data:
                parametro = record.get("parametro", "")
                valor_ponderado = record.get("valor_ponderado", 0)
                
                if parametro and parametro != "_sin_parametros_aplicables":
                    if parametro not in parametros_individuales:
                        parametros_individuales[parametro] = 0
                    parametros_individuales[parametro] += valor_ponderado
            
            # Calcular porcentajes individuales
            parametros_porcentajes = {}
            for parametro, ponderado in parametros_individuales.items():
                porcentaje_individual = (ponderado / total_conversaciones_filtradas) * 100 if total_conversaciones_filtradas > 0 else 0
                parametros_porcentajes[parametro] = porcentaje_individual
            
            # Agrupar parámetros (PROMEDIAR los porcentajes, no sumar)
            from collections import defaultdict
            parametros_agrupados_lista = defaultdict(list)
            
            for parametro, porcentaje in parametros_porcentajes.items():
                categoria = PARAMETROS_AGRUPADOS.get(parametro, parametro.replace("_", " ").title())
                parametros_agrupados_lista[categoria].append(porcentaje)
            
            # Calcular porcentajes y colores (PROMEDIO por categoría)
            umbral_minimo = 5.0  # 5% mínimo
            labels = []
            data = []
            colors = []
            
            for categoria in sorted(parametros_agrupados_lista.keys()):
                porcentajes_grupo = parametros_agrupados_lista[categoria]
                
                # PROMEDIO de los porcentajes del grupo
                porcentaje_promedio = sum(porcentajes_grupo) / len(porcentajes_grupo) if porcentajes_grupo else 0
                
                # Filtro: Solo incluir categorías significativas
                if porcentaje_promedio > umbral_minimo:
                    labels.append(categoria)
                    data.append(round(porcentaje_promedio, 2))
                    
                    # Sistema de colores tipo semáforo
                    if porcentaje_promedio >= 80:
                        colors.append("#28a745")  # Verde - Supera objetivo
                    elif porcentaje_promedio >= 60:
                        colors.append("#ffc107")  # Amarillo - Cerca del objetivo
                    else:
                        colors.append("#dc3545")  # Rojo - Por debajo del objetivo
            
            return {
                "series": [{"name": "Cumplimiento", "data": data}],
                "labels": labels,
                "colors": colors,  # ← Nuevo: colores dinámicos
                "total": total_conversaciones_filtradas
            }
        
        # Complaints severity stacked - requires special handling with FIXED CATEGORIES
        if aggregation_type == "complaints_severity_stacked":
            from collections import Counter, defaultdict
            
            # CATEGORÍAS FIJAS - Siempre se devuelven (mismo orden que data_processor.py)
            CATEGORIAS_FIJAS = [
                "Actitud Asesor",
                "Conocimiento Asesor",
                "Precio",
                "Atención Deficiente",
                "Problemas Técnicos",
                "Calidad Producto",
                "Producto No Disponible",
                "Promoción No Aplicada"
            ]
            
            # Estructura: {categoria: {severidad: count}}
            category_severity = defaultdict(Counter)
            
            # Procesar raw_data con formato "categoria→severidad"
            for record in filtered_raw_data:
                value = record.get("value", "")
                if "→" in value:
                    parts = value.split("→")
                    if len(parts) == 2:
                        categoria, severidad = parts
                        category_severity[categoria][severidad] += 1
            
            # Rellenar categorías faltantes con conteos de 0
            for categoria_fija in CATEGORIAS_FIJAS:
                if categoria_fija not in category_severity:
                    category_severity[categoria_fija] = Counter()
            
            # Calcular porcentajes
            category_totals = {}
            for categoria, severities_dict in category_severity.items():
                category_totals[categoria] = sum(severities_dict.values())
            
            # Generar series para stacked bar
            severities = ["leve", "moderada", "severa"]
            series_list = []
            
            for severidad in severities:
                serie_data = []
                # IMPORTANTE: Usar el orden fijo de categorías
                for categoria in CATEGORIAS_FIJAS:
                    count = category_severity[categoria].get(severidad, 0)
                    total = category_totals[categoria]
                    # Convertir a porcentaje con 2 decimales
                    percentage = round((count / total * 100), 2) if total > 0 else 0
                    serie_data.append(percentage)
                
                # Siempre agregar todas las series, incluso si son todo 0
                series_list.append({
                    "name": severidad.capitalize(),
                    "data": serie_data
                })
            
            return {
                "series": series_list,
                "labels": CATEGORIAS_FIJAS,  # Categorías fijas
                "total": len(filtered_raw_data)
            }
        
        # Interaction type distribution - requires special handling with adjusted percentages
        if aggregation_type == "interaction_type_distribution":
            from collections import Counter
            
            # Contar frecuencias
            counts = Counter(values)
            
            # Ordenar por frecuencia (most_common)
            ordered_items = counts.most_common()
            labels = [str(k) for k, _ in ordered_items]
            counts_list = [v for _, v in ordered_items]
            
            # Convertir a porcentajes ajustados que suman exactamente 100.0%
            series_simple = adjust_percentages_to_100(counts_list, decimal_places=1)
            
            return {
                "series": series_simple,
                "labels": labels,
                "total": len(filtered_raw_data)
            }
        
        # WordCloud aggregations - requires special handling
        if aggregation_type in {
            "string_frequency_wordcloud",
            "wordcloud_positive_sentiment_evidences",
            "wordcloud_negative_sentiment_evidences"
        } or chart_type == "wordcloud":
            from collections import Counter
            
            # Para wordclouds, contar frecuencia de valores
            counts = Counter(values)
            top = counts.most_common(50)  # WordClouds muestran hasta 50 términos
            
            labels = [str(k) for k, _ in top]
            series_data = [v for _, v in top]
            
            # WordClouds usan formato especial con wordcloud_data
            return {
                "series": [{"name": "Frecuencia", "data": series_data}],
                "labels": labels,
                "wordcloud_data": [{"text": label, "value": value} for label, value in zip(labels, series_data)],
                "total": len(filtered_raw_data)
            }

        # fallback generic
        from collections import Counter
        counts = Counter(values)
        top = counts.most_common(10)
        labels = [str(k) for k, _ in top]
        series_simple = [v for _, v in top]
        if chart_type in simple_charts:
            return {"series": series_simple, "labels": labels, "total": len(filtered_raw_data)}
        return {"series": [{"name": "Distribución", "data": series_simple}], "labels": labels, "total": len(filtered_raw_data)}

    def _update_apex_config(self, original_config: Dict[str, Any], recalculated_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update ApexCharts config with recalculated series/labels/categories."""
        updated = dict(original_config or {})
        if recalculated_data.get("series") is not None:
            updated["series"] = recalculated_data["series"]
        if recalculated_data.get("labels") is not None:
            updated["labels"] = recalculated_data["labels"]
        # NUEVO: Actualizar colores dinámicos (para gráfico de protocolo)
        if recalculated_data.get("colors") is not None:
            updated["colors"] = recalculated_data["colors"]
        # sync xaxis categories when present
        if "xaxis" in updated and isinstance(updated["xaxis"], dict) and recalculated_data.get("labels") is not None:
            if "categories" in updated["xaxis"]:
                updated["xaxis"]["categories"] = recalculated_data["labels"]
        # CRÍTICO: Actualizar wordcloud_data para wordclouds
        if recalculated_data.get("wordcloud_data") is not None:
            updated["wordcloud_data"] = recalculated_data["wordcloud_data"]
        
        # NUEVO: Reemplazar "calculated" en annotations con el promedio real
        if "annotations" in updated and "xaxis" in updated["annotations"]:
            series = recalculated_data.get("series", [])
            if series and isinstance(series, list) and len(series) > 0:
                # Calcular promedio de los datos
                data_values = series[0].get("data", [])
                if data_values:
                    promedio = sum(data_values) / len(data_values)
                    
                    # Reemplazar "calculated" con el promedio real
                    for annotation in updated["annotations"]["xaxis"]:
                        if isinstance(annotation, dict) and annotation.get("x") == "calculated":
                            annotation["x"] = round(promedio, 2)
                            # Actualizar también el texto del label
                            if "label" in annotation and "text" in annotation["label"]:
                                annotation["label"]["text"] = f"Promedio: {promedio:.1f}%"
        
        return updated
    
    async def get_chart_by_uuid(self, chart_uuid: str, client_id: str):
        """Get a specific chart by UUID."""
        try:
            # Validate client exists (following DashboardService pattern)
            client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
            ClientValidator.validate_client_exists(client_doc, client_id)
            
            # Access charts collection through repository
            charts_collection = self.db['charts']
            
            # Filter by both UUID and client_id for security
            query = {
                "chart_uuid": chart_uuid,
                "filters.client_id": client_id
            }
            
            chart_doc = charts_collection.find_one(query)
            
            if not chart_doc:
                return None  # Return None instead of raising exception
            
            return self._document_to_chart_response(chart_doc)
            
        except Exception as e:
            logger.error(f"Error getting chart by UUID: {e}")
            raise Exception(f"Error retrieving chart: {str(e)}")
    
    async def get_charts_by_category(self, client_id: str) -> ChartsCategoriesResponse:
        """Get charts grouped by category."""
        try:
            # Validate client exists (following DashboardService pattern)
            client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
            ClientValidator.validate_client_exists(client_doc, client_id)
            
            # Access charts collection through repository
            charts_collection = self.db['charts']
            
            # Aggregate charts by category
            pipeline = [
                {"$match": {"filters.client_id": client_id}},
                {"$group": {
                    "_id": "$category",
                    "charts": {"$push": "$$ROOT"},
                    "count": {"$sum": 1}
                }},
                {"$sort": {"count": -1}}
            ]
            
            categories_data = list(charts_collection.aggregate(pipeline))
            
            categories = []
            total_charts = 0
            
            for cat_data in categories_data:
                category_name = cat_data["_id"]
                charts_docs = cat_data["charts"]
                count = cat_data["count"]
                
                # Convert documents to response models
                charts = []
                for chart_doc in charts_docs:
                    try:
                        chart_response = self._document_to_chart_response(chart_doc)
                        charts.append(chart_response)
                    except Exception as e:
                        logger.warning(f"Error converting chart document: {e}")
                
                categories.append(ChartsByCategory(
                    category=category_name,
                    charts=charts,
                    count=count
                ))
                
                total_charts += count
            
            return ChartsCategoriesResponse(
                categories=categories,
                total_categories=len(categories),
                total_charts=total_charts
            )
            
        except Exception as e:
            logger.error(f"Error getting charts by category: {e}")
            raise Exception(f"Error retrieving charts by category: {str(e)}")
    
    async def get_available_filters(
        self, 
        client_id: str, 
        fecha_inicio: Optional[str] = None, 
        fecha_fin: Optional[str] = None
    ) -> ChartFiltersAvailable:
        """
        Get available filter options for a specific client.
        
        Si fecha_inicio y fecha_fin se proporcionan, devuelve SOLO operadores/coordinadores
        que tienen datos reales en ese período (filtros dinámicos).
        
        Args:
            client_id: UUID del cliente
            fecha_inicio: Fecha inicio YYYY-MM-DD (opcional)
            fecha_fin: Fecha fin YYYY-MM-DD (opcional)
        
        Returns:
            ChartFiltersAvailable con filtros disponibles
        """
        try:
            from datetime import datetime
            
            # Validate client exists
            client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
            ClientValidator.validate_client_exists(client_doc, client_id)
            
            # Acceder a colecciones
            charts_collection = self.db['charts']
            analyses_collection = self.db['analyses']
            
            # Base query para charts (para chart_types y categories)
            base_query_charts = {"filters.client_id": client_id}
            
            # Get chart types y categories desde charts collection
            chart_types = list(charts_collection.distinct("chart_type", base_query_charts))
            categories_english = list(charts_collection.distinct("category", base_query_charts))
            # ✅ TRADUCIR categorías disponibles de INGLÉS a ESPAÑOL
            categories = [CODE_TO_NAME.get(cat, cat) for cat in categories_english]
            
            # Base query para analyses (para operadores/coordinadores DINÁMICOS)
            base_query_analyses = {"clientId": client_doc["_id"]}
            
            # Si se proporcionan fechas, FILTRAR por período
            if fecha_inicio and fecha_fin:
                try:
                    start_date = datetime.strptime(fecha_inicio, "%Y-%m-%d")
                    end_date = datetime.strptime(fecha_fin, "%Y-%m-%d")
                    
                    # Agregar filtro de fecha
                    base_query_analyses["analyzedAt"] = {
                        "$gte": start_date,
                        "$lte": end_date
                    }
                    
                    logger.info(f"Filtros dinámicos: {fecha_inicio} a {fecha_fin}")
                except ValueError as e:
                    logger.warning(f"Formato de fecha inválido: {e}. Ignorando filtro de fecha.")
            
            # Obtener operadores y coordinadores CON DATOS REALES en el período
            operadores = list(analyses_collection.distinct("operador", base_query_analyses))
            coordinadores = list(analyses_collection.distinct("coordinador", base_query_analyses))
            
            # Filtrar valores vacíos/None
            operadores = [op for op in operadores if op]
            coordinadores = [coord for coord in coordinadores if coord]
            
            # Obtener agencias y puntos desde analyses (también dinámicos)
            agencies_oids = list(analyses_collection.distinct("agencyId", base_query_analyses))
            points_oids = list(analyses_collection.distinct("pointId", base_query_analyses))
            
            # Convertir ObjectIds a strings
            agencies = [str(a) for a in agencies_oids if a]
            points = [str(p) for p in points_oids if p]
            
            # Date ranges predefinidos
            date_ranges = ["ultima_semana", "ultimo_mes", "ultimos_3_meses", "ultimos_6_meses"]
            
            # Periods (si se usan)
            periods = []
            
            logger.info(f"Filtros disponibles: {len(operadores)} operadores, {len(coordinadores)} coordinadores")
            
            return ChartFiltersAvailable(
                clients=[client_id],
                agencies=agencies,
                points=points,
                operadores=operadores,  # ← NUEVO: Filtros dinámicos
                coordinadores=coordinadores,  # ← NUEVO: Filtros dinámicos
                chart_types=[ct for ct in chart_types if ct],
                categories=[c for c in categories if c],
                date_ranges=date_ranges,
                periods=periods
            )
            
        except Exception as e:
            logger.error(f"Error getting available filters: {e}")
            raise Exception(f"Error retrieving available filters: {str(e)}")
    
    async def get_chart_stats(self, client_id: str) -> ChartStatsResponse:
        """Get chart statistics for a specific client."""
        try:
            # Validate client exists (following DashboardService pattern)
            client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
            ClientValidator.validate_client_exists(client_doc, client_id)
            
            # Access charts collection through repository
            charts_collection = self.db['charts']
            
            # Filter by client_id
            base_query = {"filters.client_id": client_id}
            
            # Total charts for this client
            total_charts = charts_collection.count_documents(base_query)
            
            # Charts by type for this client
            type_pipeline = [
                {"$match": base_query},
                {"$group": {"_id": "$chart_type", "count": {"$sum": 1}}}
            ]
            charts_by_type = {
                item["_id"]: item["count"] 
                for item in charts_collection.aggregate(type_pipeline)
            }
            
            # Charts by category for this client
            category_pipeline = [
                {"$match": base_query},
                {"$group": {"_id": "$category", "count": {"$sum": 1}}}
            ]
            charts_by_category = {
                item["_id"]: item["count"] 
                for item in charts_collection.aggregate(category_pipeline)
            }
            
            # Charts by client (only this client)
            charts_by_client = {client_id: total_charts}
            
            # Last generated for this client
            last_chart = charts_collection.find_one(
                base_query, 
                sort=[("metadata.generated_at", -1)]
            )
            last_generated = None
            if last_chart and "metadata" in last_chart:
                last_generated = last_chart["metadata"].get("generated_at")
            
            # Storage size (approximate for this client)
            try:
                # Get sample document size and multiply by count
                sample_doc = charts_collection.find_one(base_query)
                if sample_doc:
                    import json
                    doc_size = len(json.dumps(sample_doc, default=str).encode('utf-8'))
                    storage_size_mb = (doc_size * total_charts) / (1024 * 1024)
                else:
                    storage_size_mb = 0.0
            except:
                storage_size_mb = 0.0
            
            return ChartStatsResponse(
                total_charts=total_charts,
                charts_by_type=charts_by_type,
                charts_by_category=charts_by_category,
                charts_by_client=charts_by_client,
                last_generated=last_generated,
                storage_size_mb=storage_size_mb
            )
            
        except Exception as e:
            logger.error(f"Error getting chart stats: {e}")
            raise Exception(f"Error retrieving chart statistics: {str(e)}")
    
    def _document_to_chart_response(self, chart_doc: Dict[str, Any]) -> ChartResponse:
        """Convert MongoDB document to ChartResponse."""
        try:
            # Handle ObjectId conversion
            if "_id" in chart_doc:
                del chart_doc["_id"]
            
            # Ensure required fields exist
            chart_doc.setdefault("chart_id", "")
            chart_doc.setdefault("chart_uuid", "")
            chart_doc.setdefault("chart_type", "bar")
            chart_doc.setdefault("category", "unknown")
            chart_doc.setdefault("title", "")
            chart_doc.setdefault("description", "")
            chart_doc.setdefault("filters", {})
            chart_doc.setdefault("apex_config", {})
            chart_doc.setdefault("data_summary", {})
            chart_doc.setdefault("metadata", {})
            
            # ✅ TRADUCIR categoría de INGLÉS (MongoDB) a ESPAÑOL (API)
            category_english = chart_doc.get("category", "unknown")
            category_spanish = CODE_TO_NAME.get(category_english, category_english)
            chart_doc["category"] = category_spanish
            
            # Ensure filters have client_id
            if "client_id" not in chart_doc["filters"]:
                chart_doc["filters"]["client_id"] = ""
            
            # Ensure data_summary has required fields
            data_summary = chart_doc["data_summary"]
            data_summary.setdefault("total_records", 0)
            data_summary.setdefault("processed_records", 0)
            data_summary.setdefault("date_range", {"start": "N/A", "end": "N/A"})
            data_summary.setdefault("aggregation_type", "")
            data_summary.setdefault("data_source", "")
            
            # Ensure metadata has required fields
            metadata = chart_doc["metadata"]
            metadata.setdefault("generated_at", datetime.now())
            metadata.setdefault("data_version", "1.0")
            metadata.setdefault("generator_version", "1.0.0")
            metadata.setdefault("status", "active")
            metadata.setdefault("last_updated", datetime.now())
            metadata.setdefault("tags", [])
            
            return ChartResponse(**chart_doc)
            
        except Exception as e:
            logger.error(f"Error converting document to ChartResponse: {e}")
            raise Exception(f"Error converting chart document: {str(e)}")

