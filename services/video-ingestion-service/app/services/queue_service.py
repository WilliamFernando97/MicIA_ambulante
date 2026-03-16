"""
Queue service for Redis operations.
Handles publishing video processing tasks to Redis queue for VLLM processor.
"""

import redis
from typing import Dict, Any, Optional
import json
import logging

from ..config import settings

logger = logging.getLogger(__name__)


class QueueError(Exception):
    """Base exception for queue-related errors."""
    pass


class PublishError(QueueError):
    """Exception raised when publishing to queue fails."""
    pass


def get_redis_client() -> redis.Redis:
    """
    Create and return Redis client.
    
    Returns:
        Redis client instance
    
    Raises:
        QueueError: If client creation fails
    """
    try:
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        
        # Test connection
        redis_client.ping()
        
        logger.debug(f"Redis client created: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
        return redis_client
    
    except redis.ConnectionError as e:
        logger.error(f"Failed to connect to Redis: {e}")
        raise QueueError(f"Failed to connect to Redis: {e}")
    
    except Exception as e:
        logger.error(f"Failed to create Redis client: {e}")
        raise QueueError(f"Failed to create Redis client: {e}")


def publish_video_to_queue(
    video_id: str,
    storage_path: str,
    metadata: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Publish video processing task to Redis queue for VLLM processor.
    
    Args:
        video_id: UUID of the video
        storage_path: S3 storage path of the video
        metadata: Optional metadata dictionary
    
    Returns:
        True if publishing was successful
    
    Raises:
        PublishError: If publishing fails
    """
    try:
        redis_client = get_redis_client()
        queue_name = settings.REDIS_QUEUE_NAME
        
        # Prepare message payload
        message = {
            "video_id": video_id,
            "storage_path": storage_path,
            "timestamp": str(redis_client.time()[0])  # Redis server timestamp
        }
        
        if metadata:
            message["metadata"] = metadata
        
        # Serialize message to JSON
        message_json = json.dumps(message)
        
        logger.info(f"Publishing video to queue: video_id={video_id}, queue={queue_name}")
        
        # Push message to Redis list (queue)
        redis_client.rpush(queue_name, message_json)
        
        logger.info(f"Video published to queue successfully: {video_id}")
        return True
    
    except redis.RedisError as e:
        logger.error(f"Redis error during publish: {e}")
        raise PublishError(f"Failed to publish video to queue: {e}")
    
    except json.JSONEncodeError as e:
        logger.error(f"JSON encoding error: {e}")
        raise PublishError(f"Failed to encode message: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error during publish: {e}")
        raise PublishError(f"Unexpected error during publish: {e}")


def get_queue_length(queue_name: Optional[str] = None) -> int:
    """
    Get the current length of the processing queue.
    
    Args:
        queue_name: Optional queue name (defaults to settings.REDIS_QUEUE_NAME)
    
    Returns:
        Number of items in the queue
    
    Raises:
        QueueError: If operation fails
    """
    try:
        redis_client = get_redis_client()
        queue_name = queue_name or settings.REDIS_QUEUE_NAME
        
        length = redis_client.llen(queue_name)
        logger.debug(f"Queue length: {queue_name}={length}")
        
        return length
    
    except redis.RedisError as e:
        logger.error(f"Redis error getting queue length: {e}")
        raise QueueError(f"Failed to get queue length: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error getting queue length: {e}")
        raise QueueError(f"Unexpected error getting queue length: {e}")


def check_redis_health() -> Dict[str, Any]:
    """
    Check Redis connection health.
    
    Returns:
        Dictionary with health status
    """
    try:
        redis_client = get_redis_client()
        
        # Ping Redis
        redis_client.ping()
        
        # Get queue length
        queue_length = get_queue_length()
        
        return {
            "status": "healthy",
            "host": settings.REDIS_HOST,
            "port": settings.REDIS_PORT,
            "queue_name": settings.REDIS_QUEUE_NAME,
            "queue_length": queue_length
        }
    
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }


def clear_queue(queue_name: Optional[str] = None) -> bool:
    """
    Clear all items from the queue.
    WARNING: This should only be used for testing or maintenance.
    
    Args:
        queue_name: Optional queue name (defaults to settings.REDIS_QUEUE_NAME)
    
    Returns:
        True if queue was cleared
    
    Raises:
        QueueError: If operation fails
    """
    try:
        redis_client = get_redis_client()
        queue_name = queue_name or settings.REDIS_QUEUE_NAME
        
        logger.warning(f"Clearing queue: {queue_name}")
        
        redis_client.delete(queue_name)
        
        logger.info(f"Queue cleared: {queue_name}")
        return True
    
    except redis.RedisError as e:
        logger.error(f"Redis error clearing queue: {e}")
        raise QueueError(f"Failed to clear queue: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error clearing queue: {e}")
        raise QueueError(f"Unexpected error clearing queue: {e}")

