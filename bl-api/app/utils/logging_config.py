# app/utils/logging_config.py

import logging
from logging.handlers import RotatingFileHandler

def setup_logging():
    """
    Configura el sistema de logging para la aplicación.
    """
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)  # Nivel global de logging

    # Formateador
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Handler para la consola
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)  # Nivel para consola
    console_handler.setFormatter(formatter)

    # Handler para archivo con rotación
    file_handler = RotatingFileHandler(
        'app.log',
        maxBytes=5*1024*1024,  # 5 MB
        backupCount=3
    )
    file_handler.setLevel(logging.DEBUG)  # Nivel para archivo
    file_handler.setFormatter(formatter)

    # Añadir handlers al logger
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)