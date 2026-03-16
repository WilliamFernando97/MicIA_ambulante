from typing import Optional
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Configuración del cliente (requeridas)
    client_name: str = "farmamia"
    general_api_host: str = "http://localhost:8000"
    client_uuid: str = "default-client-uuid"
    user_uuid_id: str = "default-user-uuid"
    client_username: str = "admin"
    client_password: str = "admin123"
    
    # Seguridad (requeridas)
    fernet_key: str = "development-fernet-key-change-in-production"
    jwt_key: str = "development-jwt-key-change-in-production"
    jwt_pool_sessions: int = 100
    
    # API Keys (requeridas)
    hf_hub_offline: int = 1
    openai_api_key: str = "dummy-key"
    tavily_api_key: str = "dummy-key"
    
    # Servicios opcionales (con defaults)
    langsmith_tracing: bool = False
    langsmith_endpoint: Optional[str] = None
    langsmith_api_key: Optional[str] = None
    langsmith_project: Optional[str] = None
    sentry_dsn: Optional[str] = None
    decrypt_service_host: Optional[str] = None
    decrypt_service_route: Optional[str] = None

    class Config:
        env_file = ".env"

# Instancia de configuración
settings = Settings()