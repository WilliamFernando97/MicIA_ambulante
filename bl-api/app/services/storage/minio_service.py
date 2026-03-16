"""
MinIO Storage Service

Servicio para almacenar y gestionar archivos en MinIO.
Maneja videos, audios y otros archivos multimedia.
"""

import os
import logging
from typing import Optional, BinaryIO
from io import BytesIO

from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)


class MinIOService:
    """Servicio de almacenamiento MinIO"""
    
    def __init__(self):
        self.endpoint = os.getenv("MINIO_ENDPOINT", "minio:9000")
        self.access_key = os.getenv("MINIO_ACCESS_KEY", "minio")
        self.secret_key = os.getenv("MINIO_SECRET_KEY", "minio123")
        self.bucket_name = os.getenv("MINIO_BUCKET", "micia-sessions")
        self.secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
        
        self.client = Minio(
            self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure,
        )
        
        self._ensure_bucket()

    def _ensure_bucket(self):
        """Crea el bucket si no existe"""
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
                logger.info(f"Bucket created: {self.bucket_name}")
        except S3Error as e:
            logger.error(f"Error ensuring bucket: {e}")
            raise

    async def upload_file(
        self,
        data: bytes,
        object_name: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """
        Sube un archivo a MinIO.
        
        Args:
            data: Contenido del archivo en bytes
            object_name: Ruta del objeto (ej: 'videos/sess_123.mp4')
            content_type: MIME type del archivo
            
        Returns:
            URL del objeto guardado
        """
        try:
            data_stream = BytesIO(data)
            data_length = len(data)
            
            self.client.put_object(
                self.bucket_name,
                object_name,
                data_stream,
                data_length,
                content_type=content_type,
            )
            
            logger.info(f"File uploaded: {object_name} ({data_length} bytes)")
            return f"{self.bucket_name}/{object_name}"
            
        except S3Error as e:
            logger.error(f"Error uploading file: {e}")
            raise

    async def upload_file_stream(
        self,
        file_stream: BinaryIO,
        object_name: str,
        content_type: str = "application/octet-stream",
        file_size: Optional[int] = None,
    ) -> str:
        """
        Sube un archivo desde un stream.
        
        Args:
            file_stream: Stream de datos
            object_name: Ruta del objeto
            content_type: MIME type
            file_size: Tamaño del archivo (opcional)
            
        Returns:
            URL del objeto guardado
        """
        try:
            if file_size is None:
                # Leer todo el contenido para determinar el tamaño
                content = file_stream.read()
                file_size = len(content)
                file_stream = BytesIO(content)
            
            self.client.put_object(
                self.bucket_name,
                object_name,
                file_stream,
                file_size,
                content_type=content_type,
            )
            
            logger.info(f"File uploaded (stream): {object_name}")
            return f"{self.bucket_name}/{object_name}"
            
        except S3Error as e:
            logger.error(f"Error uploading file stream: {e}")
            raise

    async def download_file(self, object_name: str) -> bytes:
        """
        Descarga un archivo de MinIO.
        
        Args:
            object_name: Ruta del objeto
            
        Returns:
            Contenido del archivo en bytes
        """
        try:
            response = self.client.get_object(self.bucket_name, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            
            logger.info(f"File downloaded: {object_name} ({len(data)} bytes)")
            return data
            
        except S3Error as e:
            logger.error(f"Error downloading file: {e}")
            raise

    async def get_presigned_url(
        self,
        object_name: str,
        expires_hours: int = 1,
    ) -> str:
        """
        Genera URL presignada para acceso temporal.
        
        Args:
            object_name: Ruta del objeto
            expires_hours: Horas de validez
            
        Returns:
            URL presignada
        """
        try:
            from datetime import timedelta
            
            url = self.client.presigned_get_object(
                self.bucket_name,
                object_name,
                expires=timedelta(hours=expires_hours),
            )
            
            return url
            
        except S3Error as e:
            logger.error(f"Error generating presigned URL: {e}")
            raise

    async def delete_file(self, object_name: str) -> bool:
        """
        Elimina un archivo de MinIO.
        
        Args:
            object_name: Ruta del objeto
            
        Returns:
            True si se eliminó correctamente
        """
        try:
            self.client.remove_object(self.bucket_name, object_name)
            logger.info(f"File deleted: {object_name}")
            return True
            
        except S3Error as e:
            logger.error(f"Error deleting file: {e}")
            raise

    async def file_exists(self, object_name: str) -> bool:
        """
        Verifica si un archivo existe.
        
        Args:
            object_name: Ruta del objeto
            
        Returns:
            True si existe
        """
        try:
            self.client.stat_object(self.bucket_name, object_name)
            return True
        except S3Error:
            return False

    async def list_files(self, prefix: str = "") -> list:
        """
        Lista archivos con un prefijo.
        
        Args:
            prefix: Prefijo para filtrar (ej: 'videos/')
            
        Returns:
            Lista de nombres de objetos
        """
        try:
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=True,
            )
            
            return [obj.object_name for obj in objects]
            
        except S3Error as e:
            logger.error(f"Error listing files: {e}")
            raise

    async def get_file_info(self, object_name: str) -> dict:
        """
        Obtiene información de un archivo.
        
        Args:
            object_name: Ruta del objeto
            
        Returns:
            Dict con información del archivo
        """
        try:
            stat = self.client.stat_object(self.bucket_name, object_name)
            
            return {
                "name": object_name,
                "size": stat.size,
                "content_type": stat.content_type,
                "last_modified": stat.last_modified,
                "etag": stat.etag,
            }
            
        except S3Error as e:
            logger.error(f"Error getting file info: {e}")
            raise

