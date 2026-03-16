"""
Rutas de la API del Pipeline Service
"""
import asyncio
import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Optional

from app.api.models import (
    PipelineExecuteRequest,
    PipelineExecuteResponse,
    JobStatusResponse,
    JobResultResponse,
    JobListResponse,
    HealthResponse,
    JobStatus
)
from app.jobs.manager import job_manager, JobInfo
from app.core.executor import pipeline_executor
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pipeline", tags=["Pipeline"])


async def _run_pipeline_job(job: JobInfo):
    """Función que ejecuta el pipeline en background"""
    try:
        await pipeline_executor.execute_async(job)
    except asyncio.CancelledError:
        logger.info(f"Job {job.job_id} cancelado")
    except Exception as e:
        logger.exception(f"Error en job {job.job_id}: {e}")
        job.status = JobStatus.FAILED
        job.add_error(str(e))


@router.post(
    "/execute",
    response_model=PipelineExecuteResponse,
    summary="Ejecutar pipeline de análisis",
    description="Inicia la ejecución del pipeline de análisis de audios en background"
)
async def execute_pipeline(
    request: PipelineExecuteRequest,
    background_tasks: BackgroundTasks
):
    """
    Inicia la ejecución del pipeline de análisis.
    
    El pipeline se ejecuta en background y retorna inmediatamente un job_id
    para consultar el estado posteriormente.
    
    **Flujo del pipeline:**
    1. Download: Descarga audios desde SFTP
    2. Transcription: Transcribe audios con WhisperX
    3. Conversation Separator: Separa conversaciones
    4. Analysis: Analiza KPIs con LLM + RAG
    5. Output: Genera CSV/XLSX
    6. Visualizations: Genera gráficos y PDF (opcional)
    """
    # Verificar capacidad
    if not job_manager.can_accept_job():
        raise HTTPException(
            status_code=503,
            detail=f"Servidor ocupado. Máximo {settings.max_concurrent_jobs} jobs concurrentes. Intente más tarde."
        )
    
    # Crear job
    job = job_manager.create_job(params=request.model_dump())
    
    # Iniciar ejecución en background
    background_tasks.add_task(_run_pipeline_job, job)
    
    logger.info(f"Pipeline iniciado: job_id={job.job_id}, params={request.model_dump()}")
    
    return PipelineExecuteResponse(
        job_id=job.job_id,
        status=JobStatus.PENDING,
        message=f"Pipeline iniciado. Consulte el estado en /pipeline/status/{job.job_id}",
        created_at=job.created_at
    )


@router.post(
    "/execute-sync",
    response_model=JobResultResponse,
    summary="Ejecutar pipeline de forma síncrona",
    description="Ejecuta el pipeline y espera a que termine (puede tardar varios minutos)"
)
async def execute_pipeline_sync(request: PipelineExecuteRequest):
    """
    Ejecuta el pipeline de forma síncrona.
    
    **⚠️ ADVERTENCIA:** Esta operación puede tardar varios minutos.
    Se recomienda usar `/pipeline/execute` para ejecución asíncrona.
    """
    if not job_manager.can_accept_job():
        raise HTTPException(
            status_code=503,
            detail="Servidor ocupado. Intente más tarde."
        )
    
    job = job_manager.create_job(params=request.model_dump())
    
    try:
        await pipeline_executor.execute_async(job)
        return job.to_result_response()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/status/{job_id}",
    response_model=JobStatusResponse,
    summary="Consultar estado de un job",
    description="Obtiene el estado actual de un job de pipeline"
)
async def get_job_status(job_id: str):
    """
    Consulta el estado de un job de pipeline.
    
    **Estados posibles:**
    - `pending`: En cola, esperando ejecución
    - `running`: En ejecución
    - `completed`: Completado exitosamente
    - `failed`: Fallido con errores
    - `cancelled`: Cancelado por el usuario
    """
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} no encontrado"
        )
    
    return job.to_status_response()


@router.get(
    "/results/{job_id}",
    response_model=JobResultResponse,
    summary="Obtener resultados de un job",
    description="Obtiene los resultados completos de un job completado"
)
async def get_job_results(job_id: str):
    """
    Obtiene los resultados de un job completado.
    
    Solo disponible cuando el job está en estado `completed`.
    """
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} no encontrado"
        )
    
    if job.status not in [JobStatus.COMPLETED, JobStatus.FAILED]:
        raise HTTPException(
            status_code=400,
            detail=f"Job {job_id} aún no ha terminado. Estado actual: {job.status}"
        )
    
    return job.to_result_response()


@router.delete(
    "/cancel/{job_id}",
    summary="Cancelar un job",
    description="Cancela un job pendiente o en ejecución"
)
async def cancel_job(job_id: str):
    """
    Cancela un job de pipeline.
    
    Solo se pueden cancelar jobs en estado `pending` o `running`.
    """
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} no encontrado"
        )
    
    if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
        raise HTTPException(
            status_code=400,
            detail=f"No se puede cancelar un job en estado {job.status}"
        )
    
    success = job_manager.cancel_job(job_id)
    if success:
        return {"message": f"Job {job_id} cancelado exitosamente"}
    else:
        raise HTTPException(status_code=500, detail="No se pudo cancelar el job")


@router.get(
    "/jobs",
    response_model=JobListResponse,
    summary="Listar jobs",
    description="Lista los jobs más recientes"
)
async def list_jobs(limit: int = 50):
    """
    Lista los jobs de pipeline más recientes.
    """
    jobs = job_manager.list_jobs(limit=limit)
    return JobListResponse(
        jobs=[j.to_status_response() for j in jobs],
        total=len(jobs)
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Verifica el estado del servicio"
)
async def health_check():
    """
    Health check del servicio de pipeline.
    """
    return HealthResponse(
        status="healthy",
        service=settings.service_name,
        version=settings.service_version,
        active_jobs=job_manager.get_active_jobs_count(),
        max_concurrent_jobs=settings.max_concurrent_jobs
    )

