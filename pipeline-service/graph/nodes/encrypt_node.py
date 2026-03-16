"""
Encryption Node

Nodo de LangGraph para encriptar conversaciones antes de MongoDB.
Se ejecuta DESPUÉS de la fusión y ANTES de mongo_persist.
"""

import asyncio
import logging
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


def encrypt_conversations_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Nodo de LangGraph para encriptar conversaciones antes de guardar en MongoDB.
    
    Flujo en el grafo:
        fusion_node -> encrypt_conversations_node -> mongo_persist_node
    
    Input (state):
        - conversations: Lista de conversaciones con texto (anonimizado)
        - analysis_results: Resultados del análisis (no se encriptan)
        
    Output (state actualizado):
        - conversations: Con campo 'encrypted_conversation' y 'conversation' vacío
        - encryption_stats: Estadísticas de encriptación
        
    IMPORTANTE: Solo se encripta el texto de la conversación, no los resultados
    del análisis (que ya están basados en texto anonimizado).
    """
    from app.services.eaas_client import get_eaas_client
    
    logger.info("🔐 Iniciando nodo de encriptación...")
    start_time = datetime.now()
    
    # Obtener cliente EAAS
    eaas_client = get_eaas_client()
    
    # Procesar conversaciones
    conversations = state.get("conversations", [])
    encrypted_conversations = []
    
    total_encrypted = 0
    total_skipped = 0
    errors = []
    
    for i, conv in enumerate(conversations):
        conv_id = conv.get("conversation_id", f"conv_{i}")
        
        # Obtener texto a encriptar (preferir el anonimizado si existe)
        text_to_encrypt = conv.get("conversation", "")
        
        # Si no hay texto, mantener como está
        if not text_to_encrypt:
            encrypted_conversations.append(conv)
            total_skipped += 1
            continue
        
        try:
            # Ejecutar encriptación
            result = asyncio.get_event_loop().run_until_complete(
                eaas_client.encrypt(text_to_encrypt)
            )
            
            if result.success and result.encrypted_data:
                # Crear conversación con datos encriptados
                conv_updated = conv.copy()
                conv_updated["encrypted_conversation"] = {
                    "data": result.encrypted_data,
                    "encrypted_at": datetime.utcnow().isoformat(),
                    "version": "v1",  # Versión del esquema de encriptación
                }
                
                # IMPORTANTE: Limpiar texto plano para no guardarlo
                conv_updated["conversation"] = ""
                
                # Mantener el texto original encriptado por separado si existe
                if conv.get("original_conversation"):
                    original_result = asyncio.get_event_loop().run_until_complete(
                        eaas_client.encrypt(conv["original_conversation"])
                    )
                    if original_result.success:
                        conv_updated["encrypted_original"] = {
                            "data": original_result.encrypted_data,
                            "encrypted_at": datetime.utcnow().isoformat(),
                        }
                    # Limpiar original también
                    conv_updated["original_conversation"] = ""
                
                encrypted_conversations.append(conv_updated)
                total_encrypted += 1
                
                logger.info(f"✅ Conversación {conv_id} encriptada")
                
            else:
                # Error en encriptación
                conv_updated = conv.copy()
                conv_updated["encryption"] = {
                    "success": False,
                    "error": result.error,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                # DECISIÓN DE SEGURIDAD: NO guardar texto plano si falla encriptación
                # Mejor perder datos que exponerlos
                conv_updated["conversation"] = "[ENCRYPTION_FAILED]"
                
                encrypted_conversations.append(conv_updated)
                errors.append({"conv_id": conv_id, "error": result.error})
                
                logger.warning(f"⚠️ Conversación {conv_id} no encriptada: {result.error}")
                
        except Exception as e:
            logger.error(f"❌ Error encriptando conversación {conv_id}: {str(e)}")
            
            conv_updated = conv.copy()
            conv_updated["encryption"] = {
                "success": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }
            # Seguridad: no guardar texto plano
            conv_updated["conversation"] = "[ENCRYPTION_ERROR]"
            
            encrypted_conversations.append(conv_updated)
            errors.append({"conv_id": conv_id, "error": str(e)})
    
    # También encriptar la transcripción completa si existe
    full_transcription = state.get("transcription", {})
    if full_transcription and full_transcription.get("text"):
        try:
            result = asyncio.get_event_loop().run_until_complete(
                eaas_client.encrypt(full_transcription["text"])
            )
            if result.success:
                full_transcription["encrypted_text"] = {
                    "data": result.encrypted_data,
                    "encrypted_at": datetime.utcnow().isoformat(),
                }
                # Limpiar texto plano
                full_transcription["text"] = ""
                if full_transcription.get("original_text"):
                    original_result = asyncio.get_event_loop().run_until_complete(
                        eaas_client.encrypt(full_transcription["original_text"])
                    )
                    if original_result.success:
                        full_transcription["encrypted_original_text"] = {
                            "data": original_result.encrypted_data,
                            "encrypted_at": datetime.utcnow().isoformat(),
                        }
                    full_transcription["original_text"] = ""
                logger.info("✅ Transcripción completa encriptada")
        except Exception as e:
            logger.error(f"❌ Error encriptando transcripción completa: {e}")
    
    # Calcular tiempo de procesamiento
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    
    # Preparar estadísticas
    encryption_stats = {
        "total_conversations": len(conversations),
        "encrypted": total_encrypted,
        "skipped": total_skipped,
        "errors": len(errors),
        "error_details": errors[:5] if errors else [],
        "processing_time_ms": round(processing_time_ms, 2),
        "timestamp": datetime.utcnow().isoformat(),
    }
    
    logger.info(
        f"🔐 Encriptación completada: "
        f"{total_encrypted}/{len(conversations)} conversaciones, "
        f"{len(errors)} errores, "
        f"{processing_time_ms:.0f}ms"
    )
    
    # Retornar estado actualizado
    return {
        **state,
        "conversations": encrypted_conversations,
        "transcription": full_transcription,
        "encryption_stats": encryption_stats,
    }


def should_encrypt(state: Dict[str, Any]) -> bool:
    """
    Condición para el grafo: determina si se debe ejecutar encriptación.
    
    Returns:
        True si hay conversaciones para encriptar
    """
    conversations = state.get("conversations", [])
    # Verificar que hay al menos una conversación con texto
    return any(conv.get("conversation") for conv in conversations)


# Función auxiliar para desencriptar (usada por BL-API)
async def decrypt_conversation(encrypted_data: str) -> str:
    """
    Función auxiliar para desencriptar una conversación.
    Usada por el endpoint /decrypt de BL-API.
    """
    from app.services.eaas_client import get_eaas_client
    
    client = get_eaas_client()
    result = await client.decrypt(encrypted_data)
    
    if result.success:
        return result.decrypted_text
    else:
        raise ValueError(f"Decryption failed: {result.error}")

