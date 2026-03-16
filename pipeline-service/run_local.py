#!/usr/bin/env python3
"""
Script para ejecutar el Pipeline Service localmente (sin Docker)

Este servicio es completamente autónomo con copias locales de graph/ y config/
"""
import sys
import os

# Agregar el directorio del servicio al path
SERVICE_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SERVICE_ROOT)

if __name__ == "__main__":
    import uvicorn
    from app.core.config import settings
    
    print(f"🚀 Iniciando Pipeline Service en http://{settings.api_host}:{settings.api_port}")
    print(f"📁 Service root: {SERVICE_ROOT}")
    print(f"📖 Documentación: http://localhost:{settings.api_port}/docs")
    print(f"📦 Usando copias locales de graph/ y config/")
    
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        reload_dirs=[
            SERVICE_ROOT, 
            os.path.join(SERVICE_ROOT, "graph"), 
            os.path.join(SERVICE_ROOT, "config")
        ]
    )

