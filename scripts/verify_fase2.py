#!/usr/bin/env python3
"""
Script de Verificación - FASE 2: Base de Datos Vectorial de SKUs (Milvus + CLIP)

Este script verifica que todos los componentes de la FASE 2 estén correctamente
implementados y funcionando.

Verificaciones:
1. Servicios creados (MilvusClient, CLIPService)
2. Scripts de inicialización y carga
3. Configuración YAML de productos
4. Integración en video_nodes.py
5. Docker-compose con servicios de Milvus
6. Conexión a Milvus (opcional, si está corriendo)

Uso:
    python scripts/verify_fase2.py
    python scripts/verify_fase2.py --test-connection
"""

import os
import sys
from pathlib import Path

# Fix encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Directorio base
BASE_DIR = Path(__file__).parent.parent
PIPELINE_SERVICE = BASE_DIR / "pipeline-service"
SCRIPTS_DIR = BASE_DIR / "scripts"


def print_header(title: str):
    """Imprimir encabezado de sección."""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_check(name: str, passed: bool, details: str = ""):
    """Imprimir resultado de verificación."""
    status = "[OK]" if passed else "[ERROR]"
    print(f"  {status} {name}")
    if details and not passed:
        print(f"       -> {details}")


def print_warn(name: str, details: str = ""):
    """Imprimir advertencia."""
    print(f"  [WARN] {name}")
    if details:
        print(f"       -> {details}")


def check_file_exists(path: Path, description: str) -> bool:
    """Verificar que un archivo existe."""
    exists = path.exists()
    print_check(description, exists, f"No encontrado: {path}")
    return exists


def check_file_contains(path: Path, content: str, description: str) -> bool:
    """Verificar que un archivo contiene cierto contenido."""
    if not path.exists():
        print_check(description, False, f"Archivo no existe: {path}")
        return False
    
    try:
        text = path.read_text(encoding='utf-8')
        contains = content in text
        print_check(description, contains, f"No contiene: {content[:50]}...")
        return contains
    except Exception as e:
        print_check(description, False, f"Error leyendo archivo: {e}")
        return False


def verify_services():
    """Verificar que los servicios están creados."""
    print_header("VERIFICACIÓN DE SERVICIOS")
    
    services_dir = PIPELINE_SERVICE / "app" / "services"
    
    all_passed = True
    
    # MilvusClient
    milvus_client = services_dir / "milvus_client.py"
    if check_file_exists(milvus_client, "MilvusClient service"):
        all_passed &= check_file_contains(
            milvus_client, 
            "class MilvusClient", 
            "  -> Clase MilvusClient definida"
        )
        all_passed &= check_file_contains(
            milvus_client, 
            "def search_products", 
            "  -> Método search_products"
        )
        all_passed &= check_file_contains(
            milvus_client, 
            "def insert_product", 
            "  -> Método insert_product"
        )
    else:
        all_passed = False
    
    # CLIPService
    clip_service = services_dir / "clip_service.py"
    if check_file_exists(clip_service, "CLIPService service"):
        all_passed &= check_file_contains(
            clip_service, 
            "class CLIPService", 
            "  -> Clase CLIPService definida"
        )
        all_passed &= check_file_contains(
            clip_service, 
            "def get_image_embedding", 
            "  -> Método get_image_embedding"
        )
        all_passed &= check_file_contains(
            clip_service, 
            "def get_text_embedding", 
            "  -> Método get_text_embedding"
        )
    else:
        all_passed = False
    
    # __init__.py actualizado
    init_file = services_dir / "__init__.py"
    if check_file_exists(init_file, "Services __init__.py"):
        all_passed &= check_file_contains(
            init_file, 
            "MilvusClient", 
            "  -> Export MilvusClient"
        )
        all_passed &= check_file_contains(
            init_file, 
            "CLIPService", 
            "  -> Export CLIPService"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_scripts():
    """Verificar scripts de inicialización."""
    print_header("VERIFICACIÓN DE SCRIPTS")
    
    all_passed = True
    
    # Script de inicialización de Milvus
    init_milvus = SCRIPTS_DIR / "init_milvus_collection.py"
    if check_file_exists(init_milvus, "Script init_milvus_collection.py"):
        all_passed &= check_file_contains(
            init_milvus, 
            "create_collection", 
            "  -> Función create_collection"
        )
        all_passed &= check_file_contains(
            init_milvus, 
            "EMBEDDING_DIM = 512", 
            "  -> Dimensión CLIP correcta (512)"
        )
    else:
        all_passed = False
    
    # Script de carga de SKUs
    load_skus = SCRIPTS_DIR / "load_sample_skus.py"
    if check_file_exists(load_skus, "Script load_sample_skus.py"):
        all_passed &= check_file_contains(
            load_skus, 
            "SAMPLE_PRODUCTS", 
            "  -> Productos de ejemplo definidos"
        )
        all_passed &= check_file_contains(
            load_skus, 
            "insert_products", 
            "  -> Función insert_products"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_config():
    """Verificar configuración YAML."""
    print_header("VERIFICACIÓN DE CONFIGURACIÓN")
    
    all_passed = True
    
    # YAML de productos
    yaml_config = PIPELINE_SERVICE / "config" / "productos_farmacia.yaml"
    if check_file_exists(yaml_config, "Configuración productos_farmacia.yaml"):
        all_passed &= check_file_contains(
            yaml_config, 
            "productos:", 
            "  -> Sección productos definida"
        )
        all_passed &= check_file_contains(
            yaml_config, 
            "categorias:", 
            "  -> Sección categorías definida"
        )
        all_passed &= check_file_contains(
            yaml_config, 
            "MED-001", 
            "  -> SKU de ejemplo (MED-001)"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_video_nodes():
    """Verificar integración en video_nodes.py."""
    print_header("VERIFICACIÓN DE VIDEO_NODES")
    
    video_nodes = PIPELINE_SERVICE / "graph" / "nodes" / "video_nodes.py"
    
    all_passed = True
    
    if check_file_exists(video_nodes, "video_nodes.py"):
        all_passed &= check_file_contains(
            video_nodes, 
            "_get_clip_service", 
            "  -> Helper _get_clip_service"
        )
        all_passed &= check_file_contains(
            video_nodes, 
            "_get_milvus_client", 
            "  -> Helper _get_milvus_client"
        )
        all_passed &= check_file_contains(
            video_nodes, 
            "FASE 2", 
            "  -> Comentarios de FASE 2"
        )
        all_passed &= check_file_contains(
            video_nodes, 
            "CLIPService centralizado", 
            "  -> Uso de CLIPService centralizado"
        )
        all_passed &= check_file_contains(
            video_nodes, 
            "MilvusClient centralizado", 
            "  -> Uso de MilvusClient centralizado"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_docker_compose():
    """Verificar configuración de Docker Compose."""
    print_header("VERIFICACIÓN DE DOCKER-COMPOSE")
    
    docker_compose = BASE_DIR / "docker-compose.yml"
    
    all_passed = True
    
    if check_file_exists(docker_compose, "docker-compose.yml"):
        all_passed &= check_file_contains(
            docker_compose, 
            "milvus:", 
            "  -> Servicio milvus definido"
        )
        all_passed &= check_file_contains(
            docker_compose, 
            "etcd:", 
            "  -> Servicio etcd definido"
        )
        all_passed &= check_file_contains(
            docker_compose, 
            "milvus_minio:", 
            "  -> Servicio milvus_minio definido"
        )
        all_passed &= check_file_contains(
            docker_compose, 
            "19530:", 
            "  -> Puerto Milvus (19530)"
        )
        all_passed &= check_file_contains(
            docker_compose, 
            "MILVUS_HOST", 
            "  -> Variable MILVUS_HOST"
        )
        all_passed &= check_file_contains(
            docker_compose, 
            "CLIP_MODEL", 
            "  -> Variable CLIP_MODEL"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_requirements():
    """Verificar dependencias en requirements.txt."""
    print_header("VERIFICACIÓN DE DEPENDENCIAS")
    
    requirements = PIPELINE_SERVICE / "requirements.txt"
    
    all_passed = True
    
    if check_file_exists(requirements, "requirements.txt"):
        all_passed &= check_file_contains(requirements, "pymilvus", "  -> pymilvus")
        all_passed &= check_file_contains(requirements, "transformers", "  -> transformers")
        all_passed &= check_file_contains(requirements, "torch", "  -> torch")
        all_passed &= check_file_contains(requirements, "Pillow", "  -> Pillow")
    else:
        all_passed = False
    
    return all_passed


def test_milvus_connection():
    """Probar conexión a Milvus (opcional)."""
    print_header("TEST DE CONEXIÓN A MILVUS")
    
    try:
        from pymilvus import connections, utility
        
        milvus_host = os.getenv("MILVUS_HOST", "localhost")
        milvus_port = int(os.getenv("MILVUS_PORT", "19530"))
        
        print(f"  Conectando a {milvus_host}:{milvus_port}...")
        
        connections.connect(
            alias="default",
            host=milvus_host,
            port=milvus_port,
        )
        
        print_check("Conexión a Milvus", True)
        
        # Verificar colección
        collection_name = os.getenv("MILVUS_COLLECTION", "productos_farmacia")
        has_collection = utility.has_collection(collection_name)
        print_check(f"Colección '{collection_name}' existe", has_collection)
        
        if has_collection:
            from pymilvus import Collection
            collection = Collection(collection_name)
            print(f"  -> Entidades: {collection.num_entities}")
        
        connections.disconnect("default")
        return True
        
    except ImportError:
        print_warn("pymilvus no instalado", "pip install pymilvus")
        return False
    except Exception as e:
        print_check("Conexión a Milvus", False, str(e))
        print_warn("Milvus no está corriendo", "docker-compose up -d milvus")
        return False


def test_clip_availability():
    """Probar disponibilidad de CLIP."""
    print_header("TEST DE DISPONIBILIDAD CLIP")
    
    try:
        import torch
        cuda_available = torch.cuda.is_available()
        device = "cuda" if cuda_available else "cpu"
        print_check(f"PyTorch disponible (device: {device})", True)
        
        from transformers import CLIPProcessor, CLIPModel
        print_check("transformers (CLIP) disponible", True)
        
        return True
        
    except ImportError as e:
        print_check("Dependencias CLIP", False, str(e))
        print_warn("Instalar dependencias", "pip install torch transformers")
        return False


def main():
    """Función principal."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Verificar FASE 2: Base de Datos Vectorial de SKUs"
    )
    parser.add_argument(
        "--test-connection",
        action="store_true",
        help="Probar conexión a Milvus (requiere que esté corriendo)"
    )
    parser.add_argument(
        "--test-clip",
        action="store_true",
        help="Probar disponibilidad de CLIP"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("  VERIFICACIÓN FASE 2: Base de Datos Vectorial de SKUs")
    print("  (Milvus + CLIP)")
    print("=" * 60)
    
    results = {
        "services": verify_services(),
        "scripts": verify_scripts(),
        "config": verify_config(),
        "video_nodes": verify_video_nodes(),
        "docker_compose": verify_docker_compose(),
        "requirements": verify_requirements(),
    }
    
    # Tests opcionales
    if args.test_connection:
        results["milvus_connection"] = test_milvus_connection()
    
    if args.test_clip:
        results["clip_available"] = test_clip_availability()
    
    # Resumen
    print_header("RESUMEN")
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for name, result in results.items():
        status = "[OK]" if result else "[ERROR]"
        print(f"  {status} {name.replace('_', ' ').title()}")
    
    print("\n" + "-" * 60)
    print(f"  Total: {passed}/{total} verificaciones pasadas")
    
    if passed == total:
        print("\n  [OK] FASE 2 COMPLETADA EXITOSAMENTE!")
        print("\n  Próximos pasos:")
        print("  1. Levantar servicios: docker-compose up -d milvus etcd milvus_minio")
        print("  2. Inicializar colección: python scripts/init_milvus_collection.py")
        print("  3. Cargar SKUs: python scripts/load_sample_skus.py")
        print("  4. Continuar con FASE 3: Pipeline de Video")
        return 0
    else:
        print("\n  [ERROR] FASE 2 tiene verificaciones fallidas")
        print("  Revisar los errores arriba y corregir antes de continuar.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
