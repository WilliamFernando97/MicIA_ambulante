"""
Main FastAPI application for VLLM Processor Service.
Provides health check endpoint for monitoring.
"""

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse
import logging
from datetime import datetime
import subprocess
import os

from .config import settings
from .logging_config import setup_logging
from .models.vllm_loader import get_model_loader
from .celery_app import celery_app
from .database import get_db

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="VLLM Processor Service",
    description="Video processing service with VLLM model for entity detection",
    version=settings.SERVICE_VERSION,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None
)


@app.on_event("startup")
async def startup_event():
    """
    Startup event handler.
    """
    logger.info(f"Starting {settings.SERVICE_NAME} v{settings.SERVICE_VERSION}")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"VLLM Model: {settings.VLLM_MODEL_NAME}")
    logger.info(f"Device: {settings.VLLM_DEVICE}")


@app.on_event("shutdown")
async def shutdown_event():
    """
    Shutdown event handler.
    """
    logger.info(f"Shutting down {settings.SERVICE_NAME}")


@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    """
    Health check endpoint.
    
    Verifies:
    - Service is running
    - Database connection
    - Celery connection
    - GPU availability (if CUDA device)
    - VLLM model status
    
    Returns:
        JSON response with health status
    """
    
    health_status = {
        "service": settings.SERVICE_NAME,
        "version": settings.SERVICE_VERSION,
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "checks": {}
    }
    
    overall_healthy = True
    
    # Check database connection
    try:
        db = get_db()
        db_health = db.health_check()
        health_status["checks"]["database"] = db_health
        
        if db_health.get("status") != "healthy":
            overall_healthy = False
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        overall_healthy = False
    
    # Check Celery connection
    try:
        celery_health = check_celery_connection()
        health_status["checks"]["celery"] = celery_health
        
        if celery_health.get("status") != "healthy":
            overall_healthy = False
    except Exception as e:
        logger.error(f"Celery health check failed: {e}")
        health_status["checks"]["celery"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        overall_healthy = False
    
    # Check GPU availability (if CUDA device)
    if settings.VLLM_DEVICE == "cuda":
        try:
            gpu_health = check_gpu_availability()
            health_status["checks"]["gpu"] = gpu_health
            
            if gpu_health.get("status") != "healthy":
                overall_healthy = False
        except Exception as e:
            logger.error(f"GPU health check failed: {e}")
            health_status["checks"]["gpu"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            overall_healthy = False
    else:
        health_status["checks"]["gpu"] = {
            "status": "not_applicable",
            "message": "CPU mode, GPU not required"
        }
    
    # Check VLLM model status
    try:
        model_health = check_model_status()
        health_status["checks"]["model"] = model_health
        
        if model_health.get("status") != "healthy":
            overall_healthy = False
    except Exception as e:
        logger.error(f"Model health check failed: {e}")
        health_status["checks"]["model"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        overall_healthy = False
    
    # Set overall status
    if not overall_healthy:
        health_status["status"] = "unhealthy"
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=health_status
        )
    
    return health_status


def check_celery_connection() -> dict:
    """
    Check Celery broker connection.
    
    Returns:
        Dictionary with Celery health status
    """
    
    try:
        # Ping Celery broker
        celery_app.control.inspect().ping()
        
        # Get active workers
        active_workers = celery_app.control.inspect().active()
        
        worker_count = len(active_workers) if active_workers else 0
        
        return {
            "status": "healthy",
            "broker": settings.CELERY_BROKER_URL.split("@")[-1] if "@" in settings.CELERY_BROKER_URL else settings.CELERY_BROKER_URL,
            "workers": worker_count
        }
    
    except Exception as e:
        logger.error(f"Celery connection check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }


def check_gpu_availability() -> dict:
    """
    Check GPU availability using nvidia-smi.
    
    Returns:
        Dictionary with GPU health status
    """
    
    try:
        # Run nvidia-smi command
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,name,memory.total,memory.used,memory.free,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode != 0:
            return {
                "status": "unhealthy",
                "error": "nvidia-smi command failed",
                "stderr": result.stderr
            }
        
        # Parse GPU information
        gpus = []
        for line in result.stdout.strip().split("\n"):
            if line:
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 6:
                    gpus.append({
                        "index": int(parts[0]),
                        "name": parts[1],
                        "memory_total_mb": int(parts[2]),
                        "memory_used_mb": int(parts[3]),
                        "memory_free_mb": int(parts[4]),
                        "utilization_percent": int(parts[5])
                    })
        
        if not gpus:
            return {
                "status": "unhealthy",
                "error": "No GPUs detected"
            }
        
        return {
            "status": "healthy",
            "gpus": gpus,
            "gpu_count": len(gpus)
        }
    
    except FileNotFoundError:
        return {
            "status": "unhealthy",
            "error": "nvidia-smi not found (NVIDIA drivers not installed)"
        }
    
    except subprocess.TimeoutExpired:
        return {
            "status": "unhealthy",
            "error": "nvidia-smi command timed out"
        }
    
    except Exception as e:
        logger.error(f"GPU availability check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }


def check_model_status() -> dict:
    """
    Check VLLM model loading status.
    
    Returns:
        Dictionary with model health status
    """
    
    try:
        model_loader = get_model_loader()
        
        # Check if model is loaded
        if model_loader.model is None:
            return {
                "status": "not_loaded",
                "message": "Model not loaded yet (will be loaded on first inference)",
                "model_name": settings.VLLM_MODEL_NAME,
                "device": settings.VLLM_DEVICE
            }
        
        # Get model info
        model_info = model_loader.get_model_info()
        
        return {
            "status": "healthy",
            "model_loaded": True,
            "model_name": model_info.get("model_name"),
            "device": model_info.get("device"),
            "gpu_memory": model_info.get("gpu_memory")
        }
    
    except Exception as e:
        logger.error(f"Model status check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }


@app.get("/", status_code=status.HTTP_200_OK)
async def root():
    """
    Root endpoint.
    
    Returns:
        Service information
    """
    
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.SERVICE_VERSION,
        "status": "running",
        "health_check": "/health"
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )

