#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHARTS UPDATER - FARMAMIA
=========================
Actualiza los charts de Farmamia con datos reales de la colección analyses
y los guarda en la colección charts de MongoDB.

Copiado desde: scripts/populate_charts_farmamia.py
Uso: Llamado desde mongo_persist.py después de persistir análisis
"""

import sys
import os
from datetime import datetime, timedelta
from pymongo import MongoClient
from bson import ObjectId
import uuid
import json
import traceback
import logging

logger = logging.getLogger(__name__)

# Agregar directorio utils al path para imports locales
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'utils')))

# Configuración - MongoDB Farmamia
CONFIG = {
    "mongo_uri": "mongodb://development:development@ear-farmamia-mongodb-headless.ear-farmamia:27017/development?authSource=development",
    "db_name": "development",
    "client_id": "dbad817e-3761-40b9-99e4-27fca4224076"  # UUID de Farmamia
}

class FarmamiaChartsPopulator:
    """Poblador de charts de Farmamia con catálogo oficial y data processor"""
    
    def __init__(self):
        self.db = None
        self.charts_catalog = None
        self.data_processor = None
        self.extras = None
        self.client_oid = None  # Cache del ObjectId del cliente
        self.stats = {'created': 0, 'errors': 0, 'processed': 0}
        
    def connect_mongodb(self):
        """Conectar a MongoDB"""
        try:
            self.client = MongoClient(CONFIG["mongo_uri"], serverSelectionTimeoutMS=10000)
            self.client.admin.command('ping')
            self.db = self.client[CONFIG["db_name"]]
            print(f"✅ Conectado a MongoDB: {CONFIG['db_name']}")
            return True
        except Exception as e:
            print(f"❌ Error conectando a MongoDB: {e}")
            return False
    
    def load_official_catalog(self):
        """Cargar catálogo oficial de Farmamia CON categorías"""
        try:
            print("🎨 CARGANDO CATÁLOGO OFICIAL DE FARMAMIA...")
            
            # Importar desde graph/utils/ (archivos copiados localmente)
            from graph.utils.chart_catalog import (
                CHART_CATALOG_FIXED,
                ChartType,
                ChartCategory,
                FARMAMIA_COLORS
            )
            logger.info("✅ chart_catalog cargado desde graph/utils/")
            
            # Crear diccionario completo con categorías
            charts_with_categories = {}
            
            for category_key, category_data in CHART_CATALOG_FIXED.items():
                category_enum = category_data.get('category')
                category_name = category_enum.value if hasattr(category_enum, 'value') else str(category_enum)
                
                charts_in_category = category_data.get('charts', {})
                
                for chart_id, chart_config in charts_in_category.items():
                    complete_config = chart_config.copy()
                    complete_config['category'] = category_name
                    charts_with_categories[chart_id] = complete_config
            
            self.charts_catalog = charts_with_categories
            self.extras = {
                'FARMAMIA_COLORS': FARMAMIA_COLORS,
                'ChartType': ChartType,
                'ChartCategory': ChartCategory
            }
            
            print(f"✅ Catálogo cargado: {len(self.charts_catalog)} charts con categorías")
            
            # Validar que todos tienen categoría
            charts_without_category = [
                chart_id for chart_id, config in self.charts_catalog.items()
                if 'category' not in config or not config['category']
            ]
            
            if charts_without_category:
                print(f"❌ FATAL: Charts sin categoría: {charts_without_category}")
                return False
            
            print(f"✅ Validación: Todos los charts tienen categoría")
            return True
            
        except Exception as e:
            print(f"❌ Error cargando catálogo: {e}")
            print(f"💡 Traceback: {traceback.format_exc()}")
            return False
    
    def get_client_oid(self):
        """Obtener ObjectId del cliente desde UUID (con cache)"""
        if self.client_oid:
            return self.client_oid
        
        client_doc = self.db.clients.find_one({"uuid": CONFIG["client_id"]})
        if not client_doc:
            print(f"❌ Cliente no encontrado: {CONFIG['client_id']}")
            return None
        
        self.client_oid = client_doc["_id"]
        print(f"✅ Cliente encontrado: {client_doc.get('name', 'Sin nombre')} (ObjectId: {self.client_oid})")
        return self.client_oid
    
    def get_analyses_data(self, filters=None):
        """Obtener datos de analyses y convertir a formato list[dict]"""
        query = {}
        
        # Buscar cliente por UUID
        client_oid = self.get_client_oid()
        if not client_oid:
            return []
        
        # Filtrar por clientId
        query['clientId'] = client_oid
        
        if filters:
            if 'fecha_inicio' in filters and 'fecha_fin' in filters:
                # FIX: Incluir todo el día hasta 23:59:59
                query['analyzedAt'] = {
                    '$gte': datetime.strptime(filters['fecha_inicio'], '%Y-%m-%d'),
                    '$lte': datetime.strptime(filters['fecha_fin'] + ' 23:59:59', '%Y-%m-%d %H:%M:%S')
                }
        
        # Obtener documentos y convertir ObjectIds a strings
        raw_docs = list(self.db.analyses.find(query))
        
        # Convertir a formato compatible con data_processor
        converted_docs = []
        for doc in raw_docs:
            converted = {}
            for key, value in doc.items():
                if isinstance(value, ObjectId):
                    converted[key] = str(value)
                elif isinstance(value, datetime):
                    converted[key] = value.strftime('%Y-%m-%d')
                else:
                    converted[key] = value
            
            # CRÍTICO: Preservar campos originales para conversation_id
            # data_processor busca: conversationId, recordingId, _id
            # Estos ya están en converted (como strings si eran ObjectId)
            
            # Agregar campos adicionales necesarios para filtrado
            converted['agencia_id'] = str(doc.get('agencyId', ''))
            converted['punto_id'] = str(doc.get('pointId', ''))
            converted['fecha'] = doc.get('analyzedAt').strftime('%Y-%m-%d') if doc.get('analyzedAt') else ''
            converted['operador'] = doc.get('operador', 'NO IDENTIFICADO')
            converted['coordinador'] = doc.get('coordinador', 'NO IDENTIFICADO')
            
            converted_docs.append(converted)
        
        return converted_docs
    
    def process_chart_data(self, chart_config, filters=None):
        """
        Procesar datos usando el FixedApexChartsDataProcessor oficial
        con todas las mejores prácticas implementadas
        """
        try:
            # Obtener datos de MongoDB
            data = self.get_analyses_data(filters)
            
            if not data:
                print(f"⚠️ No hay datos en analyses para procesar")
                return None
            
            # Importar el procesador oficial con mejores prácticas
            from graph.utils.data_processor import FixedApexChartsDataProcessor
            
            # Crear instancia del procesador con los datos
            processor = FixedApexChartsDataProcessor(data)
            
            # Procesar usando el método oficial
            result = processor.process_data_for_chart(chart_config)
            
            if not result:
                print(f"⚠️ Procesador retornó None")
                return None
            
            # El procesador retorna {"processed_data": [...], "raw_data": [...]}
            processed_data = result.get('processed_data', [])
            raw_data = result.get('raw_data', [])
            
            if not processed_data:
                print(f"⚠️ processed_data está vacío")
                return None
            
            # Manejar formato especial para stacked bar charts
            if isinstance(processed_data, dict) and 'series' in processed_data:
                # Es un gráfico stacked (bar_stacked_severidad_quejas)
                return {
                    'labels': processed_data.get('categories', []),
                    'values': processed_data.get('series', []),
                    'total': sum(sum(s.get('data', [])) for s in processed_data.get('series', [])),
                    'raw_data': raw_data,
                    'processed_data_full': processed_data,
                    'is_stacked': True
                }
            
            # Convertir a formato compatible con el resto del script
            # El processed_data viene como [{"label": "...", "value": ...}]
            labels = []
            values = []
            
            for item in processed_data:
                if isinstance(item, dict):
                    label = item.get('label', item.get('text', item.get('word', '')))
                    value = item.get('value', item.get('frequency', item.get('weight', 0)))
                    labels.append(label)
                    values.append(value)
                elif isinstance(item, str):
                    # Fallback si es un string
                    labels.append(item)
                    values.append(1)
            
            return {
                'labels': labels,
                'values': values,
                'total': sum(values) if values else 0,
                'raw_data': raw_data,
                'processed_data_full': processed_data  # Mantener datos completos
            }
            
        except Exception as e:
            print(f"❌ Error procesando datos para chart: {e}")
            print(f"💡 Traceback: {traceback.format_exc()}")
            return None
    
    def create_apex_config(self, chart_id, chart_config, processed_data):
        """Crear configuración ApexCharts"""
        if not processed_data:
            return None
        
        chart_type = chart_config['type']
        chart_type_str = chart_type.value if hasattr(chart_type, 'value') else str(chart_type)
        title = chart_config.get('title', chart_id)
        
        apex_config = {
            "chart": {"type": chart_type_str, "height": 400, "toolbar": {"show": True}},
            "title": {"text": title},
            "dataLabels": {"enabled": True}
        }
        
        # Obtener configuración específica del catálogo
        catalog_config = chart_config.get('config', {})
        
        # Manejar stacked bar chart (severidad de quejas)
        if processed_data.get('is_stacked'):
            apex_config.update({
                "series": processed_data['values'],  # Ya viene en formato correcto con series
                "xaxis": {
                    "categories": processed_data['labels'],
                    "title": catalog_config.get('xaxis', {}).get('title', {})
                },
                "chart": {
                    "type": "bar",
                    "height": catalog_config.get('chart', {}).get('height', 450),
                    "stacked": True
                },
                "plotOptions": catalog_config.get('plotOptions', {"bar": {"horizontal": True}}),
                "yaxis": catalog_config.get('yaxis', {}),
                "legend": catalog_config.get('legend', {"position": "top"})
            })
            
            # Copiar colores y dataLabels del catálogo
            if 'colors' in catalog_config:
                apex_config['colors'] = catalog_config['colors']
            if 'dataLabels' in catalog_config:
                apex_config['dataLabels'] = catalog_config['dataLabels']
                
        elif chart_type_str in ['bar', 'line']:
            series_name = "Proporción" if 'frequency' in chart_config.get('aggregation', '') else "Frecuencia"
            
            apex_config.update({
                "series": [{"name": series_name, "data": processed_data['values']}],
                "xaxis": {
                    "categories": processed_data['labels'],
                    "title": catalog_config.get('xaxis', {}).get('title', {})
                },
                "yaxis": {
                    "title": catalog_config.get('yaxis', {}).get('title', {"text": "Cantidad"})
                }
            })
            
            # Aplicar configuración de barras horizontales si existe
            if catalog_config.get('plotOptions', {}).get('bar', {}).get('horizontal'):
                apex_config['plotOptions'] = catalog_config['plotOptions']
            
            # Copiar dataLabels del catálogo si existen
            if 'dataLabels' in catalog_config:
                apex_config['dataLabels'] = catalog_config['dataLabels']
        
        elif chart_type_str in ['pie', 'donut']:
            apex_config.update({
                "series": processed_data['values'],
                "labels": processed_data['labels'],
                "legend": catalog_config.get('legend', {"position": "bottom"})
            })
            
            if chart_type_str == 'donut':
                apex_config['plotOptions'] = catalog_config.get('plotOptions', {
                    "pie": {"donut": {"size": "50%"}}
                })
            
            # CRÍTICO: Copiar dataLabels del catálogo para pie/donut
            if 'dataLabels' in catalog_config:
                apex_config['dataLabels'] = catalog_config['dataLabels']
        
        elif chart_type_str == 'wordcloud':
            apex_config.update({
                "series": [{"name": "Frecuencia", "data": processed_data['values']}],
                "labels": processed_data['labels'],
                "wordcloud_data": [
                    {"text": label, "value": value} 
                    for label, value in zip(processed_data['labels'], processed_data['values'])
                ],
                "wordcloud": catalog_config.get('wordcloud', {
                    "rotateRatio": 0,
                    "colors": ["#00a651", "#0066cc", "#28a745"]
                })
            })
        
        # Aplicar colores del catálogo
        if 'colors' in catalog_config:
            apex_config['colors'] = catalog_config['colors']
        
        # Copiar annotations del catálogo (para líneas de objetivo y promedio)
        if 'annotations' in catalog_config:
            apex_config['annotations'] = catalog_config['annotations']
            
            # Reemplazar "calculated" con el promedio real de los datos
            if 'xaxis' in apex_config['annotations']:
                # Obtener los datos de la serie
                if 'series' in apex_config and isinstance(apex_config['series'], list) and len(apex_config['series']) > 0:
                    data_values = apex_config['series'][0].get('data', [])
                    if data_values:
                        promedio = sum(data_values) / len(data_values)
                        
                        # Buscar y reemplazar "calculated"
                        for annotation in apex_config['annotations']['xaxis']:
                            if isinstance(annotation, dict) and annotation.get('x') == 'calculated':
                                annotation['x'] = round(promedio, 2)
                                # Actualizar también el texto del label
                                if 'label' in annotation and 'text' in annotation['label']:
                                    annotation['label']['text'] = f"Promedio: {promedio:.1f}%"
        
        # Copiar grid del catálogo
        if 'grid' in catalog_config:
            apex_config['grid'] = catalog_config['grid']
        
        # Copiar legend del catálogo (para sobrescribir el default)
        if 'legend' in catalog_config and chart_type_str not in ['pie', 'donut']:
            apex_config['legend'] = catalog_config['legend']
        
        return apex_config
    
    def create_chart_document(self, chart_id, chart_config, filters=None):
        """Crear documento de chart usando el data processor oficial"""
        try:
            # Validación estricta
            if 'category' not in chart_config:
                print(f"❌ FATAL: Chart {chart_id} sin categoría")
                return None
            
            category = chart_config['category']
            if not category or category.strip() == '':
                print(f"❌ FATAL: Chart {chart_id} con categoría vacía")
                return None
            
            # Obtener ObjectId del cliente
            client_oid = self.get_client_oid()
            if not client_oid:
                print(f"❌ No se pudo obtener ObjectId del cliente")
                return None
            
            # Procesar datos usando el procesador oficial
            processed_data = self.process_chart_data(chart_config, filters)
            if not processed_data:
                print(f"⚠️ Sin datos para {chart_id}")
                return None
            
            # Crear config ApexCharts
            apex_config = self.create_apex_config(chart_id, chart_config, processed_data)
            if not apex_config:
                print(f"❌ Error config ApexCharts: {chart_id}")
                return None
            
            # Obtener el tipo de chart
            chart_type = chart_config['type']
            chart_type_str = chart_type.value if hasattr(chart_type, 'value') else str(chart_type)
            
            now = datetime.now()
            doc = {
                # ============================================
                # CAMPOS REQUERIDOS POR SCHEMA DE MONGODB
                # ============================================
                "clientId": client_oid,                    # ObjectId (requerido)
                "categoryCode": category,                   # string (requerido)
                "chartType": chart_type_str,               # string (requerido)
                
                # ============================================
                # CAMPOS ADICIONALES DE LA API
                # ============================================
                "chart_id": chart_id,
                "chart_uuid": str(uuid.uuid4()),
                "chart_type": chart_type_str,              # Mantener para compatibilidad con API
                "category": category,                       # Mantener para compatibilidad con API
                "title": chart_config.get('title', f'Chart {chart_id}'),
                "description": chart_config.get('description', f'Gráfico {chart_id} con datos reales'),
                
                "filters": filters or {
                    "client_id": CONFIG["client_id"],
                    "agencia_id": None,
                    "punto_id": None,
                    "fecha_inicio": None,  # Se calcula automáticamente en populate_all_charts
                    "fecha_fin": None,      # Se calcula automáticamente en populate_all_charts
                    "operador": "TODOS",
                    "coordinador": "TODOS",
                    "periodo": None
                },
                
                "apex_config": apex_config,
                
                # Datos granulares para filtrado dinámico
                "raw_data": processed_data.get('raw_data', []),
                
                "data_summary": {
                    "total_records": int(processed_data.get('total', 0)),  # ← Convertir a int
                    "processed_records": int(processed_data.get('total', 0)),  # ← Convertir a int
                    "date_range": {"start": "2025-10-23", "end": "2025-10-30"},
                    "aggregation_type": chart_config.get('aggregation', 'list_frequency'),
                    "data_source": chart_config.get('data_source', 'analyses'),
                    "periodo": None,
                    "filter_applied": False,
                    "total_records_filtered": 0
                },
                
                "metadata": {
                    "generated_at": now,
                    "data_version": "v1.0-farmamia",
                    "generator_version": "farmamia-1.0.0",
                    "status": "active",
                    "last_updated": now,
                    "expires_at": now + timedelta(days=30),
                    "tags": ["farmamia", "octubre_2025", "real_data", category]
                }
            }
            
            self.stats['processed'] += 1
            return doc
            
        except Exception as e:
            print(f"❌ Error creando documento {chart_id}: {e}")
            print(f"💡 Traceback: {traceback.format_exc()}")
            self.stats['errors'] += 1
            return None
    
    def get_date_range_from_mongodb(self):
        """
        Calcula automáticamente el rango de fechas desde MongoDB
        """
        client_oid = self.get_client_oid()
        
        pipeline = [
            {"$match": {"clientId": client_oid}},
            {"$group": {
                "_id": None,
                "min_date": {"$min": "$analyzedAt"},
                "max_date": {"$max": "$analyzedAt"}
            }}
        ]
        
        result = list(self.db.analyses.aggregate(pipeline))
        
        if result and result[0].get("min_date") and result[0].get("max_date"):
            min_date = result[0]["min_date"].strftime("%Y-%m-%d")
            max_date = result[0]["max_date"].strftime("%Y-%m-%d")
            print(f"📅 Rango de fechas detectado automáticamente:")
            print(f"   Desde: {min_date}")
            print(f"   Hasta: {max_date}")
            print()
            return min_date, max_date
        else:
            # Fallback si no hay datos
            print("⚠️  No se encontraron datos, usando rango por defecto")
            return "2025-01-01", "2025-12-31"
    
    def populate_all_charts(self):
        """Poblar todos los charts"""
        print(f"🚀 POBLANDO CHARTS DE FARMAMIA CON DATA PROCESSOR OFICIAL")
        print(f"=" * 70)
        print(f"📊 Charts a procesar: {len(self.charts_catalog)}")
        
        # Obtener ObjectId del cliente
        client_oid = self.get_client_oid()
        if not client_oid:
            print(f"❌ No se pudo obtener ObjectId del cliente")
            return False
        
        # Obtener rango de fechas automáticamente desde MongoDB
        fecha_inicio, fecha_fin = self.get_date_range_from_mongodb()
        
        # Eliminar charts existentes (usando clientId como ObjectId)
        deleted = self.db.charts.delete_many({"clientId": client_oid})
        print(f"🗑️ Charts eliminados: {deleted.deleted_count}")
        
        # Generar documentos
        docs_to_insert = []
        filters = {
            "client_id": CONFIG["client_id"],
            "agencia_id": None,
            "punto_id": None,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin,
            "operador": "TODOS",
            "coordinador": "TODOS",
            "periodo": None
        }
        
        print(f"\n📈 PROCESANDO CON MEJORES PRÁCTICAS:")
        for chart_id, chart_config in self.charts_catalog.items():
            print(f"\n   🔄 Procesando: {chart_id}")
            doc = self.create_chart_document(chart_id, chart_config, filters)
            
            if doc:
                docs_to_insert.append(doc)
                category = doc['category']
                total_records = doc['data_summary']['total_records']
                series_count = len(doc['apex_config'].get('series', []))
                labels_count = len(doc['apex_config'].get('labels', []))
                print(f"      ✅ {chart_id}")
                print(f"         Categoría: {category}")
                print(f"         Registros: {total_records}")
                print(f"         Series: {series_count}, Labels: {labels_count}")
            else:
                print(f"      ❌ {chart_id} → ERROR")
        
        # Insertar en MongoDB
        if docs_to_insert:
            try:
                result = self.db.charts.insert_many(docs_to_insert)
                self.stats['created'] = len(result.inserted_ids)
                
                print(f"\n" + "="*70)
                print(f"🎉 POBLACIÓN COMPLETADA")
                print(f"=" * 70)
                print(f"   ✅ Charts creados: {self.stats['created']}")
                print(f"   📊 Charts procesados: {self.stats['processed']}")
                print(f"   ❌ Errores: {self.stats['errors']}")
                
                # Verificar resultado
                final_count = self.db.charts.count_documents({"clientId": client_oid})
                
                print(f"\n🎯 VERIFICACIÓN:")
                print(f"   📊 Total charts en MongoDB: {final_count}")
                
                # Mostrar categorías finales
                categories = list(self.db.charts.distinct("category", {"clientId": client_oid}))
                print(f"   📂 Categorías: {len(categories)}")
                for category in sorted(categories):
                    count = self.db.charts.count_documents({
                        "clientId": client_oid,
                        "category": category
                    })
                    print(f"      • {category}: {count} charts")
                
                # Verificar que los charts tienen datos
                print(f"\n📊 VALIDACIÓN DE DATOS:")
                charts_with_data = self.db.charts.count_documents({
                    "clientId": client_oid,
                    "data_summary.total_records": {"$gt": 0}
                })
                charts_with_series = self.db.charts.count_documents({
                    "clientId": client_oid,
                    "apex_config.series": {"$ne": []}
                })
                
                print(f"   ✅ Charts con datos: {charts_with_data}/{final_count}")
                print(f"   ✅ Charts con series: {charts_with_series}/{final_count}")
                
                return True
                
            except Exception as e:
                print(f"❌ Error insertando: {e}")
                print(f"💡 Traceback: {traceback.format_exc()}")
                return False
        else:
            print("❌ No se generaron charts válidos")
            return False
    
    def run(self):
        """Ejecutar población completa"""
        print("=" * 70)
        print("🚀 POPULATE CHARTS FARMAMIA")
        print("📦 Usando FixedApexChartsDataProcessor con mejores prácticas")
        print("=" * 70)
        
        # Conectar
        if not self.connect_mongodb():
            return False
        
        # Cargar catálogo
        if not self.load_official_catalog():
            return False
        
        # Poblar charts
        success = self.populate_all_charts()
        
        # Cerrar conexión
        if hasattr(self, 'client'):
            self.client.close()
        
        if success:
            print(f"\n" + "="*70)
            print(f"🎉 ¡POBLACIÓN EXITOSA!")
            print(f"="*70)
            print(f"✅ Charts de Farmamia poblados correctamente")
            print(f"✅ Usando data_processor.py con mejores prácticas:")
            print(f"   • Priorización de SKU sobre ASR")
            print(f"   • Validación robusta de tipos")
            print(f"   • Manejo de datos vacíos")
            print(f"   • Normalización de valores")
            print(f"\n📌 Siguiente paso:")
            print(f"   Ejecuta: curl http://localhost:8001/charts?client_id={CONFIG['client_id']}")
            print(f"="*70)
        else:
            print(f"\n❌ Error en la población")
        
        return success

def main():
    """Función principal"""
    populator = FarmamiaChartsPopulator()
    return populator.run()

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
