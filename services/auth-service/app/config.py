"""
Configuration module for Auth Service.
Loads environment variables and provides configuration settings.
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    """
    
    # General
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    
    # PostgreSQL Database
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "vllm_graphquery"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "changeme_postgres_password"
    POSTGRES_MAX_CONNECTIONS: int = 100
    
    # JWT Configuration
    JWT_SECRET_KEY: str = "changeme_jwt_secret_key_min_32_characters_long"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # CORS Configuration
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"
    CORS_ALLOW_CREDENTIALS: bool = True
    
    # Service Configuration
    SERVICE_NAME: str = "auth-service"
    SERVICE_VERSION: str = "1.0.0"
    
    @property
    def database_url(self) -> str:
        """
        Construct PostgreSQL connection URL.
        """
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )
    
    @property
    def cors_origins_list(self) -> list[str]:
        """
        Parse CORS origins from comma-separated string.
        """
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()

