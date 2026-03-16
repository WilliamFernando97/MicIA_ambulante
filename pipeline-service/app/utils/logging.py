"""
Configuración de logging para el Pipeline Service
"""
import logging
import sys
from typing import Optional


def setup_logging(level: str = "INFO", json_format: bool = False):
    """
    Configura el logging del servicio.
    
    Args:
        level: Nivel de logging (DEBUG, INFO, WARNING, ERROR)
        json_format: Si True, usa formato JSON estructurado
    """
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    # Formato estándar (plain text) según preferencia del usuario
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Handler para stdout
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler.setLevel(log_level)
    
    # Configurar logger raíz
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers = [handler]
    
    # Reducir verbosidad de librerías externas
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    
    return root_logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Obtiene un logger con el nombre especificado.
    
    Args:
        name: Nombre del logger. Si es None, usa el módulo llamante.
        
    Returns:
        Logger configurado
    """
    return logging.getLogger(name)

