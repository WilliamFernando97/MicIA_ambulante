"""
Middleware de protección contra GHSA-7f5h-v6xp-fcq8 (Starlette DoS via Range header).

Este middleware mitiga la vulnerabilidad de Denegación de Servicio en Starlette < 0.49.1
causada por headers HTTP Range maliciosos con complejidad temporal O(n²).

Estrategia:
- Valida y limita la complejidad de los headers Range antes de que lleguen a FileResponse
- Rechaza headers Range sospechosos que puedan causar procesamiento cuadrático
- Registra intentos de explotación para monitoreo de seguridad

Ref: https://github.com/advisories/GHSA-7f5h-v6xp-fcq8
"""

import logging
import re
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.requests import Request

logger = logging.getLogger(__name__)

# Constantes de seguridad
MAX_RANGE_HEADER_LENGTH = 1000  # Limitar longitud total del header Range
MAX_RANGE_SEGMENTS = 10  # Máximo número de segmentos en el header Range
MAX_REPEATED_CHARS = 100  # Máximo de caracteres repetidos consecutivos

class RangeHeaderProtectionMiddleware(BaseHTTPMiddleware):
    """
    Middleware que protege contra ataques DoS via headers Range maliciosos.
    
    Bloquea requests con headers Range que:
    - Excedan la longitud máxima permitida
    - Contengan demasiados segmentos de rango
    - Tengan patrones de repetición sospechosos (e.g., "0000...000a-")
    """
    
    async def dispatch(self, request: Request, call_next):
        # Obtener header Range si existe
        range_header = request.headers.get("range", "")
        
        if range_header:
            # Validar longitud del header
            if len(range_header) > MAX_RANGE_HEADER_LENGTH:
                logger.warning(
                    f"🚨 BLOCKED: Suspicious Range header (length={len(range_header)}) "
                    f"from {request.client.host} to {request.url.path}"
                )
                return JSONResponse(
                    status_code=400,
                    content={
                        "detail": "Invalid Range header: header too long",
                        "error_code": "RANGE_HEADER_TOO_LONG"
                    }
                )
            
            # Validar número de segmentos (evitar "bytes=0-1,2-3,4-5,...")
            if range_header.startswith("bytes="):
                range_spec = range_header[6:]  # Remover "bytes="
                segments = range_spec.split(",")
                
                if len(segments) > MAX_RANGE_SEGMENTS:
                    logger.warning(
                        f"🚨 BLOCKED: Suspicious Range header (segments={len(segments)}) "
                        f"from {request.client.host} to {request.url.path}"
                    )
                    return JSONResponse(
                        status_code=400,
                        content={
                            "detail": "Invalid Range header: too many range segments",
                            "error_code": "RANGE_TOO_MANY_SEGMENTS"
                        }
                    )
            
            # Detectar patrones de repetición sospechosos (e.g., "000000...0000a-")
            # Este es el patrón usado en el exploit PoC
            if self._has_suspicious_pattern(range_header):
                logger.warning(
                    f"🚨 BLOCKED: Suspicious Range header pattern "
                    f"from {request.client.host} to {request.url.path}. "
                    f"Possible exploit attempt for GHSA-7f5h-v6xp-fcq8"
                )
                return JSONResponse(
                    status_code=400,
                    content={
                        "detail": "Invalid Range header: suspicious pattern detected",
                        "error_code": "RANGE_SUSPICIOUS_PATTERN"
                    }
                )
        
        # Si el header Range es válido (o no existe), continuar con el request
        response = await call_next(request)
        return response
    
    def _has_suspicious_pattern(self, range_header: str) -> bool:
        """
        Detecta patrones sospechosos en el header Range que podrían ser intentos de exploit.
        
        Patrones detectados:
        - Muchos dígitos repetidos seguidos de un carácter (e.g., "0000000...000a-")
        - Secuencias largas de caracteres idénticos
        """
        # Detectar secuencias largas de dígitos repetidos
        digit_repeats = re.findall(r'(\d)\1{' + str(MAX_REPEATED_CHARS) + ',}', range_header)
        if digit_repeats:
            return True
        
        # Detectar cualquier carácter repetido muchas veces
        char_repeats = re.findall(r'(.)\1{' + str(MAX_REPEATED_CHARS) + ',}', range_header)
        if char_repeats:
            return True
        
        return False

