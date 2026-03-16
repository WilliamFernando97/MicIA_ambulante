"""
MinIO Service - Servicio para Gestión de Frames y Audio

Este servicio maneja la conexión y operaciones con MinIO para:
- Descargar frames subidos por el APK
- Subir resultados procesados
- Gestionar archivos de audio
- Limpiar archivos temporales

Configuración vía variables de entorno:
- MINIO_ENDPOINT: Endpoint de MinIO (default: localhost:9000)
- MINIO_ACCESS_KEY: Access key
- MINIO_SECRET_KEY: Secret key
- MINIO_FRAMES_BUCKET: Bucket para frames (default: micia-frames)
- MINIO_AUDIO_BUCKET: Bucket para audio (default: micia-audio)
- MINIO_SECURE: Usar HTTPS (default: false)
"""

import os
import logging
import tempfile
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from datetime import datetime
import json

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin123")
MINIO_FRAMES_BUCKET = os.getenv("MINIO_FRAMES_BUCKET", "micia-frames")
MINIO_AUDIO_BUCKET = os.getenv("MINIO_AUDIO_BUCKET", "micia-audio")
MINIO_SESSIONS_BUCKET = os.getenv("MINIO_BUCKET", "micia-sessions")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"

# Directorio temporal para frames descargados
FRAMES_TEMP_DIR = os.getenv("FRAMES_TEMP_DIR", "/tmp/frames")


# ============================================================================
# SERVICIO MINIO
# ============================================================================

class MinIOService:
    """
    Servicio para operaciones con MinIO.
    
    Uso:
        service = MinIOService()
        service.connect()
        
        # Descargar frames de una sesión
        frames = service.download_session_frames(session_id)
        
        # Subir resultados
        service.upload_analysis_results(session_id, results)
        
        service.cleanup_temp_files(session_id)
    """
    
    def __init__(
        self,
        endpoint: str = MINIO_ENDPOINT,
        access_key: str = MINIO_ACCESS_KEY,
        secret_key: str = MINIO_SECRET_KEY,
        secure: bool = MINIO_SECURE,
    ):
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.secure = secure
        self._client = None
        self._connected = False
    
    def connect(self) -> bool:
        """
        Conectar a MinIO.
        
        Returns:
            bool: True si la conexión fue exitosa
        """
        try:
            from minio import Minio
            
            self._client = Minio(
                self.endpoint,
                access_key=self.access_key,
                secret_key=self.secret_key,
                secure=self.secure,
            )
            
            # Verificar conexión listando buckets
            buckets = self._client.list_buckets()
            self._connected = True
            
            logger.info(f"Conectado a MinIO en {self.endpoint}")
            logger.info(f"Buckets disponibles: {[b.name for b in buckets]}")
            
            return True
            
        except ImportError:
            logger.error("minio no instalado. Ejecutar: pip install minio")
            return False
        except Exception as e:
            logger.error(f"Error conectando a MinIO: {e}")
            self._connected = False
            return False
    
    def is_connected(self) -> bool:
        """Verificar si está conectado."""
        return self._connected and self._client is not None
    
    def _ensure_connected(self):
        """Asegurar conexión."""
        if not self.is_connected():
            if not self.connect():
                raise ConnectionError("No se pudo conectar a MinIO")
    
    def _ensure_bucket(self, bucket_name: str):
        """Crear bucket si no existe."""
        try:
            if not self._client.bucket_exists(bucket_name):
                self._client.make_bucket(bucket_name)
                logger.info(f"Bucket creado: {bucket_name}")
        except Exception as e:
            logger.warning(f"Error verificando/creando bucket {bucket_name}: {e}")
    
    def download_session_frames(
        self,
        session_id: str,
        output_dir: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Descargar frames de una sesión desde MinIO.
        
        Args:
            session_id: ID de la sesión
            output_dir: Directorio de salida (default: temp)
            
        Returns:
            Lista de frames con paths locales y timestamps
        """
        self._ensure_connected()
        
        # Directorio de salida
        if output_dir is None:
            output_dir = os.path.join(FRAMES_TEMP_DIR, session_id)
        
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        frames = []
        
        try:
            # Listar objetos en el bucket de frames para esta sesión
            prefix = f"{session_id}/"
            objects = self._client.list_objects(
                MINIO_FRAMES_BUCKET,
                prefix=prefix,
                recursive=True,
            )
            
            for obj in objects:
                # Solo procesar imágenes
                if not obj.object_name.lower().endswith(('.jpg', '.jpeg', '.png')):
                    continue
                
                # Descargar frame
                local_path = os.path.join(output_dir, os.path.basename(obj.object_name))
                
                try:
                    self._client.fget_object(
                        MINIO_FRAMES_BUCKET,
                        obj.object_name,
                        local_path,
                    )
                    
                    # Extraer timestamp del nombre o metadata
                    timestamp = self._extract_timestamp_from_name(obj.object_name)
                    
                    frames.append({
                        "path": local_path,
                        "minio_path": obj.object_name,
                        "timestamp": timestamp,
                        "size": obj.size,
                        "session_id": session_id,
                    })
                    
                except Exception as e:
                    logger.warning(f"Error descargando {obj.object_name}: {e}")
            
            # Ordenar por timestamp
            frames.sort(key=lambda x: x["timestamp"])
            
            logger.info(f"Descargados {len(frames)} frames de sesión {session_id}")
            
        except Exception as e:
            logger.error(f"Error listando frames: {e}")
        
        return frames
    
    def _extract_timestamp_from_name(self, filename: str) -> int:
        """
        Extraer timestamp del nombre del archivo.
        
        Formato esperado: frame_1234567890123.jpg o 1234567890123.jpg
        """
        try:
            name = Path(filename).stem
            
            # Intentar extraer número del nombre
            if name.startswith("frame_"):
                ts = int(name.replace("frame_", ""))
            else:
                # Intentar parsear directamente
                ts = int(name.split("_")[-1])
            
            return ts
            
        except (ValueError, IndexError):
            # Usar timestamp actual como fallback
            return int(datetime.now().timestamp() * 1000)
    
    def download_session_audio(
        self,
        session_id: str,
        output_dir: Optional[str] = None,
    ) -> Optional[str]:
        """
        Descargar audio de una sesión desde MinIO.
        
        Args:
            session_id: ID de la sesión
            output_dir: Directorio de salida
            
        Returns:
            Path al archivo de audio descargado
        """
        self._ensure_connected()
        
        if output_dir is None:
            output_dir = os.path.join(FRAMES_TEMP_DIR, session_id)
        
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        try:
            # Buscar archivo de audio
            prefix = f"{session_id}/"
            objects = self._client.list_objects(
                MINIO_AUDIO_BUCKET,
                prefix=prefix,
                recursive=True,
            )
            
            for obj in objects:
                if obj.object_name.lower().endswith(('.mp3', '.wav', '.m4a', '.aac')):
                    local_path = os.path.join(output_dir, os.path.basename(obj.object_name))
                    
                    self._client.fget_object(
                        MINIO_AUDIO_BUCKET,
                        obj.object_name,
                        local_path,
                    )
                    
                    logger.info(f"Audio descargado: {local_path}")
                    return local_path
            
            logger.warning(f"No se encontró audio para sesión {session_id}")
            return None
            
        except Exception as e:
            logger.error(f"Error descargando audio: {e}")
            return None
    
    def upload_analysis_results(
        self,
        session_id: str,
        results: Dict[str, Any],
        filename: str = "analysis_results.json",
    ) -> Optional[str]:
        """
        Subir resultados de análisis a MinIO.
        
        Args:
            session_id: ID de la sesión
            results: Diccionario con resultados
            filename: Nombre del archivo
            
        Returns:
            Path en MinIO del archivo subido
        """
        self._ensure_connected()
        self._ensure_bucket(MINIO_SESSIONS_BUCKET)
        
        try:
            # Crear archivo temporal
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix='.json',
                delete=False,
            ) as f:
                json.dump(results, f, ensure_ascii=False, indent=2, default=str)
                temp_path = f.name
            
            # Subir a MinIO
            object_name = f"{session_id}/results/{filename}"
            
            self._client.fput_object(
                MINIO_SESSIONS_BUCKET,
                object_name,
                temp_path,
                content_type="application/json",
            )
            
            # Limpiar temporal
            os.unlink(temp_path)
            
            logger.info(f"Resultados subidos: {object_name}")
            return object_name
            
        except Exception as e:
            logger.error(f"Error subiendo resultados: {e}")
            return None
    
    def upload_processed_frame(
        self,
        session_id: str,
        local_path: str,
        annotations: Optional[Dict] = None,
    ) -> Optional[str]:
        """
        Subir frame procesado (con anotaciones) a MinIO.
        
        Args:
            session_id: ID de la sesión
            local_path: Path local del frame
            annotations: Metadata de anotaciones
            
        Returns:
            Path en MinIO
        """
        self._ensure_connected()
        self._ensure_bucket(MINIO_SESSIONS_BUCKET)
        
        try:
            filename = os.path.basename(local_path)
            object_name = f"{session_id}/processed_frames/{filename}"
            
            # Preparar metadata
            metadata = {}
            if annotations:
                metadata["x-amz-meta-annotations"] = json.dumps(annotations)
            
            self._client.fput_object(
                MINIO_SESSIONS_BUCKET,
                object_name,
                local_path,
                content_type="image/jpeg",
                metadata=metadata if metadata else None,
            )
            
            return object_name
            
        except Exception as e:
            logger.error(f"Error subiendo frame: {e}")
            return None
    
    def cleanup_temp_files(self, session_id: str):
        """
        Limpiar archivos temporales de una sesión.
        
        Args:
            session_id: ID de la sesión
        """
        temp_dir = os.path.join(FRAMES_TEMP_DIR, session_id)
        
        try:
            if os.path.exists(temp_dir):
                import shutil
                shutil.rmtree(temp_dir)
                logger.info(f"Limpiados archivos temporales: {temp_dir}")
        except Exception as e:
            logger.warning(f"Error limpiando temporales: {e}")
    
    def get_session_info(self, session_id: str) -> Dict[str, Any]:
        """
        Obtener información de una sesión en MinIO.
        
        Args:
            session_id: ID de la sesión
            
        Returns:
            Dict con información de archivos
        """
        self._ensure_connected()
        
        info = {
            "session_id": session_id,
            "frames_count": 0,
            "audio_files": [],
            "result_files": [],
            "total_size_bytes": 0,
        }
        
        try:
            # Contar frames
            frames_objects = list(self._client.list_objects(
                MINIO_FRAMES_BUCKET,
                prefix=f"{session_id}/",
                recursive=True,
            ))
            info["frames_count"] = len([
                o for o in frames_objects 
                if o.object_name.lower().endswith(('.jpg', '.jpeg', '.png'))
            ])
            info["total_size_bytes"] += sum(o.size for o in frames_objects)
            
            # Audio
            audio_objects = list(self._client.list_objects(
                MINIO_AUDIO_BUCKET,
                prefix=f"{session_id}/",
                recursive=True,
            ))
            info["audio_files"] = [o.object_name for o in audio_objects]
            info["total_size_bytes"] += sum(o.size for o in audio_objects)
            
            # Resultados
            try:
                results_objects = list(self._client.list_objects(
                    MINIO_SESSIONS_BUCKET,
                    prefix=f"{session_id}/",
                    recursive=True,
                ))
                info["result_files"] = [o.object_name for o in results_objects]
                info["total_size_bytes"] += sum(o.size for o in results_objects)
            except:
                pass
            
        except Exception as e:
            logger.error(f"Error obteniendo info de sesión: {e}")
        
        return info


# ============================================================================
# SINGLETON PARA USO GLOBAL
# ============================================================================

_minio_service: Optional[MinIOService] = None


def get_minio_service() -> MinIOService:
    """
    Obtener instancia singleton del servicio MinIO.
    
    Returns:
        MinIOService: Instancia conectada
    """
    global _minio_service
    
    if _minio_service is None:
        _minio_service = MinIOService()
        _minio_service.connect()
    
    return _minio_service


def close_minio_service():
    """Cerrar conexión del servicio singleton."""
    global _minio_service
    _minio_service = None


# ============================================================================
# FUNCIONES DE UTILIDAD
# ============================================================================

def download_frames_for_pipeline(
    session_id: str,
    frames_info: Optional[List[Dict]] = None,
) -> List[Dict[str, Any]]:
    """
    Función helper para descargar frames para el pipeline.
    
    Si frames_info viene del APK con paths de MinIO, descarga.
    Si ya son paths locales, los valida y retorna.
    
    Args:
        session_id: ID de la sesión
        frames_info: Info de frames (puede tener minio_path o path local)
        
    Returns:
        Lista de frames con paths locales válidos
    """
    service = get_minio_service()
    
    # Si no hay info de frames, descargar todos de la sesión
    if not frames_info:
        return service.download_session_frames(session_id)
    
    # Verificar si son paths de MinIO o locales
    frames = []
    output_dir = os.path.join(FRAMES_TEMP_DIR, session_id)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    for frame in frames_info:
        minio_path = frame.get("minio_path")
        local_path = frame.get("path")
        timestamp = frame.get("timestamp", 0)
        
        # Si tiene path de MinIO, descargar
        if minio_path and not (local_path and os.path.exists(local_path)):
            try:
                local_path = os.path.join(output_dir, os.path.basename(minio_path))
                service._client.fget_object(
                    MINIO_FRAMES_BUCKET,
                    minio_path,
                    local_path,
                )
            except Exception as e:
                logger.warning(f"Error descargando frame {minio_path}: {e}")
                continue
        
        # Validar que existe
        if local_path and os.path.exists(local_path):
            frames.append({
                "path": local_path,
                "minio_path": minio_path,
                "timestamp": timestamp,
                "session_id": session_id,
            })
    
    return frames


def check_minio_connection() -> Dict[str, Any]:
    """
    Verificar conexión a MinIO y estado de buckets.
    
    Returns:
        Dict con estado de conexión
    """
    status = {
        "connected": False,
        "endpoint": MINIO_ENDPOINT,
        "buckets": [],
        "error": None,
    }
    
    try:
        service = MinIOService()
        status["connected"] = service.connect()
        
        if status["connected"]:
            buckets = service._client.list_buckets()
            status["buckets"] = [b.name for b in buckets]
            
            # Verificar buckets requeridos
            required = [MINIO_FRAMES_BUCKET, MINIO_AUDIO_BUCKET, MINIO_SESSIONS_BUCKET]
            status["missing_buckets"] = [b for b in required if b not in status["buckets"]]
        
    except Exception as e:
        status["error"] = str(e)
    
    return status
