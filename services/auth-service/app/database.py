"""
Database connection and operations for Auth Service.
Uses psycopg2 for PostgreSQL connectivity with connection pooling.
"""

import psycopg2
from psycopg2 import pool, extras
from typing import Optional, Dict, Any, List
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
        Automatically returns connection to pool after use.
        
        Usage:
            with db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM users")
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
        
        Args:
            query: SQL query string
            params: Query parameters (tuple)
            fetch_one: Return single row
            fetch_all: Return all rows
        
        Returns:
            Query result or None
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                
                if fetch_one:
                    return cur.fetchone()
                elif fetch_all:
                    return cur.fetchall()
                
                return None
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check database connection health.
        
        Returns:
            Dictionary with health status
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
    Used in FastAPI dependency injection.
    """
    return db

