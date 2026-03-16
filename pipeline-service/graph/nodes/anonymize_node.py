"""
Anonymization Node

Nodo de LangGraph para anonimizar transcripciones.
Se ejecuta DESPUÉS de la transcripción y ANTES del análisis.
"""

import asyncio
import logging
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


def anonymize_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Nodo de LangGraph para anonimizar transcripciones.
    
    Flujo en el grafo:
        transcription_node -> anonymize_node -> analysis_node
    
    Input (state):
        - conversations: Lista de conversaciones con campo 'conversation' (texto)
        - transcription: Transcripción completa (opcional)
        
    Output (state actualizado):
        - conversations: Con 'conversation' anonimizado y 'original_conversation' preservado
        - anonymization_stats: Estadísticas de anonimización
    """
    from app.services.anon_client import get_anon_client
    
    logger.info("🔒 Iniciando nodo de anonimización...")
    start_time = datetime.now()
    
    # Obtener cliente de anonimización
    anon_client = get_anon_client()
    
    # Procesar conversaciones
    conversations = state.get("conversations", [])
    anonymized_conversations = []
    
    total_pii_detected = 0
    total_processed = 0
    errors = []
    
    for i, conv in enumerate(conversations):
        original_text = conv.get("conversation", "")
        conv_id = conv.get("conversation_id", f"conv_{i}")
        
        # Si no hay texto o es muy corto, mantener como está
        if not original_text or len(original_text.strip()) < 10:
            anonymized_conversations.append(conv)
            logger.debug(f"Conversación {conv_id} omitida (texto muy corto)")
            continue
        
        try:
            # Ejecutar anonimización asíncrona
            result = asyncio.get_event_loop().run_until_complete(
                anon_client.anonymize(original_text, language="es")
            )
            
            if result.success:
                # Crear conversación actualizada
                conv_updated = conv.copy()
                conv_updated["conversation"] = result.redacted_text
                conv_updated["original_conversation"] = original_text  # Para encriptar después
                conv_updated["anonymization"] = {
                    "processed": True,
                    "pii_count": result.stats.get("num_spans", 0),
                    "spans": result.spans[:10] if result.spans else [],  # Limitar para no sobrecargar
                    "timestamp": datetime.utcnow().isoformat(),
                }
                
                anonymized_conversations.append(conv_updated)
                total_pii_detected += result.stats.get("num_spans", 0)
                total_processed += 1
                
                logger.info(
                    f"✅ Conversación {conv_id} anonimizada: "
                    f"{result.stats.get('num_spans', 0)} PII detectados"
                )
            else:
                # Error en anonimización, mantener texto original con flag
                conv_updated = conv.copy()
                conv_updated["anonymization"] = {
                    "processed": False,
                    "error": result.error,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                anonymized_conversations.append(conv_updated)
                errors.append({"conv_id": conv_id, "error": result.error})
                
                logger.warning(f"⚠️ Conversación {conv_id} no anonimizada: {result.error}")
                
        except Exception as e:
            logger.error(f"❌ Error procesando conversación {conv_id}: {str(e)}")
            # En caso de error crítico, mantener original
            conv_updated = conv.copy()
            conv_updated["anonymization"] = {
                "processed": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }
            anonymized_conversations.append(conv_updated)
            errors.append({"conv_id": conv_id, "error": str(e)})
    
    # También anonimizar la transcripción completa si existe
    full_transcription = state.get("transcription", {})
    if full_transcription and full_transcription.get("text"):
        try:
            result = asyncio.get_event_loop().run_until_complete(
                anon_client.anonymize(full_transcription["text"], language="es")
            )
            if result.success:
                full_transcription["original_text"] = full_transcription["text"]
                full_transcription["text"] = result.redacted_text
                logger.info(f"✅ Transcripción completa anonimizada")
        except Exception as e:
            logger.error(f"❌ Error anonimizando transcripción completa: {e}")
    
    # Calcular tiempo de procesamiento
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    
    # Preparar estadísticas
    anonymization_stats = {
        "total_conversations": len(conversations),
        "processed": total_processed,
        "pii_detected": total_pii_detected,
        "errors": len(errors),
        "error_details": errors[:5] if errors else [],  # Limitar errores reportados
        "processing_time_ms": round(processing_time_ms, 2),
        "timestamp": datetime.utcnow().isoformat(),
    }
    
    logger.info(
        f"🔒 Anonimización completada: "
        f"{total_processed}/{len(conversations)} conversaciones, "
        f"{total_pii_detected} PII detectados, "
        f"{len(errors)} errores, "
        f"{processing_time_ms:.0f}ms"
    )
    
    # Retornar estado actualizado
    return {
        **state,
        "conversations": anonymized_conversations,
        "transcription": full_transcription,
        "anonymization_stats": anonymization_stats,
    }


def should_anonymize(state: Dict[str, Any]) -> bool:
    """
    Condición para el grafo: determina si se debe ejecutar anonimización.
    
    Returns:
        True si hay conversaciones para anonimizar
    """
    conversations = state.get("conversations", [])
    return len(conversations) > 0


# Función auxiliar para uso directo
async def anonymize_text_direct(text: str) -> str:
    """
    Función auxiliar para anonimizar un texto directamente.
    Útil para pruebas o uso fuera del grafo.
    """
    from app.services.anon_client import get_anon_client
    
    client = get_anon_client()
    result = await client.anonymize(text)
    return result.redacted_text if result.success else text

