#!/usr/bin/env python3
"""
🔧 PROCESADOR DE DATOS - FARMAMIA
Maneja agregaciones específicas para análisis farmacéutico con generación de raw_data
"""

import sys
from pathlib import Path
from typing import Dict, Any, List, Optional
from collections import Counter
import pandas as pd
from datetime import datetime, timedelta
import json

# Agregar ruta del proyecto
current_dir = Path.cwd()
sys.path.append(str(current_dir))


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


class FixedApexChartsDataProcessor:
    """Procesador de datos para gráficos de Farmamia con soporte de raw_data"""
    
    def __init__(self, data: List[Dict[str, Any]]):
        self.data = data
    
    def process_data_for_chart(self, chart_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Procesa datos para un gráfico específico.
        
        Retorna:
            {
                "processed_data": [...],  # Datos procesados para el gráfico
                "raw_data": [...]         # Datos sin procesar para filtrado dinámico
            }
        """
        
        data_source = chart_config.get("data_source", "")
        aggregation = chart_config.get("aggregation", "")
        
        try:
            # Mapear agregaciones a métodos
            aggregation_methods = {
                # Agregaciones genéricas
                "categorical_count": self._process_categorical_count,
                "boolean_distribution": self._process_boolean_distribution,
                "list_frequency_wordcloud": self._process_list_frequency_wordcloud,
                "score_distribution_with_labels": self._process_score_distribution_with_labels,
                
                # Agregaciones específicas de Farmamia
                "product_availability_distribution": self._process_product_availability_distribution,
                "product_frequency_top10": self._process_product_frequency_top10,
                "product_frequency_top15": self._process_product_frequency_top15,
                "need_resolution_distribution": self._process_need_resolution_distribution,
                "interaction_type_distribution": self._process_interaction_type_distribution,
                "daily_conversion_rate": self._process_daily_conversion_rate,
                "daily_lost_sales": self._process_daily_lost_sales,
                "lost_sales_product_frequency": self._process_lost_sales_product_frequency,
                "sentiment_distribution": self._process_sentiment_distribution,
                "complaints_severity_stacked": self._process_complaints_severity_stacked,
                "protocol_parameters_breakdown": self._process_protocol_parameters_breakdown,
                
                # Promociones
                "promotion_initiative": self._process_promotion_initiative,
                "promotion_types": self._process_promotion_types,
                
                # Wordclouds especiales
                "string_frequency_wordcloud": self._process_string_frequency_wordcloud,
                "wordcloud_positive_sentiment_evidences": self._process_wordcloud_positive_sentiment_evidences,
                "wordcloud_negative_sentiment_evidences": self._process_wordcloud_negative_sentiment_evidences
            }
            
            if aggregation in aggregation_methods:
                return aggregation_methods[aggregation](data_source)
            else:
                print(f"⚠️ Agregación no implementada: {aggregation}")
                return {
                    "processed_data": [],
                    "raw_data": []
                }
                
        except Exception as e:
            print(f"❌ Error procesando {aggregation}: {e}")
            import traceback
            traceback.print_exc()
            return {
                "processed_data": [],
                "raw_data": []
            }
    
    def _get_nested_value(self, record: Dict, path: str) -> Any:
        """Obtiene valor anidado usando notación de punto"""
        try:
            keys = path.split('.')
            value = record
            for key in keys:
                if isinstance(value, dict):
                    value = value.get(key)
                elif isinstance(value, list) and key.isdigit():
                    value = value[int(key)] if int(key) < len(value) else None
                else:
                    return None
            return value
        except:
            return None
    
    def _extract_base_fields(self, record: Dict) -> Dict[str, Any]:
        """Extrae campos base para raw_data (agencia_id, punto_id, fecha, operador, coordinador, conversation_id)"""
        # Generar un ID único de conversación
        # Prioridad: conversationId > recordingId > _id del análisis
        conversation_id = None
        if "conversationId" in record:
            conversation_id = str(record["conversationId"])
        elif "recordingId" in record:
            conversation_id = str(record["recordingId"])
        elif "_id" in record:
            conversation_id = str(record["_id"])
        else:
            # Fallback: crear un ID único basado en campos disponibles
            conversation_id = f"{record.get('agencia_id', '')}_{record.get('fecha', '')}_{record.get('operador', '')}"
        
        return {
            "conversation_id": conversation_id,  # ← NUEVO: Identificador único
            "agencia_id": record.get("agencia_id", record.get("sucursal_id", "AG001")),
            "punto_id": record.get("punto_id", record.get("punto_venta_id", "PT001")),
            "fecha": record.get("fecha", record.get("analyzedAt", datetime.now().strftime("%Y-%m-%d"))),
            "operador": record.get("operador", record.get("farmaceutico", record.get("speaker_farmaceutico", "Operador Desconocido"))),
            "coordinador": record.get("coordinador", record.get("supervisor", "Coordinador Desconocido"))
        }
    
    # ===============================================================
    # CATEGORÍA 1: DISPONIBILIDAD DE PRODUCTOS
    # ===============================================================
    
    def _process_product_availability_distribution(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 1: PIE - Distribución de Disponibilidad de Productos
        Data source: productos.productos_solicitados
        
        Analiza el campo 'disponible' en cada producto:
        - True → Disponible
        - False → No Disponible  
        - None/null → No Catalogado
        
        Siguiendo mejores prácticas del nodo de visualización:
        - Validación robusta de tipos
        - Priorización de datos de catálogo (SKU) sobre detección ASR
        - Manejo de casos vacíos con mensajes informativos
        """
        processed_data = []
        raw_data = []
        
        disponibilidad_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            
            # Obtener productos con validación robusta
            productos_data = self._get_nested_value(record, "productos")
            
            if not isinstance(productos_data, dict):
                continue
            
            productos_solicitados = productos_data.get('productos_solicitados', [])
            
            if not isinstance(productos_solicitados, list) or len(productos_solicitados) == 0:
                continue
            
            # Procesar cada producto con validaciones
            for producto in productos_solicitados:
                if not isinstance(producto, dict):
                    continue
                
                # Obtener nombre del producto (priorizar SKU si hay match con catálogo)
                catalogo_match = producto.get('catalogo_match', False)
                sku_info = producto.get('sku', {})
                
                if catalogo_match and isinstance(sku_info, dict) and sku_info.get('nombre'):
                    # Si hay match con catálogo, usar el nombre del SKU
                    nombre_producto = str(sku_info.get('nombre', '')).strip()
            else:
                # Sin match: usar nombre detectado por ASR
                nombre_producto = str(producto.get('nombre_detectado', '')).strip()
            
            if not nombre_producto:
                nombre_producto = "Desconocido"
            
            # Clasificar según disponibilidad
            # CAMBIO: Unir "No Catalogado" con "Disponible"
            disponible = producto.get("disponible")
            
            if disponible is False:
                categoria = "No Disponible"
            else:  # True, None, o cualquier otro valor → Disponible
                categoria = "Disponible"
            
            disponibilidad_counts[categoria] += 1
            
            # raw_data para filtrado dinámico
            raw_data.append({
                **base_fields,
                    "producto": nombre_producto,
                    "catalogo_match": catalogo_match,
                    "value": categoria
            })
        
        # Processed data
        if disponibilidad_counts:
            # Ordenar por frecuencia
            for categoria, count in disponibilidad_counts.most_common():
                processed_data.append({
                    "label": categoria,
                    "value": count
                })
        else:
            # Fallback si no hay productos
            processed_data.append({
                "label": "Sin Productos Detectados",
                "value": 1
            })
        
        # ✅ Normalizar a porcentajes que sumen exactamente 100.0%
        counts_list = [item["value"] for item in processed_data]
        percentages = adjust_percentages_to_100(counts_list, decimal_places=1)
        for i, item in enumerate(processed_data):
            item["value"] = percentages[i]
        
        return {
            "processed_data": processed_data,
            "raw_data": raw_data
        }
    
    def _process_product_frequency_top10(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 2: BAR - TOP 10 Productos Más Solicitados
        Data source: productos.productos_solicitados
        
        MEJORES PRÁCTICAS APLICADAS (de data_visualization_node.py):
        - Priorizar SKU.nombre (catálogo) sobre nombre_detectado (ASR)
        - Validación robusta de tipos
        - Normalización de strings con .strip()
        """
        processed_data = []
        raw_data = []
        
        product_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            
            # Obtener productos con validación robusta
            productos_data = self._get_nested_value(record, "productos")
            
            if not isinstance(productos_data, dict):
                continue
            
            productos_solicitados = productos_data.get('productos_solicitados', [])
            
            if not isinstance(productos_solicitados, list) or len(productos_solicitados) == 0:
                continue
            
            for producto in productos_solicitados:
                if not isinstance(producto, dict):
                    continue
                
                # PRIORIZAR SKU.nombre (catálogo) sobre nombre_detectado (ASR)
                catalogo_match = producto.get('catalogo_match', False)
                sku_info = producto.get('sku', {})
                
                if catalogo_match and isinstance(sku_info, dict) and sku_info.get('nombre'):
                    # Si hay match con catálogo, SIEMPRE usar el nombre del SKU
                    nombre = str(sku_info.get('nombre', '')).strip()
                else:
                    # Sin match: usar nombre detectado por ASR
                    nombre = str(producto.get('nombre_detectado', '')).strip()
                
                if nombre:  # Solo agregar si no está vacío
                    product_counts[nombre] += 1
                    
                    # raw_data para filtrado dinámico
                    # IMPORTANTE: usar "value" para que chart_services.py pueda recalcular
                    raw_data.append({
                        **base_fields,
                        "value": nombre,  # ← Clave "value" para recalcular
                        "producto": nombre,  # ← Mantener por compatibilidad
                        "catalogo_match": catalogo_match
                    })
        
        # Processed data - Top 10
        if product_counts:
            for producto, count in product_counts.most_common(10):
                processed_data.append({
                    "label": producto,
                    "value": count
                })
        else:
            processed_data.append({"label": "Sin Productos Detectados", "value": 1})
        
        return {
            "processed_data": processed_data,
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 2: RESOLUCIÓN DE NECESIDADES
    # ===============================================================
    
    def _process_need_resolution_distribution(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 3: DONUT - Distribución de Resolución de Necesidades
        Data source: need_resolution.necesidad_resuelta.valor
        """
        processed_data = []
        raw_data = []
        
        resolution_counts = Counter()
        
        # Mapeo de valores a labels descriptivos
        # CAMBIO: Unir "Indeterminado" con "Resuelta"
        label_map = {
            "true": "Resuelta",
            "false": "No Resuelta",
            "indeterminado": "Resuelta",  # ← Cambio aquí
            True: "Resuelta",
            False: "No Resuelta"
        }
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            resolution = self._get_nested_value(record, data_source)
            
            # Mapear el valor a label descriptivo
            if resolution in label_map:
                resolution_str = label_map[resolution]
            elif isinstance(resolution, str):
                resolution_str = "Resuelta"  # ← Default a "Resuelta"
            else:
                resolution_str = "Resuelta"  # ← Default a "Resuelta"
            
            resolution_counts[resolution_str] += 1
            
            # raw_data
            raw_data.append({
                **base_fields,
                "value": resolution_str
            })
        
        # Processed data
        for res, count in resolution_counts.most_common():
            processed_data.append({
                "label": res,
                "value": count
            })
        
        # ✅ Normalizar a porcentajes que sumen exactamente 100.0%
        if processed_data:
            counts_list = [item["value"] for item in processed_data]
            percentages = adjust_percentages_to_100(counts_list, decimal_places=1)
            for i, item in enumerate(processed_data):
                item["value"] = percentages[i]
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Datos", "value": 1}],
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 3: TIPO DE INTERACCIÓN
    # ===============================================================
    
    def _process_interaction_type_distribution(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 5: PIE - Distribución de Tipos de Interacción
        Data source: tipo_interaccion.tipo
        
        IMPORTANTE: Devuelve porcentajes ajustados que suman exactamente 100.0%
        para evitar el problema de "suma = 100.1%" reportado por Calidad.
        """
        processed_data = []
        raw_data = []
        
        type_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            tipo = self._get_nested_value(record, data_source)
            
            if isinstance(tipo, str):
                tipo_str = tipo
            else:
                tipo_str = "indeterminado"
            
            type_counts[tipo_str] += 1
            
            # raw_data
            raw_data.append({
                **base_fields,
                "value": tipo_str
            })
        
        # Obtener conteos en orden de frecuencia
        ordered_items = type_counts.most_common()
        labels = [tipo for tipo, _ in ordered_items]
        counts = [count for _, count in ordered_items]
        
        # Convertir a porcentajes ajustados que suman exactamente 100.0%
        percentages = adjust_percentages_to_100(counts, decimal_places=1)
        
        # Processed data con porcentajes
        for tipo, percentage in zip(labels, percentages):
            processed_data.append({
                "label": tipo.replace("_", " ").title(),
                "value": percentage  # ← Ahora es porcentaje, no count
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Datos", "value": 100.0}],
            "raw_data": raw_data
        }
    
    def _process_daily_conversion_rate(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 6: LINE - Tasa de Conversión Diaria
        Data source: sale_consultation.tipo_interaccion.intencion_compra_detectada
        """
        processed_data = []
        raw_data = []
        
        daily_conversions = {}
        daily_totals = {}
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            fecha = base_fields["fecha"]
            
            # Determinar si es venta - buscar en sale_consultation.tipo_interaccion.valor
            es_venta = False
            sale_consultation = self._get_nested_value(record, "sale_consultation")
            if isinstance(sale_consultation, dict):
                tipo_interaccion = sale_consultation.get("tipo_interaccion", {})
                if isinstance(tipo_interaccion, dict):
                    valor = tipo_interaccion.get("valor", "")
                    # Según el diagnóstico, los valores son: "venta_efectiva", "solo_consulta", "mixta"
                    es_venta = valor == "venta_efectiva"
            
            if fecha not in daily_totals:
                daily_totals[fecha] = 0
                daily_conversions[fecha] = 0
            
            daily_totals[fecha] += 1
            if es_venta:
                daily_conversions[fecha] += 1
            
            # raw_data
            raw_data.append({
                **base_fields,
                "value": 1 if es_venta else 0
            })
        
        # Processed data - Calcular tasa de conversión por día con fechas
        fechas_ordenadas = sorted(daily_totals.keys())
        for fecha in fechas_ordenadas:
            tasa = (daily_conversions[fecha] / daily_totals[fecha] * 100) if daily_totals[fecha] > 0 else 0
            processed_data.append({
                "fecha": fecha,
                "label": fecha,  # Para usar en categories del gráfico
                "value": round(tasa, 2)
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"fecha": "2025-11-01", "label": "2025-11-01", "value": 0}],
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 4: VENTAS PERDIDAS
    # ===============================================================
    
    def _process_daily_lost_sales(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 7: LINE - Ventas Perdidas por Tiempo
        Data source: venta_perdida.es_venta_perdida
        """
        processed_data = []
        raw_data = []
        
        daily_lost_sales = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            fecha = base_fields["fecha"]
            
            es_venta_perdida = self._get_nested_value(record, data_source)
            
            if es_venta_perdida is True or (isinstance(es_venta_perdida, str) and es_venta_perdida.lower() == "true"):
                daily_lost_sales[fecha] += 1
                
                # raw_data
                raw_data.append({
                    **base_fields,
                    "value": 1
                })
        
        # Processed data con fechas formateadas
        fechas_ordenadas = sorted(daily_lost_sales.keys())
        for fecha in fechas_ordenadas:
            processed_data.append({
                "fecha": fecha,  # Ya está en formato YYYY-MM-DD
                "label": fecha,   # Para usar en categories del gráfico
                "value": daily_lost_sales[fecha]
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"fecha": "2025-11-01", "label": "2025-11-01", "value": 0}],
            "raw_data": raw_data
        }
    
    def _process_lost_sales_product_frequency(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 8: BAR - TOP 10 Productos con Ventas Perdidas
        Data source: venta_perdida.productos_venta_perdida
        """
        processed_data = []
        raw_data = []
        
        product_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            productos_data = self._get_nested_value(record, data_source)
            
            if isinstance(productos_data, list):
                for producto_item in productos_data:
                    if isinstance(producto_item, dict):
                        producto_name = producto_item.get("nombre_producto", producto_item.get("sku", "Producto Desconocido"))
                    elif isinstance(producto_item, str):
                        producto_name = producto_item
                    else:
                        continue
                    
                    product_counts[producto_name] += 1
                    
                    # raw_data
                    raw_data.append({
                        **base_fields,
                        "value": producto_name
                    })
        
        # Processed data - TOP 10
        for product, count in product_counts.most_common(10):
            processed_data.append({
                "label": product,
                "value": count
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Productos", "value": 1}],
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 5: CROSS-SELLING
    # ===============================================================
    
    def _process_boolean_distribution(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 9: DONUT - Distribución booleana (Efectividad Cross-Selling)
        Data source: cross_selling.efectividad
        """
        processed_data = []
        raw_data = []
        
        bool_counts = Counter()
        
        # CAMBIO: Unir "Indeterminado" con "Efectivo"
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            value = self._get_nested_value(record, data_source)
            
            if isinstance(value, bool):
                value_str = "Efectivo" if value else "No Efectivo"
            elif isinstance(value, str) and value.lower() in ["no efectivo", "no_efectivo"]:
                value_str = "No Efectivo"
            else:
                # Indeterminado, None, o cualquier otro valor → Efectivo
                value_str = "Efectivo"
            
            bool_counts[value_str] += 1
            
            # raw_data
            raw_data.append({
                **base_fields,
                "value": value_str
            })
        
        # Processed data
        for val, count in bool_counts.most_common():
            processed_data.append({
                "label": val,
                "value": count
            })
        
        # ✅ Normalizar a porcentajes que sumen exactamente 100.0%
        if processed_data:
            counts_list = [item["value"] for item in processed_data]
            percentages = adjust_percentages_to_100(counts_list, decimal_places=1)
            for i, item in enumerate(processed_data):
                item["value"] = percentages[i]
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Datos", "value": 1}],
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 6: PROMOCIONES
    # ===============================================================
    
    def _process_promotion_initiative(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 11: PIE - Iniciativa de Mención de Promociones
        Data source: promotions
        
        ESTRUCTURA REAL EN MONGODB:
        {
            "promotions": {
                "hay_mencion": False,
                "iniciativa": "sin_mencion",  // ← Campo directo, no anidado
                "mencion_promocion": False,   // ← Redundante (booleano)
                ...
            }
        }
        
        Lógica (como data_visualization_node.py):
        - Si hay_mencion = True: contar según 'iniciativa'
        - Si hay_mencion = False: contar como 'no_aplica'
        """
        processed_data = []
        raw_data = []
        
        iniciativa_counts = {'asesor_proactivo': 0, 'cliente_pregunta': 0, 'no_aplica': 0}
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            promotions_data = self._get_nested_value(record, "promotions")
            
            iniciativa_value = 'no_aplica'  # Default
            
            if isinstance(promotions_data, dict):
                # ✅ SOPORTE PARA ESTRUCTURA ANIDADA (CSV original - CORREGIDA)
                if 'mencion_promocion' in promotions_data and isinstance(promotions_data['mencion_promocion'], dict):
                    mencion_data = promotions_data['mencion_promocion']
                    hay_mencion = mencion_data.get('hay_mencion', False)
                    iniciativa = mencion_data.get('iniciativa', 'no_aplica')
                else:
                    # ✅ SOPORTE PARA ESTRUCTURA DIRECTA (backward compatible)
                    hay_mencion = promotions_data.get('hay_mencion', False)
                    iniciativa = promotions_data.get('iniciativa', 'no_aplica')
                
                if hay_mencion:
                    # Si hay mención, usar el campo iniciativa
                    if iniciativa in iniciativa_counts:
                        iniciativa_counts[iniciativa] += 1
                        iniciativa_value = iniciativa
                    else:
                        iniciativa_counts['no_aplica'] += 1
                        iniciativa_value = 'no_aplica'
                else:
                    # Sin mención → no_aplica
                    iniciativa_counts['no_aplica'] += 1
                    iniciativa_value = 'no_aplica'
                
                # raw_data
                raw_data.append({
                    **base_fields,
                    "value": iniciativa_value
                })
        
        # Processed data - SIEMPRE incluir las 3 categorías (como data_visualization_node.py)
        labels_mapping = {
            'asesor_proactivo': 'Asesor Proactivo',
            'cliente_pregunta': 'Cliente Pregunta',
            'no_aplica': 'No Aplica'
        }
        
        for iniciativa_key in ['asesor_proactivo', 'cliente_pregunta', 'no_aplica']:
            processed_data.append({
                "label": labels_mapping[iniciativa_key],
                "value": iniciativa_counts[iniciativa_key]
            })
        
        return {
            "processed_data": processed_data,
            "raw_data": raw_data
        }
    
    def _process_promotion_types(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 12: BAR - Tipos de Promociones Mencionadas
        Data source: promotions
        
        ESTRUCTURA REAL EN MONGODB:
        {
            "promotions": {
                "hay_mencion": False,
                "tipo_promocion": "...",  // ← Solo existe si hay_mencion=True
                ...
            }
        }
        
        Lógica (como data_visualization_node.py):
        - Solo contar cuando hay_mencion = True
        - Contar frecuencia de tipo_promocion
        """
        processed_data = []
        raw_data = []
        
        tipo_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            promotions_data = self._get_nested_value(record, "promotions")
            
            if isinstance(promotions_data, dict):
                # ✅ SOPORTE PARA ESTRUCTURA ANIDADA (CSV original - CORREGIDA)
                if 'mencion_promocion' in promotions_data and isinstance(promotions_data['mencion_promocion'], dict):
                    mencion_data = promotions_data['mencion_promocion']
                    hay_mencion = mencion_data.get('hay_mencion', False)
                    tipo = mencion_data.get('tipo_promocion', 'OTRO')
                else:
                    # ✅ SOPORTE PARA ESTRUCTURA DIRECTA (backward compatible)
                    hay_mencion = promotions_data.get('hay_mencion', False)
                    tipo = promotions_data.get('tipo_promocion', 'OTRO')
                
                # Solo procesar si hay_mencion=True
                if hay_mencion:
                    if tipo and isinstance(tipo, str) and tipo.strip():
                        tipo_counts[tipo] += 1
                        
                        # raw_data
                        raw_data.append({
                            **base_fields,
                            "value": tipo
                        })
        
        # Processed data (ordenar por frecuencia)
        for tipo, count in tipo_counts.most_common():
            processed_data.append({
                "label": tipo.replace("_", " ").title(),
                "value": count
            })
        
        # Si no hay datos, mostrar mensaje apropiado
        if not processed_data:
            processed_data.append({
                "label": "Sin Promociones Mencionadas",
                "value": 0
            })
        
        return {
            "processed_data": processed_data,
            "raw_data": raw_data
        }
    
    def _process_categorical_count(self, data_source: str) -> Dict[str, Any]:
        """
        Agregación genérica: Conteo categórico
        Usada para: quejas (categoría), etc.
        """
        processed_data = []
        raw_data = []
        
        category_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            value = self._get_nested_value(record, data_source)
            
            if isinstance(value, str):
                value_str = value
            elif isinstance(value, list) and len(value) > 0:
                value_str = value[0] if isinstance(value[0], str) else str(value[0])
            else:
                value_str = "desconocido"
            
            category_counts[value_str] += 1
            
            # raw_data
            raw_data.append({
                **base_fields,
                "value": value_str
            })
        
        # Processed data
        for cat, count in category_counts.most_common():
            processed_data.append({
                "label": cat.replace("_", " ").title(),
                "value": count
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Datos", "value": 1}],
            "raw_data": raw_data
        }
    
    def _process_score_distribution_with_labels(self, data_source: str) -> Dict[str, Any]:
        """
        Agregación genérica: Distribución de scores (1-5) con etiquetas descriptivas
        Convierte scores numéricos a labels legibles (Deficiente, Insuficiente, Regular, Bueno, Excelente)
        Basado en mejores prácticas de NETLIFE
        """
        from .chart_catalog import get_score_label
        
        processed_data = []
        raw_data = []
        score_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            value = self._get_nested_value(record, data_source)
            
            # Validar que es un score válido (1-5)
            if isinstance(value, (int, float)) and 1 <= value <= 5:
                score = int(value)
                score_counts[score] += 1
                
                # raw_data
                raw_data.append({
                    **base_fields,
                    "score_numeric": score,
                    "score_label": get_score_label(score),
                    "value": score
                })
        
        # Si no hay datos, retornar placeholder
        if not score_counts:
            return {
                "processed_data": [{"label": "Sin datos", "value": 0}],
                "raw_data": []
            }
        
        # Processed data con labels descriptivos y orden numérico
        for score in sorted(score_counts.keys()):
            processed_data.append({
                "label": get_score_label(score),
                "value": score_counts[score],
                "score_numeric": score
            })
        
        return {
            "processed_data": processed_data,
            "raw_data": raw_data
        }
    
    def _process_product_frequency_top15(self, data_source: str) -> Dict[str, Any]:
        """
        Agregación: Top 15 productos más frecuentes
        Similar a top10 pero con 15 elementos (estándar NETLIFE)
        """
        processed_data = []
        raw_data = []
        product_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            productos_data = self._get_nested_value(record, data_source)
            
            if isinstance(productos_data, list):
                for producto_item in productos_data:
                    if isinstance(producto_item, dict):
                        # Extraer nombre del producto (múltiples campos posibles)
                        producto_name = (
                            producto_item.get("nombre_detectado") or
                            producto_item.get("producto_inferido") or
                            producto_item.get("frase_exacta") or
                            str(producto_item)
                        )
                        
                        if producto_name and producto_name not in ["", "None", "str"]:
                            product_counts[producto_name] += 1
                            
                            # raw_data
                            raw_data.append({
                                **base_fields,
                                "producto_name": producto_name,
                                "value": producto_name
                            })
        
        # Si no hay datos
        if not product_counts:
            return {
                "processed_data": [{"label": "Sin Productos", "value": 1}],
                "raw_data": []
            }
        
        # Top 15 productos
        for product, count in product_counts.most_common(15):
            processed_data.append({
                "label": product,
                "value": count,
                "producto_name": product
            })
        
        return {
            "processed_data": processed_data,
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 7: SATISFACCIÓN DEL CLIENTE
    # ===============================================================
    
    def _process_sentiment_distribution(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 13: DONUT - Distribución de Sentimientos
        Data source: sentimientos.sentimiento_cliente.sentimiento
        """
        processed_data = []
        raw_data = []
        
        sentiment_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            sentiment = self._get_nested_value(record, data_source)
            
            if isinstance(sentiment, str):
                sentiment_str = sentiment
            else:
                sentiment_str = "neutral"
            
            sentiment_counts[sentiment_str] += 1
            
            # raw_data
            raw_data.append({
                **base_fields,
                "value": sentiment_str
            })
        
        # Processed data - ORDEN FIJO: Positivo, Neutral, Negativo
        # Para coincidir con colores del catálogo: [verde, amarillo, rojo]
        orden_sentimientos = ["positivo", "neutral", "negativo"]
        
        for sent_key in orden_sentimientos:
            count = sentiment_counts.get(sent_key, 0)
            if count > 0:  # Solo agregar si hay datos
                processed_data.append({
                    "label": sent_key.capitalize(),
                    "value": count
                })
        
        # ✅ Normalizar a porcentajes que sumen exactamente 100.0%
        if processed_data:
            counts_list = [item["value"] for item in processed_data]
            percentages = adjust_percentages_to_100(counts_list, decimal_places=1)
            for i, item in enumerate(processed_data):
                item["value"] = percentages[i]
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Neutral", "value": 1}],
            "raw_data": raw_data
        }
    
    def _process_list_frequency_wordcloud(self, data_source: str) -> Dict[str, Any]:
        """
        Agregación genérica: WordCloud de frecuencia de listas O strings únicos
        Usada para: keywords de satisfacción/insatisfacción, razones no resolución, productos cross-selling
        """
        processed_data = []
        raw_data = []
        
        term_counts = Counter()
        
        # Mapeo de códigos a descripciones legibles (para razones de no resolución)
        razon_map = {
            "otro": "Otro",
            "cliente_desiste": "Cliente Desiste",
            "sin_stock": "Sin Stock",
            "producto_no_existe": "Producto No Existe",
            "fuera_horario": "Fuera de Horario",
            "precio_alto": "Precio Alto",
            "no_hay_receta": "No Hay Receta"
        }
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            terms_data = self._get_nested_value(record, data_source)
            
            # Manejar tanto listas como strings únicos
            if isinstance(terms_data, list):
                for term in terms_data:
                    if isinstance(term, str) and term.strip():
                        # Mapear código a descripción si existe
                        term_clean = term.strip()
                        term_display = razon_map.get(term_clean, term_clean.replace("_", " ").title())
                        term_counts[term_display] += 1
                        
                        # raw_data
                        raw_data.append({
                            **base_fields,
                            "value": term_display
                        })
            elif isinstance(terms_data, str) and terms_data.strip():
                # Caso de string único
                term_clean = terms_data.strip()
                term_display = razon_map.get(term_clean, term_clean.replace("_", " ").title())
                term_counts[term_display] += 1
                
                # raw_data
                raw_data.append({
                    **base_fields,
                    "value": term_display
                        })
        
        # Processed data - TOP 50 para wordcloud
        # Filtrar "Otro" si hay otras razones más específicas
        filtered_counts = term_counts.copy()
        if len(filtered_counts) > 1 and "Otro" in filtered_counts:
            # Si "Otro" domina (>50% del total), mantenerlo, sino reducir su peso
            total = sum(term_counts.values())
            if filtered_counts["Otro"] / total < 0.5:
                filtered_counts["Otro"] = max(1, filtered_counts["Otro"] // 3)  # Reducir peso
        
        for term, count in filtered_counts.most_common(50):
            processed_data.append({
                "label": term,
                "value": count,
                "weight": count
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Términos", "value": 1, "weight": 1}],
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 8: QUEJAS Y RECLAMOS
    # ===============================================================
    
    def _process_complaints_severity_stacked(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 17: BAR STACKED - Quejas por Categoría y Severidad
        Data source: complaints.queja.severidad
        
        IMPORTANTE: Devuelve CATEGORÍAS FIJAS que siempre se muestran,
        rellenando con 0 las que no tienen datos en el periodo filtrado.
        Esto evita que el gráfico "cambie" al aplicar filtros.
        """
        processed_data = []
        raw_data = []
        
        # CATEGORÍAS FIJAS - Siempre se devuelven, incluso si no hay datos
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
        category_severity = {}
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            
            # Extraer complaints.queja (dict, no list)
            complaints = self._get_nested_value(record, "complaints")
            if isinstance(complaints, dict):
                queja = complaints.get("queja", {})
                if isinstance(queja, dict):
                    severidad = queja.get("severidad")
                    categoria_rag = queja.get("categoria_rag", "")
                    
                    # Solo procesar si hay severidad
                    if severidad:
                        # Diccionario de unificación de categorías
                        CATEGORIA_UNIFICACION = {
                            # Actitud del personal
                            'actitud_asesor': 'Actitud Asesor',
                            'actitud_del_personal': 'Actitud Asesor',
                            'trato_grosero_asesor': 'Actitud Asesor',
                            # Conocimiento del asesor
                            'conocimiento_deficiente_asesor': 'Conocimiento Asesor',
                            'desconocimiento_asesor': 'Conocimiento Asesor',
                            'desinformación_asesor': 'Conocimiento Asesor',
                            # Precios
                            'precio_alto': 'Precio',
                            'aumento_precio': 'Precio',
                            # Atención
                            'atencion_deficiente': 'Atención Deficiente',
                            'lentitud_atencion': 'Atención Deficiente',
                            # Problemas técnicos
                            'falla_impresora': 'Problemas Técnicos',
                            'sistema_caido': 'Problemas Técnicos',
                            # Otros (mantener con capitalización)
                            'calidad_producto': 'Calidad Producto',
                            'producto_no_disponible': 'Producto No Disponible',
                            'promocion_no_aplicada': 'Promoción No Aplicada'
                        }
                        
                        # Normalizar y mapear categoría
                        if categoria_rag and isinstance(categoria_rag, str) and categoria_rag.strip():
                            # Limpiar y normalizar a lowercase con underscores
                            cat_normalizada = categoria_rag.strip().lower().replace(' ', '_')
                            # Aplicar mapeo de unificación
                            categoria = CATEGORIA_UNIFICACION.get(cat_normalizada, categoria_rag.strip().title())
                        else:
                            # OMITIR "Sin Categorizar" - no agregar al gráfico
                            continue
                        
                        if categoria not in category_severity:
                            category_severity[categoria] = Counter()
                        
                        category_severity[categoria][severidad] += 1
                        
                        # raw_data
                        raw_data.append({
                            **base_fields,
                            "value": f"{categoria}→{severidad}"  # Formato para stacked
                        })
        
        # Rellenar categorías faltantes con conteos de 0
        for categoria_fija in CATEGORIAS_FIJAS:
            if categoria_fija not in category_severity:
                category_severity[categoria_fija] = Counter()
        
        # Calcular porcentajes siguiendo guía del usuario
        # Primero calcular totales por categoría
        category_totals = {}
        for categoria, severities_dict in category_severity.items():
            category_totals[categoria] = sum(severities_dict.values())
        
        # Processed data - Formato stacked con porcentajes
        # Según diagnóstico: "leve", "moderada", "severa"
        severities = ["leve", "moderada", "severa"]
        for severidad in severities:
            serie_data = []
            # IMPORTANTE: Usar el orden fijo de categorías
            for categoria in CATEGORIAS_FIJAS:
                count = category_severity[categoria].get(severidad, 0)
                total = category_totals[categoria]
                # Convertir a porcentaje con 2 decimales
                percentage = round((count / total * 100), 2) if total > 0 else 0
                serie_data.append(percentage)  # ← Dentro del loop de categorías
            
            # Siempre agregar todas las series, incluso si son todo 0
            processed_data.append({
                "name": severidad.capitalize(),
                "data": serie_data
            })
        
        # Agregar categorías fijas como labels
        categories_list = CATEGORIAS_FIJAS
        
        return {
            "processed_data": {
                "series": processed_data if processed_data else [],
                "categories": categories_list
            },
            "raw_data": raw_data
        }
    
    # ===============================================================
    # CATEGORÍA 9: CUMPLIMIENTO DE PROTOCOLO
    # ===============================================================
    
    def _process_protocol_parameters_breakdown(self, data_source: str) -> Dict[str, Any]:
        """
        Gráfico 18: BAR - Desglose de Parámetros del Protocolo
        Data source: protocolo.evaluacion
        
        IMPORTANTE: Sigue la lógica de data_visualization_node.py
        - Calcula porcentaje SOBRE TOTAL DE CONVERSACIONES, no sobre apariciones del parámetro
        - Aplica factor de penalización (score_final / score_global)
        - Solo cuenta parámetros aplicables (na=False)
        """
        processed_data = []
        raw_data = []
        
        parametros_ponderado = {}
        
        # IMPORTANTE: Total de conversaciones (no de evaluaciones)
        total_conversaciones = len(self.data)
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            protocolo_data = self._get_nested_value(record, "protocolo")
            
            # CRÍTICO: Asegurar que TODAS las conversaciones se incluyan en raw_data
            # para que el conteo de conversaciones únicas sea correcto durante filtrado
            tiene_parametros_aplicables = False
            
            if isinstance(protocolo_data, dict):
                evaluacion = protocolo_data.get("evaluacion", [])
                score_final = protocolo_data.get("score_final", 100)
                score_global = protocolo_data.get("score_global", 100)
                
                # Factor de penalización GLOBAL (se aplica a todos los parámetros)
                factor_penalizacion = score_final / score_global if score_global > 0 else 1.0
                
                if isinstance(evaluacion, list):
                    for item in evaluacion:
                        if isinstance(item, dict):
                            parametro = item.get("parametro", "")
                            na = item.get("na", False)
                            valor = item.get("valor", 0)  # 0 o 1
                            
                            # Solo contar parámetros aplicables (na=False)
                            if parametro and not na:
                                tiene_parametros_aplicables = True
                                
                                if parametro not in parametros_ponderado:
                                    parametros_ponderado[parametro] = 0
                                
                                # Aplicar factor de penalización
                                # Si valor=1 pero factor=0.7, solo cuenta como 0.7
                                valor_ponderado = valor * factor_penalizacion
                                parametros_ponderado[parametro] += valor_ponderado
                                
                                # raw_data (score 0-100)
                                raw_data.append({
                                    **base_fields,
                                    "parametro": parametro,
                                    "valor_ponderado": valor_ponderado,
                                    "factor_penalizacion": factor_penalizacion,
                                    "value": valor_ponderado * 100
                                })
            
            # Si la conversación NO tiene parámetros aplicables, agregar un registro "marker"
            # para que se cuente en el denominador durante filtrado dinámico
            if not tiene_parametros_aplicables:
                raw_data.append({
                    **base_fields,
                    "parametro": "_sin_parametros_aplicables",  # Marker especial
                    "valor_ponderado": 0,
                    "factor_penalizacion": 0,
                    "value": 0
                })
        
        # ====================================================================
        # AGRUPACIÓN Y SIMPLIFICACIÓN DE PARÁMETROS
        # ====================================================================
        # Mapeo de parámetros individuales a categorías principales (máximo 8)
        PARAMETROS_AGRUPADOS = {
            # Grupo 1: Apertura y Saludo
            "apertura_verbal_saludo": "Saludo y Apertura",
            
            # Grupo 2: Actitud y Empatía
            "actitud_respetuosa": "Actitud Profesional",
            "cordialidad_y_empatia_sostenidas": "Actitud Profesional",
            
            # Grupo 3: Exploración de Necesidades
            "exploracion_y_confirmacion_necesidad": "Exploración de Necesidades",
            "confirmacion_de_comprension": "Exploración de Necesidades",
            
            # Grupo 4: Gestión de Producto
            "alternativas_o_transferencia_por_falta_stock": "Gestión de Productos",
            "validacion_productos_y_entrega_cambio": "Gestión de Productos",
            
            # Grupo 5: Beneficios y Promociones
            "beneficios_y_promociones_vigentes": "Promociones y Beneficios",
            "comunicacion_de_ahorro": "Promociones y Beneficios",
            
            # Grupo 6: Cross-Selling (unificar ambos)
            "cross_selling_sugerencia_complementos": "Sugerencia de Complementos",
            "cross_selling_complementario": "Sugerencia de Complementos",
            
            # Grupo 7: Comunicación Clara
            "lenguaje_accesible_sin_tecnicismos": "Comunicación Clara",
            "solicitud_identificacion": "Comunicación Clara",
            
            # Grupo 8: Cierre (unificar ambos)
            "cierre_apropiado_y_despedida": "Cierre y Despedida",
            "despedida_cierre": "Cierre y Despedida",
        }
        
        # Calcular porcentajes individuales primero, LUEGO agrupar
        parametros_porcentajes = {}
        for parametro, ponderado_si in parametros_ponderado.items():
            porcentaje_individual = (ponderado_si / total_conversaciones) * 100 if total_conversaciones > 0 else 0
            parametros_porcentajes[parametro] = porcentaje_individual
        
        # Agrupar parámetros (PROMEDIAR los porcentajes, no sumar)
        from collections import defaultdict
        parametros_agrupados = defaultdict(list)
        
        for parametro, porcentaje in parametros_porcentajes.items():
            # Obtener categoría agrupada
            categoria = PARAMETROS_AGRUPADOS.get(parametro, parametro.replace("_", " ").title())
            parametros_agrupados[categoria].append(porcentaje)
        
        # Processed data: PROMEDIAR los porcentajes de cada categoría
        umbral_minimo = 5.0  # 5% mínimo (en porcentaje, no en ponderado)
        
        for categoria in sorted(parametros_agrupados.keys()):
            porcentajes_grupo = parametros_agrupados[categoria]
            
            # PROMEDIO de los porcentajes del grupo
            porcentaje_promedio = sum(porcentajes_grupo) / len(porcentajes_grupo) if porcentajes_grupo else 0
            
            # FILTRO: Solo incluir categorías significativas (> 5%)
            if porcentaje_promedio > umbral_minimo:
                processed_data.append({
                    "label": categoria,
                    "value": round(porcentaje_promedio, 2),
                    "categoria": categoria
                })
        
        return {
            "processed_data": processed_data if processed_data else [{"label": "Sin Datos", "value": 0}],
            "raw_data": raw_data
        }
    
    def _process_string_frequency_wordcloud(self, data_source: str) -> Dict[str, Any]:
        """
        WordCloud de frecuencia de strings (productos, keywords, etc.)
        """
        processed_data = []
        raw_data = []
        
        word_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            source_data = self._get_nested_value(record, data_source)
            
            if isinstance(source_data, list):
                for item in source_data:
                    if isinstance(item, str):
                        word = item.strip().lower()
                        if word:
                            word_counts[word] += 1
                    elif isinstance(item, dict):
                        # Intentar extraer un campo de texto
                        text = item.get("nombre", item.get("text", item.get("palabra", "")))
                        if text:
                            word_counts[text.strip().lower()] += 1
            elif isinstance(source_data, str):
                word = source_data.strip().lower()
                if word:
                    word_counts[word] += 1
        
        # Processed data para WordCloud
        for word, freq in word_counts.most_common(50):  # Top 50 palabras
            processed_data.append({
                "word": word,
                "frequency": freq
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"word": "Sin Datos", "frequency": 1}],
            "raw_data": raw_data
        }
    
    def _process_string_frequency_wordcloud(self, data_source: str) -> Dict[str, Any]:
        """
        WordCloud genérico para frecuencia de strings
        Usado para: productos cross-selling, razones, etc.
        """
        processed_data = []
        raw_data = []
        
        string_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            value = self._get_nested_value(record, data_source)
            
            # Manejar listas de strings
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, str) and item.strip():
                        string_counts[item.strip()] += 1
                        # Agregar a raw_data
                        raw_data.append({
                            **base_fields,
                            "value": item.strip()
                        })
            # Manejar string directo
            elif isinstance(value, str) and value.strip():
                string_counts[value.strip()] += 1
                # Agregar a raw_data
                raw_data.append({
                    **base_fields,
                    "value": value.strip()
                })
        
        # Processed data para WordCloud
        for string, freq in string_counts.most_common(50):
            processed_data.append({
                "word": string,
                "frequency": freq
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"word": "Sin Datos", "frequency": 1}],
            "raw_data": raw_data
        }
    
    def _process_wordcloud_positive_sentiment_evidences(self, data_source: str) -> Dict[str, Any]:
        """
        WordCloud de evidencias de sentimientos positivos
        """
        processed_data = []
        raw_data = []
        
        word_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            
            # Buscar sentimientos positivos
            sentimientos = self._get_nested_value(record, "sentimientos_speakers")
            if isinstance(sentimientos, dict):
                sentimiento_cliente = sentimientos.get("sentimiento_cliente", {})
                if isinstance(sentimiento_cliente, dict):
                    sentimiento = sentimiento_cliente.get("sentimiento", "")
                    evidencia = sentimiento_cliente.get("evidencia", "")
                    
                    if sentimiento in ["positivo", "satisfecho"] and evidencia:
                        # Extraer palabras clave de la evidencia
                        words = evidencia.lower().split()
                        for word in words:
                            # Filtrar palabras cortas y comunes
                            if len(word) > 3 and word not in ["para", "esta", "tiene", "está", "muy"]:
                                word_counts[word] += 1
                                
                                # CRÍTICO: Agregar a raw_data para filtrado dinámico
                                raw_data.append({
                                    **base_fields,
                                    "value": word
                                })
        
        # Processed data para WordCloud
        for word, freq in word_counts.most_common(50):
            processed_data.append({
                "word": word,
                "frequency": freq
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"word": "Sin Datos", "frequency": 1}],
            "raw_data": raw_data
        }
    
    def _process_wordcloud_negative_sentiment_evidences(self, data_source: str) -> Dict[str, Any]:
        """
        WordCloud de evidencias de sentimientos negativos
        """
        processed_data = []
        raw_data = []
        
        word_counts = Counter()
        
        for record in self.data:
            base_fields = self._extract_base_fields(record)
            
            # Buscar sentimientos negativos
            sentimientos = self._get_nested_value(record, "sentimientos_speakers")
            if isinstance(sentimientos, dict):
                sentimiento_cliente = sentimientos.get("sentimiento_cliente", {})
                if isinstance(sentimiento_cliente, dict):
                    sentimiento = sentimiento_cliente.get("sentimiento", "")
                    evidencia = sentimiento_cliente.get("evidencia", "")
                    
                    if sentimiento in ["negativo", "insatisfecho"] and evidencia:
                        # Extraer palabras clave de la evidencia
                        words = evidencia.lower().split()
                        for word in words:
                            # Filtrar palabras cortas y comunes
                            if len(word) > 3 and word not in ["para", "esta", "tiene", "está", "muy"]:
                                word_counts[word] += 1
                                
                                # CRÍTICO: Agregar a raw_data para filtrado dinámico
                                raw_data.append({
                                    **base_fields,
                                    "value": word
                                })
        
        # Processed data para WordCloud
        for word, freq in word_counts.most_common(50):
            processed_data.append({
                "word": word,
                "frequency": freq
            })
        
        return {
            "processed_data": processed_data if processed_data else [{"word": "Sin Datos", "frequency": 1}],
            "raw_data": raw_data
        }


# ===============================================================
# FUNCIÓN DE UTILIDAD PARA TESTING
# ===============================================================

def test_processor():
    """Prueba el procesador con datos dummy"""
    dummy_data = [
        {
            "agencia_id": "AG001",
            "punto_id": "PT001",
            "fecha": "2025-11-01",
            "operador": "Farmacéutico 1",
            "coordinador": "Supervisor 1",
            "disponibilidad_productos": {
                "disponibilidad_general": "disponible",
                "productos_solicitados": [
                    {"nombre_producto": "Paracetamol 500mg"}
                ]
            },
            "tipo_interaccion": {"tipo": "venta"},
            "sentimientos": {"sentimiento_cliente": {"sentimiento": "positivo"}}
        }
    ]
    
    processor = FixedApexChartsDataProcessor(dummy_data)
    
    # Test agregación
    chart_config = {
        "data_source": "disponibilidad_productos.disponibilidad_general",
        "aggregation": "product_availability_distribution"
    }
    
    result = processor.process_data_for_chart(chart_config)
    
    print("✅ Test completado:")
    print(f"   Processed data: {result['processed_data']}")
    print(f"   Raw data: {result['raw_data']}")


if __name__ == "__main__":
    test_processor()
