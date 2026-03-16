"""
Video Processing Settings

Configuración para el pipeline de procesamiento de video.
"""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class FFmpegSettings:
    """Configuración de FFmpeg para extracción de frames"""
    
    # Frames por segundo a extraer
    frame_rate: int = int(os.getenv("VIDEO_FRAME_RATE", "1"))
    
    # Calidad JPEG (1-31, menor = mejor calidad)
    quality: int = int(os.getenv("FRAME_QUALITY", "2"))
    
    # Timeout para FFmpeg en segundos
    timeout: int = int(os.getenv("FFMPEG_TIMEOUT", "300"))
    
    # Directorio temporal
    temp_dir: str = os.getenv("VIDEO_TEMP_DIR", "/tmp/micia_video")


@dataclass
class LLaVASettings:
    """Configuración del servicio LLaVA"""
    
    # URL del servicio
    base_url: str = os.getenv("LLAVA_BASE_URL", "http://llava-service:8001/v1")
    
    # Modelo a usar
    model: str = os.getenv("LLAVA_MODEL", "llava-v1.6-7b")
    
    # API Key (vLLM no requiere key real)
    api_key: str = os.getenv("LLAVA_API_KEY", "dummy")
    
    # Máximo de tokens en respuesta
    max_tokens: int = int(os.getenv("LLAVA_MAX_TOKENS", "1000"))
    
    # Temperatura (0 = determinístico)
    temperature: float = float(os.getenv("LLAVA_TEMPERATURE", "0"))
    
    # Habilitar/deshabilitar
    enabled: bool = os.getenv("LLAVA_ENABLED", "true").lower() == "true"
    
    # Timeout por request
    timeout: int = int(os.getenv("LLAVA_TIMEOUT", "60"))


@dataclass
class VideoAnalysisSettings:
    """Configuración del análisis de video"""
    
    # Máximo de frames a analizar (muestreo si hay más)
    max_frames_to_analyze: int = int(os.getenv("MAX_FRAMES_TO_ANALYZE", "30"))
    
    # Ventana de frames para análisis de acciones (alrededor de productos detectados)
    action_window_size: int = int(os.getenv("ACTION_WINDOW_SIZE", "5"))
    
    # Máximo de frames para detección de acciones
    max_action_frames: int = int(os.getenv("MAX_ACTION_FRAMES", "20"))
    
    # Umbral de confianza para productos
    product_confidence_threshold: float = float(os.getenv("PRODUCT_CONFIDENCE", "0.7"))
    
    # Limpiar archivos temporales después del procesamiento
    cleanup_temp_files: bool = os.getenv("CLEANUP_TEMP_FILES", "true").lower() == "true"


@dataclass
class VideoSettings:
    """Configuración completa de video"""
    
    ffmpeg: FFmpegSettings = None
    llava: LLaVASettings = None
    analysis: VideoAnalysisSettings = None
    
    # Habilitar pipeline de video
    enabled: bool = os.getenv("VIDEO_PIPELINE_ENABLED", "true").lower() == "true"
    
    def __post_init__(self):
        if self.ffmpeg is None:
            self.ffmpeg = FFmpegSettings()
        if self.llava is None:
            self.llava = LLaVASettings()
        if self.analysis is None:
            self.analysis = VideoAnalysisSettings()


# Singleton de configuración
_video_settings: Optional[VideoSettings] = None


def get_video_settings() -> VideoSettings:
    """Obtiene la configuración de video"""
    global _video_settings
    if _video_settings is None:
        _video_settings = VideoSettings()
    return _video_settings


# ============================================================================
# EJEMPLO DE VARIABLES DE ENTORNO
# ============================================================================
"""
# ======================================
# FFMPEG
# ======================================
VIDEO_FRAME_RATE=1
FRAME_QUALITY=2
FFMPEG_TIMEOUT=300
VIDEO_TEMP_DIR=/tmp/micia_video

# ======================================
# LLAVA
# ======================================
LLAVA_BASE_URL=http://llava-service:8001/v1
LLAVA_MODEL=llava-v1.6-7b
LLAVA_API_KEY=dummy
LLAVA_MAX_TOKENS=1000
LLAVA_TEMPERATURE=0
LLAVA_ENABLED=true
LLAVA_TIMEOUT=60

# ======================================
# ANÁLISIS DE VIDEO
# ======================================
MAX_FRAMES_TO_ANALYZE=30
ACTION_WINDOW_SIZE=5
MAX_ACTION_FRAMES=20
PRODUCT_CONFIDENCE=0.7
CLEANUP_TEMP_FILES=true
VIDEO_PIPELINE_ENABLED=true
"""

