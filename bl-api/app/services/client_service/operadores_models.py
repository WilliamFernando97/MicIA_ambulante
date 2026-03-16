"""
Modelos Pydantic para operadores.
"""
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class OperadorResponse(BaseModel):
    """Modelo para un operador individual."""
    id: str = Field(..., description="ID del operador en MongoDB")
    nombre: str = Field(..., description="Nombre del operador")
    nombre_original: Optional[str] = Field(None, description="Nombre original del operador")
    coordinador: str = Field(..., description="Coordinador a cargo")
    estado: str = Field(..., description="Estado del operador (activo/inactivo)")


class CoordinadorResponse(BaseModel):
    """Modelo para un coordinador con sus operadores."""
    coordinador: str = Field(..., description="Nombre del coordinador")
    total_operadores: int = Field(..., description="Cantidad de operadores a cargo")
    operadores: List[str] = Field(..., description="Lista de nombres de operadores")


class OperadoresListResponse(BaseModel):
    """Respuesta del endpoint /operadores."""
    success: bool = Field(default=True, description="Indica si la operación fue exitosa")
    total: int = Field(..., description="Número total de operadores")
    operadores: List[OperadorResponse] = Field(..., description="Lista de operadores")


class CoordinadoresListResponse(BaseModel):
    """Respuesta del endpoint /coordinadores."""
    success: bool = Field(default=True, description="Indica si la operación fue exitosa")
    total: int = Field(..., description="Número total de coordinadores")
    coordinadores: List[CoordinadorResponse] = Field(..., description="Lista de coordinadores con sus operadores")


class OperadoresStatsResponse(BaseModel):
    """Estadísticas de operadores."""
    success: bool = Field(default=True, description="Indica si la operación fue exitosa")
    total_operadores: int = Field(..., description="Total de operadores")
    total_coordinadores: int = Field(..., description="Total de coordinadores")
    operadores_activos: int = Field(..., description="Operadores activos")
    operadores_inactivos: int = Field(..., description="Operadores inactivos")
    distribucion_por_coordinador: dict = Field(..., description="Distribución de operadores por coordinador")

