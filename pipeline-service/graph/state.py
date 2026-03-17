"""
Pipeline State Definitions (Actualizado según reunión)

Define los estados tipados para los pipelines de LangGraph.

CAMBIOS:
- Agregado campos para nuevo flujo de video (frames_data, detected_products)
- Agregado campos para timestamping (unified_timeline, correlation_metrics)
- ELIMINADO campos de fusión compleja (fused_products, purchase_classification, etc.)
"""

from typing import TypedDict, List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime


# ============================================================================
# ESTADO BASE
# ============================================================================

class BaseState(TypedDict, total=False):
    """Estado base compartido por todos los pipelines"""
    
    # Identificadores
    session_id: str
    job_id: str
    
    # Timestamps
    started_at: str
    completed_at: str
    
    # Control de errores
    errors: List[Dict[str, Any]]
    warnings: List[str]
    
    # Status
    status: str  # pending, processing, completed, failed
    current_stage: str
    
    # Retry counts (patrón AWS Step Functions)
    retry_counts: Dict[str, int]


# ============================================================================
# ESTADO DEL PIPELINE DE AUDIO
# ============================================================================

class AudioPipelineState(BaseState, total=False):
    """Estado para el pipeline de audio MicIA"""
    
    # Input
    audio_path: str
    audio_local_path: str
    
    # Procesamiento de audio
    cleaned_audio_path: str
    vad_segments: List[Dict[str, Any]]
    
    # Transcripción
    transcription: str
    transcription_segments: List[Dict[str, Any]]  # Con timestamps para sincronización
    speaker_mapping: Dict[str, str]
    
    # Conversaciones separadas
    conversations: List[Dict[str, Any]]
    
    # Análisis
    audio_analysis: Dict[str, Any]
    
    # Seguridad
    anonymization_stats: Dict[str, Any]
    encryption_applied: bool


# ============================================================================
# ESTADO DEL PIPELINE DE VIDEO (ACTUALIZADO - Nuevo flujo)
# ============================================================================

class VideoPipelineState(BaseState, total=False):
    """
    Estado para el pipeline de video.
    
    ACTUALIZADO FASE 3: Incluye campos para Gemini, MinIO y métricas detalladas.
    Flujo: Receive Frames → YOLO → CLIP → Product Match (Milvus) → Gemini Context
    """
    
    # Input (frames del APK)
    frames_data: List[Dict[str, Any]]  # [{"path": ..., "timestamp": ..., "minio_path": ...}]
    
    # Frames validados
    frames: List[Dict[str, Any]]
    frames_count: int
    frames_from_minio: int   # FASE 3: Contador de frames descargados de MinIO
    frames_from_local: int   # FASE 3: Contador de frames locales
    
    # YOLO detection (FASE 3: stats mejoradas)
    yolo_detections: List[Dict[str, Any]]  # Objetos detectados con bboxes
    yolo_stats: Dict[str, Any]  # Incluye: frames_analyzed, total_detections, relevant_detections, persons, products
    yolo_error: Optional[str]
    yolo_retry_count: int
    
    # CLIP embeddings
    clip_embeddings: List[Dict[str, Any]]  # Embeddings de las detecciones
    clip_stats: Dict[str, Any]
    clip_error: Optional[str]
    
    # Product matching (Milvus)
    detected_products: List[Dict[str, Any]]  # Productos identificados con SKU
    product_match_stats: Dict[str, Any]
    
    # FASE 3: Gemini contextual analysis
    gemini_analysis: List[Dict[str, Any]]  # Análisis contextual de frames clave
    gemini_stats: Dict[str, Any]  # frames_analyzed, total_tokens, processing_time_ms
    gemini_error: Optional[str]
    
    # Video timing
    video_receive_time_ms: float
    
    # Cleanup
    video_cleanup_completed: bool
    files_cleaned: int  # FASE 3: Contador de archivos limpiados
    
    # FASE 3: Métricas agregadas de video
    video_pipeline_metrics: Dict[str, Any]  # Métricas consolidadas del pipeline
    
    # DEPRECATED (mantener por compatibilidad)
    video_path: str
    video_local_path: str
    video_session_dir: str
    video_info: Dict[str, Any]
    frames_dir: str
    frame_count: int
    video_products_raw: List[Dict[str, Any]]
    video_actions_raw: List[Dict[str, Any]]
    product_detection_stats: Dict[str, Any]
    action_detection_stats: Dict[str, Any]
    video_analysis: Dict[str, Any]


# ============================================================================
# ESTADO DEL PIPELINE DE FUSIÓN/TIMESTAMPING (ACTUALIZADO)
# ============================================================================

class FusionPipelineState(AudioPipelineState, VideoPipelineState, total=False):
    """
    Estado completo para el pipeline MicIA (Audio + Video).
    
    ACTUALIZADO según reunión:
    - NUEVO: unified_timeline (timestamping - LO MÁS IMPORTANTE)
    - NUEVO: correlation_metrics
    - DEPRECATED: fused_products, purchase_classification, opportunities
    """
    
    # Identificación de sesión
    location_id: str
    session_type: str  # 'counter_station' | 'bodycam'
    sync_timestamp: int
    
    # GPS (solo para bodycam)
    gps: Optional[Dict[str, float]]  # {lat, lon}
    
    # =========================================================================
    # TIMESTAMPING (NUEVO - LO MÁS IMPORTANTE)
    # =========================================================================
    unified_timeline: List[Dict[str, Any]]  # Timeline unificado audio+video
    correlation_metrics: Dict[str, Any]     # Métricas de correlación
    
    # =========================================================================
    # ANÁLISIS FINAL
    # =========================================================================
    final_analysis: Dict[str, Any]
    product_source_summary: List[Dict[str, Any]]
    business_events: List[Dict[str, Any]]
    scenarios: List[Dict[str, Any]]
    
    # =========================================================================
    # TIMESTAMPING STATS (FASE 4)
    # =========================================================================
    timestamping_stats: Dict[str, Any]  # Estadísticas del proceso de timestamping
    
    # =========================================================================
    # PERSISTENCIA
    # =========================================================================
    mongo_document_id: str
    neo4j_node_id: str  # FASE 4 - Para consultas temporales
    neo4j_persist_stats: Dict[str, Any]  # FASE 4 - Estadísticas de persistencia Neo4j
    persisted_at: str
    
    # =========================================================================
    # DEPRECATED - Mantener por compatibilidad pero NO USAR
    # =========================================================================
    fused_products: List[Dict[str, Any]]
    fusion_metrics: Dict[str, Any]
    purchase_classification: List[Dict[str, Any]]
    purchase_summary: Dict[str, Any]
    opportunities: List[Dict[str, Any]]
    positive_aspects: List[Dict[str, Any]]
    opportunity_score: Dict[str, Any]


# ============================================================================
# ESTADO INICIAL FACTORY (ACTUALIZADO)
# ============================================================================

def create_initial_state(
    session_id: str,
    video_path: Optional[str] = None,
    audio_path: Optional[str] = None,
    location_id: Optional[str] = None,
    session_type: str = "counter_station",
    sync_timestamp: Optional[int] = None,
    gps: Optional[Dict[str, float]] = None,
    frames_data: Optional[List[Dict[str, Any]]] = None,
) -> FusionPipelineState:
    """
    Crea el estado inicial para el pipeline MicIA.
    
    Args:
        session_id: ID único de la sesión
        video_path: DEPRECATED - Ruta del video en MinIO
        audio_path: Ruta del audio en MinIO
        location_id: ID de ubicación (para counter_station)
        session_type: Tipo de sesión
        sync_timestamp: Timestamp de sincronización
        gps: Coordenadas GPS (para bodycam)
        frames_data: NUEVO - Lista de frames del APK
        
    Returns:
        Estado inicial tipado
    """
    return FusionPipelineState(
        # Base
        session_id=session_id,
        status="pending",
        current_stage="initialized",
        started_at=datetime.utcnow().isoformat(),
        errors=[],
        warnings=[],
        retry_counts={},
        
        # Paths
        video_path=video_path or "",
        audio_path=audio_path or "",
        
        # Session info
        location_id=location_id or "",
        session_type=session_type,
        sync_timestamp=sync_timestamp or int(datetime.utcnow().timestamp() * 1000),
        gps=gps,
        
        # Frames del APK (FASE 3: campos adicionales)
        frames_data=frames_data or [],
        frames=[],
        frames_count=0,
        frames_from_minio=0,
        frames_from_local=0,
        
        # YOLO (FASE 3: stats mejoradas)
        yolo_detections=[],
        yolo_stats={},
        yolo_retry_count=0,
        
        # CLIP
        clip_embeddings=[],
        clip_stats={},
        
        # Product Match (Milvus)
        detected_products=[],
        product_match_stats={},
        
        # FASE 3: Gemini analysis
        gemini_analysis=[],
        gemini_stats={},
        
        # FASE 3: Video pipeline metrics
        video_pipeline_metrics={},
        video_cleanup_completed=False,
        files_cleaned=0,
        
        # Audio
        conversations=[],
        transcription_segments=[],
        
        # Timestamping (FASE 4)
        unified_timeline=[],
        correlation_metrics={},
        timestamping_stats={},
        
        # Neo4j (FASE 4)
        neo4j_persist_stats={},
        
        # DEPRECATED - Inicializar vacíos por compatibilidad
        video_products_raw=[],
        video_actions_raw=[],
        fused_products=[],
        purchase_classification=[],
        opportunities=[],
        positive_aspects=[],
    )


# ============================================================================
# HELPERS DE ESTADO
# ============================================================================

def update_state_stage(state: FusionPipelineState, stage: str) -> FusionPipelineState:
    """Actualiza el stage actual del estado"""
    return {
        **state,
        "current_stage": stage,
    }


def add_error_to_state(
    state: FusionPipelineState,
    error: str,
    stage: str,
    details: Optional[Dict] = None,
) -> FusionPipelineState:
    """Agrega un error al estado"""
    errors = state.get("errors", [])
    errors.append({
        "error": error,
        "stage": stage,
        "timestamp": datetime.utcnow().isoformat(),
        "details": details or {},
    })
    return {
        **state,
        "errors": errors,
    }


def add_warning_to_state(
    state: FusionPipelineState,
    warning: str,
) -> FusionPipelineState:
    """Agrega un warning al estado"""
    warnings = state.get("warnings", [])
    warnings.append(warning)
    return {
        **state,
        "warnings": warnings,
    }


def increment_retry_count(
    state: FusionPipelineState,
    node_name: str,
) -> FusionPipelineState:
    """Incrementa el contador de reintentos para un nodo (patrón AWS)"""
    retry_counts = state.get("retry_counts", {})
    retry_counts[node_name] = retry_counts.get(node_name, 0) + 1
    return {
        **state,
        "retry_counts": retry_counts,
    }


def get_retry_count(state: FusionPipelineState, node_name: str) -> int:
    """Obtiene el contador de reintentos para un nodo"""
    return state.get("retry_counts", {}).get(node_name, 0)


def mark_state_completed(state: FusionPipelineState) -> FusionPipelineState:
    """Marca el estado como completado"""
    return {
        **state,
        "status": "completed",
        "completed_at": datetime.utcnow().isoformat(),
    }


def mark_state_failed(state: FusionPipelineState, reason: str) -> FusionPipelineState:
    """Marca el estado como fallido"""
    return {
        **state,
        "status": "failed",
        "completed_at": datetime.utcnow().isoformat(),
        "failure_reason": reason,
    }


# ============================================================================
# ALIASES PARA RETROCOMPATIBILIDAD
# ============================================================================

# Alias para código legacy que usa el nombre antiguo
FarmamiaProcessingState = FusionPipelineState
MicIAProcessingState = FusionPipelineState


@dataclass
class PipelineMetrics:
    """Métricas de rendimiento del pipeline"""
    node_times: Dict[str, float] = field(default_factory=dict)
    
    def start_node(self, node_name: str):
        """Marca el inicio de un nodo"""
        import time
        self.node_times[f"{node_name}_start"] = time.time()
    
    def end_node(self, node_name: str):
        """Marca el fin de un nodo"""
        import time
        self.node_times[f"{node_name}_end"] = time.time()
    
    def get_node_duration(self, node_name: str) -> float:
        """Obtiene la duración de un nodo en segundos"""
        start = self.node_times.get(f"{node_name}_start", 0)
        end = self.node_times.get(f"{node_name}_end", 0)
        return end - start if start and end else 0


def get_file_size_mb(filepath: str) -> float:
    """Obtiene el tamaño de un archivo en MB"""
    import os
    if os.path.exists(filepath):
        return os.path.getsize(filepath) / (1024 * 1024)
    return 0.0


def estimate_tokens(text: str, chars_per_token: float = 4.0) -> int:
    """
    Estima el número de tokens en un texto.
    
    Usa una aproximación simple basada en caracteres.
    Para español/inglés, ~4 caracteres por token es una buena aproximación.
    
    Args:
        text: El texto a estimar
        chars_per_token: Caracteres promedio por token (default: 4.0)
    
    Returns:
        Número estimado de tokens
    """
    if not text:
        return 0
    return int(len(text) / chars_per_token)
