
# ===============================================================
# IMPORTS CON MANEJO DE DEPENDENCIAS OPCIONALES
# ===============================================================

import pandas as pd
import numpy as np
import itertools
import json
import warnings
import os
import re
import string
from collections import Counter
from datetime import datetime
import base64
from io import BytesIO
import logging

# Imports opcionales para visualizaciones
VISUALIZATION_AVAILABLE = True
MISSING_DEPENDENCIES = []

try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    import plotly.express as px
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
except ImportError as e:
    VISUALIZATION_AVAILABLE = False
    MISSING_DEPENDENCIES.append(f"Plotly/Matplotlib: {str(e)}")

try:
    from wordcloud import WordCloud
    WORDCLOUD_AVAILABLE = True
except ImportError as e:
    WORDCLOUD_AVAILABLE = False
    MISSING_DEPENDENCIES.append(f"WordCloud: {str(e)}")

# ReportLab imports para PDF
PDF_AVAILABLE = True
try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.colors import HexColor, black, white, blue, red, green
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
    from reportlab.graphics.shapes import Drawing, Rect, Line
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.piecharts import Pie
    from reportlab.graphics.charts.linecharts import HorizontalLineChart
    from reportlab.pdfgen import canvas
except ImportError as e:
    PDF_AVAILABLE = False
    MISSING_DEPENDENCIES.append(f"ReportLab: {str(e)}")

from typing import Dict, Any, List
from graph.state import FarmamiaProcessingState, PipelineMetrics, get_file_size_mb

warnings.filterwarnings("ignore")

# Configurar matplotlib/seaborn solo si están disponibles
if VISUALIZATION_AVAILABLE:
    plt.style.use("default")
    sns.set_palette("husl")

logger = logging.getLogger(__name__)

# ===============================================================
# CONFIGURACIÓN DE COLORES
# ===============================================================
# NOTA: NETLIFE_COLORS han sido movidos al archivo config para hacer 
# el sistema completamente config-driven

# ===============================================================
# UTILIDADES DE PARSING JSON
# ===============================================================

def parse_json_seguro(x):
    """Parse JSON de forma segura"""
    if pd.isna(x) or x in ('', 'None', None):
        return {}
    if isinstance(x, dict):
        return x
    try:
        return json.loads(x)
    except:
        try:
            return eval(x)
        except:
            return {}

def safe_bool_conversion(value):
    """Convierte un valor a booleano de forma segura"""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.lower() in ['true', '1', 'yes', 'sí', 'verdadero']
    return False

def safe_series_bool_conversion(series):
    """Convierte una serie de pandas a booleanos de forma segura"""
    if series.empty:
        return pd.Series([False])
    return series.apply(safe_bool_conversion)

def filter_valid_values(values_list):
    """Filtra valores válidos eliminando NA, vacíos y valores no válidos"""
    if not values_list:
        return []
    
    valid_values = []
    for value in values_list:
        if value is not None and value != '' and value != 'N/A' and value != 'NA' and \
           value != 'ninguna' and value != 'ninguno' and str(value).strip() != '' and \
           not pd.isna(value):
            valid_values.append(str(value).strip())
    
    return valid_values

def extraer_listas_de_json(df, columna_json, campo_lista):
    """Extrae listas anidadas de campos JSON"""
    todas_listas = []
    for _, row in df.iterrows():
        data = parse_json_seguro(row[columna_json])
        if isinstance(data, dict) and campo_lista in data:
            lista = data[campo_lista]
            if isinstance(lista, list):
                todas_listas.extend(lista)
    return todas_listas

# ===============================================================
# FUNCIONES DE VISUALIZACIÓN POR CATEGORÍA
# ===============================================================

class FarmamiaDataVisualizer:
    """Clase principal para generar visualizaciones de datos de Farmamia"""
    
    def __init__(self, df: pd.DataFrame, config: Dict):
        self.df = df
        self.config = config
        self.colors = config.get("visualization_config", {}).get("colors", {})
        self.visualizations = {}
        self.metrics_summary = {}
        
    def generar_todas_visualizaciones(self):
        """Genera todas las visualizaciones para todas las categorías"""
        logger.info("🎨 Iniciando generación de visualizaciones...")
        
        # Identificar columnas de análisis JSON - FARMAMIA
        columnas_analisis = [col for col in self.df.columns if col in [
            'productos', 'need_resolution', 'sale_consultation', 'no_purchase_reason',
            'cross_selling', 'complaints', 'sentimientos_speakers', 'promotions', 'protocolo'
        ]]
        
        logger.info(f"📊 Columnas de análisis detectadas: {len(columnas_analisis)}")
        
        # Generar visualizaciones por categoría
        for columna in columnas_analisis:
            categoria = self._identificar_categoria(columna)
            logger.info(f"📈 Generando visualizaciones para: {categoria}")
            
            try:
                # === VISUALIZACIONES FARMAMIA (ORDEN CORRECTO) ===
                if 'productos' in columna.lower():
                    # 1. Disponibilidad de Productos
                    self._visualizar_top_productos_solicitados(columna)  # Gráfico 2 (Top 10 Productos Solicitados)
                elif 'need_resolution' in columna.lower():
                    # 2. Resolución de Necesidades
                    self._visualizar_resolucion_necesidades(columna)  # Gráfico 3 (Donut)
                    self._visualizar_wordcloud_no_resolucion(columna)  # Gráfico 4 (WordCloud)
                elif 'sale_consultation' in columna.lower():
                    # 3. Tipo de Interacción
                    self._visualizar_tipo_interaccion(columna)  # Gráfico 5 (Solo Consulta unificado)
                    # Gráfico 6 (Tasa de Conversión) - ELIMINADO
                elif 'cross_selling' in columna.lower():
                    # 5. Cross-Selling
                    self._visualizar_cross_selling_farmamia(columna)  # Gráfico 9 (Donut)
                elif 'promotions' in columna.lower():
                    # 6. Promociones y Ofertas
                    self._visualizar_tipo_promociones(columna)  # Gráfico 12 (PRIMERO)
                    self._visualizar_iniciativa_promociones(columna)  # Gráfico 11 (SEGUNDO)
                elif 'sentimientos_speakers' in columna.lower():
                    # 7. Satisfacción del Cliente
                    self._visualizar_sentimientos_farmamia(columna)  # Gráfico 13 (Donut)
                elif 'complaints' in columna.lower():
                    # 8. Quejas y Reclamos
                    self._visualizar_severidad_quejas(columna)  # Gráfico 15 (Cruzado: Categorías x Severidad)
                elif 'protocolo' in columna.lower():
                    # 9. Cumplimiento de Protocolo
                    self._visualizar_protocolo_farmamia(columna)  # Gráfico 17 (Sankey con porcentajes)
                else:
                    logger.info(f"⚠️ Columna {columna} sin visualización específica")
                    
            except Exception as e:
                logger.error(f"❌ Error generando visualizaciones para {columna}: {str(e)}")
                continue
        
        # === VISUALIZACIONES ESPECIALES (combinan múltiples campos) ===
        try:
            # 4. Ventas Perdidas
            # Gráfico 7 (Serie Tiempo) - ELIMINADO
            if 'productos' in self.df.columns:
                self._visualizar_productos_farmamia('productos')  # Gráfico 8 (Top 10 Productos Venta Perdida)
            
            # 5. Cross-Selling (wordcloud adicional)
            self._visualizar_wordcloud_productos_crossselling()  # Gráfico 10
            
            # 7. Satisfacción del Cliente (wordclouds adicionales)
            self._visualizar_wordcloud_satisfaccion()  # NUEVO: WordCloud Satisfacción
            self._visualizar_wordcloud_insatisfaccion()  # Gráfico 14
            
            # 9. Cumplimiento de Protocolo - Solo Sankey con porcentajes
            # Gráfico 18 (Cumplimiento por Parámetro) - ELIMINADO
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones especiales: {str(e)}")
        
        logger.info(f"✅ Generadas {len(self.visualizations)} visualizaciones")
        return self.visualizations
    
    def _identificar_categoria(self, columna):
        """Identifica la categoría basándose en el nombre de la columna"""
        categorias = {
            'productos': 'Productos',
            'resolucion_problemas': 'Resolución de Problemas', 
            'protocolo': 'Protocolo',
            'predisposicion': 'Predisposición',
            'keywords_satisfaccion': 'Keywords Satisfacción',
            'evolucion_sentimiento': 'Evolución Sentimiento',
            'empatia': 'Empatía',
            'sentimientos_speakers': 'Sentimientos Speakers',
            'tiempo_resolucion': 'Tiempo Resolución',
            'cancelacion_retencion': 'Cancelación y Retención',

        }
        
        for key, value in categorias.items():
            if key in columna.lower():
                return value
        return columna.replace('_', ' ').title()

    # ===============================================================
    # FUNCIONES DE VISUALIZACIÓN FARMAMIA (9 GRÁFICOS + 2 PROTOCOLO)
    # ===============================================================
    # HARMONY V2 MIGRATION NOTES:
    # - Gráficos 1-9: Ya implementados (algunos usan JSON legacy)
    # - Nuevos gráficos de protocolo:
    #   * Gráfico 10: Distribución de Scores de Protocolo (histogram)
    #   * Gráfico 11: Cumplimiento por Parámetro del Protocolo (bar chart)
    # - Columnas expandidas disponibles en DataFrame:
    #   * Protocolo_ScoreFinal, Protocolo_ScoreGlobal, Protocolo_Penalizaciones
    #   * Proto_AperturaVerbalSaludo, Proto_ActitudRespetuosa, etc. (10 params)
    #   * Sentimiento_Cliente, Sentimiento_Asesor
    #   * TipoInteraccion, NecesidadResuelta, CrossSelling_Ocurrio, etc.
    # ===============================================================
    
    def _visualizar_sentimientos_farmamia(self, columna):
        """
        Gráfico 1 y 3: Frecuencia de Satisfacción del Cliente y Cordialidad del Cajero
        Genera 2 gráficos bar separados
        """
        visualizations = []
        
        try:
            # Extraer sentimientos de cliente y asesor
            sentimientos_cliente = []
            sentimientos_asesor = []
            
            # HARMONY V2: sentimiento_cliente con campo 'sentimiento' (no 'sentimiento_predominante')
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict):
                    # Cliente - HARMONY V2
                    cliente = data.get('sentimiento_cliente', {})
                    if isinstance(cliente, dict):
                        # Campo correcto: 'sentimiento' (no 'valor')
                        sent_cli = cliente.get('sentimiento', '')
                        if sent_cli and sent_cli != '':
                            sentimientos_cliente.append(sent_cli)
                    
                    # Asesor - NO DISPONIBLE EN HARMONY V2
                    # (requiere prompt adicional para sentimiento de asesor)
            
            # Gráfico 13: Frecuencia de Satisfacción del Cliente (Donut Chart)
            if sentimientos_cliente:
                df_cliente = pd.DataFrame({'Sentimiento': sentimientos_cliente})
                conteo_cliente = df_cliente['Sentimiento'].value_counts().reset_index()
                conteo_cliente.columns = ['Sentimiento', 'Frecuencia']
                
                labels = conteo_cliente['Sentimiento'].tolist()
                values = conteo_cliente['Frecuencia'].tolist()
                color_map = {
                    'positivo': '#28a745',
                    'neutral': '#ffc107',
                    'negativo': '#dc3545'
                }
                colors = [color_map.get(label, '#95a5a6') for label in labels]
                
                fig_cliente = go.Figure(data=[go.Pie(
                    labels=labels,
                    values=values,
                    marker=dict(colors=colors),
                    textinfo='label+percent+value',
                    textposition='outside',
                    hole=0.4
                )])
                
                fig_cliente.update_layout(
                    title='Frecuencia de Satisfacción del Cliente',
                    showlegend=True,
                    height=500
                )
                visualizations.append(('donut_satisfaccion_cliente', fig_cliente))
                logger.info("✅ Gráfico 13: Satisfacción del Cliente generado")
            
            # Gráfico 3: Frecuencia de Cordialidad del Cajero
            if sentimientos_asesor:
                df_asesor = pd.DataFrame({'Sentimiento': sentimientos_asesor})
                conteo_asesor = df_asesor['Sentimiento'].value_counts().reset_index()
                conteo_asesor.columns = ['Sentimiento', 'Frecuencia']
                conteo_asesor['Porcentaje'] = (conteo_asesor['Frecuencia'] / conteo_asesor['Frecuencia'].sum() * 100).round(1)
                
                fig_asesor = px.bar(conteo_asesor, x='Sentimiento', y='Porcentaje',
                                   title='Frecuencia de Cordialidad del Cajero',
                                   text='Porcentaje',
                                   color='Sentimiento',
                                   color_discrete_map={
                                       'positivo': '#28a745',
                                       'neutral': '#ffc107',
                                       'negativo': '#dc3545'
                                   })
                fig_asesor.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig_asesor.update_layout(
                    xaxis_title='Cordialidad del Cajero',
                    yaxis_title='Porcentaje (%)',
                    showlegend=False,
                    height=400
                )
                visualizations.append(('bar_cordialidad_cajero', fig_asesor))
                logger.info("✅ Gráfico 3: Cordialidad del Cajero generado")
        
        except Exception as e:
            logger.error(f"Error en sentimientos Farmamia: {str(e)}")
        
        # Guardar visualizaciones
        for key, fig in visualizations:
            self.visualizations[key] = fig
    
    def _visualizar_wordcloud_satisfaccion(self):
        """
        Gráfico Nuevo: Nube de Palabras - Motivos de Satisfacción del Cliente
        """
        try:
            if not WORDCLOUD_AVAILABLE:
                logger.warning("⚠️ WordCloud no disponible, saltando visualización")
                return
            
            textos_satisfaccion = []
            
            # Extraer evidencias de sentimientos positivos
            if 'sentimientos_speakers' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['sentimientos_speakers'])
                    if isinstance(data, dict):
                        cliente = data.get('sentimiento_cliente', {})
                        if isinstance(cliente, dict):
                            # Campo correcto: 'sentimiento' (no 'valor')
                            if cliente.get('sentimiento') == 'positivo':
                                evidencia = cliente.get('evidencia', '')
                                if evidencia and evidencia.strip():
                                    textos_satisfaccion.append(str(evidencia))
            
            if not textos_satisfaccion:
                logger.warning("⚠️ No hay datos de satisfacción positiva para generar WordCloud")
                return
            
            # Generar WordCloud
            texto_completo = ' '.join(textos_satisfaccion)
            
            # NUEVO ENFOQUE: Usar frases completas en lugar de palabras individuales
            import re
            from collections import Counter
            
            # Limpiar y extraer frases significativas
            frases_limpias = []
            for texto in textos_satisfaccion:
                # Remover patrones de metadata y contexto
                texto_limpio = texto
                texto_limpio = re.sub(r'SPEAKER_\d+:?\s*', '', texto_limpio)  # SPEAKER_00:
                texto_limpio = re.sub(r'UNKNOWN:?\s*', '', texto_limpio)  # UNKNOWN:
                texto_limpio = re.sub(r'\b(cliente|asesor|dice|pregunta|menciona|comenta|indica|expresa|tono)\b', '', texto_limpio, flags=re.IGNORECASE)
                texto_limpio = re.sub(r'[\'\"]+', '', texto_limpio)  # Comillas
                texto_limpio = re.sub(r'\s+', ' ', texto_limpio).strip()  # Espacios múltiples
                
                # Dividir en segmentos por puntuación fuerte
                segmentos = re.split(r'[.!?;]+', texto_limpio)
                
                for segmento in segmentos:
                    segmento = segmento.strip()
                    if not segmento:
                        continue
                    
                    # Filtrar por longitud de palabras
                    palabras = segmento.split()
                    if 2 <= len(palabras) <= 8:  # Frases de 2-8 palabras
                        # Filtrar frases con patrones no deseados
                        texto_lower = segmento.lower()
                        if any(patron in texto_lower for patron in ['pero continúa sin', 'sin expresar emociones', 'al finalizar la interacción']):
                            continue  # Saltar frases descriptivas del asesor
                        
                        frases_limpias.append(segmento)
            
            # Contar frecuencia
            contador_frases = Counter(frases_limpias)
            
            # Verificar si hay suficientes frases
            if len(contador_frases) < 3:
                # Si hay muy pocas frases, usar texto completo con stopwords básicas
                logger.info(f"⚠️ Pocas frases extraídas ({len(contador_frases)}), usando texto completo")
                stopwords_basicas = {'el', 'la', 'de', 'que', 'y', 'a', 'en', 'un', 'una', 'por', 'con', 'SPEAKER', 'UNKNOWN'}
                wordcloud = WordCloud(
                    width=800, 
                    height=400,
                    background_color='white',
                    colormap='Greens',
                    stopwords=stopwords_basicas,
                    max_words=40,
                    relative_scaling=0.5,
                    min_font_size=10
                ).generate(texto_completo)
            else:
                # Usar diccionario de frecuencias directamente (más robusto)
                frases_frecuencia = dict(contador_frases.most_common(25))
                
                wordcloud = WordCloud(
                    width=800, 
                    height=400,
                    background_color='white',
                    colormap='Greens',
                    max_words=30,
                    relative_scaling=0.5,
                    min_font_size=10
                ).generate_from_frequencies(frases_frecuencia)
            
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.imshow(wordcloud, interpolation='bilinear')
            ax.axis('off')
            ax.set_title('Motivos de Satisfacción del Cliente', fontsize=14, pad=20)
            
            self.visualizations['wordcloud_satisfaccion'] = fig
            logger.info(f"✅ Gráfico Nuevo: WordCloud Satisfacción generado ({len(textos_satisfaccion)} evidencias)")
            plt.close(fig)
            
        except Exception as e:
            logger.error(f"Error en wordcloud satisfacción: {str(e)}")
    
    def _visualizar_wordcloud_insatisfaccion(self):
        """
        Gráfico 2: Nube de Palabras - Motivos de Insatisfacción del Cliente
        """
        try:
            textos_insatisfaccion = []
            
            # Fuente 1: Quejas
            # HARMONY V2: complaints retorna un dict 'queja' (singular), no lista 'quejas'
            quejas_count = 0
            if 'complaints' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['complaints'])
                    if isinstance(data, dict) and 'queja' in data:
                        queja_obj = data['queja']
                        if isinstance(queja_obj, dict) and queja_obj.get('hay_queja', False):
                            # Prompt 07 define: categoria_rag, tipo_expresion, evidencia
                            evidencia = queja_obj.get('evidencia', '')
                            categoria = queja_obj.get('categoria_rag', '')  # categoria_rag en v2
                            # Combinar para tener más contexto
                            desc = f"{categoria} {evidencia}".strip() if (categoria and evidencia) else (evidencia or categoria)
                            if desc:
                                textos_insatisfaccion.append(str(desc))
                                quejas_count += 1
            
            # Fuente 2: Motivos de no compra
            no_purchase_count = 0
            if 'no_purchase_reason' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['no_purchase_reason'])
                    if isinstance(data, dict):
                        # Manejar estructura anidada o plana
                        no_compra = data.get('no_compra', {}) if 'no_compra' in data else data
                        if isinstance(no_compra, dict) and no_compra.get('aplica'):
                            evidencia = no_compra.get('evidencia', '') or no_compra.get('detalle', '')
                            if evidencia:
                                textos_insatisfaccion.append(str(evidencia))
                                no_purchase_count += 1
            
            # Fuente 3: Sentimientos NEGATIVOS del cliente (SOLO negativos, NO neutrales)
            # HARMONY V2: sentimiento_cliente con campo 'sentimiento' (no 'sentimiento_predominante')
            sent_neg_count = 0
            if 'sentimientos_speakers' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['sentimientos_speakers'])
                    if isinstance(data, dict):
                        cliente = data.get('sentimiento_cliente', {})
                        if isinstance(cliente, dict):
                            # SOLO sentimientos negativos (excluir neutral y positivo)
                            # Campo correcto: 'sentimiento' (no 'valor')
                            if cliente.get('sentimiento') == 'negativo':
                                evidencia = cliente.get('evidencia', '')
                                if evidencia:
                                    textos_insatisfaccion.append(str(evidencia))
                                    sent_neg_count += 1
            
            logger.info(f"📊 WordCloud Insatisfacción - Datos: {len(textos_insatisfaccion)} textos (quejas:{quejas_count}, no_compra:{no_purchase_count}, sent_neg:{sent_neg_count})")
            
            # Logging detallado: primeros 3 textos para debug
            if textos_insatisfaccion:
                logger.info(f"   → Muestra de textos recopilados:")
                for i, texto in enumerate(textos_insatisfaccion[:3], 1):
                    preview = texto[:100] + "..." if len(texto) > 100 else texto
                    logger.info(f"      {i}. {preview}")
            
            if textos_insatisfaccion and WORDCLOUD_AVAILABLE:
                texto_completo = ' '.join(textos_insatisfaccion)
                
                # NUEVO ENFOQUE: Usar frases completas significativas
                import re
                from collections import Counter
                
                # Limpiar y extraer frases significativas
                frases_limpias = []
                for texto in textos_insatisfaccion:
                    # Remover patrones de metadata y contexto
                    texto_limpio = texto
                    texto_limpio = re.sub(r'SPEAKER_\d+:?\s*', '', texto_limpio)  # SPEAKER_00:
                    texto_limpio = re.sub(r'UNKNOWN:?\s*', '', texto_limpio)  # UNKNOWN:
                    texto_limpio = re.sub(r'\b(cliente|asesor|dice|pregunta|menciona|comenta|indica|expresa|tono|molesto|frustrado|negativo)\b', '', texto_limpio, flags=re.IGNORECASE)
                    texto_limpio = re.sub(r'[\'\"]+', '', texto_limpio)  # Comillas
                    texto_limpio = re.sub(r'\s+', ' ', texto_limpio).strip()  # Espacios múltiples
                    
                    # Dividir en segmentos por puntuación fuerte
                    segmentos = re.split(r'[.!?;]+', texto_limpio)
                    
                    for segmento in segmentos:
                        segmento = segmento.strip()
                        if not segmento:
                            continue
                        
                        # Filtrar por longitud de palabras
                        palabras = segmento.split()
                        if 2 <= len(palabras) <= 8:  # Frases de 2-8 palabras
                            # Excluir frases con palabras positivas
                            texto_lower = segmento.lower()
                            palabras_positivas = {'gracias', 'bien', 'perfecto', 'excelente', 'bueno', 'genial', 'amable'}
                            if any(palabra in palabras_positivas for palabra in texto_lower.split()):
                                continue
                            
                            # Excluir frases descriptivas del asesor
                            if any(patron in texto_lower for patron in ['se siente', 'pero continúa', 'sin expresar']):
                                continue
                            
                            frases_limpias.append(segmento)
                
                # Contar frecuencia
                contador_frases = Counter(frases_limpias)
                
                # Verificar si hay suficientes frases
                if len(contador_frases) < 3:
                    # Si hay muy pocas frases, usar texto completo con stopwords básicas
                    logger.info(f"⚠️ Pocas frases extraídas ({len(contador_frases)}), usando texto completo")
                    stopwords_basicas = {'el', 'la', 'de', 'que', 'y', 'a', 'en', 'un', 'una', 'por', 'con', 'SPEAKER', 'UNKNOWN'}
                    wordcloud = WordCloud(
                        width=800, 
                        height=400,
                        background_color='white',
                        colormap='Reds',
                        stopwords=stopwords_basicas,
                        max_words=40,
                        relative_scaling=0.5,
                        min_font_size=10
                    ).generate(texto_completo)
                else:
                    # Usar diccionario de frecuencias directamente (más robusto)
                    frases_frecuencia = dict(contador_frases.most_common(25))
                    
                    wordcloud = WordCloud(
                        width=800, 
                        height=400,
                        background_color='white',
                        colormap='Reds',
                        max_words=30,
                        relative_scaling=0.5,
                        min_font_size=10
                    ).generate_from_frequencies(frases_frecuencia)
                
                fig, ax = plt.subplots(figsize=(10, 5))
                ax.imshow(wordcloud, interpolation='bilinear')
                ax.axis('off')
                ax.set_title('Motivos de Insatisfacción del Cliente', fontsize=14, pad=20)
                
                self.visualizations['wordcloud_insatisfaccion'] = fig
                logger.info("✅ Gráfico 2: WordCloud Insatisfacción generado")
                plt.close(fig)
            
        except Exception as e:
            logger.error(f"Error en wordcloud insatisfacción: {str(e)}")
    
    def _visualizar_wordcloud_cordialidad_baja(self):
        """
        Gráfico 4: Nube de Palabras - Motivos de Baja Cordialidad del Cajero
        """
        try:
            textos_cordialidad_baja = []
            sent_neg_neutral_count = 0
            
            # HARMONY V2: En Harmony v2 solo existe sentimiento_cliente, no sentimiento_asesor
            # Este gráfico NO APLICA para Farmamia Harmony v2
            # (comentado para referencia, requiere prompt adicional para sentimiento de asesor)
            if False:  # Deshabilitado para Harmony v2
                if 'sentimientos_speakers' in self.df.columns:
                    for _, row in self.df.iterrows():
                        data = parse_json_seguro(row['sentimientos_speakers'])
                        if isinstance(data, dict):
                            asesor = data.get('asesor', {}) if 'asesor' in data else data.get('agente', {})
                            if isinstance(asesor, dict):
                                sent = asesor.get('sentimiento_predominante', '')
                                if sent in ['negativo', 'neutral']:
                                    evidencia = asesor.get('evidencia', '')
                                    if evidencia:
                                        textos_cordialidad_baja.append(str(evidencia))
                                        sent_neg_neutral_count += 1
            
            logger.info(f"📊 WordCloud Cordialidad Baja - Datos: {len(textos_cordialidad_baja)} textos (asesor_neg/neutral:{sent_neg_neutral_count})")
            
            if textos_cordialidad_baja and WORDCLOUD_AVAILABLE:
                texto_completo = ' '.join(textos_cordialidad_baja)
                
                stopwords_es = set(['el', 'la', 'de', 'que', 'y', 'a', 'en', 'un', 'ser', 'se', 'no', 'haber', 'por', 'con', 'su', 'para', 'como', 'estar', 'tener', 'le', 'lo', 'todo', 'pero', 'más', 'hacer', 'o', 'poder', 'decir', 'este', 'ir', 'otro', 'ese', 'la', 'si', 'me', 'ya', 'ver', 'porque', 'dar', 'cuando', 'él', 'muy', 'sin', 'vez', 'mucho', 'saber', 'qué', 'sobre', 'mi', 'alguno', 'mismo', 'yo', 'también', 'hasta', 'año', 'dos', 'querer', 'entre', 'así', 'primero', 'desde', 'grande', 'eso', 'ni', 'nos', 'llegar', 'pasar', 'tiempo', 'ella', 'sí', 'día', 'uno', 'bien', 'poco', 'deber', 'entonces', 'poner', 'cosa', 'tanto', 'hombre', 'parecer', 'nuestro', 'tan', 'donde', 'ahora', 'parte', 'después', 'vida', 'quedar', 'siempre', 'creer', 'hablar', 'llevar', 'dejar', 'nada', 'cada', 'seguir', 'menos', 'nuevo', 'encontrar', 'algo', 'solo', 'decir', 'salir', 'volver', 'tomar', 'conocer', 'vivir', 'sentir', 'tratar', 'mirar', 'contar', 'empezar', 'esperar', 'buscar', 'existir', 'entrar', 'trabajar', 'escribir', 'perder', 'producir', 'ocurrir', 'entender', 'pedir', 'recibir', 'recordar', 'terminar', 'permitir', 'aparecer', 'conseguir', 'comenzar', 'servir', 'sacar', 'necesitar', 'mantener', 'resultar', 'leer', 'caer', 'cambiar', 'presentar', 'crear', 'abrir', 'considerar', 'oír', 'acabar', 'cliente', 'asesor', 'SPEAKER'])
                
                wordcloud = WordCloud(width=800, height=400,
                                     background_color='white',
                                     stopwords=stopwords_es,
                                     colormap='YlOrRd',
                                     max_words=50).generate(texto_completo)
                
                fig, ax = plt.subplots(figsize=(10, 5))
                ax.imshow(wordcloud, interpolation='bilinear')
                ax.axis('off')
                ax.set_title('Motivos de Baja Cordialidad del Cajero', fontsize=16, fontweight='bold')
                
                self.visualizations['wordcloud_cordialidad_baja'] = fig
                logger.info("✅ Gráfico 4: WordCloud Cordialidad Baja generado")
                plt.close(fig)
            
        except Exception as e:
            logger.error(f"Error en wordcloud cordialidad baja: {str(e)}")
    
    def _visualizar_cross_selling_farmamia(self, columna):
        """
        Gráfico 9: Productos Adicionales que se ofrecieron (Cross Selling) - Sí/No (Donut Chart)
        
        CORRECCIÓN: Usar estructura ANIDADA (data['cross_selling'])
        """
        try:
            cross_selling_data = []
            
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict):
                    # CORRECCIÓN: Buscar en estructura anidada
                    cs_data = data.get('cross_selling', {})
                    if isinstance(cs_data, dict):
                        ocurrio = cs_data.get('ocurrio', False)
                    else:
                        ocurrio = False
                    cross_selling_data.append('Sí' if ocurrio else 'No')
            
            if cross_selling_data:
                df_cs = pd.DataFrame({'Cross-Selling': cross_selling_data})
                conteo = df_cs['Cross-Selling'].value_counts().reset_index()
                conteo.columns = ['Respuesta', 'Frecuencia']
                
                labels = conteo['Respuesta'].tolist()
                values = conteo['Frecuencia'].tolist()
                colors = ['#28a745' if label == 'Sí' else '#dc3545' for label in labels]
                
                fig = go.Figure(data=[go.Pie(
                    labels=labels,
                    values=values,
                    marker=dict(colors=colors),
                    textinfo='label+percent+value',
                    textposition='outside',
                    hole=0.4
                )])
                
                fig.update_layout(
                    title='Productos Adicionales Ofrecidos (Cross-Selling)',
                    showlegend=True,
                    height=500
                )
                
                self.visualizations['donut_cross_selling'] = fig
                logger.info("✅ Gráfico 9: Cross-Selling Sí/No generado")
        
        except Exception as e:
            logger.error(f"Error en cross-selling: {str(e)}")
    
    def _visualizar_wordcloud_productos_crossselling(self):
        """
        Gráfico 6: Nube de Palabras - Frecuencia Productos Adicionales en Cross-Selling
        
        POST-PROCESAMIENTO: Si productos_ofrecidos está vacío, intenta extraer desde product_detection
        """
        try:
            productos_crossselling = []
            cross_selling_detectado = 0
            conversaciones_con_cs = []  # Para fallback
            
            if 'cross_selling' in self.df.columns:
                for idx, row in self.df.iterrows():
                    data = parse_json_seguro(row['cross_selling'])
                    if isinstance(data, dict):
                        # HARMONY V2: cross_selling tiene estructura anidada
                        cs_data = data.get('cross_selling', data)
                        if isinstance(cs_data, dict) and cs_data.get('ocurrio', False):
                            cross_selling_detectado += 1
                            conversaciones_con_cs.append(idx)
                            
                            # Intentar con productos_ofrecidos (lista, plural)
                            productos = cs_data.get('productos_ofrecidos', [])
                            if isinstance(productos, list):
                                for prod in productos:
                                    if prod:
                                        productos_crossselling.append(str(prod))
                            
                            # FALLBACK: Intentar con producto_ofrecido (string, singular)
                            if not productos:
                                producto_singular = cs_data.get('producto_ofrecido')
                                if producto_singular and str(producto_singular).strip():
                                    productos_crossselling.append(str(producto_singular).strip())
            
            # POST-PROCESAMIENTO: Si aún no hay productos, extraer desde product_detection
            if cross_selling_detectado > 0 and not productos_crossselling:
                logger.warning(f"⚠️ Se detectaron {cross_selling_detectado} conversaciones con cross-selling, pero no se capturaron productos")
                logger.info("   🔄 Intentando extraer productos desde 'product_detection' (fallback secundario)...")
                
                # Fallback: buscar productos en conversaciones donde ocurrió cross-selling
                if 'product_detection' in self.df.columns:
                    for idx in conversaciones_con_cs:
                        prod_data = parse_json_seguro(self.df.loc[idx, 'product_detection'])
                        if isinstance(prod_data, dict):
                            productos_detectados = prod_data.get('productos_detectados', [])
                            if isinstance(productos_detectados, list):
                                for prod in productos_detectados:
                                    if isinstance(prod, dict):
                                        # Priorizar nombre del SKU si existe
                                        nombre = None
                                        if prod.get('catalogo_match', False):
                                            sku = prod.get('sku', {})
                                            if isinstance(sku, dict):
                                                nombre = sku.get('nombre', '')
                                        
                                        if not nombre:
                                            nombre = prod.get('nombre_detectado', '')
                                        
                                        if nombre and nombre.strip():
                                            productos_crossselling.append(str(nombre))
                
                if productos_crossselling:
                    logger.info(f"   ✅ Extraídos {len(productos_crossselling)} productos desde product_detection")
                else:
                    logger.warning("   ❌ No se pudieron extraer productos (WordCloud no se generará)")
                    return
            
            if productos_crossselling and WORDCLOUD_AVAILABLE:
                # Normalizar y contar frecuencias de productos
                from collections import Counter
                productos_normalizados = []
                
                for prod in productos_crossselling:
                    # Limpiar nombre del producto
                    prod_limpio = str(prod).strip()
                    if prod_limpio:
                        productos_normalizados.append(prod_limpio)
                
                if not productos_normalizados:
                    logger.warning("⚠️ No hay productos válidos después de normalización")
                    return
                
                # Contar frecuencias
                frecuencias = Counter(productos_normalizados)
                
                # Generar texto para WordCloud (con frecuencias implícitas)
                texto_completo = ' '.join(productos_normalizados)
                
                stopwords_es = set(['el', 'la', 'de', 'que', 'y', 'a', 'en', 'un', 'mg', 'x', 'tableta', 'capsula', 'jarabe', 'caja', 'frasco'])
                
                # Usar colores verdes oscuros (más intensos, menos transparentes)
                from matplotlib.colors import LinearSegmentedColormap
                colors_verdes = ['#1a5f3f', '#2d7a4f', '#3d9960', '#52b373', '#66cc88']
                cmap_custom = LinearSegmentedColormap.from_list('verdes_oscuros', colors_verdes)
                
                wordcloud = WordCloud(
                    width=800, 
                    height=400,
                    background_color='white',
                    stopwords=stopwords_es,
                    colormap=cmap_custom,
                    max_words=50,
                    collocations=False,
                    relative_scaling=1.0,
                    min_font_size=14,
                    prefer_horizontal=0.7
                ).generate(texto_completo)
                
                fig, ax = plt.subplots(figsize=(10, 5))
                ax.imshow(wordcloud, interpolation='bilinear')
                ax.axis('off')
                ax.set_title('Productos Adicionales Ofrecidos en Cross-Selling', fontsize=14, pad=20)
                
                self.visualizations['wordcloud_productos_crossselling'] = fig
                logger.info(f"✅ Gráfico 6: WordCloud Productos Cross-Selling generado ({len(productos_normalizados)} menciones → {len(frecuencias)} productos únicos)")
                plt.close(fig)
            
        except Exception as e:
            logger.error(f"Error en wordcloud productos cross-selling: {str(e)}")
    
    def _visualizar_protocolo_farmamia(self, columna):
        """
        Gráfico 7: Desglose de Cumplimiento del Protocolo (Barras Horizontales)
        Reemplaza el Sankey por un gráfico más simple y fácil de entender
        """
        try:
            logger.info(f"🔍 Procesando Protocolo (Barras Horizontales) desde columna: {columna}")
            
            # HARMONY V2: evaluacion es un array de objetos
            # IMPORTANTE: Las penalizaciones son GLOBALES, no por parámetro
            # Necesitamos aplicar el factor de penalización a cada parámetro
            
            # Diccionario para almacenar cumplimiento de parámetros
            # Se llenará dinámicamente con los parámetros que existan en los datos
            parametros_cumplimiento = {}
            
            for idx, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict):
                    # Obtener datos del protocolo
                    evaluacion = data.get('evaluacion', [])
                    protocolo_data = data
                    
                    # Si 'evaluacion' está vacío, buscar en 'protocolo' nested
                    if not evaluacion and 'protocolo' in data:
                        protocolo_data = data['protocolo']
                        if isinstance(protocolo_data, dict):
                            evaluacion = protocolo_data.get('evaluacion', [])
                    
                    # Obtener score_final y score_global para calcular factor de penalización
                    score_final = protocolo_data.get('score_final', 100)
                    score_global = protocolo_data.get('score_global', 100)
                    
                    # Factor de penalización: qué porcentaje del score_global quedó después de penalizaciones
                    if score_global > 0:
                        factor_penalizacion = score_final / score_global
                    else:
                        factor_penalizacion = 1.0
                    
                    if isinstance(evaluacion, list) and len(evaluacion) > 0:
                        for item in evaluacion:
                            if isinstance(item, dict):
                                parametro = item.get('parametro', '')
                                na = item.get('na', False)
                                valor = item.get('valor', 0)  # 0 o 1
                                
                                # Solo contar parámetros aplicables (na=False)
                                if parametro and not na:
                                    # Inicializar parámetro si no existe (para nombres variantes)
                                    if parametro not in parametros_cumplimiento:
                                        parametros_cumplimiento[parametro] = {'SI': 0, 'NO': 0, 'TOTAL': 0, 'PONDERADO_SI': 0}
                                    parametros_cumplimiento[parametro]['TOTAL'] += 1
                                    
                                    # CLAVE: Aplicar el factor de penalización
                                    # Si valor=1 pero factor=0.7, solo cuenta como 0.7 cumplido
                                    valor_ponderado = valor * factor_penalizacion
                                    
                                    # Umbral: si el valor ponderado es >= 0.5, cuenta como cumplido
                                    if valor_ponderado >= 0.5:
                                        parametros_cumplimiento[parametro]['SI'] += 1
                                    else:
                                        parametros_cumplimiento[parametro]['NO'] += 1
                                    
                                    parametros_cumplimiento[parametro]['PONDERADO_SI'] += valor_ponderado
            
            # Calcular también el score_final promedio para comparación
            scores_finales = []
            for idx, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict):
                    protocolo_data = data.get('protocolo', data)
                    if isinstance(protocolo_data, dict) and 'score_final' in protocolo_data:
                        try:
                            scores_finales.append(float(protocolo_data['score_final']))
                        except:
                            pass
            
            score_promedio = np.mean(scores_finales) if scores_finales else 0
            
            logger.info(f"📊 Parámetros encontrados: {len(parametros_cumplimiento)}")
            logger.info(f"📊 Score Final Promedio (JSON): {score_promedio:.1f}%")
            if parametros_cumplimiento:
                logger.info(f"   Parámetros: {list(parametros_cumplimiento.keys())}")
            
            # Preparar datos para BARRAS HORIZONTALES
            # Filtrar solo parámetros que tienen datos (TOTAL > 0)
            param_names = [p for p in parametros_cumplimiento.keys() if parametros_cumplimiento[p]['TOTAL'] > 0]
            
            # Si no hay parámetros con datos, salir
            if not param_names:
                logger.warning("⚠️ No se encontraron parámetros con datos")
                return
            
            porcentajes = []
            colores = []
            
            # IMPORTANTE: Usar TOTAL DE CONVERSACIONES para coherencia con KPIs de tabla
            total_conversaciones = len(self.df)
            
            # Calcular porcentajes y filtrar los que resulten en 0.0%
            param_names_filtered = []
            porcentajes = []
            colores = []
            
            for param in param_names:
                total = parametros_cumplimiento[param]['TOTAL']
                ponderado_si = parametros_cumplimiento[param]['PONDERADO_SI']
                
                # Porcentaje sobre TODAS las conversaciones (coherencia con tabla)
                pct_si = (ponderado_si / total_conversaciones) * 100 if total_conversaciones > 0 else 0
                
                # FILTRO: Solo incluir parámetros con porcentaje > 0
                if pct_si > 0:
                    param_names_filtered.append(param)
                    porcentajes.append(pct_si)
                    
                    # Asignar color según el porcentaje (semáforo)
                    if pct_si >= 80:
                        colores.append('#28a745')  # Verde
                    elif pct_si >= 60:
                        colores.append('#ffc107')  # Amarillo
                    else:
                        colores.append('#dc3545')  # Rojo
            
            # Actualizar param_names con la lista filtrada
            param_names = param_names_filtered
            
            # Verificar que tengamos parámetros para graficar
            if not param_names:
                logger.warning("⚠️ Todos los parámetros resultaron en 0.0% - no se generará gráfico")
                return
            
            logger.info(f"📊 Parámetros con datos para graficar: {len(param_names)}")
            
            # Calcular totales de cumplimiento usando valores PONDERADOS
            total_ponderado_si = sum(parametros_cumplimiento[p]['PONDERADO_SI'] for p in param_names)
            total_evaluaciones = sum(parametros_cumplimiento[p]['TOTAL'] for p in param_names)
            
            # Calcular score promedio (sobre total de conversaciones, no evaluaciones)
            if total_conversaciones > 0 and total_evaluaciones > 0:
                score_promedio_visual = (total_ponderado_si / total_evaluaciones) * 100
            else:
                score_promedio_visual = 0
            
            logger.info(f"📊 Score Promedio Visual: {score_promedio_visual:.1f}%")
            
            # Crear gráfico de barras horizontales
            fig = go.Figure()
            
            fig.add_trace(go.Bar(
                y=param_names,
                x=porcentajes,
                orientation='h',
                marker=dict(
                    color=colores,
                    line=dict(color='rgba(0,0,0,0.3)', width=1)
                ),
                text=[f'{pct:.1f}%' for pct in porcentajes],
                textposition='outside',
                textfont=dict(size=14, family='Arial Black', color='black'),
                hovertemplate='<b>%{y}</b><br>Cumplimiento: %{x:.1f}%<extra></extra>'
            ))
            
            # Título con score promedio
            titulo = f'Desglose de Cumplimiento del Protocolo de Atención<br>' \
                     f'<span style="font-size:14px">Score Promedio: {score_promedio_visual:.1f}%</span>'
            
            fig.update_layout(
                title=dict(
                    text=titulo,
                    font=dict(size=18, color='#2c3e50', family='Arial Black'),
                    x=0.5,
                    xanchor='center'
                ),
                xaxis=dict(
                    title=dict(
                        text='Porcentaje de Cumplimiento (%)',
                        font=dict(size=14, family='Arial')
                    ),
                    range=[0, 105],  # Espacio extra para las etiquetas
                    gridcolor='lightgray',
                    zeroline=False
                ),
                yaxis=dict(
                    title=dict(
                        text='',
                        font=dict(size=14, family='Arial')
                    ),
                    autorange='reversed'  # Primer parámetro arriba
                ),
                height=max(400, len(param_names) * 60),
                margin=dict(l=200, r=100, t=100, b=60),
                paper_bgcolor='white',
                plot_bgcolor='white',
                font=dict(size=12, family='Arial')
            )
            
            # Agregar línea de referencia en 80% (objetivo)
            fig.add_vline(
                x=80, 
                line_dash="dash", 
                line_color="green", 
                opacity=0.5,
                annotation_text="Objetivo: 80%",
                annotation_position="top"
            )
            
            # Agregar línea vertical para la media del protocolo cumplido
            fig.add_vline(
                x=score_promedio_visual, 
                line_dash="dot", 
                line_color="blue", 
                opacity=0.6,
                annotation_text=f"Media: {score_promedio_visual:.1f}%",
                annotation_position="bottom"
            )
            
            self.visualizations['bar_cumplimiento_protocolo'] = fig
            logger.info(f"✅ Gráfico 17: Barras Horizontales Protocolo generado ({len(param_names)} parámetros)")
            logger.info(f"   → Score Promedio: {score_promedio_visual:.1f}%")
        
        except Exception as e:
            logger.error(f"Error en gráfico de barras protocolo: {str(e)}")
    
    def _visualizar_distribucion_scores_protocolo(self):
        """
        Gráfico 10: Distribución de Scores del Protocolo de Atención
        Histogram mostrando la distribución de Protocolo_ScoreFinal
        """
        try:
            # Verificar si existe la columna expandida
            if 'Protocolo_ScoreFinal' not in self.df.columns:
                logger.warning("⚠️ Columna Protocolo_ScoreFinal no encontrada, saltando gráfico")
                return
            
            scores = self.df['Protocolo_ScoreFinal'].dropna()
            
            if len(scores) == 0:
                logger.warning("⚠️ Sin datos de scores de protocolo")
                return
            
            fig = px.histogram(
                scores,
                nbins=20,
                title='Distribución de Scores del Protocolo de Atención',
                labels={'value': 'Score Final', 'count': 'Frecuencia'},
                color_discrete_sequence=['#17a2b8']
            )
            
            fig.update_layout(
                xaxis_title='Score Final (0-100)',
                yaxis_title='Número de Conversaciones',
                showlegend=False,
                height=400
            )
            
            self.visualizations['histogram_distribucion_scores_protocolo'] = fig
            logger.info(f"✅ Gráfico 10: Distribución Scores generado ({len(scores)} scores)")
        
        except Exception as e:
            logger.error(f"Error en distribución scores protocolo: {str(e)}")
    
    def _visualizar_productos_farmamia(self, columna):
        """
        Gráfico 8: Top 10 Productos con Mayor Frecuencia de Venta Perdida
        """
        try:
            productos_venta_perdida = []
            
            for _, row in self.df.iterrows():
                # Verificar si es venta perdida
                # LÓGICA CORREGIDA: Venta perdida = Intención de compra + NO concretada
                # HARMONY V2: usar flag 'venta_perdida' directamente
                es_venta_perdida = False
                
                if 'sale_consultation' in self.df.columns:
                    sale_data = parse_json_seguro(row['sale_consultation'])
                    if isinstance(sale_data, dict):
                        tipo_interaccion = sale_data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            es_venta_perdida = tipo_interaccion.get('venta_perdida', False)
                
                # Si es venta perdida, extraer productos
                if es_venta_perdida:
                    productos_data = parse_json_seguro(row[columna])
                    if isinstance(productos_data, dict):
                        # HARMONY V2: productos_solicitados en lugar de productos_mencionados
                        productos_solicitados = productos_data.get('productos_solicitados', [])
                        if isinstance(productos_solicitados, list):
                            for prod in productos_solicitados:
                                if isinstance(prod, dict):
                                    # CORRECCIÓN: Priorizar SKU.nombre (catálogo) sobre nombre_detectado (ASR)
                                    catalogo_match = prod.get('catalogo_match', False)
                                    sku_info = prod.get('sku', {})
                                    
                                    if catalogo_match and isinstance(sku_info, dict) and sku_info.get('nombre'):
                                        # Si hay match con catálogo, SIEMPRE usar el nombre del SKU
                                        nombre = sku_info.get('nombre', '').strip()
                                    else:
                                        # Sin match: usar nombre detectado por ASR
                                        nombre = prod.get('nombre_detectado', '').strip()
                                    if nombre:
                                        productos_venta_perdida.append(str(nombre))
            
            if productos_venta_perdida:
                # Contar frecuencias - Top 10
                df_productos = pd.DataFrame({'Producto': productos_venta_perdida})
                conteo = df_productos['Producto'].value_counts().head(10).reset_index()
                conteo.columns = ['Producto', 'Frecuencia']
                
                # Ordenar para barplot horizontal
                conteo = conteo.sort_values('Frecuencia', ascending=True)
                
                fig = go.Figure(data=[go.Bar(
                    y=conteo['Producto'],
                    x=conteo['Frecuencia'],
                    orientation='h',
                    marker=dict(color='#e74c3c'),
                    text=conteo['Frecuencia'],
                    textposition='outside',
                    textfont=dict(size=10)
                )])
                
                fig.update_layout(
                    title='Top 10 Productos con Mayor Frecuencia de Venta Perdida',
                    xaxis_title='Frecuencia',
                    yaxis_title='Producto',
                    height=max(400, len(conteo) * 40),
                    showlegend=False
                )
                
                self.visualizations['bar_top10_productos_venta_perdida'] = fig
                logger.info(f"✅ Gráfico 8: Top 10 Productos Venta Perdida generado ({len(conteo)} productos)")
        
        except Exception as e:
            logger.error(f"Error en productos venta perdida: {str(e)}")
    
    def _visualizar_distribucion_scores_protocolo(self):
        """
        Gráfico 10: Distribución de Scores del Protocolo de Atención
        Histogram mostrando la distribución de Protocolo_ScoreFinal
        """
        try:
            # Verificar si existe la columna expandida
            if 'Protocolo_ScoreFinal' not in self.df.columns:
                logger.warning("⚠️ Columna Protocolo_ScoreFinal no encontrada, saltando gráfico")
                return
            
            scores = self.df['Protocolo_ScoreFinal'].dropna()
            
            if len(scores) == 0:
                logger.warning("⚠️ Sin datos de scores de protocolo")
                return
            
            # Calcular estadísticas
            mean_score = scores.mean()
            median_score = scores.median()
            
            # Crear histogram con Plotly
            fig = px.histogram(
                scores,
                x=scores,
                nbins=20,
                title='Distribución de Scores del Protocolo de Atención',
                labels={'x': 'Score Final', 'y': 'Frecuencia'},
                color_discrete_sequence=['#1f77b4']
            )
            
            # Agregar líneas de referencia para media y mediana
            fig.add_vline(x=mean_score, line_dash="dash", line_color="red",
                         annotation_text=f"Media: {mean_score:.1f}",
                         annotation_position="top right")
            fig.add_vline(x=median_score, line_dash="dot", line_color="green",
                         annotation_text=f"Mediana: {median_score:.1f}",
                         annotation_position="top left")
            
            fig.update_layout(
                xaxis_title='Score Final del Protocolo (0-100)',
                yaxis_title='Número de Conversaciones',
                showlegend=False,
                height=450
            )
            
            self.visualizations['histogram_distribucion_scores_protocolo'] = fig
            logger.info(f"✅ Gráfico 10: Distribución Scores Protocolo generado (Media: {mean_score:.1f})")
        
        except Exception as e:
            logger.error(f"Error en distribución scores protocolo: {str(e)}")
    
    # ===============================================================
    # NUEVAS VISUALIZACIONES FARMAMIA - CATEGORÍAS ADICIONALES
    # ===============================================================
    
    def _visualizar_top_productos_solicitados(self, columna='productos'):
        """Gráfico 2: Top 10 Productos Más Solicitados (Bar Chart)"""
        try:
            productos_counter = {}
            
            if columna in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict):
                        productos_solicitados = data.get('productos_solicitados', [])
                        if isinstance(productos_solicitados, list):
                            for prod in productos_solicitados:
                                if isinstance(prod, dict):
                                    # CORRECCIÓN: Priorizar SKU.nombre (catálogo) sobre nombre_detectado (ASR)
                                    catalogo_match = prod.get('catalogo_match', False)
                                    sku_info = prod.get('sku', {})
                                    
                                    if catalogo_match and isinstance(sku_info, dict) and sku_info.get('nombre'):
                                        # Si hay match con catálogo, SIEMPRE usar el nombre del SKU
                                        nombre = sku_info.get('nombre', '').strip()
                                    else:
                                        # Sin match: usar nombre detectado por ASR
                                        nombre = prod.get('nombre_detectado', '').strip()
                                    
                                    if nombre:
                                        productos_counter[nombre] = productos_counter.get(nombre, 0) + 1
            
            if not productos_counter:
                logger.warning("⚠️ No hay datos para Top Productos Solicitados")
                return
            
            # Top 10
            top_10 = sorted(productos_counter.items(), key=lambda x: x[1], reverse=True)[:10]
            
            nombres = [item[0] for item in top_10]
            counts = [item[1] for item in top_10]
            
            fig = go.Figure(data=[go.Bar(
                x=counts,
                y=nombres,
                orientation='h',
                marker=dict(color='#3498db'),
                text=counts,
                textposition='outside',
                textfont=dict(size=10)
            )])
            
            fig.update_layout(
                title='Top 10 Productos Más Solicitados',
                xaxis_title='Número de Solicitudes',
                yaxis_title='Producto',
                yaxis=dict(autorange="reversed"),
                height=500,
                showlegend=False
            )
            
            self.visualizations['bar_top_productos_solicitados'] = fig
            logger.info(f"✅ Gráfico 2: Top 10 Productos Solicitados generado ({len(top_10)} productos)")
            
        except Exception as e:
            logger.error(f"Error en top productos solicitados: {str(e)}")
    
    def _visualizar_resolucion_necesidades(self, columna='need_resolution'):
        """Gráfico 3: Distribución de Resolución de Necesidades (Donut Chart)
        
        APLICA POST-PROCESAMIENTO para alinear con tipo_interaccion:
        - venta_efectiva → resuelta
        - solo_consulta → no_resuelta
        - mixta/indeterminado → usar valor del prompt
        """
        try:
            resolucion_counts = {'resuelta': 0, 'no_resuelta': 0, 'indeterminado': 0}
            
            if columna in self.df.columns and 'sale_consultation' in self.df.columns:
                for _, row in self.df.iterrows():
                    # Obtener tipo de interacción
                    sale_data = parse_json_seguro(row['sale_consultation'])
                    tipo_interaccion_valor = 'indeterminado'
                    if isinstance(sale_data, dict):
                        tipo_interaccion = sale_data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            tipo_interaccion_valor = tipo_interaccion.get('valor', 'indeterminado')
                    
                    # Obtener valor de necesidad_resuelta del prompt
                    data = parse_json_seguro(row[columna])
                    necesidad_valor = 'indeterminado'
                    
                    if isinstance(data, dict):
                        necesidad = data.get('necesidad_resuelta', {})
                        if isinstance(necesidad, dict):
                            valor_raw = necesidad.get('valor', 'indeterminado')
                            
                            # NORMALIZAR: El prompt a veces devuelve booleanos (true/false)
                            if valor_raw is True or valor_raw == 'true':
                                necesidad_valor = 'resuelta'
                            elif valor_raw is False or valor_raw == 'false':
                                necesidad_valor = 'no_resuelta'
                            else:
                                necesidad_valor = str(valor_raw).lower()
                    
                    # APLICAR LÓGICA DE NEGOCIO (coherencia con tipo_interaccion)
                    if tipo_interaccion_valor == 'venta_efectiva':
                        # Cliente compró → necesidad SIEMPRE resuelta
                        resolucion_counts['resuelta'] += 1
                    elif tipo_interaccion_valor == 'venta_perdida':
                        # Venta perdida → necesidad NO resuelta
                        resolucion_counts['no_resuelta'] += 1
                    else:
                        # solo_consulta, mixta, indeterminado → usar valor del prompt
                        # CORRECCIÓN: Solo Consulta puede tener necesidad resuelta
                        # (ej: cliente pregunta precio y se le responde correctamente)
                        if necesidad_valor == 'resuelta':
                            resolucion_counts['resuelta'] += 1
                        elif necesidad_valor == 'no_resuelta':
                            resolucion_counts['no_resuelta'] += 1
                        else:
                            # Si no hay valor válido del prompt, inferir según tipo
                            if tipo_interaccion_valor == 'solo_consulta':
                                # Asumir que si fue solo consulta, fue resuelta (dio información)
                                resolucion_counts['resuelta'] += 1
                            elif tipo_interaccion_valor == 'mixta':
                                # Mixta puede ser resuelta (hubo intento de venta)
                                resolucion_counts['resuelta'] += 1
                            else:
                                # indeterminado → clasificar como no_resuelta
                                resolucion_counts['no_resuelta'] += 1
            
            # Simplificar: solo 2 categorías (Resuelta / No Resuelta)
            # Ya no mostramos "Indeterminado" porque se infiere según tipo_interaccion
            total_resuelta = resolucion_counts['resuelta']
            total_no_resuelta = resolucion_counts['no_resuelta']
            
            labels = ['Resuelta', 'No Resuelta']
            values = [total_resuelta, total_no_resuelta]
            colors = ['#2ecc71', '#e74c3c']
            
            fig = go.Figure(data=[go.Pie(
                labels=labels,
                values=values,
                marker=dict(colors=colors),
                textinfo='label+percent+value',
                textposition='outside',
                hole=0.4
            )])
            
            fig.update_layout(
                title='Resolución de Necesidades del Cliente',
                showlegend=True,
                height=500
            )
            
            self.visualizations['donut_resolucion_necesidades'] = fig
            logger.info(f"✅ Gráfico 3: Resolución de Necesidades generado (Total: {sum(values)})")
            
        except Exception as e:
            logger.error(f"Error en resolución necesidades: {str(e)}")
    
    def _visualizar_wordcloud_no_resolucion(self, columna='need_resolution'):
        """Gráfico 4: WordCloud Razones de No Resolución
        
        APLICA POST-PROCESAMIENTO para alinear con tipo_interaccion:
        - solo_consulta → buscar razon_no_resolucion
        - venta_efectiva → NO incluir (necesidad resuelta)
        """
        try:
            if not WORDCLOUD_AVAILABLE:
                logger.warning("⚠️ WordCloud no disponible, saltando visualización")
                return
            
            razones = []
            
            if columna in self.df.columns and 'sale_consultation' in self.df.columns:
                for _, row in self.df.iterrows():
                    # Obtener tipo de interacción
                    sale_data = parse_json_seguro(row['sale_consultation'])
                    tipo_interaccion_valor = 'indeterminado'
                    if isinstance(sale_data, dict):
                        tipo_interaccion = sale_data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            tipo_interaccion_valor = tipo_interaccion.get('valor', 'indeterminado')
                    
                    # SOLO procesar conversaciones donde la necesidad NO fue resuelta
                    # REGLA: venta_efectiva → necesidad resuelta (SKIP)
                    # REGLA: solo_consulta → necesidad NO resuelta (INCLUIR)
                    if tipo_interaccion_valor == 'venta_efectiva':
                        continue  # Skip, necesidad resuelta
                    
                    # Obtener razón de no resolución
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict):
                        necesidad = data.get('necesidad_resuelta', {})
                        if isinstance(necesidad, dict):
                            razon = necesidad.get('razon_no_resolucion', '')
                            if razon and razon.strip():
                                razones.append(str(razon))
            
            if not razones:
                logger.warning("⚠️ No hay razones de no resolución para generar WordCloud")
                return
            
            # Normalizar y consolidar razones (eliminar duplicados y variantes)
            razones_normalizadas = []
            for razon in razones:
                razon_lower = str(razon).lower().strip()
                # Normalizar variantes comunes
                if 'sin stock' in razon_lower or 'sin_stock' in razon_lower or 'no stock' in razon_lower:
                    razones_normalizadas.append('sin_stock')
                elif 'desiste' in razon_lower or 'cliente desiste' in razon_lower:
                    razones_normalizadas.append('cliente_desiste')
                elif 'precio' in razon_lower or 'caro' in razon_lower:
                    razones_normalizadas.append('precio_alto')
                elif 'no disponible' in razon_lower or 'indisponible' in razon_lower:
                    razones_normalizadas.append('producto_no_disponible')
                elif 'no interesado' in razon_lower or 'no le interesa' in razon_lower:
                    razones_normalizadas.append('cliente_no_interesado')
                else:
                    # Mantener razón original normalizada
                    razones_normalizadas.append(razon_lower.replace(' ', '_'))
            
            # Generar WordCloud con frecuencias (cuenta duplicados)
            from collections import Counter
            frecuencias = Counter(razones_normalizadas)
            
            if not frecuencias:
                logger.warning("⚠️ No hay razones válidas después de normalización")
                return
            
            wordcloud = WordCloud(
                width=800, 
                height=400,
                background_color='white',
                colormap='Reds',
                max_words=50,
                relative_scaling=0.5,
                min_font_size=10
            ).generate_from_frequencies(frecuencias)
            
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.imshow(wordcloud, interpolation='bilinear')
            ax.axis('off')
            ax.set_title('Razones de No Resolución de Necesidades', fontsize=14, pad=20)
            
            self.visualizations['wordcloud_no_resolucion'] = fig
            logger.info(f"✅ Gráfico 4: WordCloud No Resolución generado ({len(razones)} razones → {len(frecuencias)} únicas)")
            
        except Exception as e:
            logger.error(f"Error en wordcloud no resolución: {str(e)}")
    
    def _visualizar_tipo_interaccion(self, columna='sale_consultation'):
        """Gráfico 5: Tipo de Interacción (Pie Chart)"""
        try:
            venta_exitosa = 0
            solo_consulta = 0
            venta_perdida = 0
            mixta = 0
            indeterminado = 0
            
            if columna in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict):
                        tipo_interaccion = data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            valor = tipo_interaccion.get('valor', '')
                            venta_perdida_flag = tipo_interaccion.get('venta_perdida', False)
                            
                            # CORRECCIÓN: Usar 'venta_efectiva' (no 'venta_exitosa')
                            if valor == 'venta_efectiva':
                                venta_exitosa += 1
                            elif valor == 'solo_consulta':
                                if venta_perdida_flag:
                                    venta_perdida += 1
                                else:
                                    solo_consulta += 1
                            elif valor == 'mixta':
                                mixta += 1
                            elif valor == 'indeterminado':
                                indeterminado += 1
            
            # Incluir solo categorías con valores > 0
            labels = []
            values = []
            colors = []
            
            if venta_exitosa > 0:
                labels.append('Venta Exitosa')
                values.append(venta_exitosa)
                colors.append('#2ecc71')
            
            if solo_consulta > 0:
                labels.append('Solo Consulta')
                values.append(solo_consulta)
                colors.append('#3498db')
            
            if venta_perdida > 0:
                labels.append('Venta Perdida')
                values.append(venta_perdida)
                colors.append('#e74c3c')
            
            if mixta > 0:
                labels.append('Mixta')
                values.append(mixta)
                colors.append('#f39c12')
            
            if indeterminado > 0:
                labels.append('Indeterminado')
                values.append(indeterminado)
                colors.append('#95a5a6')
            
            fig = go.Figure(data=[go.Pie(
                labels=labels, 
                values=values,
                marker=dict(colors=colors),
                textinfo='label+percent',
                textposition='outside',
                hole=0.3
            )])
            
            fig.update_layout(
                title='Distribución de Tipos de Interacción',
                showlegend=True,
                height=500
            )
            
            self.visualizations['pie_tipo_interaccion'] = fig
            logger.info(f"✅ Gráfico 5: Tipo de Interacción generado (Total: {sum(values)} - Efectiva:{venta_exitosa}, Consulta:{solo_consulta}, Perdida:{venta_perdida}, Mixta:{mixta})")
            
        except Exception as e:
            logger.error(f"Error en tipo interacción: {str(e)}")
    
    def _visualizar_severidad_quejas(self, columna='complaints'):
        """Gráfico 15: Quejas por Categoría y Severidad (Grouped Bar Chart)"""
        try:
            # Usar dimension_principal como categoría (ya que categoria_rag está vacío)
            # Estructura: {dimension: {severidad: count}}
            dimension_severidad = {}
            
            if columna in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict) and 'queja' in data:
                        queja_obj = data['queja']
                        if isinstance(queja_obj, dict) and queja_obj.get('hay_queja', False):
                            # Usar dimension_principal como categoría
                            dimension = queja_obj.get('dimension_principal', 'Sin especificar')
                            severidad = queja_obj.get('severidad', 'media')
                            
                            # Normalizar dimensión
                            if dimension and str(dimension).strip():
                                dimension = str(dimension).strip().capitalize()
                            else:
                                dimension = 'Sin especificar'
                            
                            # Normalizar severidad
                            severidad_lower = str(severidad).lower().strip()
                            if severidad_lower in ['baja', 'leve']:
                                severidad_norm = 'leve'
                            elif severidad_lower in ['media', 'moderada']:
                                severidad_norm = 'moderada'
                            elif severidad_lower == 'alta':
                                severidad_norm = 'alta'
                            elif severidad_lower in ['critica', 'crítica']:
                                severidad_norm = 'critica'
                            else:
                                severidad_norm = 'moderada'
                            
                            # Agregar al contador
                            if dimension not in dimension_severidad:
                                dimension_severidad[dimension] = {'leve': 0, 'moderada': 0, 'alta': 0, 'critica': 0}
                            dimension_severidad[dimension][severidad_norm] += 1
            
            if not dimension_severidad:
                logger.warning("⚠️ No hay datos de quejas para visualizar")
                return
            
            # Preparar datos para gráfico agrupado
            dimensiones = list(dimension_severidad.keys())
            severidades = ['Leve', 'Moderada', 'Alta', 'Crítica']
            severidades_keys = ['leve', 'moderada', 'alta', 'critica']
            colors = ['#f39c12', '#e67e22', '#e74c3c', '#c0392b']
            
            fig = go.Figure()
            
            # Cada severidad es una serie (agrupadas por dimensión)
            for sev, sev_key, color in zip(severidades, severidades_keys, colors):
                values = [dimension_severidad[dim][sev_key] for dim in dimensiones]
                # Solo agregar si hay al menos un valor > 0
                if sum(values) > 0:
                    # Calcular porcentaje para cada dimensión
                    total_por_dim = [sum(dimension_severidad[dim].values()) for dim in dimensiones]
                    porcentajes = [f"{v}/{total_por_dim[i]} ({v/total_por_dim[i]*100:.1f}%)" if v > 0 and total_por_dim[i] > 0 else '' 
                                   for i, v in enumerate(values)]
                    
                    fig.add_trace(go.Bar(
                        name=sev,
                        x=dimensiones,
                        y=values,
                        text=[str(v) if v > 0 else '' for v in values],
                        textposition='outside',
                        textfont=dict(size=12, family='Arial Black'),
                        marker=dict(color=color),
                        hovertemplate='<b>%{x}</b><br>Severidad: ' + sev + '<br>Cantidad: %{y}<br>' + 
                                      '<br>'.join([f'{dim}: {porcentajes[i]}' for i, dim in enumerate(dimensiones)]) +
                                      '<extra></extra>'
                    ))
            
            total_quejas = sum([sum(dimension_severidad[dim].values()) for dim in dimensiones])
            
            fig.update_layout(
                title={
                    'text': f'Distribución de Quejas: Categoría vs Severidad (Total: {total_quejas})',
                    'font': {'size': 16, 'family': 'Arial Black'}
                },
                xaxis_title='Categoría de Queja',
                yaxis_title='Número de Quejas',
                barmode='group',
                showlegend=True,
                legend=dict(
                    title='Nivel de Severidad', 
                    orientation='v', 
                    yanchor='top', 
                    y=0.99, 
                    xanchor='right', 
                    x=0.99,
                    bgcolor='rgba(255, 255, 255, 0.8)',
                    bordercolor='gray',
                    borderwidth=1
                ),
                height=500,
                xaxis={'categoryorder': 'total descending'},
                yaxis=dict(gridcolor='lightgray', zeroline=False, dtick=1),
                plot_bgcolor='white',
                font=dict(size=12),
                margin=dict(t=80, b=60, l=60, r=140)
            )
            
            self.visualizations['bar_severidad_quejas_cruzado'] = fig
            logger.info(f"✅ Gráfico 15: Quejas por Categoría y Severidad generado ({len(dimensiones)} categorías, {total_quejas} quejas)")
            
        except Exception as e:
            logger.error(f"Error en severidad quejas: {str(e)}")
    
    def _visualizar_iniciativa_promociones(self, columna='promotions'):
        """Gráfico 11: Iniciativa de Mención de Promociones (Pie Chart)"""
        try:
            iniciativa_counts = {'asesor_proactivo': 0, 'cliente_pregunta': 0, 'no_aplica': 0}
            
            if columna in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict):
                        mencion = data.get('mencion_promocion', {})
                        if isinstance(mencion, dict):
                            if mencion.get('hay_mencion', False):
                                iniciativa = mencion.get('iniciativa', 'no_aplica')
                                if iniciativa in iniciativa_counts:
                                    iniciativa_counts[iniciativa] += 1
                                else:
                                    iniciativa_counts['no_aplica'] += 1
                            else:
                                iniciativa_counts['no_aplica'] += 1
            
            labels = ['Asesor Proactivo', 'Cliente Pregunta', 'No Aplica']
            values = [iniciativa_counts['asesor_proactivo'], 
                      iniciativa_counts['cliente_pregunta'], 
                      iniciativa_counts['no_aplica']]
            colors = ['#2ecc71', '#3498db', '#95a5a6']
            
            fig = go.Figure(data=[go.Pie(
                labels=labels, 
                values=values,
                marker=dict(colors=colors),
                textinfo='label+percent',
                textposition='outside',
                hole=0.3
            )])
            
            fig.update_layout(
                title='Iniciativa de Mención de Promociones',
                showlegend=True,
                height=500
            )
            
            self.visualizations['pie_iniciativa_promociones'] = fig
            logger.info(f"✅ Gráfico 11: Iniciativa Promociones generado (Total: {sum(values)})")
            
        except Exception as e:
            logger.error(f"Error en iniciativa promociones: {str(e)}")
    
    def _visualizar_tipo_promociones(self, columna='promotions'):
        """Gráfico 12: Tipo de Promociones Mencionadas (Bar Chart)"""
        try:
            tipo_counts = {}
            
            if columna in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict):
                        mencion = data.get('mencion_promocion', {})
                        if isinstance(mencion, dict) and mencion.get('hay_mencion', False):
                            tipo = mencion.get('tipo_promocion', 'OTRO')
                            if tipo and tipo.strip():
                                tipo_counts[tipo] = tipo_counts.get(tipo, 0) + 1
            
            if not tipo_counts:
                logger.warning("⚠️ No hay tipos de promociones para visualizar")
                return
            
            # Ordenar por frecuencia
            tipos_sorted = sorted(tipo_counts.items(), key=lambda x: x[1], reverse=True)
            
            tipos = [item[0] for item in tipos_sorted]
            counts = [item[1] for item in tipos_sorted]
            
            fig = go.Figure(data=[go.Bar(
                x=counts,
                y=tipos,
                orientation='h',
                marker=dict(color='#9b59b6'),
                text=counts,
                textposition='outside',
                textfont=dict(size=10)
            )])
            
            fig.update_layout(
                title='Tipos de Promociones Mencionadas',
                xaxis_title='Número de Menciones',
                yaxis_title='Tipo de Promoción',
                yaxis=dict(autorange="reversed"),
                height=max(400, len(tipos) * 40),
                showlegend=False
            )
            
            self.visualizations['bar_tipo_promociones'] = fig
            logger.info(f"✅ Gráfico 12: Tipos de Promociones generado ({len(tipos)} tipos)")
            
        except Exception as e:
            logger.error(f"Error en tipo promociones: {str(e)}")

    # ===============================================================
    # FUNCIONES OBSOLETAS (NETLIFE/ISP) - NO USAR EN FARMAMIA
    # ===============================================================

    def _visualizar_cancelacion_retencion(self, columna):
        """Visualizaciones definitivas para cancelación y retención - MEJORADO"""
        categoria = "Cancelación y Retención"
        
        # Extraer métricas de retención
        df_ret = pd.json_normalize(self.df[columna].apply(self._extraer_metricas_retencion))
        df_combined = pd.concat([self.df, df_ret], axis=1)
        
        # Colores estandarizados Netlife
        colores_netlife = {
            'primary': '#1f4788',
            'secondary': '#ff7f0e', 
            'success': '#2ca02c',
            'danger': '#d62728',
            'warning': '#ff7f0e',
            'info': '#17a2b8',
            'neutral': '#7f7f7f'
        }
        
        # Inicializaciones para evitar variables no definidas
        visualizations = []
        agg_daily = None
        tipos_estrategias = []
        
        try:
            # 1. Línea - Intentos de cancelación por día
            if 'archivo_dia' in df_combined.columns and 'cancel_intent_detected' in df_combined.columns:
                agg_daily = (df_combined.groupby('archivo_dia')
                           .agg(conversaciones=('cancel_intent_detected', 'size'),
                                intentos_cancel=('cancel_intent_detected', 'sum'),
                                intentos_retener=('agente_intento_retener', 'sum'),
                                clientes_retenidos=('cliente_retenido', 'sum'))
                           .reset_index())
                
                fig = px.line(agg_daily, x='archivo_dia', y='intentos_cancel',
                            markers=True, template='plotly_white',
                            color_discrete_sequence=[colores_netlife['danger']])
                fig.update_layout(
                    xaxis_title='Día',
                    yaxis_title='Intentos de Cancelación',
                    title=None,
                    margin=dict(t=60, b=80, l=60, r=60)
                )
                visualizations.append(('line_cancelacion_dia', fig))
            
            # 2. Donut - Distribución global de intención de cancelación
            if 'cancel_intent_detected' in df_combined.columns:
                sin_intento = (~df_combined['cancel_intent_detected']).sum()
                con_intento = df_combined['cancel_intent_detected'].sum()
                
                fig = go.Figure(go.Pie(
                    labels=['Sin intento', 'Con intento'],
                    values=[sin_intento, con_intento],
                    hole=.5,  # Donut chart
                    marker_colors=[colores_netlife['primary'], colores_netlife['danger']]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('donut_intencion_cancelacion', fig))
            
            # 3. Barras - Servicios con mayor intención de cancelar
            # Preferir listas ya normalizadas del DataFrame combinado
            servicios_all = []
            if 'servicios_cancelar_lista' in df_combined.columns:
                for v in df_combined['servicios_cancelar_lista'].dropna():
                    if isinstance(v, (list, tuple, set)):
                        servicios_all.extend(list(v))
                    elif isinstance(v, str) and v.strip():
                        servicios_all.append(v)
            # Fallback: leer desde JSON crudo si no hay datos normalizados
            if not servicios_all:
                servicios_all = extraer_listas_de_json(self.df, columna, 'servicios_a_cancelar')
            if servicios_all:
                sv = pd.Series(servicios_all).value_counts().head(10).reset_index()
                sv.columns = ['Servicio', 'Frecuencia']
                sv['Porcentaje'] = (sv['Frecuencia'] / sv['Frecuencia'].sum() * 100).round(1)
                
                fig = px.bar(sv, x='Servicio', y='Porcentaje',
                           template='plotly_white',
                           color_discrete_sequence=[colores_netlife['primary']],
                           text='Porcentaje')
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='inside', textfont=dict(color='white'))
                fig.update_layout(
                    yaxis_title='Porcentaje (%)',
                    xaxis={'tickangle': 45},
                    title=None,
                    margin=dict(t=80, b=140, l=60, r=60)
                )
                visualizations.append(('bar_servicios_cancelar', fig))
            
            # 4. WordCloud - Servicios (usando frases completas)
            if servicios_all:
                wc_fig = self._generar_wordcloud_frases(servicios_all, 'Servicios a Cancelar')
                if wc_fig:
                    visualizations.append(('wordcloud_servicios', wc_fig))
            
            # 5. Barras - Motivos de cancelación
            motivos_all = []
            if 'motivos_cancelacion_lista' in df_combined.columns:
                for v in df_combined['motivos_cancelacion_lista'].dropna():
                    if isinstance(v, (list, tuple, set)):
                        motivos_all.extend(list(v))
                    elif isinstance(v, str) and v.strip():
                        motivos_all.append(v)
            if not motivos_all:
                motivos_all = extraer_listas_de_json(self.df, columna, 'motivos_cancelacion')
            if motivos_all:
                mt = pd.Series(motivos_all).value_counts().head(10).reset_index()
                mt.columns = ['Motivo', 'Frecuencia']
                mt['Porcentaje'] = (mt['Frecuencia'] / mt['Frecuencia'].sum() * 100).round(1)
                
                fig = px.bar(mt, x='Motivo', y='Porcentaje',
                           template='plotly_white',
                           color_discrete_sequence=[colores_netlife['secondary']],
                           text='Porcentaje')
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='inside', textfont=dict(color='white'))
                fig.update_layout(
                    yaxis_title='Porcentaje (%)',
                    xaxis={'tickangle': 45},
                    title=None,
                    margin=dict(t=80, b=140, l=60, r=60)
                )
                visualizations.append(('bar_motivos_cancelacion', fig))
            
            # 6. WordCloud - Motivos (usando frases completas)
            if motivos_all:
                wc_fig = self._generar_wordcloud_frases(motivos_all, 'Motivos de Cancelación')
                if wc_fig:
                    visualizations.append(('wordcloud_motivos', wc_fig))
            
            # 7. Línea - Intentos de retención por día (recalcular local si es necesario)
            if 'archivo_dia' in df_combined.columns and 'agente_intento_retener' in df_combined.columns:
                agg_ret = (df_combined.groupby('archivo_dia')
                           .agg(intentos_retener=('agente_intento_retener', 'sum'))
                           .reset_index())
                fig = px.line(agg_ret, x='archivo_dia', y='intentos_retener',
                            markers=True, template='plotly_white',
                            color_discrete_sequence=[colores_netlife['info']])
                fig.update_layout(
                    xaxis_title='Día',
                    yaxis_title='Intentos de Retención',
                    title=None,
                    margin=dict(t=60, b=80, l=60, r=60)
                )
                visualizations.append(('line_retencion_dia', fig))
            
            # 8. Barras - Estrategias de retención
            tipos_estrategias = []
            # Preferir listas normalizadas
            if 'estrategias_tipo_lista' in df_combined.columns:
                for v in df_combined['estrategias_tipo_lista'].dropna():
                    if isinstance(v, (list, tuple, set)):
                        tipos_estrategias.extend(list(v))
                    elif isinstance(v, str) and v.strip():
                        tipos_estrategias.append(v)
            # Fallback: leer estructuras originales y extraer 'tipo'
            if not tipos_estrategias:
                estrategias_all = extraer_listas_de_json(self.df, columna, 'estrategias_utilizadas')
                if estrategias_all:
                    for estrategia in estrategias_all:
                        if isinstance(estrategia, dict) and 'tipo' in estrategia:
                            tipos_estrategias.append(estrategia['tipo'])
                
                if tipos_estrategias:
                    es = pd.Series(tipos_estrategias).value_counts().head(10).reset_index()
                    es.columns = ['Estrategia', 'Frecuencia']
                    es['Porcentaje'] = (es['Frecuencia'] / es['Frecuencia'].sum() * 100).round(1)
                    
                    fig = px.bar(es, x='Estrategia', y='Porcentaje',
                               template='plotly_white',
                               color_discrete_sequence=[colores_netlife['success']],
                               text='Porcentaje')
                    fig.update_traces(texttemplate='%{text:.1f}%', textposition='inside', textfont=dict(color='white'))
                    fig.update_layout(
                        yaxis_title='Porcentaje (%)',
                        xaxis={'tickangle': 45},
                        title=None,
                        margin=dict(t=80, b=140, l=60, r=60)
                    )
                    visualizations.append(('bar_estrategias_retencion', fig))
            
            # 9. WordCloud - Estrategias (usando frases completas)
            if tipos_estrategias:
                wc_fig = self._generar_wordcloud_frases(tipos_estrategias, 'Estrategias de Retención')
                if wc_fig:
                    visualizations.append(('wordcloud_estrategias', wc_fig))
            
            # 10. Donut - Resultado global de retención
            if 'cliente_retenido' in df_combined.columns:
                cliente_retenido_bool = safe_series_bool_conversion(df_combined['cliente_retenido'])
                no_retenido = (~cliente_retenido_bool).sum()
                retenido = cliente_retenido_bool.sum()
                
                fig = go.Figure(go.Pie(
                    labels=['No Retenido', 'Retenido'],
                    values=[no_retenido, retenido],
                    hole=.5,  # Donut chart
                    marker_colors=[colores_netlife['danger'], colores_netlife['success']]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('donut_resultado_retencion', fig))
            
            # (Eliminado) Histograma - Número de ofertas por conversación
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de cancelación/retención: {str(e)}")
        
        self.visualizations[categoria] = visualizations
        
        # Calcular métricas resumen
        self.metrics_summary[categoria] = self._calcular_metricas_retencion(df_combined)

    def _extraer_metricas_retencion(self, ret_json):
        """Extrae métricas específicas de retención del JSON"""
        d = parse_json_seguro(ret_json)
        
        met = {
            'cancel_intent_detected': False,
            'servicios_cancelar_lista': [],
            'servicios_cancelar_n': 0,
            'motivos_cancelacion_lista': [],
            'motivos_cancelacion_n': 0,
            'nivel_determinacion': 'N/A',
            'agente_intento_retener': False,
            'estrategias_tipo_lista': [],
            'ofertas_realizadas': 0,
            'nivel_esfuerzo': 'N/A',
            'calidad_retencion': np.nan,
            'departamento_retencion_mencionado': False,
            'cliente_retenido': False,
            'tiempo_dedicado_retencion': 'N/A',
            'efectividad_agente': 'N/A'
        }
        
        if not isinstance(d, dict):
            return met
        
        # Intento de cancelación
        intento = d.get('intento_cancelacion', {})
        met['cancel_intent_detected'] = intento.get('detectado', False)
        met['servicios_cancelar_lista'] = intento.get('servicios_a_cancelar', []) or []
        met['servicios_cancelar_n'] = len(met['servicios_cancelar_lista'])
        met['motivos_cancelacion_lista'] = intento.get('motivos_cancelacion', []) or []
        met['motivos_cancelacion_n'] = len(met['motivos_cancelacion_lista'])
        met['nivel_determinacion'] = intento.get('nivel_determinacion', 'N/A')
        
        # Esfuerzo de retención
        esfuerzo = d.get('esfuerzo_retencion', {})
        met['agente_intento_retener'] = esfuerzo.get('agente_intento_retener', False)
        estr = esfuerzo.get('estrategias_utilizadas', [])
        met['estrategias_tipo_lista'] = [e.get('tipo') for e in estr if isinstance(e, dict)]
        met['ofertas_realizadas'] = len(estr)
        met['nivel_esfuerzo'] = esfuerzo.get('nivel_esfuerzo', 'N/A')
        met['calidad_retencion'] = esfuerzo.get('calidad_retencion', np.nan)
        met['departamento_retencion_mencionado'] = esfuerzo.get('departamento_retencion_mencionado', False)
        
        # Resultado
        resultado = d.get('resultado', {})
        met['cliente_retenido'] = resultado.get('cliente_retenido', False)
        
        # Métricas
        metricas = d.get('metricas', {})
        met['tiempo_dedicado_retencion'] = metricas.get('tiempo_dedicado_retencion', 'N/A')
        met['efectividad_agente'] = metricas.get('efectividad_agente', 'N/A')
        
        return met

    def _visualizar_identificacion_productos(self, columna):
        """Visualizaciones para identificación de productos - MEJORADO"""
        categoria = "Identificación de Productos"
        visualizations = []
        
        try:
            # 1. Top 10 Productos Más Mencionados (MANTENER)
            productos_mencionados = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'productos_mencionados' in data:
                    productos = data['productos_mencionados']
                    if isinstance(productos, list):
                        for item in productos:
                            if isinstance(item, str):
                                productos_mencionados.append(item)
                            elif isinstance(item, dict):
                                if 'producto_inferido' in item and item['producto_inferido']:
                                    productos_mencionados.append(str(item['producto_inferido']))
                                elif 'producto' in item and item['producto']:
                                    productos_mencionados.append(str(item['producto']))
            
            productos_validos = filter_valid_values(productos_mencionados)
            if productos_validos:
                prod_counts = pd.Series(productos_validos).value_counts().head(10)
                # Convertir a porcentajes
                prod_percentages = (prod_counts / prod_counts.sum() * 100).round(1)
                
                fig = px.bar(x=prod_percentages.index.astype(str), y=prod_percentages.values,
                           template='plotly_white',
                           color_discrete_sequence=['#1f4788'],
                           text=prod_percentages.values)
                
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='inside', textfont=dict(color='white'))
                fig.update_layout(
                    xaxis_title='Productos',
                    yaxis_title='Porcentaje (%)',
                    xaxis={'tickangle': 45},
                    title=None,
                    margin=dict(t=60, b=120, l=60, r=60)  # Más margen para etiquetas
                )
                
                visualizations.append(('bar_productos_mencionados', fig))
            
            # 2. Distribución de Intenciones Principales (MANTENER)
            intenciones = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'intencion_principal' in data:
                    intenciones.append(data['intencion_principal'])
            
            intenciones_validas = filter_valid_values(intenciones)
            if intenciones_validas:
                int_counts = pd.Series(intenciones_validas).value_counts().reset_index()
                int_counts.columns = ['Intención', 'Frecuencia']
                int_counts['Porcentaje'] = (int_counts['Frecuencia'] / int_counts['Frecuencia'].sum() * 100).round(1)
                
                # Convertir a donut chart usando go.Pie
                fig = go.Figure(go.Pie(
                    labels=int_counts['Intención'],
                    values=int_counts['Porcentaje'],
                    hole=.5,  # Donut chart
                    marker_colors=[self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), self.colors.get('secondary', '#ff7f0e'), self.colors.get('success', '#2ca02c'), self.colors.get('warning', '#ff7f0e'), self.colors.get('danger', '#d62728'), self.colors.get('neutral', '#7f7f7f')]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('pie_intenciones', fig))
            
            # 3. NUEVO: Gráfico de barras agrupadas para cruce Productos x Intenciones
            if productos_validos and intenciones_validas:
                # Crear matriz de productos x intenciones
                matriz_data = []
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict):
                        productos = data.get('productos_mencionados', [])
                        intencion = data.get('intencion_principal', '')
                        
                        if productos and intencion:
                            for item in productos:
                                producto = ''
                                if isinstance(item, str):
                                    producto = item
                                elif isinstance(item, dict):
                                    producto = item.get('producto_inferido', item.get('producto', ''))
                                
                                if producto and intencion:
                                    matriz_data.append({'Producto': producto, 'Intención': intencion})
                
                if matriz_data:
                    df_matriz = pd.DataFrame(matriz_data)
                    # Crear tabla cruzada
                    crosstab = pd.crosstab(df_matriz['Producto'], df_matriz['Intención'])
                    
                    # Tomar solo los top 8 productos y top 6 intenciones para mejor visualización
                    top_productos = crosstab.sum(axis=1).nlargest(8).index
                    top_intenciones = crosstab.sum(axis=0).nlargest(6).index
                    crosstab_filtered = crosstab.loc[top_productos, top_intenciones]
                    
                    # OPCIÓN 1: GRÁFICO DE BARRAS AGRUPADAS
                    # Convertir a porcentajes por producto
                    crosstab_percentages = crosstab_filtered.div(crosstab_filtered.sum(axis=1), axis=0) * 100
                    crosstab_percentages = crosstab_percentages.round(1)
                    
                    # Convertir a formato largo para barras agrupadas
                    crosstab_melted = crosstab_percentages.reset_index().melt(
                        id_vars='Producto', 
                        var_name='Intención', 
                        value_name='Porcentaje'
                    )
                    
                    # Colores estandarizados Netlife
                    colores_netlife = ['#1f4788', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b']
                    
                    fig_barras = px.bar(crosstab_melted, 
                                      x='Producto', 
                                      y='Porcentaje',
                                      color='Intención',
                                      template='plotly_white',
                                      color_discrete_sequence=colores_netlife,
                                      text='Porcentaje')
                    
                    # Labels centrados dentro de las barras y sin 100%
                    fig_barras.update_traces(
                        texttemplate='%{text:.1f}%', 
                        textposition='inside',  # Centrado dentro
                        textfont=dict(color='white', size=10)  # Texto blanco para contraste
                    )
                    fig_barras.update_layout(
                        xaxis_title='Producto',
                        yaxis_title='Porcentaje (%)',
                        xaxis={'tickangle': 45},
                        yaxis={'range': [0, 100]},  # Sin mostrar 100% arriba automáticamente
                        title=None,
                        legend=dict(
                            orientation="h",
                            yanchor="bottom",
                            y=1.15,  # Mover leyenda más arriba
                            xanchor="center",
                            x=0.5
                        ),
                        margin=dict(t=120, b=120, l=60, r=60)  # Más margen superior para leyenda y etiquetas
                    )
                    
                    visualizations.append(('bar_grouped_productos_intenciones', fig_barras))

            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de productos: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_resolucion_problemas(self, columna):
        """Visualizaciones para resolución de problemas - MEJORADO"""
        categoria = "Resolución de Problemas"
        visualizations = []
        
        try:
            # 1. Top 10 Categorías de Problemas (MANTENER)
            problemas_all = extraer_listas_de_json(self.df, columna, 'problemas_identificados')
            if problemas_all:
                categorias_problemas = []
                frases_clave_problema = []
                estados_resolucion = []
                satisfaccion_general = []
                efectividad_agente = []
                gravedad_problemas = []
                descripciones_problemas = []
                
                for problema in problemas_all:
                    if isinstance(problema, dict):
                        if 'categoria' in problema:
                            categorias_problemas.append(problema['categoria'])
                        if 'frases_clave_problema' in problema:
                            # Mantener frases completas en lugar de separarlas
                            frases_problema = problema['frases_clave_problema']
                            if isinstance(frases_problema, list):
                                frases_clave_problema.extend(frases_problema)
                            elif isinstance(frases_problema, str):
                                frases_clave_problema.append(frases_problema)
                        if 'estado_resolucion' in problema:
                            estados_resolucion.append(problema['estado_resolucion'])
                        if 'gravedad' in problema:
                            gravedad_problemas.append(problema['gravedad'])
                        if 'descripcion' in problema:
                            descripciones_problemas.append(problema['descripcion'])
                
                # Extraer datos del resumen
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row[columna])
                    if isinstance(data, dict) and 'resumen' in data:
                        resumen = data['resumen']
                        if isinstance(resumen, dict):
                            if 'satisfaccion_general' in resumen:
                                satisfaccion_general.append(resumen['satisfaccion_general'])
                            if 'efectividad_agente' in resumen:
                                try:
                                    efectividad_agente.append(float(resumen['efectividad_agente']))
                                except:
                                    pass
                
                categorias_validas = filter_valid_values(categorias_problemas)
                if categorias_validas:
                    cat_counts = pd.Series(categorias_validas).value_counts().head(10).reset_index()
                    cat_counts.columns = ['Categoría', 'Frecuencia']
                    cat_counts['Porcentaje'] = (cat_counts['Frecuencia'] / cat_counts['Frecuencia'].sum() * 100).round(1)
                    
                    fig = px.bar(cat_counts, x='Categoría', y='Porcentaje',
                               template='plotly_white',
                               color_discrete_sequence=['#1f4788'],
                               text='Porcentaje')
                    fig.update_traces(texttemplate='%{text:.1f}%', textposition='inside', textfont=dict(color='white'))
                    fig.update_xaxes(tickangle=45, tickmode='linear')
                    fig.update_layout(
                        yaxis_title='Porcentaje (%)', 
                        title=None,
                        margin=dict(t=80, b=160, l=80, r=80),  # Márgenes más amplios para labels largos
                        height=500  # Altura fija para mejor proporción
                    )
                    visualizations.append(('bar_categorias_problemas', fig))
                
                # 2. NUEVO: WordCloud de frases_clave_problema (usando frases completas)
                frases_validas = filter_valid_values(frases_clave_problema)
                if frases_validas:
                    wc_fig = self._generar_wordcloud_frases(frases_validas, 'Frases Clave de Problemas')
                    if wc_fig:
                        visualizations.append(('wordcloud_frases_problemas', wc_fig))
                

                
                # 4. NUEVO: Density plot de efectividad_agente con línea roja indicando la media
                if efectividad_agente:
                    efectividad_valida = [x for x in efectividad_agente if x > 0]
                    if efectividad_valida:
                        media_efectividad = np.mean(efectividad_valida)
                        
                        # Crear density plot como curva usando KDE
                        from scipy.stats import gaussian_kde
                        
                        # Crear KDE
                        kde = gaussian_kde(efectividad_valida)
                        x_range = np.linspace(min(efectividad_valida), max(efectividad_valida), 200)
                        density = kde(x_range)
                        
                        fig = go.Figure()
                        
                        # Agregar curva de densidad
                        fig.add_trace(go.Scatter(
                            x=x_range,
                            y=density,
                            mode='lines',
                            name='Densidad',
                            line=dict(color=self.colors.get('primary', '#1f77b4'), width=3),
                            fill='tozeroy',
                            fillcolor=f"rgba(31, 71, 136, 0.3)"  # Azul Netlife con transparencia
                        ))
                        
                        # Línea roja para la media
                        fig.add_vline(x=media_efectividad, line_dash="dash", line_color="red",
                                    annotation_text=f"Media: {media_efectividad:.1f}")
                        
                        fig.update_layout(
                            xaxis_title='Efectividad del Agente',
                            yaxis_title='Densidad',
                            template='plotly_white',
                            title=None
                        )
                        
                        visualizations.append(('density_efectividad_agente', fig))
                
                # 3. NUEVO: Gráfico de barras agrupadas Estado de Resolución vs Satisfacción
                estados_validos = filter_valid_values(estados_resolucion)
                satisfaccion_valida = filter_valid_values(satisfaccion_general)
                
                if estados_validos and satisfaccion_valida:
                    # Crear datos para cruce
                    cruce_data = []
                    for _, row in self.df.iterrows():
                        data = parse_json_seguro(row[columna])
                        if isinstance(data, dict):
                            problemas = data.get('problemas_identificados', [])
                            resumen = data.get('resumen', {})
                            satisfaccion = resumen.get('satisfaccion_general', '')
                            
                            for problema in problemas:
                                if isinstance(problema, dict):
                                    estado = problema.get('estado_resolucion', '')
                                    if estado and satisfaccion:
                                        cruce_data.append({'Estado': estado, 'Satisfacción': satisfaccion})
                    
                    if cruce_data:
                        df_cruce = pd.DataFrame(cruce_data)
                        crosstab = pd.crosstab(df_cruce['Estado'], df_cruce['Satisfacción'])
                        
                        # Convertir a porcentajes por estado
                        crosstab_percentages = crosstab.div(crosstab.sum(axis=1), axis=0) * 100
                        crosstab_percentages = crosstab_percentages.round(1)
                        
                        # Crear gráfico de barras agrupadas
                        fig_barras = go.Figure()
                        
                        # Mapeo específico de colores por nivel de satisfacción
                        colores_satisfaccion = {
                            'ALTA': self.colors.get('danger', '#d62728'),      # Rojo
                            'Alta': self.colors.get('danger', '#d62728'),      # Rojo
                            'MEDIA': self.colors.get('warning', '#ff7f0e'),    # Amarillo
                            'Media': self.colors.get('warning', '#ff7f0e'),    # Amarillo
                            'BAJA': self.colors.get('success', '#2ca02c'),     # Verde
                            'Baja': self.colors.get('success', '#2ca02c'),     # Verde
                            'MUY_ALTA': '#8B0000',                 # Rojo oscuro
                            'Muy Alta': '#8B0000',                 # Rojo oscuro
                            'MUY_BAJA': '#006400',                 # Verde oscuro
                            'Muy Baja': '#006400',                 # Verde oscuro
                        }
                        
                        # Colores por defecto para otros valores
                        colores_default = [
                            self.colors.get('info', '#17a2b8'),       # Azul claro
                            self.colors.get('secondary', '#ff7f0e'),  # Morado
                            '#FF6B6B',  # Coral
                            '#4ECDC4',  # Turquesa
                            '#45B7D1'   # Azul
                        ]
                        
                        for i, satisfaccion in enumerate(crosstab_percentages.columns):
                            # Usar mapeo específico si existe, sino usar colores por defecto
                            if satisfaccion in colores_satisfaccion:
                                color = colores_satisfaccion[satisfaccion]
                            else:
                                color = colores_default[i % len(colores_default)]
                            fig_barras.add_trace(go.Bar(
                                name=satisfaccion,
                                x=crosstab_percentages.index,
                                y=crosstab_percentages[satisfaccion].values,
                                marker_color=color,
                                text=crosstab_percentages[satisfaccion].values,
                                texttemplate='%{text:.1f}%',
                                textposition='outside'
                            ))
                        
                        fig_barras.update_layout(
                            barmode='group',
                            xaxis_title='Estado de Resolución',
                            yaxis_title='Porcentaje (%)',
                            template='plotly_white',
                            title=None,
                            legend=dict(
                                orientation="h",
                                yanchor="bottom",
                                y=1.15,  # Mover leyenda más arriba
                                xanchor="center",
                                x=0.5
                            ),
                            margin=dict(t=120, b=80, l=60, r=60)  # Más margen para leyenda y etiquetas
                        )
                        
                        visualizations.append(('bar_grouped_estado_satisfaccion', fig_barras))

            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de problemas: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_satisfaccion_cliente(self, columna):
        """Visualizaciones para satisfacción del cliente"""
        categoria = "Satisfacción del Cliente"
        visualizations = []
        
        try:
            # Nivel de satisfacción
            niveles_satisfaccion = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'nivel_satisfaccion' in data:
                    niveles_satisfaccion.append(data['nivel_satisfaccion'])
            
            if niveles_satisfaccion:
                sat_counts = pd.Series(niveles_satisfaccion).value_counts().reset_index()
                sat_counts.columns = ['Nivel', 'Frecuencia']
                # Convertir a donut chart usando go.Pie
                fig = go.Figure(go.Pie(
                    labels=sat_counts['Nivel'],
                    values=sat_counts['Frecuencia'],
                    hole=.5,  # Donut chart
                    marker_colors=[self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), self.colors.get('secondary', '#ff7f0e'), self.colors.get('success', '#2ca02c'), self.colors.get('warning', '#ff7f0e'), self.colors.get('danger', '#d62728'), self.colors.get('neutral', '#7f7f7f')]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('pie_satisfaccion', fig))
            
            # Indicadores de satisfacción/insatisfacción
            indicadores_all = extraer_listas_de_json(self.df, columna, 'indicadores_satisfaccion')
            if indicadores_all:
                ind_counts = pd.Series(indicadores_all).value_counts().head(15).reset_index()
                ind_counts.columns = ['Indicador', 'Frecuencia']
                # Convertir a porcentajes
                ind_counts['Porcentaje'] = (ind_counts['Frecuencia'] / ind_counts['Frecuencia'].sum() * 100).round(1)
                fig = px.bar(ind_counts, x='Indicador', y='Porcentaje',
                           
                           template='plotly_white',
                           text='Porcentaje')
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig.update_xaxes(tickangle=45)
                fig.update_layout(
                    yaxis_title='Porcentaje (%)',
                    margin=dict(t=60, b=140, l=60, r=60)  # Más margen inferior para etiquetas largas
                )
                visualizations.append(('bar_indicadores_satisfaccion', fig))
                
                # WordCloud de indicadores
                wc_fig = self._generar_wordcloud(indicadores_all, 'Indicadores de Satisfacción')
                if wc_fig:
                    visualizations.append(('wordcloud_indicadores', wc_fig))
            
            # NUEVO: Satisfacción por Operador
            operadores = self.df['Operador'].dropna()
            operadores_validos = operadores[operadores != 'NO IDENTIFICADO']
            
            if len(operadores_validos) > 0:
                # Extraer satisfacción por operador
                satisfaccion_operador_data = []
                
                for _, row in self.df.iterrows():
                    operador = row.get('Operador', 'NO IDENTIFICADO')
                    if operador != 'NO IDENTIFICADO':
                        data = parse_json_seguro(row[columna])
                        if isinstance(data, dict) and 'nivel_satisfaccion' in data:
                            satisfaccion_operador_data.append({
                                'Operador': operador,
                                'Satisfacción': data['nivel_satisfaccion']
                            })
                
                if satisfaccion_operador_data:
                    df_sat_op = pd.DataFrame(satisfaccion_operador_data)
                    # Crear tabla cruzada con porcentajes
                    crosstab = pd.crosstab(df_sat_op['Operador'], df_sat_op['Satisfacción'], normalize='index') * 100
                    
                    if not crosstab.empty:
                        # Crear gráfico de barras agrupadas
                        fig_sat_op = go.Figure()
                        
                        # Colores específicos por nivel de satisfacción
                        colores_satisfaccion = {
                            'ALTA': self.colors.get('success', '#2ca02c'),
                            'Alta': self.colors.get('success', '#2ca02c'),
                            'MEDIA': self.colors.get('warning', '#ff7f0e'),
                            'Media': self.colors.get('warning', '#ff7f0e'),
                            'BAJA': self.colors.get('danger', '#d62728'),
                            'Baja': self.colors.get('danger', '#d62728')
                        }
                        
                        colores_default = [self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), self.colors.get('secondary', '#ff7f0e')]
                        
                        for i, satisfaccion in enumerate(crosstab.columns):
                            color = colores_satisfaccion.get(satisfaccion, colores_default[i % len(colores_default)])
                            fig_sat_op.add_trace(go.Bar(
                                name=satisfaccion,
                                x=crosstab.index,
                                y=crosstab[satisfaccion].values,
                                marker_color=color,
                                text=crosstab[satisfaccion].round(1).values,
                                texttemplate='%{text}%',
                                textposition='outside'
                            ))
                        
                        fig_sat_op.update_layout(
                            barmode='group',
                            xaxis_title='Operador',
                            yaxis_title='Porcentaje (%)',
                            template='plotly_white',
                            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
                            margin=dict(t=120, b=100, l=60, r=60),
                            title=None
                        )
                        fig_sat_op.update_xaxes(tickangle=45)
                        
                        visualizations.append(('bar_satisfaccion_operador', fig_sat_op))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de satisfacción: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_comunicacion_efectiva(self, columna):
        """Visualizaciones para comunicación efectiva"""
        categoria = "Comunicación Efectiva"
        visualizations = []
        
        try:
            # Nivel de comunicación
            niveles_comunicacion = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'nivel_comunicacion' in data:
                    niveles_comunicacion.append(data['nivel_comunicacion'])
            
            if niveles_comunicacion:
                com_counts = pd.Series(niveles_comunicacion).value_counts().reset_index()
                com_counts.columns = ['Nivel', 'Frecuencia']
                # Convertir a porcentajes
                com_counts['Porcentaje'] = (com_counts['Frecuencia'] / com_counts['Frecuencia'].sum() * 100).round(1)
                fig = px.bar(com_counts, x='Nivel', y='Porcentaje',
                           
                           template='plotly_white',
                           text='Porcentaje')
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig.update_layout(
                    yaxis_title='Porcentaje (%)',
                    margin=dict(t=60, b=80, l=60, r=60)
                )
                visualizations.append(('bar_niveles_comunicacion', fig))
            
            # Frases de empatía detectadas
            frases_empatia = extraer_listas_de_json(self.df, columna, 'frases_empatia_detectadas')
            if frases_empatia:
                emp_counts = pd.Series(frases_empatia).value_counts().head(10).reset_index()
                emp_counts.columns = ['Frase', 'Frecuencia']
                # Convertir a porcentajes
                emp_counts['Porcentaje'] = (emp_counts['Frecuencia'] / emp_counts['Frecuencia'].sum() * 100).round(1)
                fig = px.bar(emp_counts, x='Frase', y='Porcentaje',
                           
                           template='plotly_white',
                           text='Porcentaje')
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig.update_xaxes(tickangle=45)
                fig.update_layout(
                    yaxis_title='Porcentaje (%)',
                    margin=dict(t=60, b=140, l=60, r=60)  # Más margen para frases largas
                )
                visualizations.append(('bar_frases_empatia', fig))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de comunicación: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_protocolo(self, columna):
        """Visualizaciones para cumplimiento de protocolos - MEJORADO"""
        categoria = "Protocolo"
        visualizations = []
        
        try:
            # NUEVO: Parallel Categories Diagram mostrando el flujo por fases del protocolo
            flujo_data = []
            
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'detalle' in data:
                    detalle = data['detalle']
                    if isinstance(detalle, dict):
                        # Extraer estado binario de cada fase del protocolo (SÍ/NO)
                        # Umbral: puntaje >= 15 (60% de 25) = SÍ, < 15 = NO
                        
                        # Para las primeras 3 etapas, usar tanto 'cumplido' como puntaje
                        saludo_puntaje = detalle.get('saludo_inicial', {}).get('puntaje', 0) or 0
                        saludo_cumplido = detalle.get('saludo_inicial', {}).get('cumplido', False)
                        saludo = 'SÍ' if (saludo_cumplido and saludo_puntaje >= 15) else 'NO'
                        
                        verificacion_puntaje = detalle.get('verificacion_identidad', {}).get('puntaje', 0) or 0
                        verificacion_cumplido = detalle.get('verificacion_identidad', {}).get('cumplido', False)
                        verificacion = 'SÍ' if (verificacion_cumplido and verificacion_puntaje >= 15) else 'NO'
                        
                        despedida_puntaje = detalle.get('despedida_formal', {}).get('puntaje', 0) or 0
                        despedida_cumplido = detalle.get('despedida_formal', {}).get('cumplido', False)
                        despedida = 'SÍ' if (despedida_cumplido and despedida_puntaje >= 15) else 'NO'
                        
                        # Para comunicación verbal, solo usar puntaje
                        comunicacion_puntaje = detalle.get('comunicacion_verbal', {}).get('puntaje', 0) or 0
                        comunicacion = 'SÍ' if comunicacion_puntaje >= 15 else 'NO'
                        
                        flujo_data.append({
                            'Saludo Inicial': saludo,
                            'Verificación Identidad': verificacion,
                            'Despedida Formal': despedida,
                            'Comunicación Verbal': comunicacion,
                            'Count': 1
                        })
            
            if flujo_data:
                df_flujo = pd.DataFrame(flujo_data)
                # Agrupar por combinaciones únicas
                df_flujo_agg = df_flujo.groupby(['Saludo Inicial', 'Verificación Identidad', 'Despedida Formal', 'Comunicación Verbal']).sum().reset_index()
                
                # Calcular porcentajes por etapa (SÍ y NO)
                total_conversaciones = df_flujo['Count'].sum()
                porcentajes_etapas = {}
                for etapa in ['Saludo Inicial', 'Verificación Identidad', 'Despedida Formal', 'Comunicación Verbal']:
                    si_count = df_flujo[df_flujo[etapa] == 'SÍ']['Count'].sum()
                    no_count = df_flujo[df_flujo[etapa] == 'NO']['Count'].sum()
                    pct_si = (si_count / total_conversaciones * 100) if total_conversaciones > 0 else 0
                    pct_no = (no_count / total_conversaciones * 100) if total_conversaciones > 0 else 0
                    porcentajes_etapas[etapa] = {'si': pct_si, 'no': pct_no}
                
                # Mapear los valores ANTES de crear el gráfico para evitar errores de PDF
                df_flujo_mapped = df_flujo_agg.copy()
                for col in ['Saludo Inicial', 'Verificación Identidad', 'Despedida Formal', 'Comunicación Verbal']:
                    df_flujo_mapped[col] = df_flujo_mapped[col].map({
                        'SÍ': f'SÍ ({porcentajes_etapas[col]["si"]:.1f}%)',
                        'NO': f'NO ({porcentajes_etapas[col]["no"]:.1f}%)'
                    })
                
                # Crear parallel categories diagram con valores ya mapeados
                fig = go.Figure(data=[go.Parcats(
                    dimensions=[
                        {'label': 'Saludo Inicial',
                         'values': df_flujo_mapped['Saludo Inicial'],
                         'categoryorder': 'array',
                         'categoryarray': [f'SÍ ({porcentajes_etapas["Saludo Inicial"]["si"]:.1f}%)', 
                                         f'NO ({porcentajes_etapas["Saludo Inicial"]["no"]:.1f}%)']},
                        {'label': 'Verificación Identidad',
                         'values': df_flujo_mapped['Verificación Identidad'],
                         'categoryorder': 'array',
                         'categoryarray': [f'SÍ ({porcentajes_etapas["Verificación Identidad"]["si"]:.1f}%)', 
                                         f'NO ({porcentajes_etapas["Verificación Identidad"]["no"]:.1f}%)']},
                        {'label': 'Despedida Formal',
                         'values': df_flujo_mapped['Despedida Formal'],
                         'categoryorder': 'array',
                         'categoryarray': [f'SÍ ({porcentajes_etapas["Despedida Formal"]["si"]:.1f}%)', 
                                         f'NO ({porcentajes_etapas["Despedida Formal"]["no"]:.1f}%)']},
                        {'label': 'Comunicación Verbal',
                         'values': df_flujo_mapped['Comunicación Verbal'],
                         'categoryorder': 'array',
                         'categoryarray': [f'SÍ ({porcentajes_etapas["Comunicación Verbal"]["si"]:.1f}%)', 
                                         f'NO ({porcentajes_etapas["Comunicación Verbal"]["no"]:.1f}%)']}
                    ],
                    counts=df_flujo_mapped['Count'],
                    line={'color': df_flujo_mapped['Count'], 
                          'colorscale': 'Blues',
                          'shape': 'hspline'}
                )])
                
                fig.update_layout(
                    template='plotly_white',
                    title=None,
                    margin=dict(l=80, r=80, t=80, b=100),
                    height=500,
                    font=dict(size=11)
                )
                
                visualizations.append(('parcats_flujo_protocolo', fig))
            

            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de protocolo: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_empatia_predisposicion(self, columna):
        """Visualizaciones para empatía y predisposición en una página - MEJORADO"""
        categoria = "Empatía y Predisposición"
        visualizations = []
        
        try:
            # 1. EMPATÍA: Barplot con score en x-axis y frecuencia en y-axis
            scores_empatia = []
            if 'empatia' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['empatia'])
                    if isinstance(data, dict) and 'score' in data:
                        try:
                            score = int(float(data['score']))
                            if 1 <= score <= 5:  # Validar rango
                                scores_empatia.append(score)
                        except:
                            continue
            
            if scores_empatia:
                # Crear conteo por score con etiquetas descriptivas y convertir a porcentajes
                score_labels = {1: '1-Muy Deficiente', 2: '2-Deficiente', 3: '3-Aceptable', 4: '4-Bueno', 5: '5-Excelente'}
                df_empatia = pd.DataFrame({'Score': scores_empatia})
                empatia_counts = df_empatia['Score'].value_counts().sort_index().reset_index()
                empatia_counts.columns = ['Score', 'Frecuencia']
                # Convertir a porcentajes
                empatia_counts['Porcentaje'] = (empatia_counts['Frecuencia'] / empatia_counts['Frecuencia'].sum() * 100).round(1)
                empatia_counts['Label'] = empatia_counts['Score'].map(score_labels)
                
                fig_empatia = px.bar(empatia_counts, x='Label', y='Porcentaje',
                                   template='plotly_white',
                                   color_discrete_sequence=['#2ca02c'],
                                   text='Porcentaje')
                
                fig_empatia.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig_empatia.update_layout(
                    xaxis_title='Score de Empatía',
                    yaxis_title='Porcentaje (%)',
                    title=None,
                    xaxis={'tickangle': 45},
                    margin=dict(t=60, b=100, l=60, r=60)  # Más margen para etiquetas largas
                )
                visualizations.append(('bar_empatia_scores', fig_empatia))
            
            # 2. PREDISPOSICIÓN: Barplot con score en x-axis y frecuencia en y-axis
            scores_predisposicion = []
            if 'predisposicion' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['predisposicion'])
                    if isinstance(data, dict) and 'score' in data:
                        try:
                            score = int(float(data['score']))
                            if 1 <= score <= 5:  # Validar rango
                                scores_predisposicion.append(score)
                        except:
                            continue
            
            if scores_predisposicion:
                # Crear conteo por score con etiquetas descriptivas y convertir a porcentajes
                score_labels = {1: '1-Muy Deficiente', 2: '2-Deficiente', 3: '3-Aceptable', 4: '4-Bueno', 5: '5-Excelente'}
                df_predisposicion = pd.DataFrame({'Score': scores_predisposicion})
                pred_counts = df_predisposicion['Score'].value_counts().sort_index().reset_index()
                pred_counts.columns = ['Score', 'Frecuencia']
                # Convertir a porcentajes
                pred_counts['Porcentaje'] = (pred_counts['Frecuencia'] / pred_counts['Frecuencia'].sum() * 100).round(1)
                pred_counts['Label'] = pred_counts['Score'].map(score_labels)
                
                fig_predisposicion = px.bar(pred_counts, x='Label', y='Porcentaje',
                                          template='plotly_white',
                                          color_discrete_sequence=['#1f4788'],
                                          text='Porcentaje')
                
                fig_predisposicion.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig_predisposicion.update_layout(
                    xaxis_title='Score de Predisposición',
                    yaxis_title='Porcentaje (%)',
                    title=None,
                    xaxis={'tickangle': 45},
                    margin=dict(t=60, b=100, l=60, r=60)  # Más margen para etiquetas largas
                )
                visualizations.append(('bar_predisposicion_scores', fig_predisposicion))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de empatía y predisposición: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_keywords_satisfaccion(self, columna):
        """Visualizaciones para keywords de satisfacción"""
        categoria = "Keywords Satisfacción"
        visualizations = []
        
        try:
            # 1. WordCloud Keywords de Satisfacción
            keywords_satisfaccion = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'keywords_satisfaccion' in data:
                    keywords = data['keywords_satisfaccion']
                    if isinstance(keywords, list):
                        keywords_satisfaccion.extend(keywords)
            
            keywords_satisfaccion_validos = filter_valid_values(keywords_satisfaccion)
            if keywords_satisfaccion_validos:
                wc_fig = self._generar_wordcloud(keywords_satisfaccion_validos, 'Keywords de Satisfacción')
                if wc_fig:
                    visualizations.append(('wordcloud_satisfaccion', wc_fig))
            
            # 2. WordCloud Keywords de Insatisfacción
            keywords_insatisfaccion = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'keywords_insatisfaccion' in data:
                    keywords = data['keywords_insatisfaccion']
                    if isinstance(keywords, list):
                        keywords_insatisfaccion.extend(keywords)
            
            keywords_insatisfaccion_validos = filter_valid_values(keywords_insatisfaccion)
            if keywords_insatisfaccion_validos:
                # Crear colormap personalizado para insatisfacción
                from matplotlib.colors import LinearSegmentedColormap
                colormap_rojo = LinearSegmentedColormap.from_list('netlife_reds', ['#fdeaea', self.colors.get('danger', '#d62728')])
                wc_fig = self._generar_wordcloud_frases(keywords_insatisfaccion_validos, 'Keywords de Insatisfacción', colormap=colormap_rojo)
                if wc_fig:
                    visualizations.append(('wordcloud_insatisfaccion', wc_fig))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de keywords satisfacción: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_sentimientos_speakers(self, columna):
        """Visualizaciones para sentimientos de speakers - MEJORADO"""
        categoria = "Sentimientos Speakers"
        visualizations = []
        
        try:
            # 1. CLIENTE: Pie chart de sentimiento_predominante
            sentimientos_cliente = []
            frases_clave_cliente = []
            
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'cliente' in data:
                    cliente = data['cliente']
                    if isinstance(cliente, dict):
                        if 'sentimiento_predominante' in cliente:
                            sentimientos_cliente.append(cliente['sentimiento_predominante'])
                        if 'frases_clave' in cliente and isinstance(cliente['frases_clave'], list):
                            frases_clave_cliente.extend(cliente['frases_clave'])
            
            sentimientos_cliente_validos = filter_valid_values(sentimientos_cliente)
            if sentimientos_cliente_validos:
                sent_counts = pd.Series(sentimientos_cliente_validos).value_counts().reset_index()
                sent_counts.columns = ['Sentimiento', 'Frecuencia']
                sent_counts['Porcentaje'] = (sent_counts['Frecuencia'] / sent_counts['Frecuencia'].sum() * 100).round(1)
                
                # Convertir a donut chart usando go.Pie
                fig = go.Figure(go.Pie(
                    labels=sent_counts['Sentimiento'],
                    values=sent_counts['Porcentaje'],
                    hole=.5,  # Donut chart
                    marker_colors=[self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), self.colors.get('secondary', '#ff7f0e'), self.colors.get('success', '#2ca02c'), self.colors.get('warning', '#ff7f0e'), self.colors.get('danger', '#d62728'), self.colors.get('neutral', '#7f7f7f')]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('pie_sentimientos_cliente', fig))
            
            # 2. CLIENTE: WordCloud de frases_clave
            frases_cliente_validas = filter_valid_values(frases_clave_cliente)
            if frases_cliente_validas:
                wc_fig = self._generar_wordcloud_frases(frases_cliente_validas, 'Frases Clave del Cliente')
                if wc_fig:
                    visualizations.append(('wordcloud_frases_cliente', wc_fig))
            
            # 3. AGENTE: Pie chart de sentimiento_predominante
            sentimientos_agente = []
            frases_clave_agente = []
            
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'agente' in data:
                    agente = data['agente']
                    if isinstance(agente, dict):
                        if 'sentimiento_predominante' in agente:
                            sentimientos_agente.append(agente['sentimiento_predominante'])
                        if 'frases_clave' in agente and isinstance(agente['frases_clave'], list):
                            frases_clave_agente.extend(agente['frases_clave'])
            
            sentimientos_agente_validos = filter_valid_values(sentimientos_agente)
            if sentimientos_agente_validos:
                sent_counts = pd.Series(sentimientos_agente_validos).value_counts().reset_index()
                sent_counts.columns = ['Sentimiento', 'Frecuencia']
                sent_counts['Porcentaje'] = (sent_counts['Frecuencia'] / sent_counts['Frecuencia'].sum() * 100).round(1)
                
                # Convertir a donut chart usando go.Pie
                fig = go.Figure(go.Pie(
                    labels=sent_counts['Sentimiento'],
                    values=sent_counts['Porcentaje'],
                    hole=.5,  # Donut chart
                    marker_colors=[self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), self.colors.get('secondary', '#ff7f0e'), self.colors.get('success', '#2ca02c'), self.colors.get('warning', '#ff7f0e'), self.colors.get('danger', '#d62728'), self.colors.get('neutral', '#7f7f7f')]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('pie_sentimientos_agente', fig))
            
            # 4. AGENTE: WordCloud de frases_clave
            frases_agente_validas = filter_valid_values(frases_clave_agente)
            if frases_agente_validas:
                wc_fig = self._generar_wordcloud_frases(frases_agente_validas, 'Frases Clave del Agente')
                if wc_fig:
                    visualizations.append(('wordcloud_frases_agente', wc_fig))
            
            # NUEVO: Sentimientos por Operador
            operadores = self.df['Operador'].dropna()
            operadores_validos = operadores[operadores != 'NO IDENTIFICADO']
            
            if len(operadores_validos) > 0:
                # Extraer sentimientos del cliente por operador
                sentimientos_operador_data = []
                
                for _, row in self.df.iterrows():
                    operador = row.get('Operador', 'NO IDENTIFICADO')
                    if operador != 'NO IDENTIFICADO':
                        data = parse_json_seguro(row[columna])
                        if isinstance(data, dict) and 'cliente' in data:
                            cliente = data['cliente']
                            if isinstance(cliente, dict) and 'sentimiento_predominante' in cliente:
                                sentimientos_operador_data.append({
                                    'Operador': operador,
                                    'Sentimiento': cliente['sentimiento_predominante']
                                })
                
                if sentimientos_operador_data:
                    df_sent_op = pd.DataFrame(sentimientos_operador_data)
                    # Crear tabla cruzada con porcentajes
                    crosstab_sent = pd.crosstab(df_sent_op['Operador'], df_sent_op['Sentimiento'], normalize='index') * 100
                    
                    if not crosstab_sent.empty:
                        # Crear gráfico de barras agrupadas
                        fig_sent_op = go.Figure()
                        
                        # Colores específicos por sentimiento
                        colores_sentimiento = {
                            'POSITIVO': self.colors.get('success', '#2ca02c'),
                            'Positivo': self.colors.get('success', '#2ca02c'),
                            'NEGATIVO': self.colors.get('danger', '#d62728'),
                            'Negativo': self.colors.get('danger', '#d62728'),
                            'NEUTRAL': self.colors.get('neutral', '#7f7f7f'),
                            'Neutral': self.colors.get('neutral', '#7f7f7f'),
                            'FRUSTRADO': self.colors.get('warning', '#ff7f0e'),
                            'Frustrado': self.colors.get('warning', '#ff7f0e')
                        }
                        
                        colores_default = [self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), self.colors.get('secondary', '#ff7f0e')]
                        
                        for i, sentimiento in enumerate(crosstab_sent.columns):
                            color = colores_sentimiento.get(sentimiento, colores_default[i % len(colores_default)])
                            fig_sent_op.add_trace(go.Bar(
                                name=sentimiento,
                                x=crosstab_sent.index,
                                y=crosstab_sent[sentimiento].values,
                                marker_color=color,
                                text=crosstab_sent[sentimiento].round(1).values,
                                texttemplate='%{text}%',
                                textposition='outside'
                            ))
                        
                        fig_sent_op.update_layout(
                            barmode='group',
                            xaxis_title='Operador',
                            yaxis_title='Porcentaje (%)',
                            template='plotly_white',
                            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
                            margin=dict(t=120, b=100, l=60, r=60),
                            title=None
                        )
                        fig_sent_op.update_xaxes(tickangle=45)
                        
                        visualizations.append(('bar_sentimientos_operador', fig_sent_op))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de sentimientos speakers: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_tiempo_resolucion(self, columna):
        """Visualización para tiempo de resolución - MEJORADO"""
        categoria = "Tiempo Resolución"
        visualizations = []
        
        try:
            # NUEVO: Density plot de distribución del tiempo de resolución
            tiempos_resolucion = []
            
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'tiempo_resolucion' in data:
                    try:
                        tiempo = float(data['tiempo_resolucion'])
                        if tiempo > 0:  # Filtrar valores válidos
                            tiempos_resolucion.append(tiempo)
                    except:
                        continue
            
            if tiempos_resolucion:
                # Convertir a minutos para mejor interpretación
                tiempos_minutos = [t/60 for t in tiempos_resolucion]
                media_tiempo = np.mean(tiempos_minutos)
                
                # Crear density plot como curva usando KDE
                from scipy.stats import gaussian_kde
                
                # Crear KDE
                kde = gaussian_kde(tiempos_minutos)
                x_range = np.linspace(min(tiempos_minutos), max(tiempos_minutos), 200)
                density = kde(x_range)
                
                fig = go.Figure()
                
                # Agregar curva de densidad
                fig.add_trace(go.Scatter(
                    x=x_range,
                    y=density,
                    mode='lines',
                    name='Densidad',
                    line=dict(color=self.colors.get('primary', '#1f77b4'), width=3),
                    fill='tozeroy',
                    fillcolor=f"rgba(31, 71, 136, 0.3)"  # Azul Netlife con transparencia
                ))
                
                # Línea roja para la media
                fig.add_vline(x=media_tiempo, line_dash="dash", line_color="red",
                            annotation_text=f"Media: {media_tiempo:.1f} min")
                
                fig.update_layout(
                    xaxis_title='Tiempo de Resolución (minutos)',
                    yaxis_title='Densidad',
                    template='plotly_white',
                    title=None
                )
                
                visualizations.append(('density_tiempo_resolucion', fig))
            
            # NUEVO: Tiempo de Resolución por Operador
            operadores = self.df['Operador'].dropna()
            operadores_validos = operadores[operadores != 'NO IDENTIFICADO']
            
            if len(operadores_validos) > 0:
                # Extraer tiempo de resolución por operador
                tiempo_operador_data = []
                
                for _, row in self.df.iterrows():
                    operador = row.get('Operador', 'NO IDENTIFICADO')
                    if operador != 'NO IDENTIFICADO':
                        data = parse_json_seguro(row[columna])
                        if isinstance(data, dict) and 'tiempo_resolucion' in data:
                            try:
                                tiempo = float(data['tiempo_resolucion'])
                                if tiempo > 0:  # Filtrar valores válidos
                                    tiempo_operador_data.append({
                                        'Operador': operador,
                                        'Tiempo_Minutos': tiempo / 60  # Convertir a minutos
                                    })
                            except:
                                continue
                
                if tiempo_operador_data:
                    df_tiempo_op = pd.DataFrame(tiempo_operador_data)
                    
                    # Crear box plot por operador
                    fig_tiempo_op = go.Figure()
                    
                    # Agregar una caja por cada operador
                    operadores_unicos = df_tiempo_op['Operador'].unique()
                    colores_operador = [self.colors.get('primary', '#1f77b4'), self.colors.get('secondary', '#ff7f0e'), self.colors.get('info', '#17a2b8'), 
                                     self.colors.get('success', '#2ca02c'), self.colors.get('warning', '#ff7f0e'), self.colors.get('danger', '#d62728')]
                    
                    for i, operador in enumerate(operadores_unicos):
                        datos_operador = df_tiempo_op[df_tiempo_op['Operador'] == operador]['Tiempo_Minutos']
                        color = colores_operador[i % len(colores_operador)]
                        
                        fig_tiempo_op.add_trace(go.Box(
                            y=datos_operador,
                            name=operador,
                            marker_color=color,
                            boxpoints='outliers'  # Mostrar outliers
                        ))
                    
                    fig_tiempo_op.update_layout(
                        xaxis_title='Operador',
                        yaxis_title='Tiempo de Resolución (minutos)',
                        template='plotly_white',
                        margin=dict(t=60, b=100, l=60, r=60),
                        title=None
                    )
                    fig_tiempo_op.update_xaxes(tickangle=45)
                    
                    visualizations.append(('box_tiempo_operador', fig_tiempo_op))
            
            # NUEVO: Tiempo de Resolución por Intenciones Principales
            # Necesito acceder a la columna de productos para obtener intenciones
            if 'productos' in self.df.columns:
                tiempo_intencion_data = []
                
                for _, row in self.df.iterrows():
                    # Obtener tiempo de resolución
                    data_tiempo = parse_json_seguro(row[columna])
                    tiempo_resolucion = None
                    if isinstance(data_tiempo, dict) and 'tiempo_resolucion' in data_tiempo:
                        try:
                            tiempo_resolucion = float(data_tiempo['tiempo_resolucion']) / 60  # Convertir a minutos
                        except:
                            continue
                    
                    # Obtener intención principal
                    data_productos = parse_json_seguro(row['productos'])
                    if isinstance(data_productos, dict) and 'intencion_principal' in data_productos and tiempo_resolucion and tiempo_resolucion > 0:
                        tiempo_intencion_data.append({
                            'Intención': data_productos['intencion_principal'],
                            'Tiempo_Minutos': tiempo_resolucion
                        })
                
                if tiempo_intencion_data:
                    df_tiempo_int = pd.DataFrame(tiempo_intencion_data)
                    df_tiempo_int_valido = df_tiempo_int[df_tiempo_int['Intención'].notna()]
                    df_tiempo_int_valido = df_tiempo_int_valido[df_tiempo_int_valido['Intención'] != '']
                    
                    if not df_tiempo_int_valido.empty:
                        # Tomar solo las top 8 intenciones más frecuentes para mejor visualización
                        top_intenciones = df_tiempo_int_valido['Intención'].value_counts().head(8).index
                        df_tiempo_int_filtered = df_tiempo_int_valido[df_tiempo_int_valido['Intención'].isin(top_intenciones)]
                        
                        # Crear box plot por intención
                        fig_tiempo_int = go.Figure()
                        
                        colores_intencion = [self.colors.get('primary', '#1f77b4'), self.colors.get('secondary', '#ff7f0e'), self.colors.get('info', '#17a2b8'), 
                                           self.colors.get('success', '#2ca02c'), self.colors.get('warning', '#ff7f0e'), self.colors.get('danger', '#d62728'),
                                           self.colors.get('neutral', '#7f7f7f'), NETLIFE_COLORS['dark']]
                        
                        for i, intencion in enumerate(top_intenciones):
                            datos_intencion = df_tiempo_int_filtered[df_tiempo_int_filtered['Intención'] == intencion]['Tiempo_Minutos']
                            color = colores_intencion[i % len(colores_intencion)]
                            
                            fig_tiempo_int.add_trace(go.Box(
                                y=datos_intencion,
                                name=intencion,
                                marker_color=color,
                                boxpoints='outliers'
                            ))
                        
                        fig_tiempo_int.update_layout(
                            xaxis_title='Intención Principal',
                            yaxis_title='Tiempo de Resolución (minutos)',
                            template='plotly_white',
                            margin=dict(t=60, b=120, l=60, r=60),
                            title=None
                        )
                        fig_tiempo_int.update_xaxes(tickangle=45)
                        
                        visualizations.append(('box_tiempo_intenciones', fig_tiempo_int))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de tiempo resolución: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_evolucion_sentimiento(self, columna):
        """Visualización para evolución de sentimiento - MEJORADO"""
        categoria = "Evolución Sentimiento"
        visualizations = []
        
        try:
            # NUEVO: Parallel Categories Diagram por fases de evolución
            evolucion_data = []
            
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'evolucion_sentimiento' in data:
                    evolucion = data['evolucion_sentimiento']
                    if isinstance(evolucion, dict):
                        inicio = evolucion.get('inicio', {}).get('descripcion', 'NEUTRAL')
                        medio = evolucion.get('medio', {}).get('descripcion', 'NEUTRAL')
                        final = evolucion.get('final', {}).get('descripcion', 'NEUTRAL')
                        tendencia = data.get('tendencia_general', 'NINGUNA')
                        
                        evolucion_data.append({
                            'Inicio': inicio,
                            'Medio': medio,
                            'Final': final,
                            'Tendencia': tendencia,
                            'Count': 1
                        })
            
            if evolucion_data:
                df_evolucion = pd.DataFrame(evolucion_data)
                # Agrupar por combinaciones únicas
                df_evolucion_agg = df_evolucion.groupby(['Inicio', 'Medio', 'Final', 'Tendencia']).sum().reset_index()
                
                # Calcular porcentajes por etapa
                total_conversaciones = df_evolucion['Count'].sum()
                porcentajes_sentimiento = {}
                
                for etapa in ['Inicio', 'Medio', 'Final', 'Tendencia']:
                    valores_unicos = df_evolucion[etapa].unique()
                    porcentajes_sentimiento[etapa] = {}
                    for valor in valores_unicos:
                        count = df_evolucion[df_evolucion[etapa] == valor]['Count'].sum()
                        pct = (count / total_conversaciones * 100) if total_conversaciones > 0 else 0
                        porcentajes_sentimiento[etapa][valor] = pct
                
                # Mapear los valores ANTES de crear el gráfico para evitar errores de PDF
                df_evolucion_mapped = df_evolucion_agg.copy()
                for etapa in ['Inicio', 'Medio', 'Final', 'Tendencia']:
                    df_evolucion_mapped[etapa] = df_evolucion_mapped[etapa].map(
                        lambda x: f'{x} ({porcentajes_sentimiento[etapa].get(x, 0):.1f}%)'
                    )
                
                # Crear categoryarray con porcentajes para cada etapa
                def create_categoryarray(etapa):
                    return [f'{valor} ({porcentajes_sentimiento[etapa][valor]:.1f}%)' 
                           for valor in sorted(porcentajes_sentimiento[etapa].keys())]
                
                # Crear parallel categories diagram con porcentajes
                fig = go.Figure(data=[go.Parcats(
                    dimensions=[
                        {'label': 'Sentimiento Inicial',
                         'values': df_evolucion_mapped['Inicio'],
                         'categoryorder': 'array',
                         'categoryarray': create_categoryarray('Inicio')},
                        {'label': 'Sentimiento Medio',
                         'values': df_evolucion_mapped['Medio'],
                         'categoryorder': 'array',
                         'categoryarray': create_categoryarray('Medio')},
                        {'label': 'Sentimiento Final',
                         'values': df_evolucion_mapped['Final'],
                         'categoryorder': 'array',
                         'categoryarray': create_categoryarray('Final')},
                        {'label': 'Tendencia General',
                         'values': df_evolucion_mapped['Tendencia'],
                         'categoryorder': 'array',
                         'categoryarray': create_categoryarray('Tendencia')}
                    ],
                    counts=df_evolucion_mapped['Count'],
                    line={'color': df_evolucion_mapped['Count'], 
                          'colorscale': 'Viridis',
                          'shape': 'hspline'}
                )])
                
                fig.update_layout(
                    template='plotly_white',
                    title=None,
                    margin=dict(l=80, r=80, t=80, b=100),  # Más espacio para evitar overlapping
                    height=500,  # Altura fija para mejor visualización
                    font=dict(size=10)  # Fuente más pequeña para evitar overlapping
                )
                
                visualizations.append(('parcats_evolucion_sentimiento', fig))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de evolución sentimiento: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_calidad_servicio(self, columna):
        """Visualizaciones para calidad del servicio"""
        categoria = "Calidad del Servicio"
        visualizations = []
        
        try:
            # Puntaje de calidad
            puntajes_calidad = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'puntaje_calidad' in data:
                    try:
                        puntaje = float(data['puntaje_calidad'])
                        puntajes_calidad.append(puntaje)
                    except:
                        continue
            
            if puntajes_calidad:
                fig = px.histogram(puntajes_calidad, nbins=20,
                                 
                                 template='plotly_white')
                fig.update_xaxes(title='Puntaje de Calidad')
                fig.update_yaxes(title='Frecuencia')
                visualizations.append(('hist_puntajes_calidad', fig))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de calidad: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_seguimiento_casos(self, columna):
        """Visualizaciones para seguimiento de casos"""
        categoria = "Seguimiento de Casos"
        visualizations = []
        
        try:
            # Casos que requieren seguimiento
            requiere_seguimiento = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'requiere_seguimiento' in data:
                    requiere_seguimiento.append(data['requiere_seguimiento'])
            
            if requiere_seguimiento:
                seg_counts = pd.Series(requiere_seguimiento).value_counts().reset_index()
                seg_counts.columns = ['Requiere Seguimiento', 'Frecuencia']
                seg_counts['Requiere Seguimiento'] = seg_counts['Requiere Seguimiento'].map({True: 'Sí', False: 'No'})
                
                fig = go.Figure(go.Pie(
                    labels=seg_counts['Requiere Seguimiento'],
                    values=seg_counts['Frecuencia'],
                    hole=.5,  # Donut estándar
                    marker_colors=[self.colors.get('warning', '#ff7f0e'), self.colors.get('success', '#2ca02c')]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('pie_seguimiento', fig))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de seguimiento: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_escalamiento_casos(self, columna):
        """Visualizaciones para escalamiento de casos"""
        categoria = "Escalamiento de Casos"
        visualizations = []
        
        try:
            # Casos escalados
            casos_escalados = []
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict) and 'caso_escalado' in data:
                    casos_escalados.append(data['caso_escalado'])
            
            if casos_escalados:
                esc_counts = pd.Series(casos_escalados).value_counts().reset_index()
                esc_counts.columns = ['Escalado', 'Frecuencia']
                esc_counts['Escalado'] = esc_counts['Escalado'].map({True: 'Sí', False: 'No'})
                
                fig = go.Figure(go.Pie(
                    labels=esc_counts['Escalado'],
                    values=esc_counts['Frecuencia'],
                    hole=.5,  # Donut estándar
                    marker_colors=[self.colors.get('danger', '#d62728'), self.colors.get('success', '#2ca02c')]
                ))
                fig.update_layout(title=None, margin=dict(t=60, b=60, l=60, r=60))
                visualizations.append(('pie_escalamiento', fig))
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones de escalamiento: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _visualizar_categoria_generica(self, columna):
        """Visualizaciones genéricas para categorías no específicas"""
        categoria = self._identificar_categoria(columna)
        visualizations = []
        
        try:
            # Análisis básico de la estructura JSON
            campos_encontrados = {}
            for _, row in self.df.iterrows():
                data = parse_json_seguro(row[columna])
                if isinstance(data, dict):
                    for key, value in data.items():
                        if key not in campos_encontrados:
                            campos_encontrados[key] = []
                        campos_encontrados[key].append(value)
            
            # Generar visualizaciones para campos más comunes
            for campo, valores in campos_encontrados.items():
                if len(valores) > 10:  # Solo campos con suficientes datos
                    try:
                        # Para valores categóricos
                        if all(isinstance(v, (str, bool)) or v is None for v in valores):
                            val_counts = pd.Series(valores).value_counts().head(10).reset_index()
                            val_counts.columns = [campo, 'Frecuencia']
                            # Convertir a porcentajes
                            val_counts['Porcentaje'] = (val_counts['Frecuencia'] / val_counts['Frecuencia'].sum() * 100).round(1)
                            fig = px.bar(val_counts, x=campo, y='Porcentaje',
                                       title=f'Distribución de {campo}',
                                       template='plotly_white',
                                       text='Porcentaje')
                            fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                            fig.update_layout(
                                yaxis_title='Porcentaje (%)',
                                xaxis={'tickangle': 45},
                                margin=dict(t=80, b=120, l=60, r=60)  # Más margen para título y etiquetas
                            )
                            visualizations.append((f'bar_{campo}', fig))
                        
                        # Para valores numéricos
                        elif all(isinstance(v, (int, float)) or v is None for v in valores):
                            valores_num = [v for v in valores if v is not None]
                            if valores_num:
                                fig = px.histogram(valores_num, nbins=20,
                                                 title=f'Distribución de {campo}',
                                                 template='plotly_white')
                                visualizations.append((f'hist_{campo}', fig))
                    except:
                        continue
            
        except Exception as e:
            logger.error(f"❌ Error en visualizaciones genéricas para {columna}: {str(e)}")
        
        self.visualizations[categoria] = visualizations

    def _generar_wordcloud(self, texto_lista, titulo, colormap=None):
        """Genera un WordCloud a partir de una lista de textos"""
        try:
            if not WORDCLOUD_AVAILABLE:
                logger.warning("⚠️ WordCloud no disponible, saltando generación")
                return None
                
            if not texto_lista:
                return None
            
            # Filtrar valores válidos
            textos_validos = filter_valid_values(texto_lista)
            if not textos_validos:
                return None
            
            # Unir todos los textos
            texto_completo = ' '.join(str(texto) for texto in textos_validos)
            
            if len(texto_completo.strip()) < 5:
                return None
            
            # Crear WordCloud directamente del texto
            # Elegir colormap basado en la paleta corporativa si no se especifica
            if colormap is None:
                # Generar un colormap a partir de colores Netlife
                from matplotlib.colors import LinearSegmentedColormap
                cmap = LinearSegmentedColormap.from_list(
                    'netlife', [self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), '#e8f4fd']
                )
            else:
                cmap = colormap
            
            wc = WordCloud(
                width=800, 
                height=400,
                background_color="white",
                colormap=cmap,
                collocations=False,
                max_words=80,
                stopwords=set(['de','del','la','las','el','los','lo','un','una','unos','unas','y','o','en','por','para','con','sin','al','a','que','se','es','no','ya','le','les','su','sus','mi','mis','tu','tus','este','esta','esto','son','fue','ser','estar','tiene','hay','si','bien','muy','tambien','solo','solo','porque','pero','entonces','como','cuando','donde','hacer','hace','hacia','sobre','entre','cada','mas','menos','más','menos','nada','ninguno','ninguna','ningunas','ningunos','todo','toda','todas','todos']),
                relative_scaling=0.5,
                min_font_size=10
            ).generate(texto_completo)
            
            # Convertir a plotly usando matplotlib
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.imshow(wc, interpolation="bilinear")
            ax.axis("off")
            ax.set_title(f"WordCloud - {titulo}", fontsize=14, pad=15)
            
            # Convertir matplotlib a plotly
            import io
            import base64
            from PIL import Image as PILImage
            import plotly.graph_objects as go
            
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=100, 
                       facecolor='white', edgecolor='none')
            img_buffer.seek(0)
            plt.close()
            
            # Codificar imagen para plotly
            img_base64 = base64.b64encode(img_buffer.getvalue()).decode()
            
            fig_plotly = go.Figure()
            fig_plotly.add_layout_image(
                dict(
                    source=f"data:image/png;base64,{img_base64}",
                    xref="paper",
                    yref="paper",
                    x=0,
                    y=1,
                    sizex=1,
                    sizey=1,
                    sizing="stretch",
                    opacity=1,
                    layer="below"
                )
            )
            fig_plotly.update_layout(
                title=None,
                xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[0,1]),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[0,1]),
                width=1000,
                height=500
            )
            
            plt.close()
            img_buffer.close()
            
            return fig_plotly
            
        except Exception as e:
            logger.error(f"❌ Error generando WordCloud: {str(e)}")
            return None

    def _generar_wordcloud_frases(self, frases_lista, titulo, colormap=None):
        """Genera un WordCloud usando frases completas en lugar de palabras individuales"""
        try:
            if not WORDCLOUD_AVAILABLE:
                logger.warning("⚠️ WordCloud no disponible, saltando generación")
                return None
                
            if not frases_lista:
                return None
            
            # Filtrar valores válidos
            frases_validas = filter_valid_values(frases_lista)
            if not frases_validas:
                return None
            
            # Crear un diccionario de frecuencias de frases completas
            from collections import Counter
            frecuencias_frases = Counter(frases_validas)
            
            if not frecuencias_frases:
                return None
            
            # Elegir colormap basado en la paleta corporativa si no se especifica
            if colormap is None:
                from matplotlib.colors import LinearSegmentedColormap
                cmap = LinearSegmentedColormap.from_list(
                    'netlife', [self.colors.get('primary', '#1f77b4'), self.colors.get('info', '#17a2b8'), '#e8f4fd']
                )
            else:
                cmap = colormap
            
            # Crear WordCloud usando el diccionario de frecuencias
            wc = WordCloud(
                width=800, 
                height=400,
                background_color="white",
                colormap=cmap,
                collocations=False,
                max_words=50,  # Menos palabras para frases más largas
                relative_scaling=0.5,
                min_font_size=8
            ).generate_from_frequencies(frecuencias_frases)
            
            # Convertir a plotly usando matplotlib
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.imshow(wc, interpolation="bilinear")
            ax.axis("off")
            ax.set_title(f"WordCloud - {titulo}", fontsize=14, pad=15)
            
            # Convertir matplotlib a plotly
            import io
            import base64
            from PIL import Image as PILImage
            import plotly.graph_objects as go
            
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=100, 
                       facecolor='white', edgecolor='none')
            img_buffer.seek(0)
            plt.close()
            
            # Codificar imagen para plotly
            img_base64 = base64.b64encode(img_buffer.getvalue()).decode()
            
            fig_plotly = go.Figure()
            fig_plotly.add_layout_image(
                dict(
                    source=f"data:image/png;base64,{img_base64}",
                    xref="paper",
                    yref="paper",
                    x=0,
                    y=1,
                    sizex=1,
                    sizey=1,
                    sizing="stretch",
                    opacity=1,
                    layer="below"
                )
            )
            
            fig_plotly.update_layout(
                xaxis=dict(visible=False),
                yaxis=dict(visible=False),
                margin=dict(l=0, r=0, t=0, b=0),
                template='plotly_white',
                title=None
            )
            
            return fig_plotly
            
        except Exception as e:
            logger.error(f"❌ Error generando wordcloud de frases: {str(e)}")
            return None

    def _calcular_metricas_retencion(self, df_combined):
        """Calcula métricas resumen para retención"""
        try:
            total_conversaciones = len(df_combined)
            
            cancel_detected = df_combined.get('cancel_intent_detected', pd.Series([False]))
            agente_retencion = df_combined.get('agente_intento_retener', pd.Series([False]))
            cliente_retenido = df_combined.get('cliente_retenido', pd.Series([False]))
            
            intentos_cancelacion = safe_series_bool_conversion(cancel_detected).sum()
            intentos_retencion = safe_series_bool_conversion(agente_retencion).sum()
            clientes_retenidos = safe_series_bool_conversion(cliente_retenido).sum()
            
            tasa_cancelacion = (intentos_cancelacion / total_conversaciones * 100) if total_conversaciones > 0 else 0
            tasa_retencion = (clientes_retenidos / intentos_cancelacion * 100) if intentos_cancelacion > 0 else 0
            
            return {
                'total_conversaciones': total_conversaciones,
                'intentos_cancelacion': int(intentos_cancelacion),
                'intentos_retencion': int(intentos_retencion),
                'clientes_retenidos': int(clientes_retenidos),
                'tasa_cancelacion': round(tasa_cancelacion, 2),
                'tasa_retencion': round(tasa_retencion, 2)
            }
        except Exception as e:
            logger.error(f"❌ Error calculando métricas de retención: {str(e)}")
            return {}

# ===============================================================
# GENERADOR DE REPORTES PDF
# ===============================================================

class FarmamiaFooterCanvas(canvas.Canvas):
    """Canvas personalizado con footer para reportes Farmamia siguiendo estilo Netlife"""
    
    def __init__(self, *args, **kwargs):
        canvas.Canvas.__init__(self, *args, **kwargs)
        self.pages = []
        self.width, self.height = letter
        
    def showPage(self):
        self.pages.append(dict(self.__dict__))
        self._startPage()
        
    def save(self):
        page_count = len(self.pages)
        for page in self.pages:
            self.__dict__.update(page)
            if (self._pageNumber > 1):
                self.draw_canvas(page_count)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)
        
    def draw_canvas(self, page_count):
        """Dibuja header y footer en cada página siguiendo template ReporteConsolidado"""
        page = f"Página {self._pageNumber} de {page_count}"
        
        self.saveState()
        
        # Logo en esquina superior izquierda
        try:
            self.drawImage("utils/logo-telconetlatam-retina.png", 
                          30, self.height-50, 
                          width=80, height=20, 
                          preserveAspectRatio=True, mask='auto')
        except:
            logger.warning("No se pudo cargar logo-telconetlatam-retina.png")
        
        # Línea superior (delgada)
        self.setStrokeColorRGB(0, 0, 0)
        self.setLineWidth(0.5)
        self.line(30, self.height-70, letter[0] - 30, self.height-70)
        
        # Línea inferior (delgada)
        self.line(30, 78, letter[0] - 30, 78)
        
        # Número de página (esquina inferior derecha)
        self.setFont('Helvetica', 9)
        self.drawString(letter[0] - 100, 65, page)
        
        self.restoreState()

# ===============================================================
# GENERADOR DE PDF FARMAMIA (ESTILO NETLIFE PROFESIONAL)
# ===============================================================

class FarmamiaPDFReportGenerator:
    """Generador de reportes PDF para Farmamia siguiendo template profesional Netlife"""
    
    def __init__(self, visualizations, metrics_summary, df):
        self.visualizations = visualizations
        self.metrics_summary = metrics_summary
        self.df = df
        self.elements = []
        
        # Colores corporativos Netlife (reutilizados para Farmamia)
        self.colorNetlifeBlue = HexColor('#1f4788')      # Azul principal
        self.colorNetlifeBlueLight = HexColor('#4a6bb3')  # Azul claro
        self.colorNetlifeGreen = HexColor('#2d5aa0')     # Verde/Azul secundario
        self.colorNetlifeGray = HexColor('#666666')      # Gris para texto
        self.colorNetlifeAccent = HexColor('#e8f4fd')    # Azul muy claro para fondos
        self.colorNetlifeLines = HexColor('#2d5aa0')     # Color para líneas
        
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Configura estilos personalizados siguiendo template Netlife"""
        self.styles = {}
        
        # Estilo para títulos principales (páginas internas)
        self.styles['NetlifeTitle'] = ParagraphStyle(
            'NetlifeTitle',
            fontSize=18,
            spaceAfter=20,
            textColor=self.colorNetlifeBlue,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        # Estilo para subtítulos de gráficos
        self.styles['NetlifeSubtitle'] = ParagraphStyle(
            'NetlifeSubtitle',
            fontSize=14,
            spaceAfter=15,
            textColor=self.colorNetlifeBlue,
            alignment=TA_LEFT,
            fontName='Helvetica-Bold'
        )
        
        # Estilo para headers de sección
        self.styles['NetlifeSectionHeader'] = ParagraphStyle(
            'NetlifeSectionHeader',
            fontSize=12,
            spaceAfter=10,
            textColor=self.colorNetlifeBlueLight,
            alignment=TA_LEFT,
            fontName='Helvetica-Bold'
        )
        
        # Estilo para texto ejecutivo
        self.styles['ExecutiveText'] = ParagraphStyle(
            'ExecutiveText',
            fontSize=10,
            spaceAfter=8,
            textColor=self.colorNetlifeGray,
            alignment=TA_JUSTIFY,
            fontName='Helvetica',
            leading=12
        )
        
        # Estilo para detalles (portada)
        self.styles['DetailText'] = ParagraphStyle(
            'DetailText',
            fontSize=9,
            spaceAfter=6,
            textColor=self.colorNetlifeGray,
            alignment=TA_LEFT,
            fontName='Helvetica'
        )
        
        # Estilo para métricas destacadas
        self.styles['MetricValue'] = ParagraphStyle(
            'MetricValue',
            fontSize=16,
            spaceAfter=3,
            textColor=self.colorNetlifeBlue,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        self.styles['MetricLabel'] = ParagraphStyle(
            'MetricLabel',
            fontSize=9,
            spaceAfter=12,
            textColor=self.colorNetlifeGray,
            alignment=TA_CENTER,
            fontName='Helvetica'
        )

    def generar_pdf(self, output_path):
        """Genera el PDF completo siguiendo template profesional Netlife"""
        try:
            if not PDF_AVAILABLE:
                logger.warning("⚠️ ReportLab no disponible, saltando generación de PDF")
                return None
                
            logger.info(f"📄 Generando reporte PDF Farmamia: {output_path}")
            
            # Generar contenido siguiendo el patrón del template
            self._generate_first_page()
            self._generate_next_pages_header(True)
            self._generate_executive_summary()
            self._generate_farmamia_sections()
            
            # Construir PDF con canvas personalizado
            doc = SimpleDocTemplate(
                output_path,
                pagesize=letter,
                rightMargin=50,
                leftMargin=50,
                topMargin=80,
                bottomMargin=80
            )
            
            doc.multiBuild(self.elements, canvasmaker=FarmamiaFooterCanvas)
            logger.info(f"✅ Reporte PDF Farmamia generado exitosamente: {output_path}")
            
            return output_path
            
        except Exception as e:
            logger.error(f"❌ Error generando reporte PDF Farmamia: {str(e)}")
            return None
    
    def _generate_first_page(self):
        """Genera la primera página (PORTADA) siguiendo template"""
        # Logo pequeño en la esquina superior izquierda
        try:
            img = Image('utils/logo-telconetlatam-retina.png', kind='proportional')
            img.drawHeight = 0.5*inch
            img.drawWidth = 2.4*inch
            img.hAlign = 'LEFT'
            self.elements.append(img)
        except:
            logger.warning("No se pudo cargar logo-telconetlatam-retina.png")
        
        spacer = Spacer(30, 100)
        self.elements.append(spacer)
        
        # Logo principal Netlife (reutilizado para Farmamia)
        try:
            img = Image('utils/Netlife.png')
            img.drawHeight = 4.0*inch
            img.drawWidth = 4.0*inch
            self.elements.append(img)
        except:
            logger.warning("No se pudo cargar Netlife.png")
        
        spacer = Spacer(10, 100)
        self.elements.append(spacer)
        
        # Extraer fecha de análisis de metadatos
        fecha_analisis = self._extraer_fecha_analisis()
        
        # Información del reporte
        from datetime import datetime
        fecha_generacion = datetime.now().strftime("%d-%b-%Y")
        
        text = f"""REPORTE DE ANÁLISIS DE CONVERSACIONES - FARMAMIA<br/>
        Sistema: Pipeline de Análisis Farmamia<br/>
        <b>Fecha de Análisis: {fecha_analisis}</b><br/>
        Fecha de Generación del Reporte: {fecha_generacion}<br/>
        Total de Conversaciones Analizadas: {len(self.df)}<br/>
        <br/>
        <i>CONFIDENCIAL - Para uso interno</i>
        """
        
        paragraph = Paragraph(text, self.styles['DetailText'])
        self.elements.append(paragraph)
        self.elements.append(PageBreak())
    
    def _extraer_fecha_analisis(self):
        """Extrae la fecha de análisis de los metadatos de archivos de audio"""
        try:
            if hasattr(self, 'df') and self.df is not None and not self.df.empty:
                # Intentar extraer fecha de las columnas de metadatos
                if 'Año' in self.df.columns and 'Mes' in self.df.columns and 'Dia' in self.df.columns:
                    for _, row in self.df.iterrows():
                        año = str(row.get('Año', '')).strip()
                        mes = str(row.get('Mes', '')).strip()
                        dia = str(row.get('Dia', '')).strip()
                        
                        if año and mes and dia:
                            try:
                                meses = {
                                    '01': 'Enero', '02': 'Febrero', '03': 'Marzo', '04': 'Abril',
                                    '05': 'Mayo', '06': 'Junio', '07': 'Julio', '08': 'Agosto',
                                    '09': 'Septiembre', '10': 'Octubre', '11': 'Noviembre', '12': 'Diciembre'
                                }
                                mes_nombre = meses.get(mes.zfill(2), mes)
                                return f"{dia.zfill(2)} de {mes_nombre} de {año}"
                            except:
                                continue
                
                # Fallback: intentar extraer de nombre de archivo
                if 'Archivo' in self.df.columns:
                    for _, row in self.df.iterrows():
                        archivo = str(row.get('Archivo', '')).strip()
                        if archivo:
                            import re
                            match = re.search(r'(\d{4})(\d{2})(\d{2})', archivo)
                            if match:
                                año, mes, dia = match.groups()
                                meses = {
                                    '01': 'Enero', '02': 'Febrero', '03': 'Marzo', '04': 'Abril',
                                    '05': 'Mayo', '06': 'Junio', '07': 'Julio', '08': 'Agosto',
                                    '09': 'Septiembre', '10': 'Octubre', '11': 'Noviembre', '12': 'Diciembre'
                                }
                                mes_nombre = meses.get(mes, mes)
                                return f"{dia} de {mes_nombre} de {año}"
            
            # Fallback final: fecha actual
            from datetime import datetime
            return datetime.now().strftime("%d de %B de %Y")
            
        except Exception as e:
            logger.error(f"Error extrayendo fecha de análisis: {str(e)}")
            from datetime import datetime
            return datetime.now().strftime("%d de %B de %Y")
    
    def _generate_next_pages_header(self, is_second_page):
        """Genera el header para las páginas siguientes"""
        if is_second_page:
            # Título principal
            text = 'ANÁLISIS DE CONVERSACIONES - FARMAMIA'
            paragraph = Paragraph(text, self.styles['NetlifeTitle'])
            self.elements.append(paragraph)
            
            spacer = Spacer(10, 10)
            self.elements.append(spacer)
            
            # Línea decorativa superior (grosor 2)
            from reportlab.graphics.shapes import Drawing, Line
            d = Drawing(500, 1)
            line = Line(-15, 0, 483, 0)
            line.strokeColor = self.colorNetlifeLines
            line.strokeWidth = 2
            d.add(line)
            self.elements.append(d)
            
            spacer = Spacer(10, 1)
            self.elements.append(spacer)
            
            # Línea decorativa inferior (grosor 0.5)
            d = Drawing(500, 1)
            line = Line(-15, 0, 483, 0)
            line.strokeColor = self.colorNetlifeLines
            line.strokeWidth = 0.5
            d.add(line)
            self.elements.append(d)
            
            spacer = Spacer(10, 22)
            self.elements.append(spacer)
    
    # NOTA: _generate_executive_summary() está definido más abajo (línea ~3644) 
    # para usar los KPIs correctos de Farmamia
    
    def _calcular_kpis_farmamia(self):
        """Calcula KPIs específicos de Farmamia usando Harmony V2"""
        kpis = {}
        total_conversaciones = len(self.df)
        
        try:
            # Satisfacción del cliente (basada en sentimientos Harmony V2)
            # SUMA: positivo + neutral (excluye solo negativo)
            satisfaccion_positiva_neutral = 0
            if 'sentimientos_speakers' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['sentimientos_speakers'])
                    if isinstance(data, dict):
                        cliente = data.get('sentimiento_cliente', {})
                        if isinstance(cliente, dict):
                            # Campo correcto: 'sentimiento' (no 'valor')
                            sentimiento = cliente.get('sentimiento', '')
                            # Contar positivo + neutral como "satisfechos"
                            if sentimiento in ['positivo', 'neutral']:
                                satisfaccion_positiva_neutral += 1
            
            kpis['pct_satisfaccion'] = (satisfaccion_positiva_neutral / total_conversaciones * 100) if total_conversaciones > 0 else 0
            
            # Cross-selling
            cross_selling_si = 0
            if 'cross_selling' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['cross_selling'])
                    if isinstance(data, dict):
                        cs_data = data.get('cross_selling', {})
                        if isinstance(cs_data, dict) and cs_data.get('ocurrio', False):
                            cross_selling_si += 1
            
            kpis['pct_cross_selling'] = (cross_selling_si / total_conversaciones * 100) if total_conversaciones > 0 else 0
            
            # Cumplimiento de protocolo usando MISMA LÓGICA que el Sankey
            # (valores ponderados con factor de penalización)
            if 'protocolo' in self.df.columns:
                total_ponderado = 0
                total_params = 0
                
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['protocolo'])
                    if isinstance(data, dict):
                        evaluacion = data.get('evaluacion', [])
                        protocolo_data = data
                        
                        if not evaluacion and 'protocolo' in data:
                            protocolo_data = data['protocolo']
                            if isinstance(protocolo_data, dict):
                                evaluacion = protocolo_data.get('evaluacion', [])
                        
                        # Calcular factor de penalización
                        score_final = protocolo_data.get('score_final', 100)
                        score_global = protocolo_data.get('score_global', 100)
                        
                        if score_global > 0:
                            factor_penalizacion = score_final / score_global
                        else:
                            factor_penalizacion = 1.0
                        
                        # Aplicar factor a cada parámetro
                        if isinstance(evaluacion, list):
                            for item in evaluacion:
                                if isinstance(item, dict):
                                    na = item.get('na', False)
                                    valor = item.get('valor', 0)
                                    
                                    if not na:
                                        total_params += 1
                                        total_ponderado += valor * factor_penalizacion
                
                if total_params > 0:
                    kpis['pct_protocolo'] = (total_ponderado / total_params) * 100
                else:
                    kpis['pct_protocolo'] = 0
            else:
                kpis['pct_protocolo'] = 0
            
            # Ventas perdidas
            ventas_perdidas = 0
            if 'sale_consultation' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['sale_consultation'])
                    if isinstance(data, dict):
                        tipo_interaccion = data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            if tipo_interaccion.get('venta_perdida', False):
                                ventas_perdidas += 1
            
            kpis['pct_ventas_perdidas'] = (ventas_perdidas / total_conversaciones * 100) if total_conversaciones > 0 else 0
            
            # Necesidad resuelta (con POST-PROCESAMIENTO para coherencia)
            necesidad_resuelta = 0
            if 'need_resolution' in self.df.columns and 'sale_consultation' in self.df.columns:
                for _, row in self.df.iterrows():
                    # Obtener tipo de interacción para aplicar lógica de negocio
                    sale_data = parse_json_seguro(row['sale_consultation'])
                    tipo_interaccion_valor = 'indeterminado'
                    if isinstance(sale_data, dict):
                        tipo_interaccion = sale_data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            tipo_interaccion_valor = tipo_interaccion.get('valor', 'indeterminado')
                    
                    # Obtener valor de necesidad_resuelta
                    need_data = parse_json_seguro(row['need_resolution'])
                    necesidad_valor = 'indeterminado'
                    
                    if isinstance(need_data, dict):
                        necesidad = need_data.get('necesidad_resuelta', {})
                        if isinstance(necesidad, dict):
                            valor_raw = necesidad.get('valor', 'indeterminado')
                            
                            # NORMALIZAR: El prompt a veces devuelve booleanos (true/false) en lugar de strings
                            if valor_raw is True or valor_raw == 'true' or valor_raw == True:
                                necesidad_valor = 'resuelta'
                            elif valor_raw is False or valor_raw == 'false' or valor_raw == False:
                                necesidad_valor = 'no_resuelta'
                            else:
                                necesidad_valor = str(valor_raw).lower()
                    
                    # APLICAR LÓGICA DE NEGOCIO: Alinear con tipo_interaccion
                    # REGLA 1: venta_efectiva SIEMPRE implica necesidad resuelta (el cliente compró)
                    if tipo_interaccion_valor == 'venta_efectiva':
                        necesidad_resuelta += 1
                    # REGLA 2: venta_perdida implica necesidad NO resuelta
                    elif tipo_interaccion_valor == 'venta_perdida':
                        pass  # No contar como resuelta
                    # REGLA 3: solo_consulta, mixta, indeterminado → usar valor del prompt o inferir
                    else:
                        if necesidad_valor == 'resuelta':
                            necesidad_resuelta += 1
                        elif necesidad_valor == 'no_resuelta':
                            pass  # No contar
                        else:
                            # Si no hay valor válido, inferir según tipo
                            if tipo_interaccion_valor == 'solo_consulta':
                                # Asumir resuelta (dio información)
                                necesidad_resuelta += 1
                            elif tipo_interaccion_valor == 'mixta':
                                # Mixta se considera resuelta
                                necesidad_resuelta += 1
                            # else: indeterminado → no contar como resuelta
            
            kpis['pct_necesidad_resuelta'] = (necesidad_resuelta / total_conversaciones * 100) if total_conversaciones > 0 else 0
            
            # ===============================================================
            # NUEVOS KPIS - CATEGORÍAS ADICIONALES
            # ===============================================================
            
            # KPI 7: Tasa de Conversión (Ventas Exitosas / Intenciones de Compra)
            ventas_exitosas = 0
            intenciones_compra = 0
            if 'sale_consultation' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['sale_consultation'])
                    if isinstance(data, dict):
                        tipo_interaccion = data.get('tipo_interaccion', {})
                        if isinstance(tipo_interaccion, dict):
                            # CORRECCIÓN: Usar 'venta_efectiva' (no 'venta_exitosa')
                            if tipo_interaccion.get('valor', '') == 'venta_efectiva':
                                ventas_exitosas += 1
                                intenciones_compra += 1
                            elif tipo_interaccion.get('intencion_compra_detectada', False):
                                intenciones_compra += 1
            
            kpis['tasa_conversion'] = (ventas_exitosas / intenciones_compra * 100) if intenciones_compra > 0 else 0
            
            # KPI 8: Quejas Registradas (% de conversaciones con quejas)
            quejas_count = 0
            if 'complaints' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['complaints'])
                    if isinstance(data, dict) and 'queja' in data:
                        queja_obj = data['queja']
                        if isinstance(queja_obj, dict) and queja_obj.get('hay_queja', False):
                            quejas_count += 1
            
            kpis['pct_quejas'] = (quejas_count / total_conversaciones * 100) if total_conversaciones > 0 else 0
            
            # KPI 9: Promociones Mencionadas (% de conversaciones con mención proactiva de promociones)
            promociones_proactivas = 0
            if 'promotions' in self.df.columns:
                for _, row in self.df.iterrows():
                    data = parse_json_seguro(row['promotions'])
                    if isinstance(data, dict):
                        mencion = data.get('mencion_promocion', {})
                        if isinstance(mencion, dict):
                            if mencion.get('hay_mencion', False) and mencion.get('iniciativa', '') == 'asesor_proactivo':
                                promociones_proactivas += 1
            
            kpis['pct_promociones_proactivas'] = (promociones_proactivas / total_conversaciones * 100) if total_conversaciones > 0 else 0
            
        except Exception as e:
            logger.error(f"Error calculando KPIs Farmamia: {str(e)}")
        
        return kpis
    
    def _get_semaforo(self, valor, umbral_verde, umbral_amarillo):
        """Genera indicador visual tipo semáforo (mayor es mejor)
        Retorna: (texto, color_fondo_hex)
        """
        if valor >= umbral_verde:
            return ("●", "#28a745")  # Verde
        elif valor >= umbral_amarillo:
            return ("●", "#ffc107")  # Amarillo
        else:
            return ("●", "#dc3545")  # Rojo
    
    def _get_semaforo_inverso(self, valor, umbral_verde, umbral_amarillo):
        """Genera indicador visual tipo semáforo inverso (menor es mejor, para quejas)
        Retorna: (texto, color_fondo_hex)
        """
        if valor <= umbral_verde:
            return ("●", "#28a745")  # Verde
        elif valor <= umbral_amarillo:
            return ("●", "#ffc107")  # Amarillo
        else:
            return ("●", "#dc3545")  # Rojo
    
    def _generate_semaforo_legend(self):
        """Genera la leyenda explicativa de los semáforos"""
        from reportlab.lib.colors import HexColor
        
        # Título
        text = 'INTERPRETACIÓN DE INDICADORES'
        paragraph = Paragraph(text, self.styles['NetlifeSubtitle'])
        self.elements.append(paragraph)
        
        spacer = Spacer(10, 10)
        self.elements.append(spacer)
        
        # Crear tabla de leyenda
        legend_data = [
            ['Estado', 'Significado'],
            ['', ''],  # Separador
        ]
        
        # Agregar filas con colores
        legend_rows = [
            ('#28a745', 'Excelente desempeño - Se cumple o supera el objetivo'),
            ('#ffc107', 'Desempeño aceptable - Requiere monitoreo'),
            ('#dc3545', 'Requiere atención - Por debajo del objetivo')
        ]
        
        for color_hex, descripcion in legend_rows:
            legend_data.append(['', descripcion])
        
        # Crear tabla
        col_widths = [0.8*inch, 5*inch]
        legend_table = Table(legend_data, colWidths=col_widths)
        
        # Estilos
        legend_style_commands = [
            # Header
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3b5998')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            
            # Separador (fila 1)
            ('LINEBELOW', (0, 1), (-1, 1), 1, colors.grey),
            
            # Colores de fondo para los indicadores (filas 2, 3, 4)
            ('BACKGROUND', (0, 2), (0, 2), HexColor('#28a745')),  # Verde
            ('BACKGROUND', (0, 3), (0, 3), HexColor('#ffc107')),  # Amarillo
            ('BACKGROUND', (0, 4), (0, 4), HexColor('#dc3545')),  # Rojo
            
            # Texto de descripción
            ('ALIGN', (1, 2), (1, 4), 'LEFT'),
            ('FONTNAME', (1, 2), (1, 4), 'Helvetica'),
            ('FONTSIZE', (1, 2), (1, 4), 9),
            ('LEFTPADDING', (1, 2), (1, 4), 10),
            ('RIGHTPADDING', (1, 2), (1, 4), 10),
            ('TOPPADDING', (1, 2), (1, 4), 6),
            ('BOTTOMPADDING', (1, 2), (1, 4), 6),
            
            # Bordes
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]
        
        legend_table.setStyle(TableStyle(legend_style_commands))
        self.elements.append(legend_table)
        
        spacer = Spacer(10, 10)
        self.elements.append(spacer)
        
        # Nota adicional
        note_text = '<i>Nota: Los umbrales varían según la métrica. Verde indica cumplimiento óptimo, amarillo desempeño aceptable, y rojo necesidad de mejora.</i>'
        paragraph = Paragraph(note_text, self.styles['ExecutiveText'])
        self.elements.append(paragraph)
        
        spacer = Spacer(10, 20)
        self.elements.append(spacer)
    
    def _generate_farmamia_sections(self):
        """Genera las secciones de gráficos de Farmamia (19 gráficos) - ORDEN CORRECTO"""
        # HARMONY V2: Orden definido por el usuario
        # 1. Disponibilidad de Productos
        # 2. Resolución de Necesidades
        # 3. Tipo de Interacción
        # 4. Ventas Perdidas
        # 5. Cross-Selling
        # 6. Promociones y Ofertas
        # 7. Satisfacción del Cliente
        # 8. Quejas y Reclamos
        # 9. Cumplimiento de Protocolo
        
        from collections import OrderedDict
        
        graficos_farmamia = OrderedDict([
            ('Disponibilidad de Productos', [
                ('bar_top_productos_solicitados', 'Top 10 Productos Más Solicitados')
            ]),
            ('Resolución de Necesidades', [
                ('donut_resolucion_necesidades', 'Distribución de Resolución'),
                ('wordcloud_no_resolucion', 'Razones de No Resolución')
            ]),
            ('Tipo de Interacción', [
                ('pie_tipo_interaccion', 'Tipo de Interacción')
            ]),
            ('Ventas Perdidas', [
                ('bar_top10_productos_venta_perdida', 'Top 10 Productos con Venta Perdida')
            ]),
            ('Cross-Selling', [
                ('donut_cross_selling', 'Cross-Selling Sí/No'),
                ('wordcloud_productos_crossselling', 'WordCloud Productos Cross-Selling')
            ]),
            ('Promociones y Ofertas', [
                ('bar_tipo_promociones', 'Tipos de Promociones'),
                ('pie_iniciativa_promociones', 'Iniciativa de Mención')
            ]),
            ('Satisfacción del Cliente', [
                ('donut_satisfaccion_cliente', 'Frecuencia de Satisfacción del Cliente'),
                ('wordcloud_satisfaccion', 'WordCloud Satisfacción'),
                ('wordcloud_insatisfaccion', 'WordCloud Insatisfacción')
            ]),
            ('Quejas y Reclamos', [
                ('bar_severidad_quejas_cruzado', 'Severidad de Quejas por Categoría')
            ]),
            ('Cumplimiento de Protocolo', [
                ('bar_cumplimiento_protocolo', 'Desglose de Cumplimiento del Protocolo')
            ])
        ])
        
        for categoria, graficos in graficos_farmamia.items():
            self.elements.append(PageBreak())
            
            # Título de categoría
            text = categoria.upper()
            paragraph = Paragraph(text, self.styles['NetlifeSectionHeader'])
            self.elements.append(paragraph)
            
            spacer = Spacer(10, 15)
            self.elements.append(spacer)
            
            # Agregar cada gráfico en su propia página
            for i, (viz_key, viz_title) in enumerate(graficos):
                if i > 0:  # PageBreak antes de cada gráfico excepto el primero
                    self.elements.append(PageBreak())
                
                # Subtítulo del gráfico
                subtitle_paragraph = Paragraph(viz_title, self.styles['NetlifeSubtitle'])
                self.elements.append(subtitle_paragraph)
                self.elements.append(Spacer(1, 15))
                
                # Agregar gráfico
                if viz_key in self.visualizations:
                    fig = self.visualizations[viz_key]
                    if fig is not None:
                        self._agregar_grafico_al_pdf(fig, viz_title)
                else:
                    logger.warning(f"Gráfico {viz_key} no encontrado en visualizations")
                    self.elements.append(Paragraph(f"<i>[Gráfico no disponible: {viz_title}]</i>", self.styles['ExecutiveText']))
            
            spacer = Spacer(10, 20)
            self.elements.append(spacer)
    
    def _agregar_grafico_al_pdf(self, fig, titulo="Gráfico"):
        """Agrega un gráfico al PDF (soporta Plotly y Matplotlib)"""
        try:
            import io
            from reportlab.platypus import Image as RLImage
            
            logger.info(f"📊 Agregando gráfico al PDF: {titulo}")
            
            # Detectar tipo de figura y convertir a imagen
            if hasattr(fig, 'savefig'):  # Matplotlib Figure
                logger.info(f"   → Tipo: Matplotlib Figure")
                img_buffer = io.BytesIO()
                fig.savefig(img_buffer, format='png', dpi=150, bbox_inches='tight')
                img_buffer.seek(0)
                img = RLImage(img_buffer, width=6*inch, height=3.75*inch)
                logger.info(f"   ✅ Matplotlib convertido a imagen ({img.drawWidth}x{img.drawHeight} pts)")
                
            elif hasattr(fig, 'to_image'):  # Plotly Figure
                logger.info(f"   → Tipo: Plotly Figure")
                
                # NO remover título para Sankey (queremos que sea visible)
                # Solo remover para otros gráficos si es necesario
                
                # Convertir a imagen con MUY ALTA RESOLUCIÓN para texto legible
                # Especialmente importante para Sankey con porcentajes
                logger.info(f"   → Convirtiendo a PNG (1600x1000, scale=4) para máxima calidad...")
                img_bytes = fig.to_image(format="png", width=1600, height=1000, scale=4)
                logger.info(f"   → PNG generado: {len(img_bytes):,} bytes")
                
                img_buffer = io.BytesIO(img_bytes)
                img = RLImage(img_buffer, width=7*inch, height=5*inch)  # MÁS GRANDE en el PDF
                logger.info(f"   ✅ Plotly convertido a imagen ({img.drawWidth}x{img.drawHeight} pts)")
                
            else:
                logger.warning(f"❌ Tipo de figura desconocido para {titulo}: {type(fig)}")
                self.elements.append(Paragraph(f"<i>[Gráfico no soportado: {titulo}]</i>", self.styles['ExecutiveText']))
                return
            
            self.elements.append(img)
            self.elements.append(Spacer(1, 20))
            logger.info(f"   ✅ Gráfico '{titulo}' agregado al PDF exitosamente")
            
        except Exception as e:
            logger.error(f"❌ ERROR al agregar gráfico '{titulo}' al PDF: {str(e)}")
            logger.error(f"   Tipo de error: {type(e).__name__}")
            import traceback
            logger.error(f"   Traceback: {traceback.format_exc()}")
            self.elements.append(Paragraph(f"<i>Gráfico: {titulo} (disponible en archivos HTML)</i>", self.styles['ExecutiveText']))
            self.elements.append(Spacer(1, 15))

    def _generate_executive_summary(self):
        """Genera el resumen ejecutivo para Farmamia"""
        # Título de sección
        text = 'RESUMEN EJECUTIVO'
        paragraph = Paragraph(text, self.styles['NetlifeSectionHeader'])
        self.elements.append(paragraph)
        
        spacer = Spacer(10, 15)
        self.elements.append(spacer)
        
        # Calcular KPIs específicos de Farmamia
        kpis_farmamia = self._calcular_kpis_farmamia()
        
        # Métricas principales
        metrics_data = []
        
        # Headers (con texto blanco usando HTML inline)
        metrics_data.append([
            Paragraph("<b><font color='white'>Métrica</font></b>", self.styles['DetailText']),
            Paragraph("<b><font color='white'>Valor</font></b>", self.styles['DetailText']),
            Paragraph("<b><font color='white'>Estado</font></b>", self.styles['DetailText'])
        ])
        
        # Datos de métricas con semáforos
        total_conversations = len(self.df) if hasattr(self, 'df') and self.df is not None else 0
        
        # KPIs de Farmamia con indicadores (ORDEN CORRECTO - 9 Categorías)
        # Estructura: [métrica, valor, semáforo_data]
        # semáforo_data puede ser: tuple (texto, color_hex) o string simple
        metrics_rows_raw = [
            ["Total de Conversaciones", str(total_conversations), ("●", "#17a2b8")],  # Azul info
            # 1. Disponibilidad de Productos - Sin KPI primordial (informativo en gráfico)
            # 2. Resolución de Necesidades
            ["Necesidad Resuelta", f"{kpis_farmamia.get('pct_necesidad_resuelta', 0):.1f}%", self._get_semaforo(kpis_farmamia.get('pct_necesidad_resuelta', 0), 80, 60)],
            # 3. Tipo de Interacción
            ["Tasa de Conversión", f"{kpis_farmamia.get('tasa_conversion', 0):.1f}%", self._get_semaforo(kpis_farmamia.get('tasa_conversion', 0), 60, 40)],
            # 4. Ventas Perdidas
            ["Ventas Perdidas", f"{kpis_farmamia.get('pct_ventas_perdidas', 0):.1f}%", ("●", "#ffc107")],  # Amarillo warning
            # 5. Cross-Selling
            ["Cross-Selling Efectivo", f"{kpis_farmamia.get('pct_cross_selling', 0):.1f}%", self._get_semaforo(kpis_farmamia.get('pct_cross_selling', 0), 30, 15)],
            # 6. Promociones y Ofertas
            ["Promociones Proactivas", f"{kpis_farmamia.get('pct_promociones_proactivas', 0):.1f}%", self._get_semaforo(kpis_farmamia.get('pct_promociones_proactivas', 0), 50, 30)],
            # 7. Satisfacción del Cliente
            ["Satisfacción del Cliente", f"{kpis_farmamia.get('pct_satisfaccion', 0):.1f}%", self._get_semaforo(kpis_farmamia.get('pct_satisfaccion', 0), 80, 60)],
            # 8. Quejas y Reclamos
            ["Quejas Registradas", f"{kpis_farmamia.get('pct_quejas', 0):.1f}%", self._get_semaforo_inverso(kpis_farmamia.get('pct_quejas', 0), 10, 20)],
            # 9. Cumplimiento de Protocolo
            ["Cumplimiento de Protocolo", f"{kpis_farmamia.get('pct_protocolo', 0):.1f}%", self._get_semaforo(kpis_farmamia.get('pct_protocolo', 0), 85, 70)],
            ["Visualizaciones Generadas", "14", ("●", "#17a2b8")]  # Azul info
        ]
        
        # Construir filas de la tabla y recopilar colores para aplicar después
        semaforo_colors = []  # Lista de (fila_idx, color_hex)
        
        for idx, (metric, value, estado_data) in enumerate(metrics_rows_raw):
            # Procesar estado (puede ser tuple o string)
            if isinstance(estado_data, tuple):
                estado_texto, color_hex = estado_data
                semaforo_colors.append((idx + 1, color_hex))  # +1 porque fila 0 es header
            else:
                estado_texto = estado_data
            
            metrics_data.append([
                Paragraph(metric, self.styles['DetailText']),
                Paragraph(f"<b>{value}</b>", self.styles['DetailText']),
                Paragraph(f"<font color='white'><b>{estado_texto}</b></font>", self.styles['DetailText'])
            ])
        
        # Crear tabla con fondo blanco, líneas azules y cabecera azul claro
        table = Table(metrics_data, colWidths=[250, 100, 50])
        
        # Estilos base de la tabla
        table_style_commands = [
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'CENTER'),
            ('ALIGN', (2, 0), (2, -1), 'CENTER'),
            ('BACKGROUND', (0, 0), (-1, 0), self.colorNetlifeBlueLight),  # Cabecera azul claro
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),               # Filas fondo blanco (default)
            ('TEXTCOLOR', (0, 0), (-1, -1), self.colorNetlifeBlue),       # Texto azul corporativo
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),                 # Cabecera texto blanco
            ('GRID', (0, 0), (-1, -1), 1, self.colorNetlifeBlue),         # Líneas azules
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),              # Header en bold
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),                  # Contenido regular
        ]
        
        # Aplicar colores de semáforo a la columna "Estado" (columna 2)
        for fila_idx, color_hex in semaforo_colors:
            table_style_commands.append(
                ('BACKGROUND', (2, fila_idx), (2, fila_idx), HexColor(color_hex))
            )
        
        table_style = TableStyle(table_style_commands)
        table.setStyle(table_style)
        self.elements.append(table)
        
        spacer = Spacer(10, 20)
        self.elements.append(spacer)
        
        # LEYENDA DE SEMÁFOROS
        self._generate_semaforo_legend()


# ===============================================================
# FUNCIÓN PRINCIPAL DEL NODO
# ===============================================================

def generate_data_visualizations(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Nodo principal de visualización de datos
    Genera visualizaciones para todas las categorías de análisis y crea reporte PDF
    """
    logger.info("🎨 Iniciando nodo de visualización de datos...")
    
    # Verificar dependencias
    if not VISUALIZATION_AVAILABLE and not PDF_AVAILABLE:
        logger.error("❌ Dependencias de visualización no disponibles")
        for dep in MISSING_DEPENDENCIES:
            logger.error(f"   - {dep}")
        logger.info("💡 Instala las dependencias con: pip install -r requirements_visualization.txt")
        
        return {
            **state,
            "data_visualizations": {
                "error": "Dependencias faltantes",
                "missing_dependencies": MISSING_DEPENDENCIES,
                "install_command": "pip install -r requirements_visualization.txt",
                "visualizations_generated": 0
            },
            "performance_metrics": state.get("performance_metrics", PipelineMetrics())
        }
    
    try:
        # Obtener métricas y datos del estado
        metrics = state.get("performance_metrics", PipelineMetrics())
        metrics.start_node("data_visualization_node")
        
        # Obtener DataFrame final
        final_dataframe = state.get("final_dataframe")
        if final_dataframe is None:
            logger.error("❌ No se encontró DataFrame final para visualizar")
            metrics.end_node("data_visualization_node", False)
            return {**state, "data_visualizations": {"error": "DataFrame no encontrado"}, "performance_metrics": metrics}
        
        if final_dataframe.empty:
            logger.warning("⚠️ DataFrame final está vacío")
            metrics.end_node("data_visualization_node", True)
            return {**state, "data_visualizations": {"error": "DataFrame vacío", "visualizations_generated": 0}, "performance_metrics": metrics}
        
        logger.info(f"📊 Procesando {len(final_dataframe)} conversaciones para visualización")
        
        # Obtener configuración del estado
        config = state.get("config", {})
        
        # Detectar si es Farmamia o Netlife basado en las columnas
        is_farmamia = any(col in final_dataframe.columns for col in ['cross_selling', 'complaints', 'need_resolution'])
        
        if is_farmamia:
            logger.info("🏥 Modo FARMAMIA detectado - Generando 9 gráficos específicos")
        else:
            logger.info("🌐 Modo NETLIFE detectado - Generando visualizaciones legacy")
        
        # Crear visualizador
        visualizer = FarmamiaDataVisualizer(final_dataframe, config)
        
        # Generar visualizaciones disponibles
        visualizations = {}
        html_files = []
        pdf_result = None
        
        if VISUALIZATION_AVAILABLE:
            # Generar todas las visualizaciones
            visualizations = visualizer.generar_todas_visualizaciones()
            
            # Crear directorio de salida para visualizaciones
            if is_farmamia:
                output_dir = "/home/rapids/notebooks/Results/Visualizations_Farmamia"
            else:
                output_dir = "/home/rapids/notebooks/Results/Visualizations"
            os.makedirs(output_dir, exist_ok=True)
            
            # Guardar visualizaciones como HTML (solo para visualizaciones dict con key:fig)
            if isinstance(visualizations, dict):
                for key, fig in visualizations.items():
                    if fig is not None:
                        html_path = os.path.join(output_dir, f"{key}.html")
                        try:
                            if hasattr(fig, 'write_html'):
                                fig.write_html(html_path)
                                html_files.append(html_path)
                                logger.info(f"💾 Guardada visualización: {html_path}")
                        except Exception as e:
                            logger.error(f"❌ Error guardando {key}: {str(e)}")
        else:
            logger.warning("⚠️ Visualizaciones interactivas no disponibles")
            output_dir = "/home/rapids/notebooks/Results/Visualizations"
            os.makedirs(output_dir, exist_ok=True)
        
        # Generar reporte PDF ejecutivo Farmamia
        if PDF_AVAILABLE:
            # Generador Farmamia (único)
            pdf_generator = FarmamiaPDFReportGenerator(
                visualizations, 
                visualizer.metrics_summary if VISUALIZATION_AVAILABLE else {}, 
                final_dataframe
            )
            pdf_path = os.path.join(output_dir, "Reporte_Analisis_Farmamia.pdf")
            pdf_result = pdf_generator.generar_pdf(pdf_path)
        else:
            logger.warning("⚠️ Generación de PDF no disponible")
            pdf_result = None
            pdf_path = None
        
        # Actualizar métricas
        metrics.add_file_metric(pdf_path, "output_files", 
                               get_file_size_mb(pdf_path) if pdf_result else 0)
        
        for html_file in html_files:
            metrics.add_file_metric(html_file, "output_files", get_file_size_mb(html_file))
        
        # Actualizar estado
        visualization_results = {
            "visualizations_generated": len(html_files),
            "categories_analyzed": len(visualizations),
            "pdf_report_path": pdf_result,
            "html_files": html_files,
            "output_directory": output_dir,
            "summary_metrics": visualizer.metrics_summary if VISUALIZATION_AVAILABLE else {},
            "visualization_available": VISUALIZATION_AVAILABLE,
            "pdf_available": PDF_AVAILABLE,
            "wordcloud_available": WORDCLOUD_AVAILABLE,
            "missing_dependencies": MISSING_DEPENDENCIES if MISSING_DEPENDENCIES else None
        }
        
        metrics.end_node("data_visualization_node", True)
        
        logger.info(f"✅ Visualización completada:")
        logger.info(f"   📈 Visualizaciones generadas: {len(html_files)}")
        logger.info(f"   📂 Categorías analizadas: {len(visualizations)}")
        logger.info(f"   📄 Reporte PDF: {'✅' if pdf_result else '❌'}")
        logger.info(f"   📁 Directorio de salida: {output_dir}")
        
        if MISSING_DEPENDENCIES:
            logger.warning(f"⚠️ Dependencias faltantes:")
            for dep in MISSING_DEPENDENCIES:
                logger.warning(f"   - {dep}")
            logger.info(f"💡 Para instalar: pip install -r requirements_visualization.txt")
        
        return {
            **state,
            "data_visualizations": visualization_results,
            "performance_metrics": metrics
        }
        
    except Exception as e:
        logger.error(f"❌ Error en nodo de visualización: {str(e)}")
        if 'metrics' in locals():
            metrics.end_node("data_visualization_node", False)
        return {
            **state,
            "data_visualizations": {"error": str(e)},
            "performance_metrics": state.get("performance_metrics", PipelineMetrics())
        }
        
        # Estilos base de la tabla
        table_style_commands = [
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'CENTER'),
            ('ALIGN', (2, 0), (2, -1), 'CENTER'),
            ('BACKGROUND', (0, 0), (-1, 0), self.colorNetlifeBlueLight),  # Cabecera azul claro
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),               # Filas fondo blanco (default)
            ('TEXTCOLOR', (0, 0), (-1, -1), self.colorNetlifeBlue),       # Texto azul corporativo
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),                 # Cabecera texto blanco
            ('GRID', (0, 0), (-1, -1), 1, self.colorNetlifeBlue),         # Líneas azules
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),              # Header en bold
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),                  # Contenido regular
        ]
        
        # Aplicar colores de semáforo a la columna "Estado" (columna 2)
        for fila_idx, color_hex in semaforo_colors:
            table_style_commands.append(
                ('BACKGROUND', (2, fila_idx), (2, fila_idx), HexColor(color_hex))
            )
        
        table_style = TableStyle(table_style_commands)
        table.setStyle(table_style)
        self.elements.append(table)
        
        spacer = Spacer(10, 20)
        self.elements.append(spacer)
        
        # LEYENDA DE SEMÁFOROS
        self._generate_semaforo_legend()


# ===============================================================
# FUNCIÓN PRINCIPAL DEL NODO
# ===============================================================

def generate_data_visualizations(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Nodo principal de visualización de datos
    Genera visualizaciones para todas las categorías de análisis y crea reporte PDF
    """
    logger.info("🎨 Iniciando nodo de visualización de datos...")
    
    # Verificar dependencias
    if not VISUALIZATION_AVAILABLE and not PDF_AVAILABLE:
        logger.error("❌ Dependencias de visualización no disponibles")
        for dep in MISSING_DEPENDENCIES:
            logger.error(f"   - {dep}")
        logger.info("💡 Instala las dependencias con: pip install -r requirements_visualization.txt")
        
        return {
            **state,
            "data_visualizations": {
                "error": "Dependencias faltantes",
                "missing_dependencies": MISSING_DEPENDENCIES,
                "install_command": "pip install -r requirements_visualization.txt",
                "visualizations_generated": 0
            },
            "performance_metrics": state.get("performance_metrics", PipelineMetrics())
        }
    
    try:
        # Obtener métricas y datos del estado
        metrics = state.get("performance_metrics", PipelineMetrics())
        metrics.start_node("data_visualization_node")
        
        # Obtener DataFrame final
        final_dataframe = state.get("final_dataframe")
        if final_dataframe is None:
            logger.error("❌ No se encontró DataFrame final para visualizar")
            metrics.end_node("data_visualization_node", False)
            return {**state, "data_visualizations": {"error": "DataFrame no encontrado"}, "performance_metrics": metrics}
        
        if final_dataframe.empty:
            logger.warning("⚠️ DataFrame final está vacío")
            metrics.end_node("data_visualization_node", True)
            return {**state, "data_visualizations": {"error": "DataFrame vacío", "visualizations_generated": 0}, "performance_metrics": metrics}
        
        logger.info(f"📊 Procesando {len(final_dataframe)} conversaciones para visualización")
        
        # Obtener configuración del estado
        config = state.get("config", {})
        
        # Detectar si es Farmamia o Netlife basado en las columnas
        is_farmamia = any(col in final_dataframe.columns for col in ['cross_selling', 'complaints', 'need_resolution'])
        
        if is_farmamia:
            logger.info("🏥 Modo FARMAMIA detectado - Generando 9 gráficos específicos")
        else:
            logger.info("🌐 Modo NETLIFE detectado - Generando visualizaciones legacy")
        
        # Crear visualizador
        visualizer = FarmamiaDataVisualizer(final_dataframe, config)
        
        # Generar visualizaciones disponibles
        visualizations = {}
        html_files = []
        pdf_result = None
        
        if VISUALIZATION_AVAILABLE:
            # Generar todas las visualizaciones
            visualizations = visualizer.generar_todas_visualizaciones()
            
            # Crear directorio de salida para visualizaciones
            if is_farmamia:
                output_dir = "/home/rapids/notebooks/Results/Visualizations_Farmamia"
            else:
                output_dir = "/home/rapids/notebooks/Results/Visualizations"
            os.makedirs(output_dir, exist_ok=True)
            
            # Guardar visualizaciones como HTML (solo para visualizaciones dict con key:fig)
            if isinstance(visualizations, dict):
                for key, fig in visualizations.items():
                    if fig is not None:
                        html_path = os.path.join(output_dir, f"{key}.html")
                        try:
                            if hasattr(fig, 'write_html'):
                                fig.write_html(html_path)
                                html_files.append(html_path)
                                logger.info(f"💾 Guardada visualización: {html_path}")
                        except Exception as e:
                            logger.error(f"❌ Error guardando {key}: {str(e)}")
        else:
            logger.warning("⚠️ Visualizaciones interactivas no disponibles")
            output_dir = "/home/rapids/notebooks/Results/Visualizations"
            os.makedirs(output_dir, exist_ok=True)
        
        # Generar reporte PDF ejecutivo Farmamia
        if PDF_AVAILABLE:
            # Generador Farmamia (único)
            pdf_generator = FarmamiaPDFReportGenerator(
                visualizations, 
                visualizer.metrics_summary if VISUALIZATION_AVAILABLE else {}, 
                final_dataframe
            )
            pdf_path = os.path.join(output_dir, "Reporte_Analisis_Farmamia.pdf")
            pdf_result = pdf_generator.generar_pdf(pdf_path)
        else:
            logger.warning("⚠️ Generación de PDF no disponible")
            pdf_result = None
            pdf_path = None
        
        # Actualizar métricas
        metrics.add_file_metric(pdf_path, "output_files", 
                               get_file_size_mb(pdf_path) if pdf_result else 0)
        
        for html_file in html_files:
            metrics.add_file_metric(html_file, "output_files", get_file_size_mb(html_file))
        
        # Actualizar estado
        visualization_results = {
            "visualizations_generated": len(html_files),
            "categories_analyzed": len(visualizations),
            "pdf_report_path": pdf_result,
            "html_files": html_files,
            "output_directory": output_dir,
            "summary_metrics": visualizer.metrics_summary if VISUALIZATION_AVAILABLE else {},
            "visualization_available": VISUALIZATION_AVAILABLE,
            "pdf_available": PDF_AVAILABLE,
            "wordcloud_available": WORDCLOUD_AVAILABLE,
            "missing_dependencies": MISSING_DEPENDENCIES if MISSING_DEPENDENCIES else None
        }
        
        metrics.end_node("data_visualization_node", True)
        
        logger.info(f"✅ Visualización completada:")
        logger.info(f"   📈 Visualizaciones generadas: {len(html_files)}")
        logger.info(f"   📂 Categorías analizadas: {len(visualizations)}")
        logger.info(f"   📄 Reporte PDF: {'✅' if pdf_result else '❌'}")
        logger.info(f"   📁 Directorio de salida: {output_dir}")
        
        if MISSING_DEPENDENCIES:
            logger.warning(f"⚠️ Dependencias faltantes:")
            for dep in MISSING_DEPENDENCIES:
                logger.warning(f"   - {dep}")
            logger.info(f"💡 Para instalar: pip install -r requirements_visualization.txt")
        
        return {
            **state,
            "data_visualizations": visualization_results,
            "performance_metrics": metrics
        }
        
    except Exception as e:
        logger.error(f"❌ Error en nodo de visualización: {str(e)}")
        if 'metrics' in locals():
            metrics.end_node("data_visualization_node", False)
        return {
            **state,
            "data_visualizations": {"error": str(e)},
            "performance_metrics": state.get("performance_metrics", PipelineMetrics())
        } 