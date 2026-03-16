"""
Pydantic models for chart service responses.
"""
from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field
from enum import Enum


class ChartType(str, Enum):
    """Enum for chart types."""
    BAR = "bar"
    LINE = "line" 
    PIE = "pie"
    DONUT = "donut"
    AREA = "area"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    HEATMAP = "heatmap"
    RADIALBAR = "radialBar"
    TREEMAP = "treemap"
    WORDCLOUD = "wordcloud"
    SANKEY = "sankey"
    DENSITY = "density"
    BOXPLOT = "boxplot"


class ChartCategory(str, Enum):
    """Enum for chart categories."""
    PRODUCT_AVAILABILITY = "product_availability"
    NEED_RESOLUTION = "need_resolution"
    INTERACTION_TYPE = "interaction_type"
    LOST_SALES = "lost_sales"
    CROSS_SELLING = "cross_selling"
    PROMOTIONS = "promotions"
    CUSTOMER_SATISFACTION = "customer_satisfaction"
    COMPLAINTS = "complaints"
    PROTOCOL_COMPLIANCE = "protocol_compliance"


class ChartFilters(BaseModel):
    """Model for chart filters."""
    client_id: str = Field(..., description="ID del cliente")
    agencia_id: Optional[str] = Field(None, description="ID de la agencia")
    punto_id: Optional[str] = Field(None, description="ID del punto")
    fecha_inicio: Optional[str] = Field(None, description="Fecha de inicio (YYYY-MM-DD)")
    fecha_fin: Optional[str] = Field(None, description="Fecha de fin (YYYY-MM-DD)")
    operador: Optional[str] = Field(None, description="Nombre del operador")
    coordinador: Optional[str] = Field(None, description="Nombre del coordinador")
    periodo: Optional[str] = Field(None, description="Periodo predefinido")


class DataSummary(BaseModel):
    """Model for data summary."""
    total_records: int = Field(..., description="Total de registros procesados")
    processed_records: int = Field(..., description="Registros procesados exitosamente")
    date_range: Dict[str, str] = Field(..., description="Rango de fechas")
    aggregation_type: str = Field(..., description="Tipo de agregación")
    data_source: str = Field(..., description="Fuente de datos")
    periodo: Optional[str] = Field(None, description="Periodo de los datos")
    filter_applied: bool = Field(default=False, description="Indica si se aplicaron filtros dinámicos")
    total_records_filtered: int = Field(default=0, description="Total de registros después del filtrado")


class ChartMetadata(BaseModel):
    """Model for chart metadata."""
    generated_at: datetime = Field(..., description="Fecha de generación")
    data_version: str = Field(..., description="Versión de los datos")
    generator_version: str = Field(..., description="Versión del generador")
    status: str = Field(..., description="Estado del gráfico")
    last_updated: datetime = Field(..., description="Última actualización")
    expires_at: Optional[datetime] = Field(None, description="Fecha de expiración")
    tags: List[str] = Field(default_factory=list, description="Tags del gráfico")


class ChartResponse(BaseModel):
    """Response model for a single chart."""
    chart_id: str = Field(..., description="ID único del gráfico")
    chart_uuid: str = Field(..., description="UUID del gráfico")
    chart_type: ChartType = Field(..., description="Tipo de gráfico")
    category: str = Field(..., description="Categoría del gráfico (puede ser en inglés o español)")
    title: str = Field(..., description="Título del gráfico")
    description: str = Field(..., description="Descripción del gráfico")
    filters: ChartFilters = Field(..., description="Filtros aplicados")
    apex_config: Dict[str, Any] = Field(..., description="Configuración ApexCharts")
    data_summary: DataSummary = Field(..., description="Resumen de datos")
    metadata: ChartMetadata = Field(..., description="Metadatos del gráfico")


class ChartsListResponse(BaseModel):
    """Response model for charts list."""
    charts: List[ChartResponse] = Field(..., description="Lista de gráficos")
    total_count: int = Field(..., description="Total de gráficos")
    filtered_count: int = Field(..., description="Gráficos después de filtros")
    filtered: bool = Field(default=False, description="Indica si se aplicaron filtros dinámicos")
    applied_filters: Optional[Dict[str, Any]] = Field(None, description="Filtros dinámicos aplicados")
    categories: List[str] = Field(..., description="Categorías disponibles")
    chart_types: List[str] = Field(..., description="Tipos de gráfico disponibles")


class ChartsByCategory(BaseModel):
    """Response model for charts grouped by category."""
    category: str = Field(..., description="Categoría (puede ser en inglés o español)")
    charts: List[ChartResponse] = Field(..., description="Gráficos de la categoría")
    count: int = Field(..., description="Número de gráficos en la categoría")


class ChartsCategoriesResponse(BaseModel):
    """Response model for charts grouped by categories."""
    categories: List[ChartsByCategory] = Field(..., description="Gráficos por categoría")
    total_categories: int = Field(..., description="Total de categorías")
    total_charts: int = Field(..., description="Total de gráficos")


class ChartFiltersAvailable(BaseModel):
    """Response model for available filters."""
    clients: List[str] = Field(..., description="IDs de clientes disponibles")
    agencies: List[str] = Field(..., description="IDs de agencias disponibles")
    points: List[str] = Field(..., description="IDs de puntos disponibles")
    operadores: List[str] = Field(default_factory=list, description="Operadores con datos en el período")
    coordinadores: List[str] = Field(default_factory=list, description="Coordinadores con datos en el período")
    chart_types: List[str] = Field(..., description="Tipos de gráficos disponibles")
    categories: List[str] = Field(..., description="Categorías disponibles")
    date_ranges: List[str] = Field(..., description="Rangos de fechas disponibles")
    periods: List[str] = Field(..., description="Periodos predefinidos disponibles")


class ChartStatsResponse(BaseModel):
    """Response model for chart statistics."""
    total_charts: int = Field(..., description="Total de gráficos")
    charts_by_type: Dict[str, int] = Field(..., description="Gráficos por tipo")
    charts_by_category: Dict[str, int] = Field(..., description="Gráficos por categoría")
    charts_by_client: Dict[str, int] = Field(..., description="Gráficos por cliente")
    last_generated: Optional[datetime] = Field(None, description="Última generación")
    storage_size_mb: float = Field(..., description="Tamaño de almacenamiento en MB")


class ChartErrorResponse(BaseModel):
    """Response model for chart errors."""
    error: str = Field(..., description="Mensaje de error")
    error_code: str = Field(..., description="Código de error")
    details: Optional[Dict[str, Any]] = Field(None, description="Detalles adicionales")
