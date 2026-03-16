"""
Timestamping Prompts (Simplificado)

Prompts para correlación de audio y video por timestamp.

NOTA: Los prompts anteriores de fusión compleja (Product Fusion, Purchase Classification,
Opportunity Detection) fueron ELIMINADOS según decisión de reunión.
El enfoque ahora es TIMESTAMPING simple.
"""

import json
from typing import Dict, Any, List


# ============================================================================
# PROMPT: CORRELACIÓN AUDIO-VIDEO (OPCIONAL - Para uso con Gemini)
# ============================================================================

def get_correlation_prompt(
    audio_text: str,
    video_products: List[Dict],
) -> str:
    """
    Genera prompt para correlacionar texto de audio con productos de video.
    
    Uso: Cuando se quiere verificar con LLM si un producto mencionado
    coincide con uno detectado visualmente.
    """
    return f"""Analiza si los productos mencionados en el audio coinciden con los detectados en video.

AUDIO (transcripción):
"{audio_text}"

PRODUCTOS DETECTADOS EN VIDEO:
{json.dumps(video_products, ensure_ascii=False, indent=2)}

TAREA:
1. Identifica productos mencionados en el audio
2. Busca coincidencias con los productos del video
3. Indica si hubo correlación

Responde SOLO en JSON:
{{
  "productos_audio": ["lista de productos mencionados"],
  "correlaciones": [
    {{
      "producto_audio": "nombre mencionado",
      "producto_video": "nombre detectado",
      "confianza": "alta|media|baja"
    }}
  ],
  "productos_sin_correlacion_audio": ["mencionados pero no vistos"],
  "productos_sin_correlacion_video": ["vistos pero no mencionados"]
}}
"""


# ============================================================================
# PROMPT: PREGUNTA SOBRE TIMELINE (Para chatbot)
# ============================================================================

def get_timeline_question_prompt(
    question: str,
    timeline: List[Dict],
) -> str:
    """
    Genera prompt para responder preguntas sobre el timeline unificado.
    """
    return f"""Eres un asistente de análisis de interacciones en punto de venta.

TIMELINE DE EVENTOS (audio + video sincronizados por timestamp):
{json.dumps(timeline, ensure_ascii=False, indent=2)}

PREGUNTA DEL USUARIO:
{question}

INSTRUCCIONES:
- Responde basándote ÚNICAMENTE en los datos del timeline
- Incluye timestamps cuando sea relevante
- Si no hay información suficiente, indícalo
- Sé conciso y directo

Responde en español.
"""


# ============================================================================
# DEPRECATED - Mantener vacíos por compatibilidad de imports
# ============================================================================

# Schemas vacíos para evitar errores de import
PRODUCT_FUSION_SCHEMA = {}
PURCHASE_CLASSIFICATION_SCHEMA = {}
OPPORTUNITY_DETECTION_SCHEMA = {}

# Tools vacíos para evitar errores de import
FUSION_TOOLS = []
CLASSIFICATION_TOOLS = []
OPPORTUNITY_TOOLS = []


def get_product_fusion_prompt(*args, **kwargs) -> str:
    """DEPRECATED: Función eliminada"""
    return ""


def get_purchase_classification_prompt(*args, **kwargs) -> str:
    """DEPRECATED: Función eliminada"""
    return ""


def get_opportunity_detection_prompt(*args, **kwargs) -> str:
    """DEPRECATED: Función eliminada"""
    return ""
