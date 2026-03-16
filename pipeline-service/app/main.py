"""
Pipeline Service - Farmamia
Microservicio independiente para ejecutar el pipeline de análisis LangGraph

Este servicio incluye copias locales de graph/ y config/ para ser completamente autónomo.
"""
import os
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.api.routes import router as pipeline_router
from app.core.config import settings
from app.jobs.manager import job_manager

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager del servicio"""
    # Startup
    logger.info(f"🚀 Iniciando {settings.service_name} v{settings.service_version}")
    logger.info(f"🔧 Max concurrent jobs: {settings.max_concurrent_jobs}")
    
    # Verificar que los módulos del pipeline están disponibles (copias locales)
    try:
        from graph.farmamia_graph import build_netlife_graph
        from config.farmamia_config import FARMAMIA_CONFIG
        logger.info("✅ Módulos del pipeline cargados correctamente (copias locales)")
    except ImportError as e:
        logger.error(f"❌ Error cargando módulos del pipeline: {e}")
        logger.error("   Las carpetas 'graph' y 'config' deben estar en pipeline-service/")
    
    yield
    
    # Shutdown
    logger.info(f"👋 Deteniendo {settings.service_name}")
    # Limpiar jobs antiguos
    job_manager.cleanup_old_jobs(max_age_hours=1)


app = FastAPI(
    title="Pipeline Service - Farmamia",
    description="""
## Microservicio de Pipeline de Análisis

Este servicio ejecuta el pipeline de análisis de audios de Farmamia usando LangGraph.

### Flujo del Pipeline:
1. **Download**: Descarga archivos de audio desde SFTP
2. **Transcription**: Transcribe audio usando WhisperX
3. **Conversation Separator**: Separa conversaciones individuales
4. **Analysis**: Analiza KPIs usando LLM + Milvus RAG
5. **Output**: Genera archivos CSV/XLSX
6. **Visualizations**: Genera gráficos y reporte PDF (opcional)

### Uso:
1. Inicie un job con `POST /pipeline/execute`
2. Consulte el estado con `GET /pipeline/status/{job_id}`
3. Obtenga resultados con `GET /pipeline/results/{job_id}`
    """,
    version=settings.service_version,
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir router del pipeline
app.include_router(pipeline_router)


@app.get("/", tags=["Root"])
async def root():
    """Endpoint raíz con información del servicio"""
    return {
        "service": settings.service_name,
        "version": settings.service_version,
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "execute": "POST /pipeline/execute",
            "status": "GET /pipeline/status/{job_id}",
            "results": "GET /pipeline/results/{job_id}",
            "jobs": "GET /pipeline/jobs",
            "health": "GET /pipeline/health"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug
    )

