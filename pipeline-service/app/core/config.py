"""
Configuración del Pipeline Service
"""
import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Configuración del servicio de pipeline"""
    
    # Servicio
    service_name: str = "pipeline-service-farmamia"
    service_version: str = "1.0.0"
    debug: bool = False
    
    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8001
    
    # Redis para gestión de jobs (opcional)
    redis_url: Optional[str] = None
    
    # MongoDB para persistir resultados
    mongo_uri: str = os.getenv(
        "MONGO_URI", 
        "mongodb://development:development@ear-farmamia-mongodb.ear-farmamia:27017/development?authSource=admin"
    )
    mongo_db: str = os.getenv("MONGO_DB", "development")
    
    # Paths base (para importar config y graph)
    project_root: str = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    
    # Límites de concurrencia
    max_concurrent_jobs: int = 2
    job_timeout_seconds: int = 3600  # 1 hora máximo por job
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

