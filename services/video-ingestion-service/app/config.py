"""
Configuration module for Video Ingestion Service.
Loads environment variables and provides configuration settings.
"""

from pydantic_settings import BaseSettings
from typing import List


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
    
    # MinIO/S3 Storage
    S3_ENDPOINT: str = "http://minio:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "bodycam-videos"
    S3_REGION: str = "us-east-1"
    S3_USE_SSL: bool = False
    
    # Redis Queue
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""
    REDIS_QUEUE_NAME: str = "video_processing_queue"
    
    # Video Processing Configuration
    VIDEO_MAX_SIZE_MB: int = 500
    VIDEO_ALLOWED_FORMATS: List[str] = ["mp4", "mov", "avi", "mkv"]
    VIDEO_ALLOWED_MIME_TYPES: List[str] = [
        "video/mp4",
        "video/quicktime",
        "video/x-msvideo",
        "video/x-matroska"
    ]
    
    # JWT Configuration (for token validation)
    JWT_SECRET_KEY: str = "changeme_jwt_secret_key_min_32_characters_long"
    JWT_ALGORITHM: str = "HS256"
    
    # Auth Service URL (for token validation)
    AUTH_SERVICE_URL: str = "http://auth-service:8000"
    
    # CORS Configuration
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"
    CORS_ALLOW_CREDENTIALS: bool = True
    
    # Service Configuration
    SERVICE_NAME: str = "video-ingestion-service"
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
    def redis_url(self) -> str:
        """
        Construct Redis connection URL.
        """
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    @property
    def cors_origins_list(self) -> List[str]:
        """
        Parse CORS origins from comma-separated string.
        """
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    @property
    def video_max_size_bytes(self) -> int:
        """
        Convert max size from MB to bytes.
        """
        return self.VIDEO_MAX_SIZE_MB * 1024 * 1024
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()

