"""
Main FastAPI application for Video Ingestion Service.
Handles video upload, storage, and queue management.
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import logging
import time

from .config import settings
from .logging_config import setup_logging
from .routes import videos_router
from .database import get_db
from .services.storage_service import check_s3_health
from .services.queue_service import check_redis_health

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    # Startup
    logger.info(f"Starting {settings.SERVICE_NAME} v{settings.SERVICE_VERSION}")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Debug mode: {settings.DEBUG}")
    
    # Verify database connection
    try:
        db = get_db()
        db_health = db.health_check()
        logger.info(f"Database connection: {db_health['status']}")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
    
    # Verify S3 connection
    try:
        s3_health = check_s3_health()
        logger.info(f"S3 connection: {s3_health['status']}")
    except Exception as e:
        logger.error(f"S3 connection failed: {e}")
    
    # Verify Redis connection
    try:
        redis_health = check_redis_health()
        logger.info(f"Redis connection: {redis_health['status']}")
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")
    
    yield
    
    # Shutdown
    logger.info(f"Shutting down {settings.SERVICE_NAME}")
    
    # Close database connections
    try:
        db = get_db()
        db.close()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error(f"Error closing database connections: {e}")


# Create FastAPI application
app = FastAPI(
    title="Video Ingestion Service",
    description="Handles video upload, validation, storage, and queue management for VLLM processing",
    version=settings.SERVICE_VERSION,
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Middleware to log all HTTP requests.
    """
    start_time = time.time()
    
    # Log request
    logger.info(
        f"Request started",
        extra={
            "method": request.method,
            "path": request.url.path,
            "client": request.client.host if request.client else None
        }
    )
    
    # Process request
    response = await call_next(request)
    
    # Calculate duration
    duration = time.time() - start_time
    
    # Log response
    logger.info(
        f"Request completed",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": round(duration * 1000, 2)
        }
    )
    
    return response


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Handle validation errors with detailed error messages.
    """
    logger.warning(
        f"Validation error",
        extra={
            "path": request.url.path,
            "errors": exc.errors()
        }
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Validation error",
            "errors": exc.errors()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """
    Handle unexpected exceptions.
    """
    logger.error(
        f"Unexpected error",
        extra={
            "path": request.url.path,
            "error": str(exc)
        },
        exc_info=True
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected error occurred"
        }
    )


# Include routers
app.include_router(videos_router)


# Health check endpoint
@app.get(
    "/health",
    tags=["health"],
    summary="Health check",
    description="Check the health status of the service and its dependencies"
)
async def health_check():
    """
    Health check endpoint.
    
    Returns:
    - **status**: Overall health status (healthy/unhealthy)
    - **service**: Service name and version
    - **timestamp**: Current timestamp
    - **checks**: Health status of dependencies (database, S3, Redis)
    """
    checks = {}
    overall_status = "healthy"
    
    # Check database
    try:
        db = get_db()
        db_health = db.health_check()
        checks["database"] = db_health
        if db_health["status"] != "healthy":
            overall_status = "unhealthy"
    except Exception as e:
        checks["database"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "unhealthy"
    
    # Check S3
    try:
        s3_health = check_s3_health()
        checks["s3"] = s3_health
        if s3_health["status"] != "healthy":
            overall_status = "unhealthy"
    except Exception as e:
        checks["s3"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "unhealthy"
    
    # Check Redis
    try:
        redis_health = check_redis_health()
        checks["redis"] = redis_health
        if redis_health["status"] != "healthy":
            overall_status = "unhealthy"
    except Exception as e:
        checks["redis"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "unhealthy"
    
    return {
        "status": overall_status,
        "service": {
            "name": settings.SERVICE_NAME,
            "version": settings.SERVICE_VERSION
        },
        "timestamp": time.time(),
        "checks": checks
    }


# Root endpoint
@app.get(
    "/",
    tags=["root"],
    summary="Root endpoint",
    description="Get service information"
)
async def root():
    """
    Root endpoint with service information.
    """
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.SERVICE_VERSION,
        "environment": settings.ENVIRONMENT,
        "status": "running"
    }

