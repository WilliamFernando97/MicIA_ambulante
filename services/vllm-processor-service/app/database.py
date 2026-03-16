"""
Database connection and operations for VLLM Processor Service.
Uses psycopg2 for PostgreSQL connectivity.
"""

import psycopg2
from psycopg2 import pool, extras
from typing import Optional, Dict, Any
from contextlib import contextmanager
import logging

from .config import settings

logger = logging.getLogger(__name__)


class Database:
    """
    PostgreSQL database connection manager with connection pooling.
    """
    
    def __init__(self):
        """
        Initialize database connection pool.
        """
        self._pool: Optional[pool.SimpleConnectionPool] = None
        self._initialize_pool()
    
    def _initialize_pool(self) -> None:
        """
        Create connection pool for PostgreSQL.
        """
        try:
            self._pool = psycopg2.pool.SimpleConnectionPool(
                minconn=1,
                maxconn=settings.POSTGRES_MAX_CONNECTIONS,
                host=settings.POSTGRES_HOST,
                port=settings.POSTGRES_PORT,
                database=settings.POSTGRES_DB,
                user=settings.POSTGRES_USER,
                password=settings.POSTGRES_PASSWORD,
                cursor_factory=extras.RealDictCursor
            )
            logger.info(f"Database connection pool initialized: {settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}")
        except Exception as e:
            logger.error(f"Failed to initialize database connection pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """
        Context manager for database connections.
        """
        conn = None
        try:
            conn = self._pool.getconn()
            yield conn
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            if conn:
                self._pool.putconn(conn)
    
    def update_video_status(
        self,
        video_id: str,
        status: str,
        error_message: Optional[str] = None
    ) -> bool:
        """
        Update video processing status.
        
        Args:
            video_id: Video UUID
            status: Processing status (PENDING, PROCESSING, COMPLETED, FAILED)
            error_message: Optional error message if status is FAILED
        
        Returns:
            True if update was successful
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    query = """
                        UPDATE videos
                        SET processing_status = %s,
                            error_message = %s,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                    """
                    cur.execute(query, (status, error_message, video_id))
                    
                    logger.info(f"Video status updated: video_id={video_id}, status={status}")
                    return True
        except Exception as e:
            logger.error(f"Error updating video status: {e}")
            return False
    
    def create_processing_log(
        self,
        video_id: str,
        stage: str,
        status: str,
        message: str,
        error_details: Optional[Dict[str, Any]] = None,
        execution_time_ms: Optional[int] = None
    ) -> bool:
        """
        Create processing log entry.
        
        Args:
            video_id: Video UUID
            stage: Processing stage (frame_extraction, vllm_inference, etc.)
            status: Status (started, completed, failed)
            message: Log message
            error_details: Optional error details as JSON
            execution_time_ms: Optional execution time in milliseconds
        
        Returns:
            True if log was created
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    query = """
                        INSERT INTO processing_logs
                        (video_id, stage, status, message, error_details, execution_time_ms)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """
                    
                    import json
                    error_details_json = json.dumps(error_details) if error_details else None
                    
                    cur.execute(
                        query,
                        (video_id, stage, status, message, error_details_json, execution_time_ms)
                    )
                    
                    logger.debug(f"Processing log created: video_id={video_id}, stage={stage}, status={status}")
                    return True
        except Exception as e:
            logger.error(f"Error creating processing log: {e}")
            return False
    
    def get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
        """
        Get video information from database.
        
        Args:
            video_id: Video UUID
        
        Returns:
            Dictionary with video information or None
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    query = """
                        SELECT id, filename, storage_path, duration_seconds,
                               processing_status, uploaded_by
                        FROM videos
                        WHERE id = %s
                    """
                    cur.execute(query, (video_id,))
                    result = cur.fetchone()
                    
                    if result:
                        return dict(result)
                    return None
        except Exception as e:
            logger.error(f"Error getting video info: {e}")
            return None
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check database connection health.
        
        Returns:
            Dictionary with health status
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1 as health")
                    result = cur.fetchone()
                    
                    if result and result.get("health") == 1:
                        return {
                            "status": "healthy",
                            "database": settings.POSTGRES_DB,
                            "host": settings.POSTGRES_HOST
                        }
                    else:
                        return {
                            "status": "unhealthy",
                            "error": "Unexpected query result"
                        }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    def close(self) -> None:
        """
        Close all connections in the pool.
        """
        if self._pool:
            self._pool.closeall()
            logger.info("Database connection pool closed")


# Global database instance
db = Database()


def get_db() -> Database:
    """
    Get the global database instance.
    
    Returns:
        Database instance
    """
    return db

