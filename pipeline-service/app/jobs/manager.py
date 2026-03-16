"""
Gestor de Jobs del Pipeline
Maneja el ciclo de vida de los jobs de ejecución del pipeline
"""
import uuid
import asyncio
import logging
from datetime import datetime
from typing import Dict, Optional, List
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from app.api.models import (
    JobStatus, 
    JobStatusResponse, 
    NodeProgress,
    JobResultResponse
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class JobInfo:
    """Información de un job individual"""
    
    def __init__(self, job_id: str, params: dict):
        self.job_id = job_id
        self.params = params
        self.status = JobStatus.PENDING
        self.current_node: Optional[str] = None
        self.progress_percent: float = 0.0
        
        self.created_at = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        
        self.nodes_progress: Dict[str, NodeProgress] = {}
        self.logs: List[str] = []
        self.errors: List[str] = []
        self.metrics: Optional[dict] = None
        self.result: Optional[dict] = None
        
        # Task de asyncio
        self.task: Optional[asyncio.Task] = None
    
    def add_log(self, message: str):
        """Agrega un log al job"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(f"[{timestamp}] {message}")
        # Mantener solo los últimos 100 logs en memoria
        if len(self.logs) > 100:
            self.logs = self.logs[-100:]
    
    def add_error(self, error: str):
        """Agrega un error al job"""
        self.errors.append(error)
        self.add_log(f"❌ ERROR: {error}")
    
    def start_node(self, node_name: str):
        """Marca inicio de un nodo"""
        self.current_node = node_name
        self.nodes_progress[node_name] = NodeProgress(
            name=node_name,
            status="running",
            started_at=datetime.now()
        )
        self.add_log(f"🔄 Iniciando nodo: {node_name}")
    
    def complete_node(self, node_name: str, success: bool = True, files_processed: int = 0):
        """Marca finalización de un nodo"""
        if node_name in self.nodes_progress:
            node = self.nodes_progress[node_name]
            node.status = "completed" if success else "failed"
            node.completed_at = datetime.now()
            if node.started_at:
                node.duration_seconds = (node.completed_at - node.started_at).total_seconds()
            node.files_processed = files_processed
            
            status_emoji = "✅" if success else "❌"
            self.add_log(f"{status_emoji} Nodo {node_name} completado en {node.duration_seconds:.2f}s")
    
    def to_status_response(self) -> JobStatusResponse:
        """Convierte a JobStatusResponse"""
        return JobStatusResponse(
            job_id=self.job_id,
            status=self.status,
            current_node=self.current_node,
            progress_percent=self.progress_percent,
            created_at=self.created_at,
            started_at=self.started_at,
            completed_at=self.completed_at,
            nodes_progress=list(self.nodes_progress.values()),
            recent_logs=self.logs[-20:],  # Últimos 20 logs
            errors=self.errors,
            metrics=self.metrics
        )
    
    def to_result_response(self) -> JobResultResponse:
        """Convierte a JobResultResponse (solo para jobs completados)"""
        metrics = self.metrics or {}
        return JobResultResponse(
            job_id=self.job_id,
            status=self.status,
            execution_summary=metrics.get("execution_summary", {}),
            node_performance=metrics.get("node_performance", {}),
            file_statistics=metrics.get("file_statistics", {}),
            token_statistics=metrics.get("token_statistics", {}),
            processing_statistics=metrics.get("processing_statistics", {}),
            output_files=self.result.get("output_files", []) if self.result else [],
            total_audio_files=metrics.get("processing_statistics", {}).get("total_audio_files", 0),
            total_transcriptions=metrics.get("processing_statistics", {}).get("total_transcriptions", 0),
            total_conversations=metrics.get("processing_statistics", {}).get("total_conversations", 0),
            total_analyses=metrics.get("processing_statistics", {}).get("total_analysis_results", 0),
            logs=self.logs,
            errors=self.errors
        )


class JobManager:
    """
    Gestor singleton de jobs del pipeline.
    Maneja la cola de jobs y su ejecución.
    """
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._initialized = True
        self.jobs: Dict[str, JobInfo] = {}
        self.executor = ThreadPoolExecutor(max_workers=settings.max_concurrent_jobs)
        self._jobs_lock = Lock()
        
        logger.info(f"JobManager inicializado con max_concurrent_jobs={settings.max_concurrent_jobs}")
    
    def create_job(self, params: dict) -> JobInfo:
        """Crea un nuevo job"""
        job_id = str(uuid.uuid4())[:8]  # ID corto para facilidad de uso
        
        with self._jobs_lock:
            job = JobInfo(job_id=job_id, params=params)
            self.jobs[job_id] = job
            
        logger.info(f"Job creado: {job_id}")
        return job
    
    def get_job(self, job_id: str) -> Optional[JobInfo]:
        """Obtiene un job por ID"""
        return self.jobs.get(job_id)
    
    def list_jobs(self, limit: int = 50) -> List[JobInfo]:
        """Lista los jobs más recientes"""
        with self._jobs_lock:
            sorted_jobs = sorted(
                self.jobs.values(), 
                key=lambda j: j.created_at, 
                reverse=True
            )
            return sorted_jobs[:limit]
    
    def get_active_jobs_count(self) -> int:
        """Cuenta los jobs activos (pending o running)"""
        with self._jobs_lock:
            return sum(
                1 for j in self.jobs.values() 
                if j.status in [JobStatus.PENDING, JobStatus.RUNNING]
            )
    
    def can_accept_job(self) -> bool:
        """Verifica si se puede aceptar un nuevo job"""
        return self.get_active_jobs_count() < settings.max_concurrent_jobs
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancela un job si está pendiente o en ejecución"""
        job = self.get_job(job_id)
        if not job:
            return False
        
        if job.status == JobStatus.PENDING:
            job.status = JobStatus.CANCELLED
            job.add_log("⛔ Job cancelado por el usuario")
            return True
        
        if job.status == JobStatus.RUNNING and job.task:
            job.task.cancel()
            job.status = JobStatus.CANCELLED
            job.add_log("⛔ Job cancelado por el usuario durante ejecución")
            return True
        
        return False
    
    def cleanup_old_jobs(self, max_age_hours: int = 24):
        """Limpia jobs antiguos completados"""
        cutoff = datetime.now()
        with self._jobs_lock:
            to_remove = [
                job_id for job_id, job in self.jobs.items()
                if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]
                and job.completed_at
                and (cutoff - job.completed_at).total_seconds() > max_age_hours * 3600
            ]
            for job_id in to_remove:
                del self.jobs[job_id]
                logger.info(f"Job {job_id} eliminado por antigüedad")


# Instancia global
job_manager = JobManager()

