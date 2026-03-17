"""
Timestamping Node (CRÍTICO) - FASE 4: Unificación Audio/Video

Nodo principal de LangGraph para unificar análisis de audio y video por timestamp.
Este es el nodo MÁS IMPORTANTE del pipeline según la reunión de actualización.

ACTUALIZACIONES FASE 4:
- Correlación inteligente usando análisis de Gemini
- Scoring avanzado de correlaciones
- Soporte para múltiples tipos de correlación
- Integración con Neo4j para consultas temporales

NOTA: Los nodos anteriores (Product Fusion, Purchase Classifier, Opportunity Detector)
fueron ELIMINADOS según decisión de la reunión. El enfoque ahora es TIMESTAMPING.
"""

import os
import json
import logging
import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)

# Configuración
CORRELATION_WINDOW_MS = int(os.getenv("CORRELATION_WINDOW_MS", "3000"))  # 3 segundos
MIN_CORRELATION_SCORE = float(os.getenv("MIN_CORRELATION_SCORE", "0.3"))
VIDEO_WINDOW_MS = int(os.getenv("VIDEO_WINDOW_MS", "5000"))  # 5 segundos para video-only

# Keywords de farmacia para correlación semántica
PHARMACY_KEYWORDS = {
    "medicamento": ["medicina", "remedio", "droga", "pastilla", "tableta", "cápsula"],
    "dolor": ["dolor de cabeza", "jaqueca", "migraña", "cefalea"],
    "fiebre": ["temperatura", "calentura"],
    "gripe": ["resfriado", "catarro", "constipado"],
    "tos": ["expectorante", "antitusivo"],
    "vitamina": ["suplemento", "multivitamínico"],
    "crema": ["pomada", "ungüento", "gel"],
    "jarabe": ["líquido", "suspensión"],
    "receta": ["prescripción", "fórmula"],
}

BUSINESS_EVENT_CATALOG = {
    "stock_out": {
        "id": "stock_out",
        "title": "Quiebre de inventario",
        "description": "Se detecta falta de stock o indisponibilidad del producto solicitado.",
        "kind": "business",
    },
    "alternative_offered": {
        "id": "alternative_offered",
        "title": "Alternativa ofrecida",
        "description": "El asesor propone un reemplazo o solución frente a una necesidad inicial.",
        "kind": "business",
    },
    "cross_sell": {
        "id": "cross_sell",
        "title": "Cross-selling",
        "description": "Se sugiere un producto complementario dentro de la interacción.",
        "kind": "business",
    },
    "up_sell": {
        "id": "up_sell",
        "title": "Up-selling",
        "description": "Se impulsa una opción de mayor valor o una mejora frente a la opción base.",
        "kind": "business",
    },
    "effective_sale": {
        "id": "effective_sale",
        "title": "Venta efectiva",
        "description": "La interacción cierra con aceptación o intención clara de compra.",
        "kind": "business",
    },
    "lost_sale": {
        "id": "lost_sale",
        "title": "Venta perdida",
        "description": "La interacción muestra rechazo o cierre incompleto de la recomendación.",
        "kind": "business",
    },
    "promotion_mentioned": {
        "id": "promotion_mentioned",
        "title": "Promoción mencionada",
        "description": "Se menciona una promoción, descuento o campaña comercial.",
        "kind": "business",
    },
    "customer_complaint": {
        "id": "customer_complaint",
        "title": "Queja o incidencia del cliente",
        "description": "La interacción contiene señales de defecto, reclamo o molestia del cliente.",
        "kind": "business",
    },
}

SCENARIO_CATALOG = {
    "disponibilidad-busqueda": {
        "id": "disponibilidad-busqueda",
        "title": "Disponibilidad y Busqueda",
        "description": "Escenarios de busqueda, falta de stock o reemplazo inmediato durante la atencion.",
        "tone": "sky",
        "impact": "alto",
    },
    "validacion-recetas": {
        "id": "validacion-recetas",
        "title": "Validacion de Recetas",
        "description": "Eventos donde la dispensacion regulada o la precision del producto afecta la respuesta del asesor.",
        "tone": "purple",
        "impact": "alto",
    },
    "consultas-asesoramiento": {
        "id": "consultas-asesoramiento",
        "title": "Consultas y Asesoramiento",
        "description": "Conversaciones donde se orienta al cliente sobre gripe, higado, piel y alivio complementario.",
        "tone": "green",
        "impact": "medio",
    },
    "interrupciones": {
        "id": "interrupciones",
        "title": "Interrupciones",
        "description": "Momentos donde la interaccion cambia de necesidad o se abre un nuevo frente de recomendacion.",
        "tone": "amber",
        "impact": "medio",
    },
    "procesamiento-pagos": {
        "id": "procesamiento-pagos",
        "title": "Procesamiento de Pagos",
        "description": "Cierre comercial, promociones aplicadas y conversion efectiva o mixta de la recomendacion.",
        "tone": "green",
        "impact": "bajo",
    },
    "productos-especiales": {
        "id": "productos-especiales",
        "title": "Productos Especiales",
        "description": "Productos de mayor especificidad o combinaciones sensibles dentro de la recomendacion.",
        "tone": "red",
        "impact": "alto",
    },
    "problemas-tecnicos": {
        "id": "problemas-tecnicos",
        "title": "Problemas Tecnicos",
        "description": "Fricciones del pipeline analitico que afectan la lectura consolidada, no la atencion comercial.",
        "tone": "amber",
        "impact": "alto",
    },
    "seguimiento-recordatorios": {
        "id": "seguimiento-recordatorios",
        "title": "Seguimiento y Recordatorios",
        "description": "Recomendaciones complementarias o continuidad sugerida desde la conversacion comercial.",
        "tone": "sky",
        "impact": "bajo",
    },
}


# ============================================================================
# NODO: TIMESTAMPING - UNIFICACIÓN AUDIO/VIDEO (LO MÁS IMPORTANTE)
# ============================================================================

def timestamping_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Unifica detecciones de audio y video por timestamp.
    
    ESTE ES EL NODO MÁS IMPORTANTE DEL PIPELINE (FASE 4).
    
    Crea un timeline unificado donde cada segmento de tiempo tiene:
    - Lo que se dijo (audio/transcripción)
    - Lo que se vio (video/productos detectados)
    - Análisis contextual de Gemini (si disponible)
    - Correlación inteligente entre audio y video
    
    Input (state):
        - transcription_segments: Segmentos de transcripción con timestamps
        - detected_products: Productos detectados en video con timestamps
        - audio_analysis: Análisis de audio completo
        - gemini_analysis: Análisis contextual de Gemini (FASE 3)
        
    Output (state actualizado):
        - unified_timeline: Timeline unificado audio+video
        - correlation_metrics: Métricas de correlación detalladas
        - timestamping_stats: Estadísticas del proceso
    """
    logger.info("⏱️ TIMESTAMPING FASE 4: Unificando audio y video por timestamp...")
    start_time = datetime.now()
    
    session_id = state.get("session_id", "unknown")
    
    # Obtener datos de audio
    transcription_segments = state.get("transcription_segments", [])
    audio_analysis = state.get("audio_analysis", {})
    
    # Obtener datos de video
    detected_products = state.get("detected_products", [])
    
    # Obtener análisis de Gemini (FASE 3)
    gemini_analysis = state.get("gemini_analysis", [])
    
    # Crear índice de productos por timestamp para búsqueda eficiente
    product_index = _build_product_index(detected_products)
    
    # Crear índice de análisis Gemini por timestamp
    gemini_index = _build_gemini_index(gemini_analysis)
    
    # Crear timeline unificado
    timeline = []
    correlation_details = []
    
    # Si hay segmentos de transcripción, usarlos como base temporal
    if transcription_segments:
        for idx, segment in enumerate(transcription_segments):
            start_ms = int(segment.get("start", 0) * 1000)
            end_ms = int(segment.get("end", 0) * 1000)
            text = segment.get("text", "")
            speaker = segment.get("speaker", "unknown")
            
            # Buscar productos en ventana temporal expandida
            window_start = max(0, start_ms - CORRELATION_WINDOW_MS)
            window_end = end_ms + CORRELATION_WINDOW_MS
            productos_en_rango = _get_products_in_range(
                product_index, window_start, window_end
            )
            
            # Obtener contexto de Gemini para este segmento
            gemini_context = _get_gemini_context_in_range(
                gemini_index, start_ms, end_ms
            )
            
            # Calcular correlación inteligente
            correlacion = _calculate_intelligent_correlation(
                text=text,
                productos=productos_en_rango,
                gemini_context=gemini_context,
                speaker=speaker,
            )
            
            if correlacion:
                correlation_details.append({
                    "segment_idx": idx,
                    "timestamp_ms": start_ms,
                    **correlacion,
                })
            
            timeline_entry = {
                "segment_idx": idx,
                "timestamp_start_ms": start_ms,
                "timestamp_end_ms": end_ms,
                "duration_ms": end_ms - start_ms,
                "audio": {
                    "text": text,
                    "speaker": speaker,
                    "word_count": len(text.split()) if text else 0,
                },
                "video": {
                    "productos_vistos": productos_en_rango,
                    "productos_count": len(productos_en_rango),
                    "productos_unicos": len(set(
                        p.get("sku", p.get("nombre", "")) for p in productos_en_rango
                    )),
                },
                "gemini_context": gemini_context,
                "correlacion": correlacion,
            }
            
            timeline.append(timeline_entry)
    
    # Si solo hay video (sin audio), crear timeline basado en productos
    elif detected_products:
        timeline = _create_video_only_timeline(
            detected_products, gemini_index
        )
    
    # Calcular métricas detalladas de correlación
    metrics = _calculate_detailed_metrics(
        timeline=timeline,
        all_products=detected_products,
        correlation_details=correlation_details,
        gemini_analysis=gemini_analysis,
    )
    
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    
    # Estadísticas del proceso
    timestamping_stats = {
        "processing_time_ms": processing_time_ms,
        "audio_segments_processed": len(transcription_segments),
        "products_processed": len(detected_products),
        "gemini_contexts_used": len(gemini_analysis),
        "correlation_window_ms": CORRELATION_WINDOW_MS,
        "min_correlation_score": MIN_CORRELATION_SCORE,
    }
    
    logger.info(
        f"⏱️ TIMESTAMPING completado: {len(timeline)} segmentos, "
        f"{metrics.get('correlaciones_encontradas', 0)} correlaciones "
        f"(score promedio: {metrics.get('correlation_score_avg', 0):.2f}) "
        f"({processing_time_ms:.0f}ms)"
    )
    
    return {
        **state,
        "unified_timeline": timeline,
        "correlation_metrics": {
            **metrics,
            "processing_time_ms": processing_time_ms,
        },
        "timestamping_stats": timestamping_stats,
    }


# ============================================================================
# FUNCIONES DE INDEXACIÓN
# ============================================================================

def _build_product_index(products: List[Dict]) -> Dict[int, List[Dict]]:
    """
    Construye un índice de productos por timestamp (buckets de 1 segundo).
    Permite búsqueda O(1) en lugar de O(n).
    """
    index = {}
    for product in products:
        ts = product.get("timestamp", 0)
        bucket = ts // 1000 * 1000  # Redondear a segundo
        if bucket not in index:
            index[bucket] = []
        index[bucket].append(product)
    return index


def _build_gemini_index(gemini_analysis: List[Dict]) -> Dict[int, Dict]:
    """
    Construye un índice de análisis Gemini por timestamp.
    """
    index = {}
    for analysis in gemini_analysis:
        ts = analysis.get("timestamp", analysis.get("frame_timestamp", 0))
        bucket = ts // 1000 * 1000
        index[bucket] = analysis
    return index


def _get_products_in_range(
    index: Dict[int, List[Dict]],
    start_ms: int,
    end_ms: int,
) -> List[Dict]:
    """
    Obtiene productos en un rango de tiempo usando el índice.
    """
    products = []
    start_bucket = start_ms // 1000 * 1000
    end_bucket = end_ms // 1000 * 1000
    
    for bucket in range(start_bucket, end_bucket + 1000, 1000):
        if bucket in index:
            for product in index[bucket]:
                ts = product.get("timestamp", 0)
                if start_ms <= ts <= end_ms:
                    products.append(product)
    
    return products


def _get_gemini_context_in_range(
    index: Dict[int, Dict],
    start_ms: int,
    end_ms: int,
) -> Optional[Dict]:
    """
    Obtiene el contexto de Gemini más cercano al segmento de audio.
    """
    closest = None
    min_distance = float('inf')
    
    start_bucket = start_ms // 1000 * 1000
    end_bucket = end_ms // 1000 * 1000
    
    # Buscar en ventana expandida
    for bucket in range(start_bucket - 2000, end_bucket + 3000, 1000):
        if bucket in index:
            ts = index[bucket].get("timestamp", bucket)
            mid_point = (start_ms + end_ms) // 2
            distance = abs(ts - mid_point)
            
            if distance < min_distance:
                min_distance = distance
                closest = index[bucket]
    
    return closest


# ============================================================================
# CORRELACIÓN INTELIGENTE (MEJORADA FASE 4)
# ============================================================================

def _calculate_intelligent_correlation(
    text: str,
    productos: List[Dict],
    gemini_context: Optional[Dict],
    speaker: str,
) -> Optional[Dict]:
    """
    Calcula correlación inteligente entre audio y video.
    
    Combina múltiples señales:
    1. Coincidencia directa de nombres de productos
    2. Coincidencia de categorías/keywords
    3. Contexto semántico de Gemini
    4. Rol del hablante (cliente vs empleado)
    
    Returns:
        Diccionario con detalles de correlación o None
    """
    if not text and not productos:
        return None
    
    if not productos:
        return None
    
    text_lower = text.lower() if text else ""
    correlations = []
    
    for producto in productos:
        nombre = producto.get("nombre", producto.get("name", "")).lower()
        sku = producto.get("sku", "")
        categoria = producto.get("categoria", "").lower()
        
        # Score de correlación (0-1)
        score = 0.0
        match_type = "none"
        match_details = []
        
        # 1. Coincidencia directa de nombre (peso alto)
        if nombre and nombre in text_lower:
            score += 0.5
            match_type = "nombre_directo"
            match_details.append(f"nombre '{nombre}' mencionado")
        
        # 2. Coincidencia parcial de nombre (fuzzy matching)
        elif nombre and len(nombre) > 3:
            similarity = _fuzzy_match(nombre, text_lower)
            if similarity > 0.6:
                score += similarity * 0.3
                match_type = "nombre_parcial"
                match_details.append(f"nombre similar ({similarity:.0%})")
        
        # 3. Coincidencia de categoría
        if categoria and _category_mentioned(categoria, text_lower):
            score += 0.2
            if match_type == "none":
                match_type = "categoria"
            match_details.append(f"categoría '{categoria}' relacionada")
        
        # 4. Coincidencia de keywords farmacéuticos
        keyword_match = _pharmacy_keywords_match(text_lower, nombre, categoria)
        if keyword_match:
            score += 0.15
            match_details.append(f"keyword farmacia: {keyword_match}")
        
        # 5. Contexto de Gemini (si disponible)
        if gemini_context:
            gemini_score = _correlate_with_gemini(
                producto, gemini_context, text_lower
            )
            if gemini_score > 0:
                score += gemini_score
                match_details.append(f"contexto Gemini (+{gemini_score:.2f})")
        
        # 6. Bonus por rol del hablante
        if speaker and _speaker_relevance(speaker, text_lower):
            score += 0.1
            match_details.append(f"hablante relevante: {speaker}")
        
        # Normalizar score a máximo 1.0
        score = min(score, 1.0)
        
        if score >= MIN_CORRELATION_SCORE:
            correlations.append({
                "producto_sku": sku,
                "producto_nombre": producto.get("nombre", producto.get("name", "")),
                "score": round(score, 3),
                "match_type": match_type,
                "match_details": match_details,
                "timestamp_video": producto.get("timestamp", 0),
                "confidence": _score_to_confidence(score),
            })
    
    if not correlations:
        return None
    
    # Ordenar por score y tomar la mejor correlación
    correlations.sort(key=lambda x: x["score"], reverse=True)
    best = correlations[0]
    
    return {
        "tipo": best["match_type"],
        "producto_audio": text_lower[:100] if text_lower else "",
        "producto_video": best["producto_nombre"],
        "producto_sku": best["producto_sku"],
        "score": best["score"],
        "confianza": best["confidence"],
        "match_details": best["match_details"],
        "timestamp_video": best["timestamp_video"],
        "alternatives": correlations[1:3] if len(correlations) > 1 else [],
    }


def _fuzzy_match(s1: str, s2: str) -> float:
    """Calcula similitud fuzzy entre strings"""
    return SequenceMatcher(None, s1, s2).ratio()


def _category_mentioned(categoria: str, text: str) -> bool:
    """Verifica si la categoría está relacionada con el texto"""
    category_keywords = {
        "medicamentos": ["medicamento", "medicina", "remedio", "pastilla"],
        "analgesicos": ["dolor", "analgésico", "paracetamol", "ibuprofeno"],
        "vitaminas": ["vitamina", "suplemento", "nutriente"],
        "higiene": ["jabón", "shampoo", "higiene", "limpieza"],
        "cuidado personal": ["crema", "loción", "belleza", "piel"],
    }
    
    cat_lower = categoria.lower()
    for cat_key, keywords in category_keywords.items():
        if cat_key in cat_lower:
            for kw in keywords:
                if kw in text:
                    return True
    return False


def _pharmacy_keywords_match(text: str, nombre: str, categoria: str) -> Optional[str]:
    """Busca coincidencias de keywords farmacéuticos"""
    for main_keyword, synonyms in PHARMACY_KEYWORDS.items():
        if main_keyword in nombre.lower() or main_keyword in categoria.lower():
            # Buscar synonyms en el texto
            for syn in synonyms:
                if syn in text:
                    return f"{main_keyword}→{syn}"
    return None


def _correlate_with_gemini(
    producto: Dict,
    gemini_context: Dict,
    text: str,
) -> float:
    """
    Usa el contexto de Gemini para mejorar la correlación.
    
    Gemini proporciona:
    - scene_description: Descripción de la escena
    - detected_elements: Elementos detectados
    - interaction_type: Tipo de interacción
    """
    score = 0.0
    
    # Verificar si Gemini detectó el mismo tipo de producto
    gemini_products = gemini_context.get("detected_elements", {}).get("products", [])
    producto_nombre = producto.get("nombre", "").lower()
    
    for gp in gemini_products:
        if isinstance(gp, str) and producto_nombre in gp.lower():
            score += 0.2
            break
        elif isinstance(gp, dict) and producto_nombre in gp.get("name", "").lower():
            score += 0.2
            break
    
    # Verificar interacción de tipo "compra" o "consulta"
    interaction = gemini_context.get("interaction_type", "").lower()
    if "compra" in interaction or "purchase" in interaction:
        if "comprar" in text or "llevar" in text or "quiero" in text:
            score += 0.1
    elif "consulta" in interaction or "question" in interaction:
        if "qué" in text or "tiene" in text or "recomienda" in text:
            score += 0.1
    
    return score


def _speaker_relevance(speaker: str, text: str) -> bool:
    """Evalúa si el rol del hablante es relevante para compras"""
    speaker_lower = speaker.lower()
    
    # Cliente preguntando por productos
    if "cliente" in speaker_lower or "customer" in speaker_lower:
        cliente_patterns = ["tiene", "hay", "quiero", "necesito", "busco", "cuánto"]
        return any(p in text for p in cliente_patterns)
    
    # Empleado ofreciendo productos
    if "empleado" in speaker_lower or "vendedor" in speaker_lower:
        vendedor_patterns = ["tenemos", "le ofrezco", "le recomiendo", "cuesta"]
        return any(p in text for p in vendedor_patterns)
    
    return False


def _score_to_confidence(score: float) -> str:
    """Convierte score numérico a nivel de confianza"""
    if score >= 0.7:
        return "alta"
    elif score >= 0.5:
        return "media"
    elif score >= 0.3:
        return "baja"
    else:
        return "muy_baja"


# ============================================================================
# TIMELINE SOLO VIDEO
# ============================================================================

def _create_video_only_timeline(
    productos: List[Dict],
    gemini_index: Dict[int, Dict],
    window_ms: int = None,
) -> List[Dict]:
    """
    Crea timeline basado solo en productos de video.
    Agrupa por ventanas de tiempo e incluye contexto Gemini.
    """
    if not productos:
        return []
    
    window_ms = window_ms or VIDEO_WINDOW_MS
    
    # Ordenar por timestamp
    sorted_products = sorted(productos, key=lambda x: x.get("timestamp", 0))
    
    timeline = []
    current_window_start = sorted_products[0].get("timestamp", 0)
    current_products = []
    
    for product in sorted_products:
        ts = product.get("timestamp", 0)
        
        # Si el producto está dentro de la ventana actual
        if ts <= current_window_start + window_ms:
            current_products.append(product)
        else:
            # Cerrar ventana actual y crear nueva
            if current_products:
                gemini_ctx = _get_gemini_context_in_range(
                    gemini_index,
                    current_window_start,
                    current_window_start + window_ms
                )
                
                timeline.append({
                    "segment_idx": len(timeline),
                    "timestamp_start_ms": current_window_start,
                    "timestamp_end_ms": current_window_start + window_ms,
                    "duration_ms": window_ms,
                    "audio": None,
                    "video": {
                        "productos_vistos": current_products,
                        "productos_count": len(current_products),
                        "productos_unicos": len(set(
                            p.get("sku", p.get("nombre", "")) for p in current_products
                        )),
                    },
                    "gemini_context": gemini_ctx,
                    "correlacion": None,
                })
            
            current_window_start = ts
            current_products = [product]
    
    # Agregar última ventana
    if current_products:
        gemini_ctx = _get_gemini_context_in_range(
            gemini_index,
            current_window_start,
            current_window_start + window_ms
        )
        
        timeline.append({
            "segment_idx": len(timeline),
            "timestamp_start_ms": current_window_start,
            "timestamp_end_ms": current_window_start + window_ms,
            "duration_ms": window_ms,
            "audio": None,
            "video": {
                "productos_vistos": current_products,
                "productos_count": len(current_products),
                "productos_unicos": len(set(
                    p.get("sku", p.get("nombre", "")) for p in current_products
                )),
            },
            "gemini_context": gemini_ctx,
            "correlacion": None,
        })
    
    return timeline


# ============================================================================
# MÉTRICAS DETALLADAS (FASE 4)
# ============================================================================

def _calculate_detailed_metrics(
    timeline: List[Dict],
    all_products: List[Dict],
    correlation_details: List[Dict],
    gemini_analysis: List[Dict],
) -> Dict[str, Any]:
    """
    Calcula métricas detalladas del timeline unificado.
    """
    total_segmentos = len(timeline)
    segmentos_con_audio = sum(1 for t in timeline if t.get("audio"))
    segmentos_con_video = sum(1 for t in timeline if t.get("video", {}).get("productos_count", 0) > 0)
    segmentos_con_correlacion = sum(1 for t in timeline if t.get("correlacion"))
    segmentos_con_gemini = sum(1 for t in timeline if t.get("gemini_context"))
    
    # Productos únicos en timeline
    productos_en_timeline = set()
    for t in timeline:
        for p in t.get("video", {}).get("productos_vistos", []):
            productos_en_timeline.add(p.get("sku", p.get("nombre", "unknown")))
    
    # Métricas de correlación
    correlaciones = [c for c in correlation_details if c.get("score", 0) >= MIN_CORRELATION_SCORE]
    scores = [c.get("score", 0) for c in correlaciones]
    
    correlation_score_avg = sum(scores) / len(scores) if scores else 0.0
    correlation_score_max = max(scores) if scores else 0.0
    correlation_score_min = min(scores) if scores else 0.0
    
    # Distribución de tipos de correlación
    correlation_types = {}
    for c in correlaciones:
        tipo = c.get("match_type", "unknown")
        correlation_types[tipo] = correlation_types.get(tipo, 0) + 1
    
    # Distribución de confianza
    confidence_dist = {"alta": 0, "media": 0, "baja": 0, "muy_baja": 0}
    for c in correlaciones:
        conf = c.get("confidence", "baja")
        confidence_dist[conf] = confidence_dist.get(conf, 0) + 1
    
    # Calcular cobertura
    if total_segmentos > 0:
        cobertura_audio_video = round(segmentos_con_correlacion / total_segmentos * 100, 2)
        cobertura_gemini = round(segmentos_con_gemini / total_segmentos * 100, 2)
    else:
        cobertura_audio_video = 0.0
        cobertura_gemini = 0.0
    
    return {
        # Conteos básicos
        "total_segmentos": total_segmentos,
        "segmentos_con_audio": segmentos_con_audio,
        "segmentos_con_video": segmentos_con_video,
        "segmentos_con_correlacion": segmentos_con_correlacion,
        "segmentos_con_gemini": segmentos_con_gemini,
        
        # Productos
        "productos_totales_video": len(all_products),
        "productos_unicos": len(productos_en_timeline),
        "productos_correlacionados": segmentos_con_correlacion,
        
        # Scores de correlación
        "correlaciones_encontradas": len(correlaciones),
        "correlation_score_avg": round(correlation_score_avg, 3),
        "correlation_score_max": round(correlation_score_max, 3),
        "correlation_score_min": round(correlation_score_min, 3),
        
        # Distribuciones
        "correlation_types": correlation_types,
        "confidence_distribution": confidence_dist,
        
        # Coberturas
        "cobertura_audio_video": cobertura_audio_video,
        "cobertura_gemini": cobertura_gemini,
        
        # Gemini
        "gemini_contexts_available": len(gemini_analysis),
    }


# ============================================================================
# NODO: CONSOLIDACIÓN FINAL (SIMPLIFICADO)
# ============================================================================

def final_consolidation_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Consolida todos los análisis en un resultado final.
    
    INCLUYE: Correlación semántica con Gemini para productos que el
    sistema basado en reglas no pudo correlacionar.
    
    Esto resuelve casos como:
    - YOLO detecta "bottle" pero no sabe que es "Coca Cola Zero"
    - El cliente dice "también me da esto de aquí" (sin nombrar producto)
    - Gemini razona que el cliente señala la botella que tiene en la mano
    
    Combina:
    - Timeline unificado (audio + video por timestamp)
    - Correlación semántica Gemini (audio ↔ video)
    - Análisis de audio (Harmony v2)
    - Análisis visual (Gemini frames)
    - Métricas de correlación
    """
    logger.info("📦 Consolidando análisis final...")
    
    session_id = state.get("session_id")
    transcription = state.get("transcription", "")
    detected_products = state.get("detected_products", [])
    gemini_analysis = state.get("gemini_analysis", [])
    audio_analysis = state.get("audio_analysis", {})
    
    # =========================================================================
    # PASO 1: Correlación semántica Gemini (audio ↔ video)
    # =========================================================================
    gemini_correlation = {}
    
    if transcription and (detected_products or gemini_analysis):
        gemini_correlation = _run_gemini_audio_video_correlation(
            transcription=transcription,
            detected_products=detected_products,
            gemini_analysis=gemini_analysis,
            audio_analysis=audio_analysis,
        )
    
    # =========================================================================
    # PASO 2: Construir lista maestra de productos (audio + video + Gemini)
    # =========================================================================
    productos_maestro = _build_master_product_list(
        audio_analysis=audio_analysis,
        detected_products=detected_products,
        gemini_analysis=gemini_analysis,
        gemini_correlation=gemini_correlation,
    )

    # =========================================================================
    # PASO 2.5: Enriquecer productos con SKU via InMemoryProductMatcher
    # =========================================================================
    productos_maestro = _enrich_products_with_sku(productos_maestro)

    # =========================================================================
    # PASO 2.6: Enriquecer timeline y métricas con correlación semántica Gemini
    # =========================================================================
    unified_timeline = _enrich_timeline_with_semantic_context(
        timeline=state.get("unified_timeline", []),
        productos_maestro=productos_maestro,
        gemini_correlation=gemini_correlation,
    )
    unified_timeline, product_source_summary, business_events, scenarios = _enrich_timeline_with_traceability_layers(
        timeline=unified_timeline,
        productos_maestro=productos_maestro,
        audio_analysis=audio_analysis,
        warnings=state.get("warnings", []),
        errors=state.get("errors", []),
    )
    correlation_metrics = _recalculate_metrics_from_enriched_timeline(
        timeline=unified_timeline,
        fallback_metrics=state.get("correlation_metrics", {}),
        gemini_analysis=gemini_analysis,
    )

    # =========================================================================
    # PASO 2.7: Persist enriched products to Neo4j
    # =========================================================================
    _persist_matched_products_neo4j(session_id, productos_maestro)

    # =========================================================================
    # PASO 3: Construir análisis final
    # =========================================================================
    final_analysis = {
        "session_id": session_id,
        "timestamp": datetime.utcnow().isoformat(),
        "version": "3.0",  # v3: Con correlación semántica Gemini
        
        # Timeline unificado
        "unified_timeline": unified_timeline,
        
        # Lista maestra de productos (fusión audio + video)
        "productos_identificados": productos_maestro,
        "product_source_summary": product_source_summary,
        "business_events": business_events,
        "scenarios": scenarios,
        "scenario_summary": {
            "total_scenarios": len(scenarios),
            "scenario_ids": [item.get("id") for item in scenarios],
        },
        
        # Correlación semántica Gemini
        "gemini_correlation": gemini_correlation,
        
        # Métricas de correlación
        "correlation_metrics": correlation_metrics,
        
        # Resumen de audio
        "audio_summary": {
            "transcription_available": bool(transcription),
            "transcription_length": len(transcription),
            "segments_count": len(state.get("transcription_segments", [])),
            "analysis_completed": bool(audio_analysis),
            "harmony_prompts": audio_analysis.get("_metadata", {}),
        },
        
        # Resumen de video
        "video_summary": {
            "frames_received": state.get("frames_count", 0),
            "products_detected": len(detected_products),
            "gemini_frames_analyzed": len(gemini_analysis),
        },
        
        # Errores
        "errors": state.get("errors", []),
        "warnings": state.get("warnings", []),
    }
    
    logger.info(
        f"📦 Análisis final consolidado para sesión {session_id}: "
        f"{len(productos_maestro)} productos identificados"
    )
    
    return {
        **state,
        "unified_timeline": unified_timeline,
        "correlation_metrics": correlation_metrics,
        "product_source_summary": product_source_summary,
        "business_events": business_events,
        "scenarios": scenarios,
        "final_analysis": final_analysis,
    }


# ============================================================================
# CORRELACIÓN SEMÁNTICA GEMINI (AUDIO ↔ VIDEO)
# ============================================================================

def _run_gemini_audio_video_correlation(
    transcription: str,
    detected_products: List[Dict],
    gemini_analysis: List[Dict],
    audio_analysis: Dict,
) -> Dict[str, Any]:
    """
    Usa Gemini para correlacionar semánticamente audio con video.
    
    Resuelve casos que el matching basado en reglas no puede:
    - "dame esto de aquí" + YOLO ve "bottle" → Gemini infiere qué producto es
    - Producto visto pero nunca nombrado → Gemini lee la etiqueta del frame
    - Producto nombrado pero no visto → Gemini confirma ausencia
    """
    try:
        from app.services.gemini_client import GeminiClient
        
        gemini = GeminiClient()
        if not gemini._initialized:
            logger.warning("⚠️ Gemini no disponible para correlación semántica")
            return {}
        
        # Preparar productos del video para Gemini
        video_products = []
        for p in detected_products:
            video_products.append({
                "nombre": p.get("nombre", "Desconocido"),
                "yolo_class": p.get("yolo_class", ""),
                "timestamp": p.get("timestamp", 0),
                "confidence": p.get("confidence", 0),
                "match_type": p.get("match_type", ""),
            })
        
        # Agregar descripciones de Gemini como contexto visual adicional
        visual_descriptions = []
        for ga in gemini_analysis:
            desc = ga.get("description", "")
            parsed = ga.get("parsed", {})
            if parsed and isinstance(parsed, dict):
                productos_visibles = parsed.get("productos_visibles", [])
                for pv in productos_visibles:
                    visual_descriptions.append({
                        "nombre": pv.get("nombre", ""),
                        "tipo": pv.get("tipo", ""),
                        "confianza": pv.get("confianza", ""),
                        "timestamp": ga.get("timestamp", 0),
                        "fuente": "gemini_vision",
                    })
        
        # Agregar productos detectados por Gemini al listado
        all_video_evidence = video_products + visual_descriptions
        
        # Extraer productos mencionados en audio
        audio_products = []
        if isinstance(audio_analysis, dict):
            prods = audio_analysis.get("productos", {})
            if isinstance(prods, dict):
                for p in prods.get("productos_solicitados", []):
                    audio_products.append(p.get("nombre_detectado", ""))
        
        # Construir prompt enriquecido para correlación
        prompt = f"""Eres un analista experto en interacciones de farmacia. 
Tu tarea es correlacionar lo que se DIJO en el audio con lo que se VIO en el video.

=== TRANSCRIPCIÓN COMPLETA DEL AUDIO ===
"{transcription}"

=== PRODUCTOS MENCIONADOS EN AUDIO (por análisis LLM) ===
{json.dumps(audio_products, ensure_ascii=False) if audio_products else "Ninguno detectado"}

=== EVIDENCIA VISUAL (YOLO + Gemini) ===
{json.dumps(all_video_evidence, ensure_ascii=False, indent=2)}

=== TAREAS ===
1. Identifica TODOS los productos que aparecen en la interacción (audio O video).
2. Para cada producto, indica si fue:
   - MENCIONADO en audio (por nombre)
   - MENCIONADO IMPLÍCITAMENTE ("esto de aquí", "dame eso", etc.)
   - VISTO en video (por YOLO o Gemini)
   - CORRELACIONADO (visto Y mencionado)
3. Para productos implícitos (como "esto de aquí"), usa el contexto visual 
   para inferir qué producto es.
4. Para productos genéricos de YOLO (como "bottle"), usa las descripciones 
   de Gemini para identificar la marca/producto específico.

Responde SOLO en JSON:
{{
  "productos_correlacionados": [
    {{
      "nombre_producto": "nombre real del producto",
      "mencionado_audio": true/false,
      "forma_mencion": "explícita|implícita|no_mencionado",
      "frase_audio": "frase exacta donde se menciona (o null)",
      "visto_video": true/false,
      "evidencia_visual": "descripción de qué se ve en cámara (o null)",
      "confianza_correlacion": "alta|media|baja",
      "notas": "explicación breve de la correlación"
    }}
  ],
  "productos_solo_audio": ["productos mencionados pero no vistos"],
  "productos_solo_video": ["productos vistos pero no mencionados"],
  "resumen_interaccion": "descripción breve de toda la interacción"
}}"""
        
        logger.info("🔗 Ejecutando correlación semántica Gemini (audio ↔ video)...")
        result = gemini.generate_text(prompt)
        
        if result.success:
            parsed = result.parsed_json
            if parsed and isinstance(parsed, dict):
                n_corr = len(parsed.get("productos_correlacionados", []))
                logger.info(f"✅ Correlación Gemini: {n_corr} productos correlacionados")
                return parsed
            else:
                # Intentar parsear el texto directamente
                try:
                    clean = result.content.strip()
                    if clean.startswith("```json"):
                        clean = clean[7:]
                    if clean.startswith("```"):
                        clean = clean[3:]
                    if clean.endswith("```"):
                        clean = clean[:-3]
                    parsed = json.loads(clean.strip())
                    n_corr = len(parsed.get("productos_correlacionados", []))
                    logger.info(f"✅ Correlación Gemini (parsed): {n_corr} productos")
                    return parsed
                except (json.JSONDecodeError, Exception):
                    logger.warning(f"⚠️ No se pudo parsear respuesta Gemini: {result.content[:200]}")
                    return {"raw_response": result.content}
        else:
            logger.warning(f"⚠️ Error en correlación Gemini: {result.error}")
            return {"error": result.error}
            
    except Exception as e:
        logger.warning(f"⚠️ Error en correlación semántica: {e}")
        return {"error": str(e)}


def _normalize_product_key(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (value or "").lower())).strip()


def _get_nested(source: Dict[str, Any], *paths: str) -> Any:
    for path in paths:
        current: Any = source
        found = True
        for part in path.split("."):
            if not isinstance(current, dict) or part not in current:
                found = False
                break
            current = current[part]
        if found and current not in (None, "", []):
            return current
    return None


def _dedupe_preserve_order(values: List[str]) -> List[str]:
    output = []
    seen = set()
    for value in values or []:
        cleaned = str(value or "").strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        output.append(cleaned)
    return output


def _match_audio_to_product(text: str, product: Dict[str, Any]) -> bool:
    normalized_text = _normalize_product_key(text)
    if not normalized_text:
        return False

    candidates = [
        product.get("nombre", ""),
        product.get("sku_nombre", ""),
        product.get("sku", ""),
    ]
    for candidate in candidates:
        normalized_candidate = _normalize_product_key(candidate)
        if not normalized_candidate:
            continue
        if normalized_candidate in normalized_text:
            return True
        if _token_overlap_ratio(text, candidate) >= 0.72:
            return True
    return False


def _build_segment_product_evidence(
    segment: Dict[str, Any],
    productos_maestro: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_map: Dict[str, Dict[str, Any]] = {}
    audio = segment.get("audio") or {}
    audio_text = str(audio.get("text") or "")
    correlation = segment.get("correlacion") or {}
    gemini_parsed = ((segment.get("gemini_context") or {}).get("parsed") or {})
    visual_note = (
        gemini_parsed.get("descripcion_escena")
        or gemini_parsed.get("observaciones")
        or ""
    )

    def ensure_entry(product_name: str, base_product: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        key = _normalize_product_key(product_name)
        if key not in evidence_map:
            reference = base_product or {}
            evidence_map[key] = {
                "product_key": key,
                "nombre": product_name,
                "sku": reference.get("sku", ""),
                "categoria": reference.get("sku_categoria") or reference.get("categoria", ""),
                "marca": reference.get("sku_marca") or reference.get("marca", ""),
                "sources": [],
                "mentioned_audio": False,
                "seen_video": False,
                "matched_correlation": False,
                "phrase_audio": None,
                "visual_evidence": None,
                "source_count": 0,
            }
        entry = evidence_map[key]
        if base_product:
            entry["sku"] = entry.get("sku") or base_product.get("sku", "")
            entry["categoria"] = entry.get("categoria") or base_product.get("sku_categoria") or base_product.get("categoria", "")
            entry["marca"] = entry.get("marca") or base_product.get("sku_marca") or base_product.get("marca", "")
        return entry

    for product in (segment.get("video") or {}).get("productos_vistos", []) or []:
        name = product.get("nombre") or product.get("name") or product.get("sku") or ""
        if not name:
            continue
        master_match = _find_master_product_match(name, productos_maestro)
        reference = {
            **product,
            **(master_match or {}),
        }
        entry = ensure_entry(name, reference)
        entry["seen_video"] = True
        entry["visual_evidence"] = entry.get("visual_evidence") or visual_note or product.get("source")
        sources = ["video"]
        if product.get("match_type") == "gemini_vision" or product.get("source") == "gemini_vision":
            sources.append("gemini_vision")
        entry["sources"] = _dedupe_preserve_order(entry["sources"] + sources)

    for product in productos_maestro or []:
        if not _match_audio_to_product(audio_text, product):
            continue
        name = product.get("nombre") or product.get("sku_nombre") or product.get("sku") or ""
        if not name:
            continue
        entry = ensure_entry(name, product)
        entry["mentioned_audio"] = True
        entry["phrase_audio"] = entry.get("phrase_audio") or audio_text
        entry["sources"] = _dedupe_preserve_order(entry["sources"] + ["audio"])

    if correlation:
        correlated_names = _dedupe_preserve_order([
            correlation.get("producto_video"),
            correlation.get("producto_audio"),
        ])
        for correlated_name in correlated_names:
            if not correlated_name:
                continue
            match = _find_master_product_match(correlated_name, productos_maestro)
            entry = ensure_entry(correlated_name, match)
            entry["matched_correlation"] = True
            entry["mentioned_audio"] = entry["mentioned_audio"] or bool(correlation.get("producto_audio"))
            entry["seen_video"] = entry["seen_video"] or bool(correlation.get("producto_video"))
            entry["phrase_audio"] = entry.get("phrase_audio") or correlation.get("producto_audio")
            entry["visual_evidence"] = entry.get("visual_evidence") or "; ".join(
                [detail for detail in correlation.get("match_details", []) if detail]
            )
            entry["sources"] = _dedupe_preserve_order(entry["sources"] + ["correlation"])

    evidence = []
    for item in evidence_map.values():
        item["source_count"] = len(item.get("sources", []))
        evidence.append(item)

    evidence.sort(
        key=lambda item: (
            -int(item.get("matched_correlation", False)),
            -int(item.get("mentioned_audio", False)),
            -int(item.get("seen_video", False)),
            -item.get("source_count", 0),
            item.get("nombre", ""),
        )
    )
    return evidence


def _build_source_breakdown(product_evidence: List[Dict[str, Any]]) -> Dict[str, int]:
    breakdown = {"audio": 0, "video": 0, "gemini_vision": 0, "correlation": 0}
    for item in product_evidence or []:
        for source in item.get("sources", []):
            if source in breakdown:
                breakdown[source] += 1
    return breakdown


def _summarize_product_sources(
    timeline: List[Dict[str, Any]],
    productos_maestro: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    summary_map: Dict[str, Dict[str, Any]] = {}

    for product in productos_maestro or []:
        key = _normalize_product_key(product.get("nombre") or product.get("sku_nombre") or product.get("sku") or "")
        if not key:
            continue
        summary_map[key] = {
            "product_key": key,
            "nombre": product.get("nombre") or product.get("sku_nombre") or "",
            "sku": product.get("sku", ""),
            "categoria": product.get("sku_categoria") or product.get("categoria", ""),
            "marca": product.get("sku_marca") or product.get("marca", ""),
            "sources": _dedupe_preserve_order(list(product.get("fuentes", []))),
            "mentioned_audio": bool(product.get("mencionado_audio")),
            "seen_video": bool(product.get("visto_video")),
            "matched_correlation": "gemini_correlation" in (product.get("fuentes") or []),
            "segment_indices": [],
        }

    for segment in timeline or []:
        for item in segment.get("product_evidence", []) or []:
            key = item.get("product_key") or _normalize_product_key(item.get("nombre", ""))
            if not key:
                continue
            current = summary_map.setdefault(
                key,
                {
                    "product_key": key,
                    "nombre": item.get("nombre", ""),
                    "sku": item.get("sku", ""),
                    "categoria": item.get("categoria", ""),
                    "marca": item.get("marca", ""),
                    "sources": [],
                    "mentioned_audio": False,
                    "seen_video": False,
                    "matched_correlation": False,
                    "segment_indices": [],
                },
            )
            current["sources"] = _dedupe_preserve_order(current["sources"] + item.get("sources", []))
            current["mentioned_audio"] = current["mentioned_audio"] or item.get("mentioned_audio", False)
            current["seen_video"] = current["seen_video"] or item.get("seen_video", False)
            current["matched_correlation"] = current["matched_correlation"] or item.get("matched_correlation", False)
            current["segment_indices"] = _dedupe_preserve_order(
                current["segment_indices"] + [str(segment.get("segment_idx", 0))]
            )

    summary = []
    for item in summary_map.values():
        item["segment_count"] = len(item.get("segment_indices", []))
        item["source_summary"] = " + ".join(item.get("sources", [])) or "sin_fuente"
        summary.append(item)

    summary.sort(
        key=lambda item: (
            -int(item.get("matched_correlation", False)),
            -int(item.get("mentioned_audio", False)),
            -int(item.get("seen_video", False)),
            -item.get("segment_count", 0),
            item.get("nombre", ""),
        )
    )
    return summary


def _append_business_event(
    events: List[Dict[str, Any]],
    event_id: str,
    confidence: str,
    note: str,
    related_products: List[str],
) -> None:
    catalog = BUSINESS_EVENT_CATALOG.get(event_id)
    if not catalog or any(item.get("id") == event_id for item in events):
        return
    events.append({
        **catalog,
        "confidence": confidence,
        "note": note,
        "related_products": _dedupe_preserve_order(related_products),
    })


def _classify_segment_business_events(segment: Dict[str, Any], audio_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
    text = _normalize_product_key((segment.get("audio") or {}).get("text") or "")
    product_names = [item.get("nombre", "") for item in segment.get("product_evidence", []) or []]
    related_products = [name for name in product_names if name]
    events: List[Dict[str, Any]] = []

    if re.search(r"\b(sin stock|agotad|no tenemos|no hay)\b", text):
        _append_business_event(events, "stock_out", "alta", "Se detecta falta de stock o indisponibilidad.", related_products)
    if re.search(r"\b(recomiend|alternativ|le puedo ofrecer|en lugar|este de aqu[ií])\b", text) or any(
        item.get("id") == "stock_out" for item in events
    ):
        _append_business_event(events, "alternative_offered", "alta", "El asesor propone una alternativa o reemplazo.", related_products)
    if "cross" in str((segment.get("correlacion") or {}).get("tipo", "")).lower() or (
        len(related_products) >= 2 and re.search(r"\b(tambi[eé]n|junto con|complement)\b", text)
    ):
        _append_business_event(events, "cross_sell", "media", "Se detecta recomendación complementaria.", related_products)
    if re.search(r"\b(premium|plus|mejor|m[aá]s completo|superior)\b", text):
        _append_business_event(events, "up_sell", "media", "Se sugiere una opción de mayor valor.", related_products)
    if "promoc" in text:
        _append_business_event(events, "promotion_mentioned", "alta", "La conversación menciona una promoción o campaña.", related_products)
    if re.search(r"\b(me da|me llevo|listo|procedo con el pago|factura|eso ser[ií]a todo)\b", text):
        _append_business_event(events, "effective_sale", "alta", "La interacción muestra cierre comercial efectivo.", related_products)
    if re.search(r"\b(no gracias|ya no|no me llevo|despu[eé]s)\b", text):
        _append_business_event(events, "lost_sale", "media", "La interacción muestra rechazo o cierre incompleto.", related_products)
    if re.search(r"\b(defect|queja|reclamo|malo|ca[ií]d|cay[oó])\b", text):
        _append_business_event(events, "customer_complaint", "media", "Se detecta queja, incidencia o mención de defecto.", related_products)

    return events


def _summarize_business_events(
    timeline: List[Dict[str, Any]],
    audio_analysis: Dict[str, Any],
) -> List[Dict[str, Any]]:
    summary_map: Dict[str, Dict[str, Any]] = {}

    for segment in timeline or []:
        for event in segment.get("business_events", []) or []:
            key = event.get("id")
            if not key:
                continue
            current = summary_map.setdefault(
                key,
                {
                    **BUSINESS_EVENT_CATALOG.get(key, {"id": key, "title": key, "description": ""}),
                    "segments": [],
                    "count_segments": 0,
                    "related_products": [],
                    "confidence": event.get("confidence", "media"),
                    "notes": [],
                },
            )
            current["segments"] = _dedupe_preserve_order(current["segments"] + [str(segment.get("segment_idx", 0))])
            current["count_segments"] = len(current["segments"])
            current["related_products"] = _dedupe_preserve_order(
                current["related_products"] + event.get("related_products", [])
            )
            current["notes"] = _dedupe_preserve_order(current["notes"] + [event.get("note", "")])

    interaction_type = str(
        _get_nested(
            audio_analysis,
            "sale_consultation.tipo_interaccion.valor",
            "sale_consultation.tipo_interaccion",
            "tipo_interaccion",
        )
        or ""
    ).lower()
    if interaction_type == "venta_efectiva" and "effective_sale" not in summary_map:
        summary_map["effective_sale"] = {
            **BUSINESS_EVENT_CATALOG["effective_sale"],
            "segments": [],
            "count_segments": 0,
            "related_products": [],
            "confidence": "alta",
            "notes": ["Inferido desde el análisis de audio."],
        }
    if interaction_type in {"mixta", "venta_perdida"} and "lost_sale" not in summary_map:
        summary_map["lost_sale"] = {
            **BUSINESS_EVENT_CATALOG["lost_sale"],
            "segments": [],
            "count_segments": 0,
            "related_products": [],
            "confidence": "media",
            "notes": ["Inferido desde el análisis de audio."],
        }
    if bool(_get_nested(audio_analysis, "promotions.mencion_promocion.hay_mencion")) and "promotion_mentioned" not in summary_map:
        summary_map["promotion_mentioned"] = {
            **BUSINESS_EVENT_CATALOG["promotion_mentioned"],
            "segments": [],
            "count_segments": 0,
            "related_products": [],
            "confidence": "alta",
            "notes": ["Inferido desde el análisis de audio."],
        }
    if bool(_get_nested(audio_analysis, "cross_selling.cross_selling.ocurrio")) and "cross_sell" not in summary_map:
        summary_map["cross_sell"] = {
            **BUSINESS_EVENT_CATALOG["cross_sell"],
            "segments": [],
            "count_segments": 0,
            "related_products": [],
            "confidence": "media",
            "notes": ["Inferido desde el análisis de audio."],
        }

    summary = list(summary_map.values())
    summary.sort(key=lambda item: (-item.get("count_segments", 0), item.get("title", "")))
    return summary


def _classify_segment_scenarios(segment: Dict[str, Any]) -> Tuple[List[str], str]:
    text = _normalize_product_key((segment.get("audio") or {}).get("text") or "")
    event_ids = {item.get("id") for item in segment.get("business_events", []) if item.get("id")}
    product_evidence = segment.get("product_evidence", []) or []
    categories = {
        _normalize_product_key(item.get("categoria", ""))
        for item in product_evidence
        if item.get("categoria")
    }
    names = " ".join(item.get("nombre", "") for item in product_evidence)

    scenario_ids: List[str] = []
    if {"stock_out", "alternative_offered"} & event_ids:
        scenario_ids.append("disponibilidad-busqueda")
    if product_evidence or text:
        scenario_ids.append("consultas-asesoramiento")
    if {"effective_sale", "lost_sale", "promotion_mentioned"} & event_ids:
        scenario_ids.append("procesamiento-pagos")
    if {"cross_sell", "up_sell"} & event_ids:
        scenario_ids.append("seguimiento-recordatorios")
    if re.search(r"\b(receta|presion|mg|iltux|formula)\b", text):
        scenario_ids.append("validacion-recetas")
    if re.search(r"\b(tambi[eé]n|adem[aá]s|otro|otra)\b", text) and len(product_evidence) >= 2:
        scenario_ids.append("interrupciones")
    if "dermocosmeticos" in categories or re.search(r"roche|anthelios|effaclar|piel|hidratante|bloqueador", names.lower()):
        scenario_ids.append("productos-especiales")

    deduped = _dedupe_preserve_order(scenario_ids)
    if not deduped:
        return [], ""

    notes = []
    if event_ids:
        notes.append(f"Eventos detectados: {', '.join(sorted(event_ids))}.")
    if product_evidence:
        notes.append(f"Productos con evidencia: {', '.join(item.get('nombre', '') for item in product_evidence[:3])}.")
    return deduped[:3], " ".join(notes)


def _summarize_scenarios(
    timeline: List[Dict[str, Any]],
    warnings: List[str],
    errors: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    summary_map: Dict[str, Dict[str, Any]] = {}

    for segment in timeline or []:
        for scenario_id in segment.get("scenario_ids", []) or []:
            catalog = SCENARIO_CATALOG.get(scenario_id)
            if not catalog:
                continue
            current = summary_map.setdefault(
                scenario_id,
                {
                    **catalog,
                    "segments": [],
                    "count_segments": 0,
                    "notes": [],
                },
            )
            current["segments"] = _dedupe_preserve_order(current["segments"] + [str(segment.get("segment_idx", 0))])
            current["count_segments"] = len(current["segments"])
            current["notes"] = _dedupe_preserve_order(current["notes"] + [segment.get("scenario_note", "")])

    if warnings or errors:
        technical = {
            **SCENARIO_CATALOG["problemas-tecnicos"],
            "segments": [],
            "count_segments": 0,
            "notes": _dedupe_preserve_order(list(warnings or []) + [str(item) for item in errors or []]),
        }
        summary_map.setdefault("problemas-tecnicos", technical)

    summary = list(summary_map.values())
    summary.sort(key=lambda item: (-item.get("count_segments", 0), item.get("title", "")))
    return summary


def _enrich_timeline_with_traceability_layers(
    timeline: List[Dict[str, Any]],
    productos_maestro: List[Dict[str, Any]],
    audio_analysis: Dict[str, Any],
    warnings: List[str],
    errors: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    enriched = []
    for segment in timeline or []:
        current = dict(segment or {})
        product_evidence = _build_segment_product_evidence(current, productos_maestro)
        current["product_evidence"] = product_evidence
        current["source_breakdown"] = _build_source_breakdown(product_evidence)
        current["business_events"] = _classify_segment_business_events(current, audio_analysis)
        scenario_ids, scenario_note = _classify_segment_scenarios(current)
        current["scenario_ids"] = scenario_ids
        current["scenario_note"] = scenario_note
        enriched.append(current)

    source_summary = _summarize_product_sources(enriched, productos_maestro)
    business_events = _summarize_business_events(enriched, audio_analysis)
    scenarios = _summarize_scenarios(enriched, warnings, errors)
    return enriched, source_summary, business_events, scenarios


def _tokenize_product_name(value: str) -> List[str]:
    tokens = [token for token in _normalize_product_key(value).split() if len(token) >= 3]
    stopwords = {"para", "con", "sin", "una", "uno", "los", "las", "del", "por", "que", "the"}
    return [token for token in tokens if token not in stopwords]


def _token_overlap_ratio(left: str, right: str) -> float:
    left_tokens = set(_tokenize_product_name(left))
    right_tokens = set(_tokenize_product_name(right))
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / max(len(left_tokens), len(right_tokens))


def _confidence_label_to_score(confidence: str) -> float:
    mapping = {
        "alta": 0.92,
        "media": 0.76,
        "baja": 0.58,
        "muy_baja": 0.4,
    }
    return mapping.get(str(confidence or "").lower(), 0.65)


def _looks_unknown_product(product: Dict[str, Any]) -> bool:
    sku = str(product.get("sku") or "").strip().upper()
    name = str(product.get("nombre") or product.get("name") or "").strip().lower()
    return not name or "desconocido" in name or sku in {"", "UNKNOWN"}


def _find_master_product_match(product_name: str, productos_maestro: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    normalized_target = _normalize_product_key(product_name)
    best_match = None
    best_score = 0.0

    for product in productos_maestro or []:
        candidates = [
            product.get("sku_nombre", ""),
            product.get("nombre", ""),
            product.get("sku", ""),
        ]
        for candidate in candidates:
            normalized_candidate = _normalize_product_key(candidate)
            if not normalized_candidate:
                continue
            if normalized_candidate == normalized_target:
                return product
            score = max(
                _token_overlap_ratio(product_name, candidate),
                SequenceMatcher(None, normalized_target, normalized_candidate).ratio(),
            )
            if score > best_score:
                best_score = score
                best_match = product

    return best_match if best_score >= 0.45 else None


def _build_visual_products_from_gemini_context(
    gemini_context: Optional[Dict[str, Any]],
    productos_maestro: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not isinstance(gemini_context, dict):
        return []

    parsed = gemini_context.get("parsed") or {}
    if not isinstance(parsed, dict):
        return []

    timestamp = gemini_context.get("timestamp", 0)
    visual_products = []
    for product in parsed.get("productos_visibles", []) or []:
        if not isinstance(product, dict):
            continue
        raw_name = str(product.get("nombre") or "").strip()
        if not raw_name:
            continue

        master_match = _find_master_product_match(raw_name, productos_maestro)
        visual_products.append({
            "sku": (master_match or {}).get("sku", ""),
            "nombre": raw_name,
            "name": raw_name,
            "categoria": (master_match or {}).get("sku_categoria")
            or product.get("tipo")
            or "Sin categoría",
            "marca": (master_match or {}).get("sku_marca", ""),
            "confidence": _confidence_label_to_score(product.get("confianza")),
            "timestamp": timestamp,
            "match_type": "gemini_vision",
            "source": "gemini_vision",
        })

    return visual_products


def _merge_segment_video_products(
    segment: Dict[str, Any],
    productos_maestro: List[Dict[str, Any]],
) -> Dict[str, Any]:
    current_video = dict(segment.get("video") or {})
    current_products = list(current_video.get("productos_vistos", []) or [])
    gemini_products = _build_visual_products_from_gemini_context(segment.get("gemini_context"), productos_maestro)

    known_products = [product for product in current_products if not _looks_unknown_product(product)]
    base_products = known_products if known_products else []

    merged = []
    seen_keys = set()

    for product in base_products + gemini_products:
        name = product.get("nombre") or product.get("name") or product.get("sku") or ""
        key = _normalize_product_key(name or product.get("sku", ""))
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        merged.append(product)

    if not merged and current_products:
        merged = current_products

    current_video["productos_vistos"] = merged
    current_video["productos_count"] = len(merged)
    current_video["productos_unicos"] = len(
        {
            _normalize_product_key(product.get("sku") or product.get("nombre") or product.get("name") or "")
            for product in merged
            if product.get("sku") or product.get("nombre") or product.get("name")
        }
    )
    return current_video


def _build_semantic_correlation_candidates(
    gemini_correlation: Dict[str, Any],
    productos_maestro: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    candidates = []
    for item in gemini_correlation.get("productos_correlacionados", []) or []:
        if not isinstance(item, dict):
            continue
        product_name = str(item.get("nombre_producto") or "").strip()
        if not product_name:
            continue
        master_match = _find_master_product_match(product_name, productos_maestro)
        candidates.append({
            "tipo": "gemini_semantica",
            "producto_audio": item.get("frase_audio") or product_name,
            "producto_video": product_name,
            "producto_sku": (master_match or {}).get("sku", ""),
            "score": round(_confidence_label_to_score(item.get("confianza_correlacion")), 3),
            "confianza": item.get("confianza_correlacion", "media"),
            "match_details": [
                "correlación semántica Gemini",
                f"mención {item.get('forma_mencion', 'explícita')}",
                item.get("evidencia_visual") or "",
                item.get("notas") or "",
            ],
        })
    return candidates


def _select_best_segment_for_correlation(segment: Dict[str, Any], candidate: Dict[str, Any]) -> float:
    score = 0.0
    audio_text = str((segment.get("audio") or {}).get("text") or "")
    candidate_video = str(candidate.get("producto_video") or "")
    candidate_audio = str(candidate.get("producto_audio") or "")
    visible_names = [
        product.get("nombre") or product.get("name") or ""
        for product in (segment.get("video") or {}).get("productos_vistos", []) or []
    ]

    for visible_name in visible_names:
        overlap = _token_overlap_ratio(candidate_video, visible_name)
        if overlap > 0:
            score += overlap * 2.5

    if candidate_audio and audio_text:
        score += _token_overlap_ratio(candidate_audio, audio_text) * 1.8
        if candidate_audio.lower() in audio_text.lower():
            score += 1.0

    if candidate_video and audio_text:
        score += _token_overlap_ratio(candidate_video, audio_text) * 1.2

    return score


def _enrich_timeline_with_semantic_context(
    timeline: List[Dict[str, Any]],
    productos_maestro: List[Dict[str, Any]],
    gemini_correlation: Dict[str, Any],
) -> List[Dict[str, Any]]:
    enriched_timeline = []
    for segment in timeline or []:
        current = dict(segment or {})
        current["video"] = _merge_segment_video_products(current, productos_maestro)
        enriched_timeline.append(current)

    candidates = _build_semantic_correlation_candidates(gemini_correlation, productos_maestro)
    if not enriched_timeline or not candidates:
        return enriched_timeline

    for candidate in candidates:
        best_index = 0
        best_score = -1.0
        for index, segment in enumerate(enriched_timeline):
            current_score = _select_best_segment_for_correlation(segment, candidate)
            if current_score > best_score:
                best_score = current_score
                best_index = index

        existing = enriched_timeline[best_index].get("correlacion")
        if existing:
            existing_score = float(existing.get("score", 0) or 0)
            candidate_score = float(candidate.get("score", 0) or 0)
            if existing_score > candidate_score:
                continue

        enriched_timeline[best_index]["correlacion"] = candidate

    for segment in enriched_timeline:
        video = segment.get("video") or {}
        products = video.get("productos_vistos", []) or []
        video["productos_count"] = len(products)
        video["productos_unicos"] = len(
            {
                _normalize_product_key(product.get("sku") or product.get("nombre") or product.get("name") or "")
                for product in products
                if product.get("sku") or product.get("nombre") or product.get("name")
            }
        )
        segment["video"] = video

    return enriched_timeline


def _build_correlation_details_from_timeline(timeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    details = []
    for segment in timeline or []:
        correlation = segment.get("correlacion")
        if not correlation:
            continue
        details.append({
            "segment_idx": segment.get("segment_idx", 0),
            "timestamp_ms": segment.get("timestamp_start_ms", 0),
            "score": correlation.get("score", 0.0),
            "match_type": correlation.get("tipo", correlation.get("match_type", "unknown")),
            "confidence": correlation.get("confianza", correlation.get("confidence", "media")),
        })
    return details


def _recalculate_metrics_from_enriched_timeline(
    timeline: List[Dict[str, Any]],
    fallback_metrics: Dict[str, Any],
    gemini_analysis: List[Dict[str, Any]],
) -> Dict[str, Any]:
    all_products = []
    for segment in timeline or []:
        all_products.extend((segment.get("video") or {}).get("productos_vistos", []) or [])

    metrics = _calculate_detailed_metrics(
        timeline=timeline,
        all_products=all_products,
        correlation_details=_build_correlation_details_from_timeline(timeline),
        gemini_analysis=gemini_analysis,
    )

    processing_time_ms = fallback_metrics.get("processing_time_ms")
    if processing_time_ms is not None:
        metrics["processing_time_ms"] = processing_time_ms
    return metrics


def _enrich_products_with_sku(productos: List[Dict]) -> List[Dict]:
    """
    Takes product names identified by Gemini/audio and matches them against
    the product catalog (InMemoryProductMatcher) using CLIP text embeddings.
    This resolves generic names like "Mela B3 Serum" to actual SKUs.
    """
    if not productos:
        return productos

    try:
        from app.services.milvus_client import get_milvus_client
        from app.services.clip_service import get_clip_service

        matcher = get_milvus_client()
        if matcher is None or not matcher.is_connected():
            logger.warning("SKU enrichment skipped: no product matcher available")
            return productos

        clip = get_clip_service()
        if clip is None:
            logger.warning("SKU enrichment skipped: CLIP service unavailable")
            return productos

        matched = 0
        for prod in productos:
            nombre = prod.get("nombre", "")
            if not nombre or nombre.lower() in ("desconocido", "unknown"):
                continue

            query_text = f"a pharmacy product: {nombre}"
            embedding = clip.get_text_embedding(query_text)
            if embedding is None:
                continue

            results = matcher.search_products(
                embedding=embedding, top_k=1, threshold=0.65,
            )
            if results:
                best = results[0]
                prod["sku"] = best.get("sku", "")
                prod["sku_nombre"] = best.get("nombre", "")
                prod["sku_categoria"] = best.get("categoria", "")
                prod["sku_marca"] = best.get("marca", "")
                prod["sku_score"] = round(best.get("similarity_score", 0), 4)
                prod["match_type"] = "text_embedding_match"
                matched += 1
            else:
                prod["sku"] = ""
                prod["match_type"] = "no_catalog_match"

        logger.info(
            f"SKU enrichment: {matched}/{len(productos)} products matched to catalog"
        )

    except Exception as e:
        logger.error(f"SKU enrichment error: {e}")

    return productos


def _persist_matched_products_neo4j(
    session_id: str, productos: List[Dict]
):
    """
    After SKU enrichment, persist matched products to Neo4j so the graph
    contains real SKUs linked to the session, not just YOLO UNKNOWN nodes.
    """
    matched = [p for p in productos if p.get("sku")]
    if not matched or not session_id:
        return

    try:
        neo4j = _get_neo4j_service()
        if neo4j is None:
            return

        query = """
        MERGE (s:Session {session_id: $session_id})

        MERGE (p:Product {sku: $sku})
        ON CREATE SET
            p.nombre   = $nombre,
            p.categoria = $categoria,
            p.marca     = $marca,
            p.created_at = datetime()
        ON MATCH SET
            p.nombre   = $nombre,
            p.categoria = CASE WHEN $categoria <> '' THEN $categoria ELSE p.categoria END,
            p.marca     = CASE WHEN $marca <> '' THEN $marca ELSE p.marca END

        MERGE (c:Category {name: $categoria})
        MERGE (p)-[:BELONGS_TO]->(c)
        MERGE (s)-[:IDENTIFIED_PRODUCT {
            match_type: $match_type,
            score: $score,
            mencionado_audio: $mencionado_audio,
            visto_video: $visto_video,
            confianza: $confianza
        }]->(p)

        RETURN elementId(p) as pid
        """

        created = 0
        for p in matched:
            params = {
                "session_id": session_id,
                "sku": p.get("sku", ""),
                "nombre": p.get("sku_nombre", p.get("nombre", "")),
                "categoria": p.get("sku_categoria", p.get("categoria", "")),
                "marca": p.get("sku_marca", p.get("marca", "")),
                "match_type": p.get("match_type", "text_embedding_match"),
                "score": p.get("sku_score", 0.0),
                "mencionado_audio": p.get("mencionado_audio", False),
                "visto_video": p.get("visto_video", False),
                "confianza": p.get("confianza", ""),
            }
            result = neo4j.run_query(query, params)
            if result:
                created += 1

        logger.info(
            f"Neo4j enrichment: {created} matched products persisted "
            f"for session {session_id}"
        )
    except Exception as e:
        logger.error(f"Neo4j enrichment error: {e}")


def _build_master_product_list(
    audio_analysis: Dict,
    detected_products: List[Dict],
    gemini_analysis: List[Dict],
    gemini_correlation: Dict,
) -> List[Dict]:
    """
    Construye lista maestra de productos fusionando todas las fuentes.
    
    Prioridad:
    1. Gemini correlation (más precisa - correlación semántica)
    2. Audio analysis (productos mencionados - Harmony v2)
    3. Video detections (productos vistos - YOLO+CLIP)
    4. Gemini frame analysis (descripciones visuales)
    """
    productos = {}  # key: nombre normalizado
    
    # Fuente 1: Correlación Gemini (máxima prioridad)
    corr_prods = gemini_correlation.get("productos_correlacionados", [])
    for p in corr_prods:
        nombre = p.get("nombre_producto", "").strip()
        if nombre:
            key = nombre.lower()
            productos[key] = {
                "nombre": nombre,
                "fuentes": ["gemini_correlation"],
                "mencionado_audio": p.get("mencionado_audio", False),
                "visto_video": p.get("visto_video", False),
                "forma_mencion": p.get("forma_mencion", ""),
                "frase_audio": p.get("frase_audio"),
                "evidencia_visual": p.get("evidencia_visual"),
                "confianza": p.get("confianza_correlacion", "media"),
                "notas": p.get("notas", ""),
            }
    
    # Fuente 2: Audio analysis (Harmony Prompt 02)
    if isinstance(audio_analysis, dict):
        prods_audio = audio_analysis.get("productos", {})
        if isinstance(prods_audio, dict):
            for p in prods_audio.get("productos_solicitados", []):
                nombre = p.get("nombre_detectado", "").strip()
                if nombre:
                    key = nombre.lower()
                    if key not in productos:
                        productos[key] = {
                            "nombre": nombre,
                            "fuentes": ["audio_harmony"],
                            "mencionado_audio": True,
                            "visto_video": False,
                            "forma_mencion": "explícita",
                            "confianza": "alta",
                        }
                    else:
                        productos[key]["fuentes"].append("audio_harmony")
                        productos[key]["mencionado_audio"] = True
    
    # Fuente 3: Video detections (YOLO+CLIP)
    for p in detected_products:
        nombre = p.get("nombre", "").strip()
        if nombre and "desconocido" not in nombre.lower():
            key = nombre.lower()
            if key not in productos:
                productos[key] = {
                    "nombre": nombre,
                    "fuentes": ["video_yolo_clip"],
                    "mencionado_audio": False,
                    "visto_video": True,
                    "yolo_class": p.get("yolo_class", ""),
                    "confianza": "media" if p.get("match_type") == "milvus_vector_search" else "baja",
                }
            else:
                productos[key]["fuentes"].append("video_yolo_clip")
                productos[key]["visto_video"] = True
    
    # Fuente 4: Gemini frame descriptions
    for ga in gemini_analysis:
        parsed = ga.get("parsed", {})
        if isinstance(parsed, dict):
            for pv in parsed.get("productos_visibles", []):
                nombre = pv.get("nombre", "").strip()
                if nombre:
                    key = nombre.lower()
                    if key not in productos:
                        productos[key] = {
                            "nombre": nombre,
                            "fuentes": ["gemini_vision"],
                            "mencionado_audio": False,
                            "visto_video": True,
                            "confianza": pv.get("confianza", "media"),
                        }
                    else:
                        if "gemini_vision" not in productos[key]["fuentes"]:
                            productos[key]["fuentes"].append("gemini_vision")
    
    return list(productos.values())


# ============================================================================
# NODO: NEO4J PERSIST - PERSISTENCIA EN GRAFO (FASE 4)
# ============================================================================

# Lazy loading del servicio Neo4j
_neo4j_service = None


def _get_neo4j_service():
    """Obtiene el servicio Neo4j de forma lazy"""
    global _neo4j_service
    if _neo4j_service is None:
        try:
            from app.services.neo4j_service import get_neo4j_service
            _neo4j_service = get_neo4j_service()
        except ImportError as e:
            logger.warning(f"Neo4j service not available: {e}")
            _neo4j_service = None
    return _neo4j_service


def neo4j_persist_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Persiste el timeline unificado en Neo4j para consultas temporales.
    
    FASE 4: Permite consultas como:
    - "¿Qué productos se mencionaron/vieron en el minuto 2?"
    - "¿Cuándo se habló del paracetamol?"
    - "¿Qué correlaciones hubo en esta sesión?"
    
    Input (state):
        - session_id: ID de la sesión
        - unified_timeline: Timeline unificado
        - correlation_metrics: Métricas de correlación
        - location_id: ID de ubicación
        - session_type: Tipo de sesión
        
    Output (state actualizado):
        - neo4j_node_id: ID del nodo creado en Neo4j
        - neo4j_persist_stats: Estadísticas de persistencia
    """
    logger.info("🔷 NEO4J PERSIST: Guardando timeline en base de datos de grafos...")
    start_time = datetime.now()
    
    session_id = state.get("session_id", "unknown")
    unified_timeline = state.get("unified_timeline", [])
    correlation_metrics = state.get("correlation_metrics", {})
    
    # Obtener servicio Neo4j
    neo4j = _get_neo4j_service()
    
    if neo4j is None:
        logger.warning("Neo4j service not available, skipping persistence")
        return {
            **state,
            "neo4j_node_id": None,
            "neo4j_persist_stats": {
                "status": "skipped",
                "reason": "service_unavailable",
            },
        }
    
    # Intentar conectar
    if not neo4j.is_connected():
        if not neo4j.connect():
            logger.warning("Could not connect to Neo4j, skipping persistence")
            return {
                **state,
                "neo4j_node_id": None,
                "neo4j_persist_stats": {
                    "status": "skipped",
                    "reason": "connection_failed",
                },
            }
    
    try:
        # Crear nodo de sesión
        session_node_id = neo4j.create_session_node(
            session_id=session_id,
            location_id=state.get("location_id"),
            session_type=state.get("session_type", "counter_station"),
            started_at=state.get("started_at"),
            metadata={
                "frames_count": state.get("frames_count", 0),
                "products_detected": len(state.get("detected_products", [])),
                "audio_available": bool(state.get("transcription_segments")),
            },
        )
        
        # Persistir timeline completo
        persist_stats = neo4j.persist_unified_timeline(
            session_id=session_id,
            unified_timeline=unified_timeline,
            correlation_metrics=correlation_metrics,
        )
        
        processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
        
        logger.info(
            f"🔷 NEO4J PERSIST completado: "
            f"{persist_stats.get('segments_created', 0)} segmentos, "
            f"{persist_stats.get('seen_relations', 0)} seen, "
            f"{persist_stats.get('heard_relations', 0)} heard, "
            f"{persist_stats.get('match_confirmed_relations', 0)} matches "
            f"({processing_time_ms:.0f}ms)"
        )
        
        return {
            **state,
            "neo4j_node_id": session_node_id,
            "neo4j_persist_stats": {
                "status": "success",
                "session_node_id": session_node_id,
                "segments_created": persist_stats.get("segments_created", 0),
                "seen_relations": persist_stats.get("seen_relations", 0),
                "heard_relations": persist_stats.get("heard_relations", 0),
                "audio_segments_linked": persist_stats.get("audio_segments_linked", 0),
                "match_confirmed_relations": persist_stats.get("match_confirmed_relations", 0),
                "product_evidence_relations": persist_stats.get("product_evidence_relations", 0),
                "business_events_linked": persist_stats.get("business_events_linked", 0),
                "scenario_relations": persist_stats.get("scenario_relations", 0),
                "session_scenarios": persist_stats.get("session_scenarios", 0),
                "processing_time_ms": processing_time_ms,
            },
        }
        
    except Exception as e:
        logger.error(f"Error persisting to Neo4j: {e}")
        return {
            **state,
            "neo4j_node_id": None,
            "neo4j_persist_stats": {
                "status": "error",
                "error": str(e),
            },
        }


def should_persist_neo4j(state: Dict[str, Any]) -> bool:
    """
    Determina si debe persistirse en Neo4j.
    Solo persiste si hay timeline unificado.
    """
    neo4j_enabled = os.getenv("NEO4J_ENABLED", "true").lower() == "true"
    has_timeline = len(state.get("unified_timeline", [])) > 0
    return neo4j_enabled and has_timeline


# ============================================================================
# FUNCIONES CONDICIONALES PARA EL GRAFO
# ============================================================================

def should_run_timestamping(state: Dict[str, Any]) -> bool:
    """Determina si debe ejecutarse el timestamping"""
    has_audio = bool(state.get("transcription_segments")) or bool(state.get("audio_analysis"))
    has_video = bool(state.get("detected_products"))
    return has_audio or has_video


def has_unified_timeline(state: Dict[str, Any]) -> bool:
    """Verifica si hay timeline unificado"""
    return len(state.get("unified_timeline", [])) > 0


# ============================================================================
# DEPRECATED - Mantener por compatibilidad pero NO USAR
# ============================================================================

def product_fusion_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: Este nodo fue eliminado según decisión de reunión.
    Redirige a timestamping_node.
    """
    logger.warning("⚠️ product_fusion_node está DEPRECATED. Usando timestamping_node.")
    return timestamping_node(state)


def purchase_classifier_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: Este nodo fue eliminado según decisión de reunión.
    Retorna estado sin cambios.
    """
    logger.warning("⚠️ purchase_classifier_node está DEPRECATED y fue eliminado.")
    return state


def opportunity_detector_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: Este nodo fue eliminado según decisión de reunión.
    Retorna estado sin cambios.
    """
    logger.warning("⚠️ opportunity_detector_node está DEPRECATED y fue eliminado.")
    return state


def should_run_fusion(state: Dict[str, Any]) -> bool:
    """DEPRECATED: Usar should_run_timestamping"""
    return should_run_timestamping(state)


def has_fused_products(state: Dict[str, Any]) -> bool:
    """DEPRECATED: Usar has_unified_timeline"""
    return has_unified_timeline(state)
