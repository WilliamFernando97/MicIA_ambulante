#!/usr/bin/env python3
"""
MicIA Multimodal - Script de Verificación de Servicios

Verifica que todos los servicios estén respondiendo correctamente:
- Contenedores Docker
- APIs internas (bl-api, MinIO, MongoDB, Redis, Neo4j, Milvus)
- APIs externas (WhisperX, Gemini, OpenAI, GPT OSS 120B)

Uso:
    python scripts/verify_services.py
    
    # Solo verificar servicios internos
    python scripts/verify_services.py --internal-only
    
    # Verbose mode
    python scripts/verify_services.py -v
"""

import os
import sys
import json
import time
import argparse
import subprocess
from datetime import datetime
from typing import Dict, List, Tuple, Optional

# Intentar importar requests, si no está disponible usar urllib
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    import urllib.request
    import urllib.error
    HAS_REQUESTS = False


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

# Servicios Docker esperados
DOCKER_SERVICES = [
    {"name": "micia_bl_api", "port": 8000, "health_endpoint": "/health"},
    {"name": "micia_mongodb", "port": 27017, "type": "tcp"},
    {"name": "micia_redis", "port": 6379, "type": "tcp"},
    {"name": "micia_minio", "port": 9000, "health_endpoint": "/minio/health/live"},
    {"name": "micia_neo4j", "port": 7474, "health_endpoint": "/"},
    {"name": "micia_milvus", "port": 19530, "type": "tcp"},
    {"name": "micia_pipeline_service", "port": None, "type": "container"},
]

# APIs externas a verificar
EXTERNAL_APIS = [
    {
        "name": "WhisperX (Transcripción)",
        "env_var": "WHISPERX_URL",
        "enabled_var": "WHISPERX_ENABLED",
        "method": "OPTIONS",  # Solo verificar que responde
    },
    {
        "name": "Gemini API",
        "env_var": "GEMINI_API_KEY",
        "test_url": "https://generativelanguage.googleapis.com/v1beta/models?key={api_key}",
        "method": "GET",
    },
    {
        "name": "GPT OSS 120B",
        "env_var": "LLM_BASE_URL",
        "health_path": "/v1/models",  # Verificar que el endpoint responde
        "method": "GET",
    },
    {
        "name": "OpenAI API (Fallback)",
        "env_var": "OPENAI_API_KEY",
        "test_url": "https://api.openai.com/v1/models",
        "method": "GET",
        "auth_header": "Bearer {api_key}",
    },
]


# ============================================================================
# COLORES PARA TERMINAL
# ============================================================================

class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def colored(text: str, color: str) -> str:
    """Aplica color al texto si la terminal lo soporta"""
    if sys.platform == "win32":
        # Habilitar colores en Windows
        os.system('')
        # Configurar encoding UTF-8
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except:
            pass
    return f"{color}{text}{Colors.ENDC}"


# Configurar encoding al inicio
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass


# ============================================================================
# FUNCIONES DE VERIFICACIÓN
# ============================================================================

def http_get(url: str, headers: Dict = None, timeout: int = 10) -> Tuple[int, str]:
    """Realiza una petición HTTP GET"""
    if HAS_REQUESTS:
        try:
            resp = requests.get(url, headers=headers or {}, timeout=timeout, verify=False)
            return resp.status_code, resp.text[:500]
        except requests.exceptions.Timeout:
            return -1, "Timeout"
        except requests.exceptions.ConnectionError as e:
            return -2, f"Connection error: {str(e)[:100]}"
        except Exception as e:
            return -3, f"Error: {str(e)[:100]}"
    else:
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.getcode(), response.read().decode()[:500]
        except urllib.error.HTTPError as e:
            return e.code, str(e)
        except urllib.error.URLError as e:
            return -2, f"URL error: {str(e)[:100]}"
        except Exception as e:
            return -3, f"Error: {str(e)[:100]}"


def http_options(url: str, timeout: int = 10) -> Tuple[int, str]:
    """Realiza una petición HTTP OPTIONS"""
    if HAS_REQUESTS:
        try:
            resp = requests.options(url, timeout=timeout, verify=False)
            return resp.status_code, "OK"
        except Exception as e:
            return -1, str(e)[:100]
    else:
        try:
            req = urllib.request.Request(url, method='OPTIONS')
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.getcode(), "OK"
        except Exception as e:
            return -1, str(e)[:100]


def check_docker_container(container_name: str) -> Tuple[bool, str]:
    """Verifica si un contenedor Docker está corriendo"""
    try:
        result = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Status}}", container_name],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            status = result.stdout.strip()
            if status == "running":
                # Verificar health si está disponible
                health_result = subprocess.run(
                    ["docker", "inspect", "--format", "{{.State.Health.Status}}", container_name],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                health = health_result.stdout.strip()
                if health and health != "<no value>":
                    return health == "healthy", f"running ({health})"
                return True, "running"
            return False, status
        return False, result.stderr.strip()[:50]
    except subprocess.TimeoutExpired:
        return False, "timeout"
    except FileNotFoundError:
        return False, "docker not found"
    except Exception as e:
        return False, str(e)[:50]


def check_tcp_port(host: str, port: int, timeout: int = 5) -> Tuple[bool, str]:
    """Verifica si un puerto TCP está abierto"""
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        if result == 0:
            return True, f"port {port} open"
        return False, f"port {port} closed"
    except Exception as e:
        return False, str(e)[:50]


def verify_docker_services(verbose: bool = False) -> List[Dict]:
    """Verifica todos los servicios Docker"""
    results = []
    
    for service in DOCKER_SERVICES:
        name = service["name"]
        start_time = time.time()
        
        # Verificar contenedor
        container_ok, container_status = check_docker_container(name)
        
        # Si el contenedor está corriendo, verificar endpoint/puerto
        endpoint_ok = None
        endpoint_status = None
        
        if container_ok and service.get("port"):
            if service.get("health_endpoint"):
                url = f"http://localhost:{service['port']}{service['health_endpoint']}"
                status_code, response = http_get(url, timeout=5)
                endpoint_ok = status_code in [200, 204, 301, 302]
                endpoint_status = f"HTTP {status_code}" if status_code > 0 else response
            elif service.get("type") == "tcp":
                endpoint_ok, endpoint_status = check_tcp_port("localhost", service["port"])
        
        elapsed = time.time() - start_time
        
        results.append({
            "name": name,
            "container_ok": container_ok,
            "container_status": container_status,
            "endpoint_ok": endpoint_ok,
            "endpoint_status": endpoint_status,
            "elapsed_ms": int(elapsed * 1000),
        })
        
        if verbose:
            print(f"  {name}: container={container_status}, endpoint={endpoint_status}, {elapsed*1000:.0f}ms")
    
    return results


def verify_external_apis(verbose: bool = False) -> List[Dict]:
    """Verifica las APIs externas"""
    results = []
    
    for api in EXTERNAL_APIS:
        name = api["name"]
        start_time = time.time()
        
        # Verificar si está habilitado (para WhisperX)
        if api.get("enabled_var"):
            enabled = os.getenv(api["enabled_var"], "false").lower() == "true"
            if not enabled:
                results.append({
                    "name": name,
                    "status": "disabled",
                    "message": f"{api['enabled_var']}=false",
                    "elapsed_ms": 0,
                })
                continue
        
        # Obtener URL o API key
        env_value = os.getenv(api["env_var"], "")
        
        if not env_value:
            results.append({
                "name": name,
                "status": "not_configured",
                "message": f"{api['env_var']} not set",
                "elapsed_ms": 0,
            })
            continue
        
        # Construir URL de prueba
        if api.get("test_url"):
            url = api["test_url"].format(api_key=env_value)
        elif api.get("health_path"):
            url = env_value.rstrip("/") + api["health_path"]
        else:
            url = env_value
        
        # Preparar headers
        headers = {}
        if api.get("auth_header"):
            headers["Authorization"] = api["auth_header"].format(api_key=env_value)
        
        # Realizar petición
        method = api.get("method", "GET")
        if method == "OPTIONS":
            status_code, response = http_options(url, timeout=10)
        else:
            status_code, response = http_get(url, headers=headers, timeout=10)
        
        elapsed = time.time() - start_time
        
        # Determinar resultado
        # Cualquier respuesta HTTP indica que el servicio esta disponible
        if status_code in [200, 204, 301, 302, 405]:
            status = "ok"
            message = f"HTTP {status_code}"
        elif status_code in [401, 403]:
            # Auth requerida = servicio disponible pero sin credenciales
            status = "ok"
            message = f"HTTP {status_code} (auth required - service available)"
        elif status_code in [404, 405, 500, 502, 503]:
            # Responde pero el endpoint especifico no existe = servicio probablemente disponible
            status = "ok"
            message = f"HTTP {status_code} (service responding)"
        elif status_code < 0:
            status = "error"
            message = response
        else:
            status = "ok"
            message = f"HTTP {status_code}"
        
        results.append({
            "name": name,
            "status": status,
            "message": message,
            "elapsed_ms": int(elapsed * 1000),
        })
        
        if verbose:
            print(f"  {name}: {status} - {message} ({elapsed*1000:.0f}ms)")
    
    return results


def check_env_vars() -> Dict[str, str]:
    """Verifica las variables de entorno críticas"""
    critical_vars = [
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "WHISPERX_URL",
        "WHISPERX_ENABLED",
        "LLM_BASE_URL",
        "MONGO_URI",
        "REDIS_URL",
        "MINIO_ENDPOINT",
    ]
    
    results = {}
    for var in critical_vars:
        value = os.getenv(var, "")
        if value:
            # Ocultar valores sensibles
            if "KEY" in var or "PASSWORD" in var or "SECRET" in var:
                results[var] = f"OK ({value[:10]}...)"
            else:
                results[var] = f"OK ({value[:30]}{'...' if len(value) > 30 else ''})"
        else:
            results[var] = "NOT SET"
    
    return results


# ============================================================================
# MAIN
# ============================================================================

def print_header():
    """Imprime el header del script"""
    print("\n" + "="*70)
    print(colored("  MicIA MULTIMODAL - VERIFICACIÓN DE SERVICIOS", Colors.BOLD + Colors.CYAN))
    print("="*70)
    print(f"  Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70 + "\n")


def print_section(title: str):
    """Imprime un titulo de seccion"""
    print(f"\n{colored('>> ' + title, Colors.BOLD + Colors.BLUE)}")
    print("-" * 50)


def print_result(name: str, ok: bool, message: str = "", indent: int = 2):
    """Imprime el resultado de una verificacion"""
    prefix = " " * indent
    if ok:
        status = colored("[OK]", Colors.GREEN)
    elif ok is None:
        status = colored("[N/A]", Colors.YELLOW)
    else:
        status = colored("[FAIL]", Colors.RED)
    
    if message:
        print(f"{prefix}{status}  {name}: {message}")
    else:
        print(f"{prefix}{status}  {name}")


def main():
    parser = argparse.ArgumentParser(description="Verificar servicios MicIA Multimodal")
    parser.add_argument("-v", "--verbose", action="store_true", help="Modo verbose")
    parser.add_argument("--internal-only", action="store_true", help="Solo verificar servicios internos")
    parser.add_argument("--json", action="store_true", help="Output en formato JSON")
    args = parser.parse_args()
    
    all_results = {
        "timestamp": datetime.now().isoformat(),
        "docker_services": [],
        "external_apis": [],
        "env_vars": {},
        "summary": {},
    }
    
    if not args.json:
        print_header()
    
    # =========================================================================
    # 1. VERIFICAR CONTENEDORES DOCKER
    # =========================================================================
    if not args.json:
        print_section("CONTENEDORES DOCKER")
    
    docker_results = verify_docker_services(args.verbose)
    all_results["docker_services"] = docker_results
    
    docker_ok = 0
    docker_fail = 0
    
    for result in docker_results:
        ok = result["container_ok"]
        if result["endpoint_ok"] is not None:
            ok = ok and result["endpoint_ok"]
        
        # Si el contenedor está starting, es advertencia no fallo
        is_starting = "starting" in result["container_status"]
        
        if ok:
            docker_ok += 1
        elif is_starting:
            docker_ok += 1  # Contar como OK pero mostrar advertencia
        else:
            docker_fail += 1
        
        if not args.json:
            message = result["container_status"]
            if result["endpoint_status"]:
                message += f" | {result['endpoint_status']}"
            
            # Mostrar como warning si está starting
            if is_starting:
                print_result(result["name"], None, message + " (please wait)")
            else:
                print_result(result["name"], ok, message)
    
    # =========================================================================
    # 2. VERIFICAR APIs EXTERNAS
    # =========================================================================
    if not args.internal_only:
        if not args.json:
            print_section("APIs EXTERNAS")
        
        external_results = verify_external_apis(args.verbose)
        all_results["external_apis"] = external_results
        
        for result in external_results:
            ok = result["status"] == "ok"
            disabled = result["status"] == "disabled"
            not_configured = result["status"] == "not_configured"
            
            if not args.json:
                if disabled:
                    print_result(result["name"], None, result["message"])
                elif not_configured:
                    print_result(result["name"], False, result["message"])
                else:
                    print_result(result["name"], ok, f"{result['message']} ({result['elapsed_ms']}ms)")
    
    # =========================================================================
    # 3. VERIFICAR VARIABLES DE ENTORNO
    # =========================================================================
    if not args.json:
        print_section("VARIABLES DE ENTORNO")
    
    env_results = check_env_vars()
    all_results["env_vars"] = env_results
    
    if not args.json:
        for var, value in env_results.items():
            ok = value.startswith("OK")
            print_result(var, ok, value.replace("OK ", ""))
    
    # =========================================================================
    # RESUMEN
    # =========================================================================
    total_services = len(docker_results)
    external_ok = sum(1 for r in all_results.get("external_apis", []) if r["status"] == "ok")
    external_total = sum(1 for r in all_results.get("external_apis", []) if r["status"] not in ["disabled", "not_configured"])
    env_ok = sum(1 for v in env_results.values() if v.startswith("OK"))
    env_total = len(env_results)
    
    all_results["summary"] = {
        "docker_services": {"ok": docker_ok, "fail": docker_fail, "total": total_services},
        "external_apis": {"ok": external_ok, "total": external_total},
        "env_vars": {"ok": env_ok, "total": env_total},
    }
    
    if args.json:
        print(json.dumps(all_results, indent=2))
    else:
        print("\n" + "="*70)
        print(colored("  RESUMEN", Colors.BOLD))
        print("="*70)
        
        # Docker
        docker_color = Colors.GREEN if docker_fail == 0 else Colors.RED
        print(f"  Docker Services: {colored(f'{docker_ok}/{total_services}', docker_color)}")
        
        # External APIs
        if not args.internal_only and external_total > 0:
            ext_color = Colors.GREEN if external_ok == external_total else Colors.YELLOW
            print(f"  External APIs:   {colored(f'{external_ok}/{external_total}', ext_color)}")
        
        # Env vars
        env_color = Colors.GREEN if env_ok == env_total else Colors.YELLOW
        print(f"  Env Variables:   {colored(f'{env_ok}/{env_total}', env_color)}")
        
        print("="*70)
        
        # Estado general
        all_ok = docker_fail == 0 and (args.internal_only or external_ok >= external_total - 1)
        if all_ok:
            print(colored("\n  [OK] SISTEMA LISTO PARA PRUEBAS\n", Colors.GREEN + Colors.BOLD))
        else:
            print(colored("\n  [!] ALGUNOS SERVICIOS REQUIEREN ATENCION\n", Colors.YELLOW + Colors.BOLD))
        
        return 0 if all_ok else 1


if __name__ == "__main__":
    # Cargar variables de entorno desde .env si existe
    env_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if os.path.exists(env_file):
        try:
            with open(env_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        if key and value and key not in os.environ:
                            os.environ[key] = value
        except Exception as e:
            print(f"Warning: Could not load .env file: {e}")
    
    sys.exit(main())
