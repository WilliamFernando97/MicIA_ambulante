"""
Main FastAPI application for Auth Service.
Handles user authentication, JWT token management, and RBAC.
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import logging
import time
from typing import Dict, Any

from .config import settings
from .logging_config import setup_logging
from .database import db
from .routes import auth_router

# Setup structured JSON logging
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info(
        f"Starting {settings.SERVICE_NAME} v{settings.SERVICE_VERSION} "
        f"(environment: {settings.ENVIRONMENT})"
    )
    
    # Verify database connection
    health = db.health_check()
    if health["status"] == "healthy":
        logger.info("Database connection verified")
    else:
        logger.error(f"Database connection failed: {health.get('error')}")
    
    yield
    
    # Shutdown
    logger.info(f"Shutting down {settings.SERVICE_NAME}")
    db.close()


# Create FastAPI application
app = FastAPI(
    title="Auth Service",
    description="Authentication and authorization service for VLLM-GraphQuery system",
    version=settings.SERVICE_VERSION,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan
)


# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"]
)


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Log all incoming requests with timing information.
    """
    start_time = time.time()
    
    # Generate request ID (in production, use UUID or from header)
    request_id = f"{int(start_time * 1000)}"
    
    # Log request
    logger.info(
        f"Request started: method={request.method}, path={request.url.path}, "
        f"request_id={request_id}"
    )
    
    # Process request
    try:
        response = await call_next(request)
        
        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000
        
        # Log response
        logger.info(
            f"Request completed: method={request.method}, path={request.url.path}, "
            f"status_code={response.status_code}, duration_ms={duration_ms:.2f}, "
            f"request_id={request_id}"
        )
        
        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        
        return response
    
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            f"Request failed: method={request.method}, path={request.url.path}, "
            f"error={str(e)}, duration_ms={duration_ms:.2f}, request_id={request_id}",
            exc_info=True
        )
        raise


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Handle request validation errors.
    """
    logger.warning(
        f"Validation error: path={request.url.path}, errors={exc.errors()}"
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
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
        f"Unexpected error: path={request.url.path}, error={str(exc)}",
        exc_info=True
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected error occurred"
        }
    )


# Health check endpoint
@app.get(
    "/health",
    tags=["Health"],
    summary="Health check",
    description="Check service health and database connectivity"
)
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint.
    
    Returns:
        Service health status and database connectivity
    """
    # Check database connection
    db_health = db.health_check()
    
    # Determine overall health
    is_healthy = db_health["status"] == "healthy"
    
    response = {
        "status": "healthy" if is_healthy else "unhealthy",
        "service": settings.SERVICE_NAME,
        "version": settings.SERVICE_VERSION,
        "environment": settings.ENVIRONMENT,
        "checks": {
            "database": db_health
        }
    }
    
    if is_healthy:
        logger.debug("Health check passed")
        return response
    else:
        logger.warning(f"Health check failed: {response}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=response
        )


# Root endpoint
@app.get(
    "/",
    tags=["Root"],
    summary="Service information",
    description="Get basic service information"
)
async def root() -> Dict[str, str]:
    """
    Root endpoint with service information.
    """
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.SERVICE_VERSION,
        "status": "running",
        "docs": "/docs" if settings.DEBUG else "disabled"
    }


# Include routers
app.include_router(auth_router)


# Log application startup
logger.info(
    f"{settings.SERVICE_NAME} initialized: "
    f"version={settings.SERVICE_VERSION}, "
    f"environment={settings.ENVIRONMENT}, "
    f"debug={settings.DEBUG}"
)

