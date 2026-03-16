"""
EAAS (Encryption as a Service) Client

Cliente HTTP para el servicio de encriptación/desencriptación.
Utilizado para proteger las transcripciones antes de almacenar en MongoDB.
"""

import os
import base64
import logging
from typing import Optional
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)


@dataclass
class EncryptionResult:
    """Resultado de encriptación"""
    encrypted_data: str
    success: bool
    error: Optional[str] = None


@dataclass
class DecryptionResult:
    """Resultado de desencriptación"""
    decrypted_text: str
    success: bool
    error: Optional[str] = None


class EAASClient:
    """
    Cliente para el servicio EAAS (Encryption as a Service).
    
    Endpoints:
    - POST /eaas/encrypt - Encriptar datos
    - POST /eaas/decrypt - Desencriptar datos
    """
    
    def __init__(self):
        self.base_url = os.getenv(
            "EAAS_URL", 
            "http://eaas-api-service.workspace-core"
        )
        self.username = os.getenv("EAAS_USERNAME", "farmamia")
        self.password = os.getenv("EAAS_PASSWORD", "farmamia*2025")
        self.client_uuid = os.getenv(
            "EAAS_CLIENT_UUID", 
            "dbad817e-3761-40b9-99e4-27fca4224076"
        )
        self.timeout = float(os.getenv("EAAS_TIMEOUT", "30.0"))
        self.enabled = os.getenv("EAAS_ENABLED", "true").lower() == "true"
        
        logger.info(f"EAASClient initialized - URL: {self.base_url}, Enabled: {self.enabled}")

    def _text_to_base64(self, text: str) -> str:
        """Convierte texto a base64"""
        return base64.b64encode(text.encode("utf-8")).decode("utf-8")
    
    def _base64_to_text(self, b64_data: str) -> str:
        """Convierte base64 a texto"""
        return base64.b64decode(b64_data.encode("utf-8")).decode("utf-8")

    async def encrypt(self, text: str) -> EncryptionResult:
        """
        Encripta un texto usando el servicio EAAS.
        
        Args:
            text: Texto a encriptar
            
        Returns:
            EncryptionResult con datos encriptados
        """
        # Si está deshabilitado, retornar datos en base64 (sin encriptar realmente)
        if not self.enabled:
            logger.warning("EAAS service is disabled, returning base64 encoded data")
            return EncryptionResult(
                encrypted_data=self._text_to_base64(text),
                success=True,
            )
        
        if not text:
            return EncryptionResult(
                encrypted_data="",
                success=True,
            )
        
        try:
            # Convertir texto a base64
            text_b64 = self._text_to_base64(text)
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/eaas/encrypt",
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                    },
                    json={
                        "data": text_b64,
                        "data_type": "text",
                        "clientUUID": self.client_uuid,
                    },
                    auth=(self.username, self.password),
                )
                
                response.raise_for_status()
                data = response.json()
                
                encrypted_data = data.get("encrypted_data", "")
                
                if not encrypted_data:
                    raise ValueError("No encrypted_data in response")
                
                logger.info(f"Text encrypted successfully ({len(text)} chars -> {len(encrypted_data)} chars)")
                
                return EncryptionResult(
                    encrypted_data=encrypted_data,
                    success=True,
                )
                
        except httpx.TimeoutException:
            logger.error(f"EAAS encryption timeout after {self.timeout}s")
            return EncryptionResult(
                encrypted_data="",
                success=False,
                error="Service timeout",
            )
            
        except httpx.HTTPStatusError as e:
            logger.error(f"EAAS encryption HTTP error: {e.response.status_code}")
            return EncryptionResult(
                encrypted_data="",
                success=False,
                error=f"HTTP error: {e.response.status_code}",
            )
            
        except Exception as e:
            logger.error(f"EAAS encryption error: {str(e)}")
            return EncryptionResult(
                encrypted_data="",
                success=False,
                error=str(e),
            )

    async def decrypt(self, encrypted_data: str) -> DecryptionResult:
        """
        Desencripta datos usando el servicio EAAS.
        
        Args:
            encrypted_data: Datos encriptados
            
        Returns:
            DecryptionResult con texto desencriptado
        """
        # Si está deshabilitado, asumir que es base64 plano
        if not self.enabled:
            try:
                decrypted = self._base64_to_text(encrypted_data)
                return DecryptionResult(
                    decrypted_text=decrypted,
                    success=True,
                )
            except Exception:
                return DecryptionResult(
                    decrypted_text="",
                    success=False,
                    error="Failed to decode base64",
                )
        
        if not encrypted_data:
            return DecryptionResult(
                decrypted_text="",
                success=True,
            )
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/eaas/decrypt",
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                    },
                    json={
                        "encrypted_data": encrypted_data,
                        "clientUUID": self.client_uuid,
                    },
                    auth=(self.username, self.password),
                )
                
                response.raise_for_status()
                data = response.json()
                
                # El resultado viene en base64, decodificar
                decrypted_b64 = data.get("decrypted_data", "")
                
                if not decrypted_b64:
                    raise ValueError("No decrypted_data in response")
                
                decrypted_text = self._base64_to_text(decrypted_b64)
                
                logger.info(f"Text decrypted successfully ({len(decrypted_text)} chars)")
                
                return DecryptionResult(
                    decrypted_text=decrypted_text,
                    success=True,
                )
                
        except httpx.TimeoutException:
            logger.error(f"EAAS decryption timeout after {self.timeout}s")
            return DecryptionResult(
                decrypted_text="",
                success=False,
                error="Service timeout",
            )
            
        except httpx.HTTPStatusError as e:
            logger.error(f"EAAS decryption HTTP error: {e.response.status_code}")
            return DecryptionResult(
                decrypted_text="",
                success=False,
                error=f"HTTP error: {e.response.status_code}",
            )
            
        except Exception as e:
            logger.error(f"EAAS decryption error: {str(e)}")
            return DecryptionResult(
                decrypted_text="",
                success=False,
                error=str(e),
            )

    async def health_check(self) -> bool:
        """Verifica que el servicio esté disponible"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{self.base_url}/health",
                    auth=(self.username, self.password),
                )
                return response.status_code == 200
        except Exception:
            return False


# Singleton para uso global
_eaas_client: Optional[EAASClient] = None


def get_eaas_client() -> EAASClient:
    """Obtiene instancia singleton del cliente EAAS"""
    global _eaas_client
    if _eaas_client is None:
        _eaas_client = EAASClient()
    return _eaas_client

