"""
Módulo de prompts de Harmony para análisis de conversaciones
"""
from .base_harmony_caller import BaseHarmonyCaller
from .prompt_00_speaker_roles import SpeakerRoleClassifier
from .prompt_02_productos import ProductDetector
from .prompt_03_necesidad import NeedResolutionAnalyzer
from .prompt_04_interaccion import InteractionTypeClassifier
from .prompt_05_no_compra import NoPurchaseReasonAnalyzer
from .prompt_06_cross_selling import CrossSellingDetector
from .prompt_07_queja import ComplaintDetector
from .prompt_08_sentimiento import SentimentAnalyzer
from .prompt_09_promocion import PromotionMentionDetector
from .prompt_10_protocolo import ProtocolComplianceEvaluator
from .prompt_11_tecnicas_venta import TecnicasVentaEvaluator
from .prompt_11_tecnicas_venta_flexible import TecnicasVentaFlexibleEvaluator
from .prompt_conversation_separator import ConversationSeparator

__all__ = [
    'BaseHarmonyCaller',
    'SpeakerRoleClassifier',
    'ProductDetector',
    'NeedResolutionAnalyzer',
    'InteractionTypeClassifier',
    'NoPurchaseReasonAnalyzer',
    'CrossSellingDetector',
    'ComplaintDetector',
    'SentimentAnalyzer',
    'PromotionMentionDetector',
    'ProtocolComplianceEvaluator',
    'TecnicasVentaEvaluator',
    'TecnicasVentaFlexibleEvaluator',
    'ConversationSeparator',
]