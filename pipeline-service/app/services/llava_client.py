"""
LLaVA Client (DEPRECATED)

Este módulo está DEPRECATED. LLaVA ha sido reemplazado por Gemini.
Este archivo mantiene compatibilidad con imports existentes.

Usar gemini_client.py en su lugar.
"""

import logging

logger = logging.getLogger(__name__)

# Importar todo desde gemini_client para compatibilidad
from app.services.gemini_client import (
    GeminiClient,
    GeminiAnalysisResult,
    get_gemini_client,
)

# Aliases para mantener compatibilidad
LLaVAClient = GeminiClient
VisionAnalysisResult = GeminiAnalysisResult


def get_llava_client():
    """
    DEPRECATED: LLaVA ha sido reemplazado por Gemini.
    Retorna cliente Gemini para mantener compatibilidad.
    """
    logger.warning(
        "⚠️ get_llava_client() está DEPRECATED. "
        "LLaVA fue reemplazado por Gemini. Usar get_gemini_client()."
    )
    return get_gemini_client()


# Mensaje de deprecación al importar el módulo
logger.warning(
    "⚠️ Módulo llava_client está DEPRECATED. "
    "Importar desde gemini_client en su lugar."
)
