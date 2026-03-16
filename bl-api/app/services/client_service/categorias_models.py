"""
Modelos Pydantic para categorías - TRADUCCIÓN BIDIRECCIONAL.

Este módulo gestiona la traducción de categorías entre:
- MongoDB: almacena en INGLÉS (snake_case) → "product_availability"
- API responde: devuelve en ESPAÑOL → "Disponibilidad de Productos"
- API acepta filtros: en ESPAÑOL → "?category=Disponibilidad de Productos"
"""
from typing import List, Optional, Dict
from pydantic import BaseModel, Field


class CategoriaResponse(BaseModel):
    """Modelo para una categoría individual."""
    orden: int = Field(..., description="Orden de visualización (1-9)")
    nombre: str = Field(..., description="Nombre para mostrar en UI")
    codigo: str = Field(..., description="Código interno (catalog key)")
    descripcion: str = Field(..., description="Descripción de la categoría")


class CategoriasListResponse(BaseModel):
    """Respuesta del endpoint /categorias."""
    success: bool = Field(default=True, description="Indica si la operación fue exitosa")
    total: int = Field(..., description="Número total de categorías")
    categorias: List[CategoriaResponse] = Field(..., description="Lista de categorías en orden")


# Orden oficial de categorías (hardcodeado)
# Fuente: ORDEN_CORRECTO_CATEGORIAS_PDF.md - Noviembre 2025
OFFICIAL_CATEGORIES = [
    {
        "orden": 1,
        "nombre": "Disponibilidad de Productos",
        "codigo": "product_availability",
        "descripcion": "Análisis de disponibilidad de productos farmacéuticos en inventario y catálogo"
    },
    {
        "orden": 2,
        "nombre": "Resolución de Necesidades",
        "codigo": "need_resolution",
        "descripcion": "Evalúa si las necesidades del cliente fueron resueltas efectivamente"
    },
    {
        "orden": 3,
        "nombre": "Tipo de Interacción",
        "codigo": "interaction_type",
        "descripcion": "Clasifica las conversaciones: venta efectiva, consulta, mixta o venta perdida"
    },
    {
        "orden": 4,
        "nombre": "Ventas Perdidas",
        "codigo": "lost_sales",
        "descripcion": "Identifica conversaciones con intención de compra no concretada"
    },
    {
        "orden": 5,
        "nombre": "Cross-Selling",
        "codigo": "cross_selling",
        "descripcion": "Analiza la efectividad de la venta cruzada de productos adicionales"
    },
    {
        "orden": 6,
        "nombre": "Promociones y Ofertas",
        "codigo": "promotions",
        "descripcion": "Evalúa las menciones de promociones y campañas comerciales"
    },
    {
        "orden": 7,
        "nombre": "Satisfacción del Cliente",
        "codigo": "customer_satisfaction",
        "descripcion": "Analiza el sentimiento predominante del cliente durante la conversación"
    },
    {
        "orden": 8,
        "nombre": "Quejas y Reclamos",
        "codigo": "complaints",
        "descripcion": "Detecta y clasifica quejas del cliente por tipo y severidad"
    },
    {
        "orden": 9,
        "nombre": "Cumplimiento de Protocolo",
        "codigo": "protocol_compliance",
        "descripcion": "Evalúa el cumplimiento del protocolo de atención farmacéutica (score 0-100)"
    }
]

# ============================================================================
# MAPEOS BIDIRECCIONALES PARA TRADUCCIÓN
# ============================================================================
# MongoDB almacena en INGLÉS (snake_case), API devuelve/acepta ESPAÑOL
# ============================================================================

# INGLÉS (MongoDB) → ESPAÑOL (API Response)
CODE_TO_NAME: Dict[str, str] = {
    "product_availability": "Disponibilidad de Productos",
    "need_resolution": "Resolución de Necesidades",
    "interaction_type": "Tipo de Interacción",
    "lost_sales": "Ventas Perdidas",
    "cross_selling": "Cross-Selling",
    "promotions": "Promociones y Ofertas",
    "customer_satisfaction": "Satisfacción del Cliente",
    "complaints": "Quejas y Reclamos",
    "protocol_compliance": "Cumplimiento de Protocolo"
}

# ESPAÑOL (Filtros del Frontend) → INGLÉS (MongoDB Query)
NAME_TO_CODE: Dict[str, str] = {
    "Disponibilidad de Productos": "product_availability",
    "Resolución de Necesidades": "need_resolution",
    "Tipo de Interacción": "interaction_type",
    "Ventas Perdidas": "lost_sales",
    "Cross-Selling": "cross_selling",
    "Promociones y Ofertas": "promotions",
    "Satisfacción del Cliente": "customer_satisfaction",
    "Quejas y Reclamos": "complaints",
    "Cumplimiento de Protocolo": "protocol_compliance"
}
