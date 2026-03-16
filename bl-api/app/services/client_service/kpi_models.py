"""
Pydantic models for KPI responses.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class KPIVolumenConversaciones(BaseModel):
    """Model for Volumen Conversaciones KPI."""
    kpi_nombre: str = Field(default="Volumen Conversaciones", description="Nombre del KPI")
    valor: int = Field(..., description="Total de conversaciones")
    delta: Optional[float] = Field(None, description="Cambio porcentual respecto al período anterior")
    delta_absoluto: Optional[int] = Field(None, description="Cambio absoluto respecto al período anterior")
    periodo_actual: str = Field(..., description="Período actual analizado")
    periodo_anterior: Optional[str] = Field(None, description="Período anterior para comparación")


class KPIMayorProductoVentaPerdida(BaseModel):
    """Model for Mayor Producto Venta Perdida KPI."""
    kpi_nombre: str = Field(default="Mayor Producto Venta Perdida", description="Nombre del KPI")
    valor: str = Field(..., description="Nombre del producto con más ventas perdidas")
    cantidad: int = Field(..., description="Número de ventas perdidas del producto")
    top_3: List[Dict[str, Any]] = Field(default_factory=list, description="Top 3 productos con venta perdida (clave 'nombre' no 'producto')")
    periodo_actual: str = Field(..., description="Período actual analizado")


class KPISentimientoGeneralCliente(BaseModel):
    """Model for Sentimiento General del Cliente KPI."""
    kpi_nombre: str = Field(default="Sentimiento General del Cliente", description="Nombre del KPI")
    valor: str = Field(..., description="Sentimiento predominante")
    cantidad: int = Field(..., description="Número de conversaciones con este sentimiento")
    distribucion: List[Dict[str, Any]] = Field(default_factory=list, description="Distribución completa de sentimientos")
    porcentaje: Optional[float] = Field(None, description="Porcentaje del sentimiento predominante")
    periodo_actual: str = Field(..., description="Período actual analizado")


class KPIPromedioMediaProtocolo(BaseModel):
    """Model for Promedio Media Protocolo KPI."""
    kpi_nombre: str = Field(default="Promedio Media Protocolo", description="Nombre del KPI")
    valor: float = Field(..., description="Score promedio del protocolo (0-100)")
    total_conversaciones: int = Field(..., description="Total de conversaciones evaluadas")
    periodo_actual: str = Field(..., description="Período actual analizado")


class KPIDashboardResponse(BaseModel):
    """Complete KPI dashboard response."""
    success: bool = Field(default=True, description="Indica si la operación fue exitosa")
    cliente_id: str = Field(..., description="ID del cliente")
    cliente_nombre: str = Field(..., description="Nombre del cliente")
    fecha_inicio: str = Field(..., description="Fecha de inicio del período")
    fecha_fin: str = Field(..., description="Fecha de fin del período")
    
    # Filtrado dinámico
    filtered: bool = Field(default=False, description="Indica si se aplicaron filtros dinámicos")
    applied_filters: Optional[Dict[str, Any]] = Field(None, description="Filtros dinámicos aplicados")
    
    kpis: Dict[str, Any] = Field(..., description="Diccionario con todos los KPIs")
    
    # Metadatos
    generado_en: str = Field(..., description="Timestamp de generación")
    total_conversaciones_analizadas: int = Field(..., description="Total de conversaciones en el período")