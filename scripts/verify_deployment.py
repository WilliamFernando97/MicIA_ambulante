#!/usr/bin/env python3
"""
FASE 7: Script de Verificacion del Despliegue Local
=====================================================
Verifica que todos los servicios de MicIA Multimodal esten funcionando correctamente.

Uso:
    python scripts/verify_deployment.py

Servicios verificados:
    - MongoDB (puerto 27017)
    - Redis (puerto 6379)
    - MinIO (puertos 9000, 9001)
    - Milvus (puerto 19530, 9091)
    - Neo4j (puertos 7474, 7687)
    - BL-API (puerto 8000)
    - Pipeline-Service (via Redis)
"""

import sys
import os
import json
import subprocess
from datetime import datetime
from typing import Dict, List, Tuple, Optional

# Asegurar encoding UTF-8 en Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# ============================================================================
# CONFIGURACION
# ============================================================================

SERVICES = {
    "MongoDB": {
        "host": "localhost",
        "port": 27017,
        "check_type": "tcp"
    },
    "Redis": {
        "host": "localhost",
        "port": 6379,
        "check_type": "tcp"
    },
    "MinIO API": {
        "host": "localhost",
        "port": 9000,
        "check_type": "http",
        "path": "/minio/health/live"
    },
    "MinIO Console": {
        "host": "localhost",
        "port": 9001,
        "check_type": "tcp"
    },
    "Milvus": {
        "host": "localhost",
        "port": 19530,
        "check_type": "tcp"
    },
    "Milvus Health": {
        "host": "localhost",
        "port": 9091,
        "check_type": "http",
        "path": "/healthz"
    },
    "Neo4j HTTP": {
        "host": "localhost",
        "port": 7474,
        "check_type": "tcp"
    },
    "Neo4j Bolt": {
        "host": "localhost",
        "port": 7687,
        "check_type": "tcp"
    },
    "BL-API Health": {
        "host": "localhost",
        "port": 8000,
        "check_type": "http",
        "path": "/health"
    },
    "BL-API Root": {
        "host": "localhost",
        "port": 8000,
        "check_type": "http",
        "path": "/"
    },
    "BL-API Charts": {
        "host": "localhost",
        "port": 8000,
        "check_type": "http",
        "path": "/api/charts/"
    }
}

# ============================================================================
# FUNCIONES DE VERIFICACION
# ============================================================================

def check_tcp_port(host: str, port: int, timeout: int = 5) -> Tuple[bool, str]:
    """Verifica si un puerto TCP esta accesible"""
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        if result == 0:
            return True, "Puerto accesible"
        else:
            return False, f"Puerto cerrado (error: {result})"
    except socket.timeout:
        return False, "Timeout de conexion"
    except Exception as e:
        return False, str(e)


def check_http_endpoint(host: str, port: int, path: str, timeout: int = 5) -> Tuple[bool, str]:
    """Verifica si un endpoint HTTP responde correctamente"""
    try:
        import urllib.request
        import urllib.error
        
        url = f"http://{host}:{port}{path}"
        req = urllib.request.Request(url, method='GET')
        
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status = response.status
            if status == 200:
                data = response.read().decode('utf-8', errors='replace')
                try:
                    json_data = json.loads(data)
                    preview = str(json_data)[:100] + "..." if len(str(json_data)) > 100 else str(json_data)
                    return True, f"HTTP 200 - {preview}"
                except:
                    return True, f"HTTP {status}"
            else:
                return False, f"HTTP {status}"
    except urllib.error.HTTPError as e:
        return False, f"HTTP Error: {e.code}"
    except urllib.error.URLError as e:
        return False, f"URL Error: {e.reason}"
    except Exception as e:
        return False, str(e)


def check_docker_containers() -> Dict[str, Dict]:
    """Obtiene el estado de los contenedores Docker"""
    try:
        result = subprocess.run(
            ['docker', 'ps', '--format', '{{.Names}}|{{.Status}}'],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        containers = {}
        for line in result.stdout.strip().split('\n'):
            if line and '|' in line:
                name, status = line.split('|', 1)
                containers[name] = {
                    "status": status,
                    "healthy": "healthy" in status.lower(),
                    "running": "up" in status.lower()
                }
        return containers
    except Exception as e:
        return {"error": str(e)}


def verify_service(name: str, config: dict) -> Tuple[bool, str]:
    """Verifica un servicio segun su configuracion"""
    check_type = config.get("check_type", "tcp")
    host = config.get("host", "localhost")
    port = config.get("port")
    
    if check_type == "tcp":
        return check_tcp_port(host, port)
    elif check_type == "http":
        path = config.get("path", "/")
        return check_http_endpoint(host, port, path)
    else:
        return False, f"Tipo de check desconocido: {check_type}"


# ============================================================================
# MAIN
# ============================================================================

def main():
    print("=" * 70)
    print("   MICIA MULTIMODAL - VERIFICACION DE DESPLIEGUE LOCAL")
    print("   Fecha: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 70)
    print()
    
    # 1. Verificar contenedores Docker
    print("[1/3] VERIFICANDO CONTENEDORES DOCKER...")
    print("-" * 50)
    
    containers = check_docker_containers()
    
    if "error" in containers:
        print(f"   [ERROR] No se pudo obtener estado de Docker: {containers['error']}")
    else:
        micia_containers = {k: v for k, v in containers.items() if k.startswith('micia_')}
        
        for name, info in sorted(micia_containers.items()):
            status_icon = "[OK]" if info['running'] else "[ERROR]"
            health_info = " (healthy)" if info['healthy'] else ""
            print(f"   {status_icon} {name}: {info['status']}")
        
        running = sum(1 for v in micia_containers.values() if v['running'])
        print(f"\n   Total: {running}/{len(micia_containers)} contenedores corriendo")
    
    print()
    
    # 2. Verificar servicios/puertos
    print("[2/3] VERIFICANDO SERVICIOS Y ENDPOINTS...")
    print("-" * 50)
    
    results = []
    for name, config in SERVICES.items():
        success, message = verify_service(name, config)
        results.append((name, success, message))
        
        status_icon = "[OK]" if success else "[ERROR]"
        port_info = f":{config.get('port', 'N/A')}"
        print(f"   {status_icon} {name}{port_info}: {message[:60]}")
    
    passed = sum(1 for _, success, _ in results if success)
    total = len(results)
    print(f"\n   Total: {passed}/{total} verificaciones exitosas")
    
    print()
    
    # 3. Resumen
    print("[3/3] RESUMEN DEL DESPLIEGUE")
    print("-" * 50)
    
    # Servicios criticos
    critical_services = [
        ("MongoDB", 27017),
        ("Redis", 6379),
        ("MinIO API", 9000),
        ("BL-API Health", 8000)
    ]
    
    critical_ok = True
    for name, port in critical_services:
        result = next((r for r in results if r[0] == name), None)
        if result and result[1]:
            print(f"   [OK] {name} - Funcionando")
        else:
            print(f"   [ERROR] {name} - NO DISPONIBLE")
            critical_ok = False
    
    # Servicios opcionales
    optional_services = [
        ("Milvus", 19530),
        ("Neo4j HTTP", 7474)
    ]
    
    print("\n   Servicios opcionales:")
    for name, port in optional_services:
        result = next((r for r in results if r[0] == name), None)
        status = "[OK]" if (result and result[1]) else "[WARN]"
        print(f"   {status} {name}")
    
    print()
    print("=" * 70)
    
    if critical_ok:
        print("   [OK] DESPLIEGUE EXITOSO - Servicios criticos funcionando")
        print()
        print("   URLs disponibles:")
        print("   - BL-API:        http://localhost:8000/")
        print("   - Health Check:  http://localhost:8000/health")
        print("   - API Charts:    http://localhost:8000/api/charts/")
        print("   - Dashboard:     http://localhost:8000/dashboard")
        print("   - MinIO Console: http://localhost:9001/")
        print("   - Neo4j Browser: http://localhost:7474/")
        print("=" * 70)
        return 0
    else:
        print("   [ERROR] DESPLIEGUE CON ERRORES - Revisar servicios criticos")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())
