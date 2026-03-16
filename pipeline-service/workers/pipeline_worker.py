"""
Pipeline Worker

Worker que escucha la cola de Redis y ejecuta el pipeline de fusión
para cada job recibido.
"""

import os
import json
import asyncio
import logging
from datetime import datetime
from typing import Optional, Dict, Any

import redis
from pymongo import MongoClient

from graph.farmamia_fusion_graph import run_fusion_pipeline
from graph.state import FusionPipelineState

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
QUEUE_NAME = os.getenv("PIPELINE_QUEUE_NAME", "pipeline_jobs")
RESULTS_QUEUE = os.getenv("RESULTS_QUEUE_NAME", "pipeline_results")
WORKER_ID = os.getenv("WORKER_ID", f"worker-{os.getpid()}")
MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", "2"))
JOB_TIMEOUT_SECONDS = int(os.getenv("JOB_TIMEOUT_SECONDS", "3600"))
MONGO_URI = os.getenv("MONGO_URI", "mongodb://development:development@mongodb:27017/development?authSource=admin")
MONGO_DB = os.getenv("MONGO_DB", "development")


def update_session_status_in_mongo(
    session_id: str,
    status: str,
    stage: Optional[str] = None,
    progress: Optional[int] = None,
    error: Optional[str] = None,
):
    """Actualiza el documento de sesión que consume el dashboard."""
    try:
        now = datetime.utcnow()
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        db = client[MONGO_DB]

        update_fields: Dict[str, Any] = {
            "status": status,
            "updated_at": now,
        }
        if stage:
            update_fields["current_stage"] = stage
        if progress is not None:
            update_fields["progress"] = progress
        if error is not None:
            update_fields["error"] = error
        elif status == "completed":
            update_fields["error"] = None

        if status in {"completed", "failed"}:
            update_fields["completed_at"] = now

        db["sessions"].update_one({"_id": session_id}, {"$set": update_fields})
        client.close()
    except Exception as exc:
        logger.warning(f"No se pudo actualizar session {session_id} en MongoDB: {exc}")


# ============================================================================
# REDIS CLIENT
# ============================================================================

class RedisClient:
    """Cliente Redis para el worker"""
    
    def __init__(self):
        self.client = redis.from_url(REDIS_URL, decode_responses=True)
        self._connected = False
    
    def connect(self) -> bool:
        """Verifica conexión a Redis"""
        try:
            self.client.ping()
            self._connected = True
            logger.info(f"✅ Conectado a Redis: {REDIS_URL}")
            return True
        except Exception as e:
            logger.error(f"❌ Error conectando a Redis: {e}")
            return False
    
    def get_job(self, timeout: int = 5) -> Optional[Dict[str, Any]]:
        """
        Obtiene el siguiente job de la cola (blocking).
        
        Args:
            timeout: Tiempo máximo de espera en segundos
            
        Returns:
            Job dict o None si no hay jobs
        """
        try:
            result = self.client.blpop(QUEUE_NAME, timeout=timeout)
            if result:
                _, job_json = result
                return json.loads(job_json)
            return None
        except Exception as e:
            logger.error(f"Error obteniendo job: {e}")
            return None
    
    def publish_result(self, session_id: str, result: Dict[str, Any]):
        """Publica el resultado del procesamiento"""
        try:
            self.client.rpush(RESULTS_QUEUE, json.dumps({
                "session_id": session_id,
                "worker_id": WORKER_ID,
                "result": result,
                "timestamp": datetime.utcnow().isoformat(),
            }))
        except Exception as e:
            logger.error(f"Error publicando resultado: {e}")
    
    def publish_progress(self, session_id: str, stage: str, progress: int):
        """Publica progreso del procesamiento"""
        try:
            self.client.publish(f"progress:{session_id}", json.dumps({
                "stage": stage,
                "progress": progress,
                "worker_id": WORKER_ID,
                "timestamp": datetime.utcnow().isoformat(),
            }))
        except Exception:
            pass  # No es crítico si falla el progress update
    
    def update_session_status(self, session_id: str, status: str, stage: str = None):
        """Actualiza el status de una sesión en Redis"""
        try:
            key = f"session:{session_id}:status"
            data = {
                "status": status,
                "worker_id": WORKER_ID,
                "updated_at": datetime.utcnow().isoformat(),
            }
            if stage:
                data["current_stage"] = stage
            self.client.hset(key, mapping=data)
            self.client.expire(key, 86400)  # 24 horas TTL
        except Exception as e:
            logger.warning(f"Error actualizando status en Redis: {e}")


# ============================================================================
# WORKER CLASS
# ============================================================================

class PipelineWorker:
    """
    Worker que procesa jobs del pipeline.
    
    Escucha la cola de Redis y ejecuta el pipeline de fusión
    para cada job recibido.
    """
    
    def __init__(self):
        self.redis = RedisClient()
        self.running = False
        self.current_jobs: Dict[str, asyncio.Task] = {}
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENT_JOBS)
    
    async def start(self):
        """Inicia el worker"""
        logger.info(f"🚀 Iniciando Pipeline Worker: {WORKER_ID}")
        logger.info(f"   Cola: {QUEUE_NAME}")
        logger.info(f"   Max concurrent jobs: {MAX_CONCURRENT_JOBS}")
        logger.info(f"   Timeout: {JOB_TIMEOUT_SECONDS}s")
        
        if not self.redis.connect():
            logger.error("No se pudo conectar a Redis. Abortando.")
            return
        
        self.running = True
        
        while self.running:
            try:
                # Obtener siguiente job en un thread separado para no bloquear
                # el event loop de asyncio (blpop es bloqueante síncrono)
                job = await asyncio.to_thread(self.redis.get_job, 5)
                
                if job:
                    session_id = job.get("session_id", "unknown")
                    logger.info(f"📥 Job recibido de la cola: {session_id}")
                    # Procesar job de forma asíncrona
                    task = asyncio.create_task(self._process_job_with_semaphore(job))
                    self.current_jobs[session_id] = task
                    task.add_done_callback(lambda t, sid=session_id: self.current_jobs.pop(sid, None))
                    
            except KeyboardInterrupt:
                logger.info("Recibido SIGINT, deteniendo worker...")
                self.running = False
                break
                
            except Exception as e:
                logger.error(f"Error en loop principal: {e}")
                await asyncio.sleep(1)
        
        # Esperar jobs en progreso
        if self.current_jobs:
            logger.info(f"Esperando {len(self.current_jobs)} jobs en progreso...")
            await asyncio.gather(*self.current_jobs.values(), return_exceptions=True)
        
        logger.info("Worker detenido.")
    
    async def _process_job_with_semaphore(self, job: Dict[str, Any]):
        """Procesa un job respetando el límite de concurrencia"""
        async with self.semaphore:
            await self._process_job(job)
    
    async def _process_job(self, job: Dict[str, Any]):
        """
        Procesa un job individual.
        
        Job format:
        {
            "session_id": "sess_xxx",
            "type": "audio_video_fusion",
            "video_path": "...",
            "audio_path": "...",
            "sync_timestamp": 123456,
            "location_id": "farmacia_centro_caja3"
        }
        """
        session_id = job.get("session_id")
        job_type = job.get("type", "audio_video_fusion")
        
        logger.info(f"📋 Procesando job: {session_id} (tipo: {job_type})")
        
        start_time = datetime.now()
        
        try:
            # Actualizar status a processing
            self.redis.update_session_status(session_id, "processing", "started")
            update_session_status_in_mongo(session_id, "processing", "started", progress=5)
            
            # Ejecutar pipeline
            final_state = await asyncio.wait_for(
                run_fusion_pipeline(
                    session_id=session_id,
                    frames_data=job.get("frames_data"),
                    audio_path=job.get("audio_path"),
                    location_id=job.get("location_id"),
                    session_type=job.get("session_type", "counter_station"),
                    sync_timestamp=job.get("sync_timestamp"),
                ),
                timeout=JOB_TIMEOUT_SECONDS,
            )
            
            # Calcular tiempo
            processing_time_sec = (datetime.now() - start_time).total_seconds()
            
            # Determinar resultado
            if final_state.get("status") == "completed":
                logger.info(
                    f"✅ Job completado: {session_id} "
                    f"({processing_time_sec:.1f}s)"
                )
                self.redis.update_session_status(session_id, "completed")
                update_session_status_in_mongo(
                    session_id,
                    "completed",
                    final_state.get("current_stage", "finished"),
                    progress=100,
                )
                
                # Publicar resultado
                self.redis.publish_result(session_id, {
                    "status": "completed",
                    "processing_time_sec": processing_time_sec,
                    "metrics": final_state.get("fusion_metrics", {}),
                })
                
            else:
                error = final_state.get("failure_reason", "Unknown error")
                logger.error(f"❌ Job fallido: {session_id} - {error}")
                self.redis.update_session_status(session_id, "failed")
                update_session_status_in_mongo(
                    session_id,
                    "failed",
                    final_state.get("current_stage", "failed"),
                    progress=100,
                    error=error,
                )
                
                self.redis.publish_result(session_id, {
                    "status": "failed",
                    "error": error,
                    "processing_time_sec": processing_time_sec,
                })
                
        except asyncio.TimeoutError:
            logger.error(f"⏰ Job timeout: {session_id} (>{JOB_TIMEOUT_SECONDS}s)")
            self.redis.update_session_status(session_id, "failed")
            update_session_status_in_mongo(
                session_id,
                "failed",
                "timeout",
                progress=100,
                error=f"Timeout after {JOB_TIMEOUT_SECONDS}s",
            )
            self.redis.publish_result(session_id, {
                "status": "failed",
                "error": f"Timeout after {JOB_TIMEOUT_SECONDS}s",
            })
            
        except Exception as e:
            logger.error(f"❌ Error procesando job {session_id}: {str(e)}")
            self.redis.update_session_status(session_id, "failed")
            update_session_status_in_mongo(
                session_id,
                "failed",
                "worker_error",
                progress=100,
                error=str(e),
            )
            self.redis.publish_result(session_id, {
                "status": "failed",
                "error": str(e),
            })
    
    def stop(self):
        """Detiene el worker"""
        logger.info("Deteniendo worker...")
        self.running = False


# ============================================================================
# ENTRY POINT
# ============================================================================

async def main():
    """Entry point del worker"""
    # Configurar logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    
    worker = PipelineWorker()
    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())

