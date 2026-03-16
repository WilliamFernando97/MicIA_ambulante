"""
Modelos Pydantic para la API del Pipeline Service
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    """Estados posibles de un job de pipeline"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PipelineExecuteRequest(BaseModel):
    """Request para ejecutar el pipeline"""
    dia: str = Field(..., description="Día del mes (ej: '07')", pattern=r"^\d{1,2}$")
    mes: str = Field(..., description="Nombre del mes (ej: 'julio')")
    mes_num: str = Field(..., description="Número del mes (ej: '07')", pattern=r"^\d{1,2}$")
    anio: int = Field(..., description="Año (ej: 2025)", ge=2020, le=2100)
    
    # Opciones del pipeline
    generate_visualizations: bool = Field(
        default=True, 
        description="Generar visualizaciones y PDF"
    )
    skip_download_if_exists: bool = Field(
        default=True,
        description="Omitir descarga si los archivos ya existen"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "dia": "07",
                "mes": "julio",
                "mes_num": "07",
                "anio": 2025,
                "generate_visualizations": True,
                "skip_download_if_exists": True
            }
        }


class PipelineExecuteResponse(BaseModel):
    """Response al iniciar un pipeline"""
    job_id: str = Field(..., description="ID único del job")
    status: JobStatus = Field(..., description="Estado inicial del job")
    message: str = Field(..., description="Mensaje descriptivo")
    created_at: datetime = Field(default_factory=datetime.now)


class NodeProgress(BaseModel):
    """Progreso de un nodo individual"""
    name: str
    status: str  # "pending", "running", "completed", "failed", "skipped"
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    files_processed: int = 0
    errors: int = 0


class JobStatusResponse(BaseModel):
    """Response con el estado de un job"""
    job_id: str
    status: JobStatus
    current_node: Optional[str] = None
    progress_percent: float = Field(default=0.0, ge=0, le=100)
    
    # Timestamps
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Progreso por nodo
    nodes_progress: List[NodeProgress] = []
    
    # Logs recientes
    recent_logs: List[str] = []
    
    # Errores
    errors: List[str] = []
    
    # Métricas finales (solo cuando completed)
    metrics: Optional[Dict[str, Any]] = None


class JobResultResponse(BaseModel):
    """Response con los resultados de un job completado"""
    job_id: str
    status: JobStatus
    
    # Métricas de rendimiento
    execution_summary: Dict[str, Any] = {}
    node_performance: Dict[str, Any] = {}
    file_statistics: Dict[str, Any] = {}
    token_statistics: Dict[str, Any] = {}
    processing_statistics: Dict[str, Any] = {}
    
    # Paths de outputs generados
    output_files: List[str] = []
    
    # Resumen de análisis
    total_audio_files: int = 0
    total_transcriptions: int = 0
    total_conversations: int = 0
    total_analyses: int = 0
    
    # Logs completos
    logs: List[str] = []
    errors: List[str] = []


class JobListResponse(BaseModel):
    """Lista de jobs"""
    jobs: List[JobStatusResponse]
    total: int


class HealthResponse(BaseModel):
    """Response del health check"""
    status: str = "healthy"
    service: str
    version: str
    active_jobs: int = 0
    max_concurrent_jobs: int

