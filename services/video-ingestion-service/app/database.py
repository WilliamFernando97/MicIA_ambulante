"""
Database connection and operations for Video Ingestion Service.
Uses psycopg2 for PostgreSQL connectivity with connection pooling.
"""

import psycopg2
from psycopg2 import pool, extras
from typing import Optional, Dict, Any, List
from contextlib import contextmanager
import logging
import uuid
from datetime import datetime

from .config import settings
from .models.video import ProcessingStatus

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
            logger.info(
                f"Database connection pool initialized: "
                f"{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
            )
        except Exception as e:
            logger.error(f"Failed to initialize database connection pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """
        Context manager for database connections.
        Automatically returns connection to pool after use.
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
    
    def execute_query(
        self,
        query: str,
        params: Optional[tuple] = None,
        fetch_one: bool = False,
        fetch_all: bool = False
    ) -> Optional[Any]:
        """
        Execute a SQL query with parameters.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                
                if fetch_one:
                    return cur.fetchone()
                elif fetch_all:
                    return cur.fetchall()
                
                return None
    
    def create_video(
        self,
        video_id: str,
        filename: str,
        file_size_bytes: int,
        storage_path: str,
        uploaded_by: int,
        duration_seconds: Optional[float] = None,
        gps_latitude: Optional[float] = None,
        gps_longitude: Optional[float] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new video record in the database.
        
        Args:
            video_id: UUID for the video
            filename: Original filename
            file_size_bytes: File size in bytes
            storage_path: S3 storage path
            uploaded_by: User ID who uploaded the video
            duration_seconds: Optional video duration
            gps_latitude: Optional GPS latitude
            gps_longitude: Optional GPS longitude
            notes: Optional notes
        
        Returns:
            Created video record as dictionary
        """
        try:
            query = """
                INSERT INTO videos (
                    id, filename, file_size_bytes, storage_path, uploaded_by,
                    duration_seconds, gps_latitude, gps_longitude, notes,
                    processing_status, upload_date
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                RETURNING id, filename, file_size_bytes, storage_path, upload_date,
                          uploaded_by, processing_status, duration_seconds,
                          gps_latitude, gps_longitude, notes, error_message
            """
            
            result = self.execute_query(
                query,
                (
                    video_id,
                    filename,
                    file_size_bytes,
                    storage_path,
                    uploaded_by,
                    duration_seconds,
                    gps_latitude,
                    gps_longitude,
                    notes,
                    ProcessingStatus.PENDING.value
                ),
                fetch_one=True
            )
            
            logger.info(f"Video record created: {video_id} - {filename}")
            return dict(result)
        
        except Exception as e:
            logger.error(f"Error creating video record: {e}")
            raise
    
    def get_video_by_id(self, video_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve video by ID.
        """
        try:
            query = """
                SELECT id, filename, file_size_bytes, storage_path, upload_date,
                       uploaded_by, processing_status, duration_seconds,
                       gps_latitude, gps_longitude, notes, error_message
                FROM videos
                WHERE id = %s
            """
            
            result = self.execute_query(query, (video_id,), fetch_one=True)
            
            if result:
                return dict(result)
            return None
        
        except Exception as e:
            logger.error(f"Error retrieving video: {e}")
            raise
    
    def get_videos(
        self,
        page: int = 1,
        page_size: int = 20,
        user_id: Optional[int] = None
    ) -> tuple[List[Dict[str, Any]], int]:
        """
        Retrieve paginated list of videos.
        
        Returns:
            Tuple of (videos list, total count)
        """
        try:
            offset = (page - 1) * page_size
            
            # Build query based on filters
            where_clause = ""
            params = []
            
            if user_id is not None:
                where_clause = "WHERE uploaded_by = %s"
                params.append(user_id)
            
            # Get total count
            count_query = f"SELECT COUNT(*) as total FROM videos {where_clause}"
            count_result = self.execute_query(
                count_query,
                tuple(params) if params else None,
                fetch_one=True
            )
            total = count_result['total'] if count_result else 0
            
            # Get paginated videos
            query = f"""
                SELECT id, filename, file_size_bytes, storage_path, upload_date,
                       uploaded_by, processing_status, duration_seconds,
                       gps_latitude, gps_longitude, notes, error_message
                FROM videos
                {where_clause}
                ORDER BY upload_date DESC
                LIMIT %s OFFSET %s
            """
            
            params.extend([page_size, offset])
            results = self.execute_query(query, tuple(params), fetch_all=True)
            
            videos = [dict(row) for row in results] if results else []
            
            return videos, total
        
        except Exception as e:
            logger.error(f"Error retrieving videos: {e}")
            raise
    
    def update_video_status(
        self,
        video_id: str,
        status: ProcessingStatus,
        error_message: Optional[str] = None
    ) -> bool:
        """
        Update video processing status.
        """
        try:
            query = """
                UPDATE videos
                SET processing_status = %s, error_message = %s
                WHERE id = %s
            """
            
            self.execute_query(query, (status.value, error_message, video_id))
            logger.info(f"Video status updated: {video_id} -> {status.value}")
            return True
        
        except Exception as e:
            logger.error(f"Error updating video status: {e}")
            raise
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check database connection health.
        """
        try:
            result = self.execute_query("SELECT 1 as health", fetch_one=True)
            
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
    Dependency function to get database instance.
    """
    return db

