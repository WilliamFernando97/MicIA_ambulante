from fastapi import FastAPI
from fastapi.security import HTTPBearer, HTTPDigest, HTTPAuthorizationCredentials
from fastapi.openapi.utils import get_openapi
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
from app.services.auth_service.router import router as auth_router
from app.services.speech_to_text_service.router import router as speech_to_text_router
from app.services.text_to_speech.router import router as text_to_speech_router
from app.services.llama_service.router import router as llama_router
from app.services.client_service.router import router as client_router

# Nuevos routers para Fusion Pipeline
from app.api.sessions.router import router as sessions_router
from app.api.charts.router import router as charts_router
from app.api.decrypt.router import router as decrypt_router
# FASE 5: Dashboard y Gráficos - Nuevos routers
from app.api.timeline.router import router as timeline_router
from app.api.neo4j.router import router as neo4j_router
from app.api.chat.router import router as chat_router
from app.utils.logging_config import setup_logging
from fastapi.middleware.cors import CORSMiddleware
from app.middleware import RangeHeaderProtectionMiddleware
from app.utils.config import settings
import sentry_sdk
from sentry_sdk.integrations.asgi import SentryAsgiMiddleware
from app.services.auth_service.self_auth import SelfAuthUserService
from app.services.auth_service.models import AuthorizedUser
from app.shared.milvus.milvus_sdk_service import MilvusService
from app.shared.embeddings.embeddings_service import EmbeddingsService
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from pymongo import MongoClient
import sqlite3
from langgraph.checkpoint.memory import MemorySaver

# Configurar logging
setup_logging()

app = FastAPI(
    title="Microservicio Orquestador  de servicios de Inteligencia Artificial",
    description="Microservicio que orquesta todos los servicios de inteligencia artificial implementado por Telconet S.A.",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware de protección contra DoS via Range header (GHSA-7f5h-v6xp-fcq8)
app.add_middleware(RangeHeaderProtectionMiddleware)

if settings.sentry_dsn and "://" in settings.sentry_dsn:
    sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=1.0)
    app.add_middleware(SentryAsgiMiddleware)

# def startup_event():
#     # Inicializa la base de datos si es necesario
#     pass

# app.add_event_handler("startup", startup_event)

# @app.on_event("startup")
# async def on_startup():
#     # Inicializar la base de datos
#     auth_data: AuthorizedUser = await SelfAuthUserService.get_auth_user()
#     client_info = auth_data.client_info
#     llama_resource = next(
#         (res for res in client_info.get("appResources", []) if res["name"] == "LLama"),
#         None
#     )
#     print(f"Conectando al servidor Llama: {llama_resource['host']} con modelo {llama_resource['serverName']}")
#     app.state.llama_client = ChatNVIDIA(
#         model=llama_resource["serverName"],
#         base_url=llama_resource["host"].replace("/v1", ""),
#         temperature=0.0
#     )
    
#     embedding_resource = next(
#         (res for res in client_info.get("appResources", []) if res["name"] == "Embedding Server"),
#         None
#     )
#     app.state.embedding_service = EmbeddingsService(
#         url=embedding_resource["host"],
#         model_name=embedding_resource["serverName"]
#     )
    
#     mongo_resource = next(
#         (res for res in client_info.get("appResources", []) if res["name"] == "Mongo DB"),
#         None
#     )
#     mongo_client = MongoClient(f"mongodb://{mongo_resource['user']}:{mongo_resource['password']}@{mongo_resource['host']}/{mongo_resource['dbName']}?authSource=admin")
#     mongo_client = mongo_client.get_default_database()
#     app.state.mongo_client = mongo_client

# Incluye el router para `auth_service`
app.include_router(auth_router, prefix="/auth")

# Incluye el router para `langgraph service`
app.include_router(client_router)

# Incluye el router para `llama_service`
app.include_router(llama_router, prefix="/llama")

# Incluye el router para `whisper x service`
app.include_router(speech_to_text_router, prefix="/stt")

# Incluye el router para `riva service`
app.include_router(text_to_speech_router, prefix="/riva")

# Incluye routers de Fusion Pipeline
app.include_router(sessions_router)  # /api/sessions
app.include_router(charts_router)    # /api/charts
app.include_router(decrypt_router)   # /api/decrypt
# FASE 5: Dashboard y Gráficos
app.include_router(timeline_router)  # /api/timeline
app.include_router(neo4j_router)     # /api/neo4j
app.include_router(chat_router)      # /api/chat

# ============================================================================
# FASE 5: Static Files - Dashboard Web
# ============================================================================

# Path to static files
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static", "dashboard")

# Mount static files for dashboard
if os.path.exists(STATIC_DIR):
    app.mount("/dashboard/static", StaticFiles(directory=STATIC_DIR), name="dashboard-static")

# ============================================================================
# Health Check Endpoint
# ============================================================================
@app.get("/health")
async def health_check():
    """
    Health check endpoint para verificar que el servicio está funcionando.
    Usado por Docker healthcheck y load balancers.
    """
    return {
        "status": "healthy",
        "service": "bl-api",
        "version": "2.0.0"
    }


@app.get("/")
async def root():
    """Root endpoint con información del servicio"""
    return {
        "service": "MicIA Multimodal BL-API",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "dashboard": "/dashboard",
            "api": {
                "sessions": "/api/sessions",
                "charts": "/api/charts",
                "timeline": "/api/timeline",
                "neo4j": "/api/neo4j",
                "chat": "/api/chat"
            }
        }
    }


# Dashboard route
@app.get("/dashboard", include_in_schema=False)
@app.get("/dashboard/", include_in_schema=False)
async def serve_dashboard():
    """Sirve el dashboard web de MicIA Multimodal"""
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(
            index_path,
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
    return {"error": "Dashboard not found", "path": STATIC_DIR}


from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

class NoCacheStaticMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/dashboard/static"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

app.add_middleware(NoCacheStaticMiddleware)