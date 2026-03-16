"""
Business Rules - Reglas de Negocio para Farmacia

Reglas configurables para análisis de ventas y oportunidades.
Estas reglas son específicas para el dominio de Farmacia (Farma Mía).
"""

from typing import Dict, List, Any, Set
from dataclasses import dataclass, field


# ============================================================================
# REGLAS DE CROSS-SELLING
# ============================================================================

CROSS_SELL_RULES: Dict[str, List[str]] = {
    # Analgésicos y antiinflamatorios
    "paracetamol": ["protector_gastrico", "agua", "vitamina_c"],
    "ibuprofeno": ["protector_gastrico", "antiácido"],
    "aspirina": ["protector_gastrico"],
    "diclofenaco": ["protector_gastrico", "gel_topico"],
    
    # Antibióticos
    "antibiotico": ["probiotico", "vitamina_c"],
    "amoxicilina": ["probiotico"],
    "azitromicina": ["probiotico"],
    "ciprofloxacino": ["probiotico", "antiácido"],
    
    # Antigripales
    "antigripal": ["vitamina_c", "pañuelos", "termometro", "miel"],
    "descongestionante": ["pañuelos", "vaporizador"],
    "jarabe_tos": ["miel", "pastillas_garganta"],
    
    # Digestivos
    "antiácido": ["agua", "probiotico"],
    "antidiarreico": ["suero_oral", "probiotico"],
    "laxante": ["agua", "fibra"],
    
    # Dermatológicos
    "crema_piel": ["protector_solar", "humectante"],
    "protector_solar": ["after_sun", "humectante"],
    
    # Diabetes
    "glucometro": ["tiras_reactivas", "lancetas", "alcohol"],
    "insulina": ["jeringas", "algodón", "alcohol"],
    
    # Presión arterial
    "antihipertensivo": ["tensiómetro"],
    
    # Bebés y niños
    "formula_infantil": ["biberón", "pañales", "crema_rozaduras"],
    "pañales": ["toallitas", "crema_rozaduras"],
}

# Categorías de productos
PRODUCT_CATEGORIES: Dict[str, List[str]] = {
    "analgesicos": ["paracetamol", "ibuprofeno", "aspirina", "diclofenaco"],
    "antibioticos": ["amoxicilina", "azitromicina", "ciprofloxacino"],
    "antigripales": ["antigripal", "descongestionante", "jarabe_tos"],
    "digestivos": ["antiácido", "antidiarreico", "laxante", "probiotico"],
    "vitaminas": ["vitamina_c", "vitamina_d", "complejo_b", "multivitaminico"],
    "dermatologicos": ["crema_piel", "protector_solar", "humectante"],
    "diabetes": ["glucometro", "tiras_reactivas", "insulina"],
    "bebes": ["formula_infantil", "pañales", "toallitas"],
}


# ============================================================================
# REGLAS DE UPSELLING
# ============================================================================

UPSELL_RULES: Dict[str, Dict[str, Any]] = {
    # Genérico a marca
    "paracetamol_generico": {
        "upgrade": "paracetamol_marca",
        "reason": "mayor biodisponibilidad",
        "price_diff_percent": 30,
    },
    
    # Tamaño pequeño a grande
    "presentacion_pequena": {
        "upgrade": "presentacion_grande",
        "reason": "mejor precio por unidad",
        "price_diff_percent": 20,
    },
    
    # Regular a plus/forte
    "producto_regular": {
        "upgrade": "producto_forte",
        "reason": "acción más rápida",
        "price_diff_percent": 40,
    },
}


# ============================================================================
# REGLAS DE EVALUACIÓN DEL ASESOR
# ============================================================================

@dataclass
class AsesorEvaluationRules:
    """Reglas para evaluar al asesor de farmacia"""
    
    # Protocolo de atención
    required_greeting: bool = True
    required_farewell: bool = True
    required_algo_mas: bool = True  # "¿Algo más?"
    
    # Cross-selling esperado
    min_cross_sell_attempts: int = 1  # Por cada venta
    
    # Explicación de productos
    required_posologia: bool = True  # Explicar dosis
    required_contraindicaciones: bool = False  # Solo si aplica
    
    # Puntuación
    score_weights: Dict[str, float] = field(default_factory=lambda: {
        "saludo": 0.10,
        "despedida": 0.10,
        "algo_mas": 0.15,
        "cross_selling": 0.25,
        "explicacion_producto": 0.20,
        "amabilidad": 0.20,
    })


# ============================================================================
# UMBRALES Y MÉTRICAS
# ============================================================================

@dataclass
class MetricThresholds:
    """Umbrales para métricas y alertas"""
    
    # Oportunidades perdidas
    max_lost_opportunities_per_session: int = 3
    lost_opportunity_alert_threshold: float = 50.0  # USD
    
    # Compras impulsivas
    impulse_purchase_target_percent: float = 15.0  # % de ventas
    
    # Cross-selling
    cross_sell_conversion_target: float = 30.0  # %
    
    # Protocolo
    min_protocol_score: float = 70.0  # %
    
    # Tiempo de atención
    max_attention_time_seconds: int = 300  # 5 minutos
    min_attention_time_seconds: int = 30  # 30 segundos


# ============================================================================
# CLASIFICACIÓN DE TIPO DE COMPRA
# ============================================================================

PURCHASE_TYPE_DEFINITIONS = {
    "venta_consultiva": {
        "description": "Cliente pregunta o consulta, asesor explica/recomienda",
        "signals_audio": ["¿qué me recomienda?", "¿para qué sirve?", "¿cuál es mejor?"],
        "signals_video": ["examining", "pointing"],
        "value_weight": 1.2,  # Multiplicador de valor
    },
    "venta_directa": {
        "description": "Cliente pide producto específico sin consulta previa",
        "signals_audio": ["dame", "necesito", "quiero el", "el de siempre"],
        "signals_video": [],
        "value_weight": 1.0,
    },
    "compra_impulsiva": {
        "description": "Cliente toma producto sin mencionarlo verbalmente",
        "signals_audio": [],
        "signals_video": ["hand_grab", "placing"],
        "value_weight": 1.3,  # Mayor margen típicamente
    },
    "cross_selling": {
        "description": "Asesor ofrece producto adicional que cliente acepta",
        "signals_audio": ["también tenemos", "le recomiendo además", "¿le interesa?"],
        "signals_video": ["hand_give"],
        "value_weight": 1.5,  # Muy valioso
    },
    "upselling": {
        "description": "Asesor ofrece versión superior que cliente acepta",
        "signals_audio": ["tenemos uno mejor", "la versión forte", "el de marca"],
        "signals_video": [],
        "value_weight": 1.4,
    },
}


# ============================================================================
# PALABRAS CLAVE POR CATEGORÍA
# ============================================================================

PRODUCT_KEYWORDS: Dict[str, Set[str]] = {
    "medicamento": {
        "pastilla", "tableta", "cápsula", "jarabe", "ampolla",
        "crema", "pomada", "ungüento", "gotas", "spray",
        "inyección", "supositorio", "parche",
    },
    "higiene_personal": {
        "jabón", "shampoo", "desodorante", "pasta dental",
        "cepillo", "toallas", "pañuelos", "papel",
    },
    "bebidas": {
        "agua", "jugo", "suero", "leche",
    },
    "suplementos": {
        "vitamina", "mineral", "proteína", "colágeno",
        "omega", "probiótico",
    },
}


# ============================================================================
# FUNCIONES DE UTILIDAD
# ============================================================================

def get_cross_sell_suggestions(product_name: str) -> List[str]:
    """
    Obtiene sugerencias de cross-selling para un producto.
    Busca coincidencias parciales en las reglas.
    """
    product_lower = product_name.lower()
    suggestions = []
    
    for key, values in CROSS_SELL_RULES.items():
        if key in product_lower or product_lower in key:
            suggestions.extend(values)
    
    return list(set(suggestions))  # Eliminar duplicados


def get_product_category(product_name: str) -> str:
    """
    Determina la categoría de un producto por su nombre.
    """
    product_lower = product_name.lower()
    
    for category, products in PRODUCT_CATEGORIES.items():
        for product in products:
            if product in product_lower:
                return category
    
    # Buscar por keywords
    for category, keywords in PRODUCT_KEYWORDS.items():
        for keyword in keywords:
            if keyword in product_lower:
                return category
    
    return "otro"


def calculate_lost_opportunity_value(
    product_name: str,
    missed_cross_sells: List[str],
) -> float:
    """
    Calcula el valor estimado de oportunidades perdidas.
    """
    # Precios promedio estimados (USD)
    avg_prices = {
        "protector_gastrico": 5.00,
        "probiotico": 12.00,
        "vitamina_c": 8.00,
        "agua": 1.50,
        "pañuelos": 2.50,
        "default": 5.00,
    }
    
    total = 0.0
    for product in missed_cross_sells:
        price = avg_prices.get(product, avg_prices["default"])
        total += price
    
    return total


def should_suggest_cross_sell(
    purchased_products: List[str],
    offered_products: List[str],
) -> List[Dict[str, Any]]:
    """
    Determina qué productos de cross-sell deberían haberse ofrecido.
    
    Returns:
        Lista de oportunidades perdidas
    """
    opportunities = []
    offered_lower = {p.lower() for p in offered_products}
    
    for purchased in purchased_products:
        suggestions = get_cross_sell_suggestions(purchased)
        
        for suggestion in suggestions:
            if suggestion.lower() not in offered_lower:
                opportunities.append({
                    "producto_comprado": purchased,
                    "producto_sugerido": suggestion,
                    "valor_estimado": calculate_lost_opportunity_value(
                        purchased, [suggestion]
                    ),
                })
    
    return opportunities


# Instancias de configuración
ASESOR_RULES = AsesorEvaluationRules()
METRIC_THRESHOLDS = MetricThresholds()

