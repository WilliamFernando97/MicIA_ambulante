"""
Pydantic models for client service responses.
"""
from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field


class ClientResponse(BaseModel):
    """Response model for client data."""
    cliente_id: str
    nombre: str


class AgencyResponse(BaseModel):
    """Response model for agency data."""
    agencia_id: str
    nombre: str


class PointResponse(BaseModel):
    """Response model for point data."""
    punto_id: str
    nombre: str


class MicrophoneResponse(BaseModel):
    """Response model for microphone data."""
    microphone_id: str
    serialNumber: Optional[str] = None
    model: Optional[str] = None
    status: Optional[str] = None
    operadores_activos: Optional[List[str]] = None
    coordinadores_activos: Optional[List[str]] = None


class RecordingResponse(BaseModel):
    """Response model for recording data."""
    grabacion_id: str
    fecha: str
    duracion_min: int
    numero_transcripciones: int


class ConversationResponse(BaseModel):
    """Response model for conversation data."""
    transcripcion_id: str
    numero_conversacion: Optional[int] = None
    inicio_segundos: Optional[float] = None
    fin_segundos: Optional[float] = None
    cedula: Optional[str] = None
    fecha_creacion: Optional[str] = None


class TranscriptionResponse(BaseModel):
    """Response model for transcription data."""
    transcripcion_id: str
    grabacion_id: str
    microphone_id: str
    agencia: str
    punto: str
    fecha: str
    hora: str
    palabras_clave: List[str]
    texto: str
    duracion_segundos: int
    sentimiento_cliente: str
    score_cordialidad_asesor: float
    operador: Optional[str] = None
    coordinador: Optional[str] = None


class TranscriptionsListResponse(BaseModel):
    """Response model for transcriptions list."""
    cliente_id: str
    total: int
    limit: int
    offset: int
    transcripciones: List[TranscriptionResponse]


class DayStats(BaseModel):
    """Response model for daily statistics."""
    fecha: str
    nombre_dia: str
    horas_grabacion: float
    transcripciones: int
    operador_predominante: Optional[str] = None
    coordinador_predominante: Optional[str] = None


class MonthStats(BaseModel):
    """Response model for monthly statistics."""
    mes: str
    nombre_mes: str
    resumen: Dict[str, Union[float, int]]
    dias: Optional[List[DayStats]] = None


class MicrophoneStats(BaseModel):
    """Response model for microphone statistics."""
    microphone_id: str
    serialNumber: str
    model: str
    resumen: Dict[str, Union[float, int]]
    meses: Optional[List[MonthStats]] = None


class PointStats(BaseModel):
    """Response model for point statistics."""
    punto_id: str
    nombre: str
    resumen: Dict[str, Union[float, int]]
    meses: Optional[List[MonthStats]] = None
    microfonos: Optional[List[MicrophoneStats]] = None


class AgencyStats(BaseModel):
    """Response model for agency statistics."""
    agencia_id: str
    nombre: str
    resumen: Dict[str, Union[float, int]]
    meses: Optional[List[MonthStats]] = None
    puntos: Optional[List[PointStats]] = None


class ClientStats(BaseModel):
    """Response model for client statistics."""
    cliente_id: str
    nombre: str
    resumen: Dict[str, Union[float, int]]
    meses: Optional[List[MonthStats]] = None
    agencias: Optional[List[AgencyStats]] = None


class DashboardGeneralResponse(BaseModel):
    """Response model for general dashboard."""
    cliente: ClientStats


class SentimentAnalysis(BaseModel):
    """Response model for sentiment analysis."""
    predisposicion_promedio: float
    empatia_promedio: float
    distribucion_sentimientos_cliente: Dict[str, int]
    distribucion_sentimientos_agente: Dict[str, int]
    evolucion_sentimiento: Dict[str, int]


class ProtocolAnalysis(BaseModel):
    """Response model for protocol analysis."""
    cumplimiento_promedio: float
    saludo_inicial: Dict[str, int]
    verificacion_identidad: Dict[str, int]
    despedida_formal: Dict[str, int]


class ProductsAndServices(BaseModel):
    """Response model for products and services analysis."""
    productos_mas_mencionados: Dict[str, int]
    contextos_principales: Dict[str, int]
    intenciones_principales: Dict[str, int]
    total_menciones: int


class ResolutionProblems(BaseModel):
    """Response model for problem resolution analysis."""
    total_problemas_identificados: int
    problemas_resueltos: int
    resolucion_primer_contacto: int
    satisfaccion_general: Dict[str, int]
    categorias_problemas: Dict[str, int]


class CancellationRetention(BaseModel):
    """Response model for cancellation and retention analysis."""
    intentos_cancelacion: int
    retenciones_exitosas: int
    tasa_retencion: float
    motivos_cancelacion_unicos: List[str]
    estrategias_retencion_usadas: List[str]


class TimeResolution(BaseModel):
    """Response model for time resolution analysis."""
    tiempo_promedio_segundos: Optional[float] = None
    tiempo_promedio_minutos: Optional[float] = None
    tiempo_minimo_segundos: Optional[int] = None
    tiempo_maximo_segundos: Optional[int] = None
    conversaciones_con_tiempo: Optional[int] = None


class ConversationDetail(BaseModel):
    """Response model for conversation detail."""
    analysis_id: str
    conversation_id: str
    empresa: str
    agencia: str
    punto: str
    fecha: str
    hora: str
    archivo: str
    cedula: Optional[str] = None
    scores: Dict[str, float]
    sentimientos: Dict[str, str]
    productos_mencionados: List[Optional[str]]
    tiempo_resolucion_minutos: float


class ExecutiveSummary(BaseModel):
    """Response model for executive summary."""
    cliente: Dict[str, str]
    metricas_generales: Dict[str, Any]
    periodo_analisis: str
    filtros_aplicados: Dict[str, Optional[str]]


class DashboardSemanticoResponse(BaseModel):
    """Response model for semantic dashboard."""
    resumen_ejecutivo: ExecutiveSummary
    analisis_sentimientos: SentimentAnalysis
    analisis_protocolo: ProtocolAnalysis
    productos_y_servicios: ProductsAndServices
    resolucion_problemas: ResolutionProblems
    cancelacion_retencion: CancellationRetention
    tiempo_resolucion: TimeResolution
    detalle_conversaciones: List[ConversationDetail]
