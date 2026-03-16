"""
Script de verificacion FASE 0

Verifica que la limpieza y preparacion del proyecto fue exitosa.
Ejecutar: python scripts/verify_fase0.py
"""

import sys
import os
from pathlib import Path

# Configurar encoding para Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Agregar paths para imports
BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR / "pipeline-service"))

def check_file_exists(path: Path, description: str) -> bool:
    """Verifica si un archivo existe"""
    exists = path.exists()
    status = "[OK]" if exists else "[ERROR]"
    print(f"  {status} {description}: {path.name}")
    return exists

def check_file_not_exists(path: Path, description: str) -> bool:
    """Verifica que un archivo NO exista (fue eliminado)"""
    not_exists = not path.exists()
    status = "[OK]" if not_exists else "[ERROR]"
    print(f"  {status} {description}: {path.name}")
    return not_exists

def check_import(module_name: str) -> bool:
    """Verifica que un modulo se pueda importar"""
    try:
        __import__(module_name)
        print(f"  [OK] Import exitoso: {module_name}")
        return True
    except Exception as e:
        print(f"  [ERROR] Error importando {module_name}: {e}")
        return False

def main():
    print("=" * 60)
    print("VERIFICACION FASE 0 - Limpieza de Componentes")
    print("=" * 60)
    print()
    
    errors = []
    
    # ==========================================================================
    # 1. Verificar que llava-server fue eliminado
    # ==========================================================================
    print("1. Verificando eliminacion de LLaVA...")
    
    llava_server = BASE_DIR / "llava-server" / "server.py"
    if not check_file_not_exists(llava_server, "llava-server/server.py"):
        errors.append("llava-server/server.py no fue eliminado")
    
    # ==========================================================================
    # 2. Verificar archivos actualizados
    # ==========================================================================
    print("\n2. Verificando archivos actualizados...")
    
    files_to_check = [
        (BASE_DIR / "pipeline-service" / "graph" / "nodes" / "fusion_nodes.py", "fusion_nodes.py (timestamping)"),
        (BASE_DIR / "pipeline-service" / "graph" / "nodes" / "video_nodes.py", "video_nodes.py (YOLO/CLIP)"),
        (BASE_DIR / "pipeline-service" / "graph" / "farmamia_fusion_graph.py", "farmamia_fusion_graph.py"),
        (BASE_DIR / "pipeline-service" / "graph" / "state.py", "state.py"),
        (BASE_DIR / "pipeline-service" / "app" / "services" / "gemini_client.py", "gemini_client.py"),
        (BASE_DIR / "pipeline-service" / "requirements.txt", "requirements.txt"),
        (BASE_DIR / "docker-compose.yml", "docker-compose.yml"),
        (BASE_DIR / ".env.example", ".env.example"),
    ]
    
    for path, desc in files_to_check:
        if not check_file_exists(path, desc):
            errors.append(f"{desc} no existe")
    
    # ==========================================================================
    # 3. Verificar contenido de archivos clave
    # ==========================================================================
    print("\n3. Verificando contenido de archivos...")
    
    # Verificar que docker-compose no tenga llava
    docker_compose = BASE_DIR / "docker-compose.yml"
    if docker_compose.exists():
        content = docker_compose.read_text(encoding='utf-8')
        if "llava:" in content.lower() and "# llava" not in content.lower():
            print("  [WARN] docker-compose.yml puede aun contener referencias a LLaVA")
        else:
            print("  [OK] docker-compose.yml no contiene servicio LLaVA activo")
        
        if "milvus:" in content.lower():
            print("  [OK] docker-compose.yml contiene servicio Milvus")
        else:
            print("  [ERROR] docker-compose.yml no contiene servicio Milvus")
            errors.append("Milvus no esta en docker-compose.yml")
        
        if "neo4j:" in content.lower():
            print("  [OK] docker-compose.yml contiene servicio Neo4j")
        else:
            print("  [ERROR] docker-compose.yml no contiene servicio Neo4j")
            errors.append("Neo4j no esta en docker-compose.yml")
        
        if "GEMINI_API_KEY" in content:
            print("  [OK] docker-compose.yml contiene configuracion Gemini")
        else:
            print("  [WARN] docker-compose.yml no tiene GEMINI_API_KEY")
    
    # Verificar fusion_nodes tiene timestamping
    fusion_nodes = BASE_DIR / "pipeline-service" / "graph" / "nodes" / "fusion_nodes.py"
    if fusion_nodes.exists():
        content = fusion_nodes.read_text(encoding='utf-8')
        if "timestamping_node" in content:
            print("  [OK] fusion_nodes.py contiene timestamping_node")
        else:
            print("  [ERROR] fusion_nodes.py no tiene timestamping_node")
            errors.append("timestamping_node no encontrado")
    
    # Verificar video_nodes tiene YOLO
    video_nodes = BASE_DIR / "pipeline-service" / "graph" / "nodes" / "video_nodes.py"
    if video_nodes.exists():
        content = video_nodes.read_text(encoding='utf-8')
        if "yolo_detection_node" in content:
            print("  [OK] video_nodes.py contiene yolo_detection_node")
        else:
            print("  [ERROR] video_nodes.py no tiene yolo_detection_node")
            errors.append("yolo_detection_node no encontrado")
        
        if "clip_embedding_node" in content:
            print("  [OK] video_nodes.py contiene clip_embedding_node")
        else:
            print("  [ERROR] video_nodes.py no tiene clip_embedding_node")
            errors.append("clip_embedding_node no encontrado")
        
        if "product_match_node" in content:
            print("  [OK] video_nodes.py contiene product_match_node (Milvus)")
        else:
            print("  [ERROR] video_nodes.py no tiene product_match_node")
            errors.append("product_match_node no encontrado")
    
    # ==========================================================================
    # 4. Verificar imports (opcional - puede fallar si faltan dependencias)
    # ==========================================================================
    print("\n4. Verificando imports (puede requerir dependencias instaladas)...")
    
    # Solo verificar sintaxis, no imports completos
    print("  [SKIP] Saltando verificacion de imports (ejecutar con dependencias instaladas)")
    
    # ==========================================================================
    # Resumen
    # ==========================================================================
    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)
    
    if errors:
        print(f"\n[FAIL] Se encontraron {len(errors)} errores:")
        for error in errors:
            print(f"   - {error}")
        print("\nFASE 0 INCOMPLETA")
        return 1
    else:
        print("\n[SUCCESS] FASE 0 completada exitosamente!")
        print("\nProximos pasos:")
        print("  1. Copiar .env.example a .env")
        print("  2. Configurar GEMINI_API_KEY en .env")
        print("  3. Ejecutar: docker-compose up -d")
        print("  4. Continuar con FASE 1 (APK Chunking)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
