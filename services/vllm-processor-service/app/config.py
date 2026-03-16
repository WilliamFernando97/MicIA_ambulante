"""
Configuration module for VLLM Processor Service.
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
    
    # Service Configuration
    SERVICE_NAME: str = "vllm-processor-service"
    SERVICE_VERSION: str = "1.0.0"
    
    # PostgreSQL Database
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "vllm_graphquery"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "changeme_postgres_password"
    POSTGRES_MAX_CONNECTIONS: int = 100
    
    # Redis Configuration
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    REDIS_QUEUE_NAME: str = "vllm_processing_queue"
    REDIS_RESULT_QUEUE_NAME: str = "graph_population_queue"
    
    # MinIO/S3 Configuration
    S3_ENDPOINT: str = "http://minio:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "vllm-videos"
    S3_REGION: str = "us-east-1"
    S3_USE_SSL: bool = False
    
    # VLLM Model Configuration
    VLLM_MODEL_PATH: str = "./models/llava-1.6-7b"
    VLLM_MODEL_NAME: str = "llava-hf/llava-1.5-7b-hf"
    VLLM_DEVICE: str = "cuda"  # cuda or cpu
    VLLM_DEVICE_MAP: str = "auto"
    VLLM_BATCH_SIZE: int = 1
    VLLM_MAX_NEW_TOKENS: int = 512
    VLLM_TEMPERATURE: float = 0.2
    VLLM_TOP_P: float = 0.9
    
    # CUDA Configuration
    CUDA_VISIBLE_DEVICES: str = "0"
    CUDA_MEMORY_FRACTION: float = 0.9
    
    # Frame Extraction Configuration
    FRAME_EXTRACTION_FPS: float = 1.0  # Extract 1 frame per second
    FRAME_EXTRACTION_FORMAT: str = "jpg"
    FRAME_EXTRACTION_QUALITY: int = 95
    
    # Celery Configuration
    CELERY_BROKER_URL: str = "redis://redis:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/0"
    CELERY_TASK_SERIALIZER: str = "json"
    CELERY_RESULT_SERIALIZER: str = "json"
    CELERY_ACCEPT_CONTENT: list = ["json"]
    CELERY_TIMEZONE: str = "UTC"
    CELERY_ENABLE_UTC: bool = True
    CELERY_TASK_TRACK_STARTED: bool = True
    CELERY_TASK_TIME_LIMIT: int = 1800  # 30 minutes
    CELERY_TASK_SOFT_TIME_LIMIT: int = 1700  # 28 minutes
    CELERY_WORKER_PREFETCH_MULTIPLIER: int = 1
    CELERY_WORKER_MAX_TASKS_PER_CHILD: int = 10
    
    # Task Retry Configuration
    TASK_MAX_RETRIES: int = 3
    TASK_RETRY_BACKOFF: int = 60  # seconds
    TASK_RETRY_BACKOFF_MAX: int = 600  # 10 minutes
    TASK_RETRY_JITTER: bool = True
    
    # Confidence Thresholds
    CONFIDENCE_THRESHOLD_PERSON: float = 0.75
    CONFIDENCE_THRESHOLD_VEHICLE: float = 0.70
    CONFIDENCE_THRESHOLD_SAFETY_EQUIPMENT: float = 0.80
    CONFIDENCE_THRESHOLD_TOOL: float = 0.65
    CONFIDENCE_THRESHOLD_TEXT: float = 0.75
    CONFIDENCE_THRESHOLD_INTERACTION: float = 0.70
    CONFIDENCE_THRESHOLD_SPATIAL_RELATION: float = 0.60
    LOW_CONFIDENCE_MARGIN: float = 0.15
    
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
    def celery_broker_url_computed(self) -> str:
        """
        Construct Celery broker URL.
        """
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()

