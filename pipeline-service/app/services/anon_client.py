"""
Anonymization Service Client

Cliente HTTP para el servicio de anonimización LOPDP.
Detecta y reemplaza información personal identificable (PII).
"""

import os
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)


@dataclass
class AnonymizationResult:
    """Resultado de la anonimización"""
    redacted_text: str
    spans: List[Dict[str, Any]]
    stats: Dict[str, Any]
    success: bool
    error: Optional[str] = None


class AnonymizationClient:
    """
    Cliente para el servicio de anonimización LOPDP.
    
    Detecta y reemplaza:
    - Cédula/RUC
    - Teléfonos
    - Emails
    - Nombres de personas (NER)
    - Direcciones
    - Datos sensibles LOPDP (salud, religión, etc.)
    """
    
    def __init__(self):
        self.base_url = os.getenv(
            "ANON_SERVICE_URL", 
            "http://anon-service:8080"
        )
        self.timeout = float(os.getenv("ANON_TIMEOUT", "60.0"))
        self.enabled = os.getenv("ANON_ENABLED", "true").lower() == "true"
        
        # Configuración de política por defecto
        self.default_policy = {
            "placeholders": True,           # Usar [tipo] en lugar de ***
            "retention": "none",            # No retornar texto original
            "pseudonymize": False,          # No pseudonimizar
            "detect_sensitive_lopdp": True, # Detectar datos LOPDP sensibles
        }
        
        logger.info(f"AnonymizationClient initialized - URL: {self.base_url}, Enabled: {self.enabled}")

    async def anonymize(
        self,
        text: str,
        language: str = "es",
        policy: Optional[Dict[str, Any]] = None,
        return_spans: bool = True,
    ) -> AnonymizationResult:
        """
        Anonimiza un texto detectando y reemplazando PII.
        
        Args:
            text: Texto a anonimizar
            language: Código de idioma (es, en)
            policy: Política de anonimización (opcional)
            return_spans: Si retornar ubicaciones de PII detectado
            
        Returns:
            AnonymizationResult con texto anonimizado y estadísticas
        """
        # Si está deshabilitado, retornar texto original
        if not self.enabled:
            logger.warning("Anonymization service is disabled, returning original text")
            return AnonymizationResult(
                redacted_text=text,
                spans=[],
                stats={"num_spans": 0, "disabled": True},
                success=True,
            )
        
        # Validar texto
        if not text or len(text.strip()) < 5:
            return AnonymizationResult(
                redacted_text=text,
                spans=[],
                stats={"num_spans": 0, "skipped": "text_too_short"},
                success=True,
            )
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/anonymize",
                    json={
                        "text": text,
                        "language": language,
                        "policy": policy or self.default_policy,
                        "return_spans": return_spans,
                    },
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    }
                )
                
                response.raise_for_status()
                data = response.json()
                
                result = AnonymizationResult(
                    redacted_text=data.get("redacted_text", text),
                    spans=data.get("spans", []),
                    stats=data.get("stats", {}),
                    success=True,
                )
                
                logger.info(
                    f"Anonymization completed: {result.stats.get('num_spans', 0)} PII detected"
                )
                
                return result
                
        except httpx.TimeoutException:
            logger.error(f"Anonymization service timeout after {self.timeout}s")
            return AnonymizationResult(
                redacted_text=text,
                spans=[],
                stats={"error": "timeout"},
                success=False,
                error="Service timeout",
            )
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Anonymization service error: {e.response.status_code}")
            return AnonymizationResult(
                redacted_text=text,
                spans=[],
                stats={"error": f"http_{e.response.status_code}"},
                success=False,
                error=f"HTTP error: {e.response.status_code}",
            )
            
        except Exception as e:
            logger.error(f"Anonymization error: {str(e)}")
            return AnonymizationResult(
                redacted_text=text,
                spans=[],
                stats={"error": str(e)},
                success=False,
                error=str(e),
            )

    async def anonymize_batch(
        self,
        texts: List[str],
        language: str = "es",
    ) -> List[AnonymizationResult]:
        """
        Anonimiza múltiples textos.
        
        Args:
            texts: Lista de textos
            language: Código de idioma
            
        Returns:
            Lista de AnonymizationResult
        """
        results = []
        for text in texts:
            result = await self.anonymize(text, language)
            results.append(result)
        return results

    async def health_check(self) -> bool:
        """Verifica que el servicio esté disponible"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except Exception:
            return False

    def get_placeholder_mapping(self) -> Dict[str, str]:
        """
        Retorna el mapeo de tipos de PII a placeholders.
        Útil para documentación y consistencia.
        """
        return {
            "cedula": "[cédula]",
            "ruc": "[ruc]",
            "phone": "[teléfono]",
            "email": "[email]",
            "person_name": "[nombre]",
            "address": "[dirección]",
            "credit_card": "[tarjeta]",
            "bank_account": "[cuenta]",
            "date_of_birth": "[fecha_nacimiento]",
            "medical_condition": "[condición_médica]",
            "religion": "[religión]",
            "political": "[afiliación_política]",
            "ethnicity": "[etnia]",
        }


# Singleton para uso global
_anon_client: Optional[AnonymizationClient] = None


def get_anon_client() -> AnonymizationClient:
    """Obtiene instancia singleton del cliente de anonimización"""
    global _anon_client
    if _anon_client is None:
        _anon_client = AnonymizationClient()
    return _anon_client

