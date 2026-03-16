"""
Security Settings Configuration

Configuración de servicios de seguridad:
- Anonimización (LOPDP)
- Encriptación (EAAS)
"""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class AnonymizationSettings:
    """Configuración del servicio de anonimización"""
    
    # URL del servicio
    service_url: str = os.getenv("ANON_SERVICE_URL", "http://anon-service:8080")
    
    # Timeout en segundos
    timeout: float = float(os.getenv("ANON_TIMEOUT", "60.0"))
    
    # Habilitar/deshabilitar (útil para desarrollo)
    enabled: bool = os.getenv("ANON_ENABLED", "true").lower() == "true"
    
    # Idioma por defecto
    default_language: str = os.getenv("ANON_DEFAULT_LANGUAGE", "es")
    
    # Política de anonimización
    use_placeholders: bool = True
    detect_lopdp_sensitive: bool = True
    pseudonymize: bool = False


@dataclass  
class EAASSettings:
    """Configuración del servicio EAAS (Encryption as a Service)"""
    
    # URL del servicio
    service_url: str = os.getenv("EAAS_URL", "http://eaas-api-service.workspace-core")
    
    # Credenciales
    username: str = os.getenv("EAAS_USERNAME", "farmamia")
    password: str = os.getenv("EAAS_PASSWORD", "farmamia*2025")
    
    # UUID del cliente (identificador único del proyecto)
    client_uuid: str = os.getenv("EAAS_CLIENT_UUID", "dbad817e-3761-40b9-99e4-27fca4224076")
    
    # Timeout en segundos
    timeout: float = float(os.getenv("EAAS_TIMEOUT", "30.0"))
    
    # Habilitar/deshabilitar
    enabled: bool = os.getenv("EAAS_ENABLED", "true").lower() == "true"


@dataclass
class SecuritySettings:
    """Configuración general de seguridad"""
    
    anonymization: AnonymizationSettings = None
    encryption: EAASSettings = None
    
    # Si los servicios de seguridad son obligatorios
    # Si es True y un servicio falla, el pipeline falla
    # Si es False, continúa sin la protección
    security_required: bool = os.getenv("SECURITY_REQUIRED", "true").lower() == "true"
    
    # Retención de datos originales (para debugging)
    # IMPORTANTE: Solo habilitar en desarrollo
    retain_original_data: bool = os.getenv("RETAIN_ORIGINAL_DATA", "false").lower() == "true"
    
    def __post_init__(self):
        if self.anonymization is None:
            self.anonymization = AnonymizationSettings()
        if self.encryption is None:
            self.encryption = EAASSettings()


# Singleton de configuración
_security_settings: Optional[SecuritySettings] = None


def get_security_settings() -> SecuritySettings:
    """Obtiene la configuración de seguridad"""
    global _security_settings
    if _security_settings is None:
        _security_settings = SecuritySettings()
    return _security_settings


# ============================================================================
# EJEMPLO DE VARIABLES DE ENTORNO (.env)
# ============================================================================
"""
# ======================================
# SERVICIO DE ANONIMIZACIÓN (LOPDP)
# ======================================
ANON_SERVICE_URL=http://anon-service:8080
ANON_TIMEOUT=60.0
ANON_ENABLED=true
ANON_DEFAULT_LANGUAGE=es

# ======================================
# SERVICIO EAAS (ENCRIPTACIÓN)
# ======================================
EAAS_URL=http://eaas-api-service.workspace-core
EAAS_USERNAME=farmamia
EAAS_PASSWORD=farmamia*2025
EAAS_CLIENT_UUID=dbad817e-3761-40b9-99e4-27fca4224076
EAAS_TIMEOUT=30.0
EAAS_ENABLED=true

# ======================================
# CONFIGURACIÓN GENERAL DE SEGURIDAD
# ======================================
SECURITY_REQUIRED=true
RETAIN_ORIGINAL_DATA=false
"""

