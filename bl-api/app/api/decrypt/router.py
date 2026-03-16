"""
Decrypt Router

Endpoints para desencriptar conversaciones almacenadas.
Usado por el Dashboard para mostrar transcripciones.
"""

import os
import base64
import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
import httpx

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/decrypt", tags=["decrypt"])


# ============================================================================
# CONFIGURATION
# ============================================================================

EAAS_URL = os.getenv("EAAS_URL", "http://eaas-api-service.workspace-core")
EAAS_USERNAME = os.getenv("EAAS_USERNAME", "farmamia")
EAAS_PASSWORD = os.getenv("EAAS_PASSWORD", "farmamia*2025")
EAAS_CLIENT_UUID = os.getenv("EAAS_CLIENT_UUID", "dbad817e-3761-40b9-99e4-27fca4224076")


# ============================================================================
# MODELS
# ============================================================================

class DecryptRequest(BaseModel):
    encrypted_data: str
    client_uuid: Optional[str] = None


class DecryptResponse(BaseModel):
    success: bool
    decrypted_text: Optional[str] = None
    error: Optional[str] = None


class DecryptConversationRequest(BaseModel):
    session_id: str
    conversation_id: Optional[str] = None


class DecryptConversationResponse(BaseModel):
    session_id: str
    conversation_id: Optional[str] = None
    conversation_text: str
    original_text: Optional[str] = None
    success: bool


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

async def decrypt_with_eaas(encrypted_data: str, client_uuid: Optional[str] = None) -> str:
    """
    Desencripta datos usando el servicio EAAS.
    
    Args:
        encrypted_data: Datos encriptados
        client_uuid: UUID del cliente (opcional, usa default)
        
    Returns:
        Texto desencriptado
        
    Raises:
        HTTPException si falla
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{EAAS_URL}/eaas/decrypt",
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                json={
                    "encrypted_data": encrypted_data,
                    "clientUUID": client_uuid or EAAS_CLIENT_UUID,
                },
                auth=(EAAS_USERNAME, EAAS_PASSWORD),
            )
            
            response.raise_for_status()
            data = response.json()
            
            # El resultado viene en base64
            decrypted_b64 = data.get("decrypted_data", "")
            
            if not decrypted_b64:
                raise ValueError("No decrypted_data in response")
            
            # Decodificar base64
            decrypted_text = base64.b64decode(decrypted_b64.encode("utf-8")).decode("utf-8")
            
            return decrypted_text
            
    except httpx.TimeoutException:
        logger.error("EAAS decrypt timeout")
        raise HTTPException(status_code=504, detail="Decryption service timeout")
        
    except httpx.HTTPStatusError as e:
        logger.error(f"EAAS decrypt HTTP error: {e.response.status_code}")
        raise HTTPException(
            status_code=502, 
            detail=f"Decryption service error: {e.response.status_code}"
        )
        
    except Exception as e:
        logger.error(f"EAAS decrypt error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Decryption failed: {str(e)}")


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.post("/", response_model=DecryptResponse)
async def decrypt_data(request: DecryptRequest):
    """
    Desencripta datos encriptados.
    
    Usado para desencriptar cualquier dato que haya sido
    encriptado con el servicio EAAS.
    """
    try:
        decrypted = await decrypt_with_eaas(
            request.encrypted_data,
            request.client_uuid
        )
        
        return DecryptResponse(
            success=True,
            decrypted_text=decrypted,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Decryption error: {str(e)}")
        return DecryptResponse(
            success=False,
            error=str(e),
        )


@router.post("/conversation", response_model=DecryptConversationResponse)
async def decrypt_conversation(request: DecryptConversationRequest):
    """
    Desencripta una conversación específica de una sesión.
    
    Busca la sesión en MongoDB, obtiene los datos encriptados,
    y los desencripta usando EAAS.
    """
    from app.shared.db.nosql.mongo.connection import get_database
    
    try:
        db = await get_database()
        
        # Buscar en colección de análisis
        analyses = db["analyses"]
        analysis = await analyses.find_one({"session_id": request.session_id})
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Buscar la conversación
        conversations = analysis.get("conversations", [])
        
        if not conversations:
            raise HTTPException(status_code=404, detail="No conversations in session")
        
        # Si se especificó conversation_id, buscar esa específica
        conv = None
        if request.conversation_id:
            for c in conversations:
                if c.get("conversation_id") == request.conversation_id:
                    conv = c
                    break
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found")
        else:
            # Tomar la primera
            conv = conversations[0]
        
        # Obtener datos encriptados
        encrypted_conv = conv.get("encrypted_conversation", {})
        encrypted_data = encrypted_conv.get("data", "")
        
        if not encrypted_data:
            # Puede que no esté encriptado, retornar el texto plano si existe
            plain_text = conv.get("conversation", "")
            if plain_text:
                return DecryptConversationResponse(
                    session_id=request.session_id,
                    conversation_id=request.conversation_id,
                    conversation_text=plain_text,
                    success=True,
                )
            raise HTTPException(status_code=404, detail="No encrypted data found")
        
        # Desencriptar
        decrypted_text = await decrypt_with_eaas(encrypted_data)
        
        # También desencriptar original si existe
        original_text = None
        encrypted_original = conv.get("encrypted_original", {})
        if encrypted_original.get("data"):
            try:
                original_text = await decrypt_with_eaas(encrypted_original["data"])
            except Exception:
                pass  # Original es opcional
        
        return DecryptConversationResponse(
            session_id=request.session_id,
            conversation_id=conv.get("conversation_id"),
            conversation_text=decrypted_text,
            original_text=original_text,
            success=True,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error decrypting conversation: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/session/{session_id}/transcription")
async def get_decrypted_transcription(session_id: str):
    """
    Obtiene la transcripción completa desencriptada de una sesión.
    
    Usado por el dashboard para mostrar la transcripción
    en la vista de detalle de una sesión.
    """
    from app.shared.db.nosql.mongo.connection import get_database
    
    try:
        db = await get_database()
        
        # Buscar sesión
        sessions = db["sessions"]
        session = await sessions.find_one({"_id": session_id})
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Buscar análisis
        analyses = db["analyses"]
        analysis = await analyses.find_one({"session_id": session_id})
        
        transcription = analysis.get("transcription", {}) if analysis else {}
        
        # Verificar si está encriptada
        encrypted_text = transcription.get("encrypted_text", {})
        
        if encrypted_text and encrypted_text.get("data"):
            # Desencriptar
            decrypted = await decrypt_with_eaas(encrypted_text["data"])
            
            return {
                "session_id": session_id,
                "transcription": decrypted,
                "language": transcription.get("language", "es"),
                "encrypted": True,
                "success": True,
            }
        
        # No encriptada, retornar texto plano
        plain_text = transcription.get("text", "")
        
        return {
            "session_id": session_id,
            "transcription": plain_text,
            "language": transcription.get("language", "es"),
            "encrypted": False,
            "success": True,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting transcription: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def decrypt_health():
    """Verifica conectividad con servicio EAAS"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{EAAS_URL}/health",
                auth=(EAAS_USERNAME, EAAS_PASSWORD),
            )
            
            return {
                "eaas_status": "healthy" if response.status_code == 200 else "unhealthy",
                "eaas_url": EAAS_URL,
            }
    except Exception as e:
        return {
            "eaas_status": "unreachable",
            "eaas_url": EAAS_URL,
            "error": str(e),
        }

