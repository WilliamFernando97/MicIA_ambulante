"""
Celery application configuration for VLLM Processor Service.
Handles task queue management and worker configuration.
"""

from celery import Celery
from kombu import Exchange, Queue
import logging

from .config import settings

logger = logging.getLogger(__name__)

# Create Celery application
celery_app = Celery(
    "vllm_processor",
    broker=settings.celery_broker_url_computed,
    backend=settings.CELERY_RESULT_BACKEND
)

# Configure Celery
celery_app.conf.update(
    # Serialization
    task_serializer=settings.CELERY_TASK_SERIALIZER,
    result_serializer=settings.CELERY_RESULT_SERIALIZER,
    accept_content=settings.CELERY_ACCEPT_CONTENT,
    
    # Timezone
    timezone=settings.CELERY_TIMEZONE,
    enable_utc=settings.CELERY_ENABLE_UTC,
    
    # Task tracking
    task_track_started=settings.CELERY_TASK_TRACK_STARTED,
    
    # Task time limits
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
    task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
    
    # Worker configuration
    worker_prefetch_multiplier=settings.CELERY_WORKER_PREFETCH_MULTIPLIER,
    worker_max_tasks_per_child=settings.CELERY_WORKER_MAX_TASKS_PER_CHILD,
    
    # Task result expiration
    result_expires=3600,  # 1 hour
    
    # Task routing
    task_routes={
        'app.tasks.process_video.*': {'queue': 'vllm_processing'},
        'app.tasks.extract_frames.*': {'queue': 'vllm_processing'},
        'app.tasks.vllm_inference.*': {'queue': 'vllm_processing'},
    },
    
    # Task default retry policy
    task_default_retry_delay=settings.TASK_RETRY_BACKOFF,
    task_max_retries=settings.TASK_MAX_RETRIES,
    
    # Ignore result for tasks that don't need it
    task_ignore_result=False,
    
    # Task acknowledgement
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    
    # Worker pool
    worker_pool='solo' if settings.VLLM_DEVICE == 'cuda' else 'prefork',
    worker_concurrency=1 if settings.VLLM_DEVICE == 'cuda' else 2,
)

# Define queues
celery_app.conf.task_queues = (
    Queue(
        'vllm_processing',
        Exchange('vllm_processing', type='direct'),
        routing_key='vllm_processing',
        queue_arguments={'x-max-priority': 10}
    ),
)

# Task annotations for specific tasks
celery_app.conf.task_annotations = {
    'app.tasks.process_video.process_video': {
        'rate_limit': '2/m',  # 2 videos per minute (GPU limited)
        'time_limit': settings.CELERY_TASK_TIME_LIMIT,
        'soft_time_limit': settings.CELERY_TASK_SOFT_TIME_LIMIT,
    },
}

# Auto-discover tasks
celery_app.autodiscover_tasks(['app.tasks'])

logger.info("Celery application configured")
logger.info(f"Broker: {settings.CELERY_BROKER_URL}")
logger.info(f"Backend: {settings.CELERY_RESULT_BACKEND}")
logger.info(f"Worker pool: {celery_app.conf.worker_pool}")
logger.info(f"Worker concurrency: {celery_app.conf.worker_concurrency}")

