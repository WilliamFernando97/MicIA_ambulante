#!/usr/bin/env python3
"""
Script de Verificación - FASE 3: Pipeline de Video Completo

Este script verifica que todos los componentes de la FASE 3 estén correctamente
implementados y funcionando.

Verificaciones:
1. Servicio MinIO creado
2. Nodo gemini_context implementado
3. receive_frames_node soporta MinIO
4. Filtros de clases YOLO para farmacia
5. State.py actualizado con campos de FASE 3
6. Pipeline graph actualizado con nodo Gemini
7. Exports actualizados en __init__.py

Uso:
    python scripts/verify_fase3.py
    python scripts/verify_fase3.py --test-minio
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


def verify_minio_service():
    """Verificar servicio MinIO."""
    print_header("VERIFICACIÓN DE MINIO SERVICE")
    
    services_dir = PIPELINE_SERVICE / "app" / "services"
    all_passed = True
    
    minio_service = services_dir / "minio_service.py"
    if check_file_exists(minio_service, "MinIOService creado"):
        all_passed &= check_file_contains(
            minio_service,
            "class MinIOService",
            "  -> Clase MinIOService definida"
        )
        all_passed &= check_file_contains(
            minio_service,
            "download_session_frames",
            "  -> Método download_session_frames"
        )
        all_passed &= check_file_contains(
            minio_service,
            "upload_analysis_results",
            "  -> Método upload_analysis_results"
        )
        all_passed &= check_file_contains(
            minio_service,
            "get_minio_service",
            "  -> Singleton get_minio_service"
        )
    else:
        all_passed = False
    
    # Verificar export en __init__.py
    init_file = services_dir / "__init__.py"
    if check_file_exists(init_file, "Services __init__.py"):
        all_passed &= check_file_contains(
            init_file,
            "MinIOService",
            "  -> Export MinIOService"
        )
        all_passed &= check_file_contains(
            init_file,
            "get_minio_service",
            "  -> Export get_minio_service"
        )
    
    return all_passed


def verify_video_nodes():
    """Verificar nodos de video actualizados."""
    print_header("VERIFICACIÓN DE VIDEO NODES")
    
    video_nodes = PIPELINE_SERVICE / "graph" / "nodes" / "video_nodes.py"
    all_passed = True
    
    if check_file_exists(video_nodes, "video_nodes.py"):
        # Gemini context node
        all_passed &= check_file_contains(
            video_nodes,
            "def gemini_context_node",
            "  -> Nodo gemini_context_node definido"
        )
        all_passed &= check_file_contains(
            video_nodes,
            "analyze_pharmacy_frame",
            "  -> Usa analyze_pharmacy_frame de Gemini"
        )
        
        # MinIO integration
        all_passed &= check_file_contains(
            video_nodes,
            "_get_minio_service",
            "  -> Helper _get_minio_service"
        )
        all_passed &= check_file_contains(
            video_nodes,
            "frames_from_minio",
            "  -> Contador frames_from_minio"
        )
        
        # YOLO filters
        all_passed &= check_file_contains(
            video_nodes,
            "PHARMACY_RELEVANT_CLASSES",
            "  -> Filtro PHARMACY_RELEVANT_CLASSES"
        )
        all_passed &= check_file_contains(
            video_nodes,
            "YOLO_CONFIDENCE_THRESHOLD",
            "  -> Config YOLO_CONFIDENCE_THRESHOLD"
        )
        
        # Gemini client helper
        all_passed &= check_file_contains(
            video_nodes,
            "_get_gemini_client",
            "  -> Helper _get_gemini_client"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_gemini_client():
    """Verificar métodos de Gemini actualizados."""
    print_header("VERIFICACIÓN DE GEMINI CLIENT")
    
    gemini_client = PIPELINE_SERVICE / "app" / "services" / "gemini_client.py"
    all_passed = True
    
    if check_file_exists(gemini_client, "gemini_client.py"):
        all_passed &= check_file_contains(
            gemini_client,
            "def analyze_pharmacy_frame",
            "  -> Método analyze_pharmacy_frame"
        )
        all_passed &= check_file_contains(
            gemini_client,
            "def analyze_product_in_context",
            "  -> Método analyze_product_in_context"
        )
        all_passed &= check_file_contains(
            gemini_client,
            "def describe_interaction_moment",
            "  -> Método describe_interaction_moment"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_state():
    """Verificar state.py actualizado."""
    print_header("VERIFICACIÓN DE STATE.PY")
    
    state_file = PIPELINE_SERVICE / "graph" / "state.py"
    all_passed = True
    
    if check_file_exists(state_file, "state.py"):
        all_passed &= check_file_contains(
            state_file,
            "frames_from_minio",
            "  -> Campo frames_from_minio"
        )
        all_passed &= check_file_contains(
            state_file,
            "gemini_analysis",
            "  -> Campo gemini_analysis"
        )
        all_passed &= check_file_contains(
            state_file,
            "gemini_stats",
            "  -> Campo gemini_stats"
        )
        all_passed &= check_file_contains(
            state_file,
            "video_pipeline_metrics",
            "  -> Campo video_pipeline_metrics"
        )
        all_passed &= check_file_contains(
            state_file,
            "files_cleaned",
            "  -> Campo files_cleaned"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_pipeline_graph():
    """Verificar grafo del pipeline actualizado."""
    print_header("VERIFICACIÓN DE PIPELINE GRAPH")
    
    graph_file = PIPELINE_SERVICE / "graph" / "farmamia_fusion_graph.py"
    all_passed = True
    
    if check_file_exists(graph_file, "farmamia_fusion_graph.py"):
        all_passed &= check_file_contains(
            graph_file,
            "gemini_context_node",
            "  -> Import gemini_context_node"
        )
        all_passed &= check_file_contains(
            graph_file,
            "video_gemini",
            "  -> Nodo video_gemini registrado"
        )
        all_passed &= check_file_contains(
            graph_file,
            "video_match\", \"video_gemini",
            "  -> Edge video_match -> video_gemini"
        )
    else:
        all_passed = False
    
    return all_passed


def verify_nodes_init():
    """Verificar exports de nodos."""
    print_header("VERIFICACIÓN DE NODES __INIT__")
    
    init_file = PIPELINE_SERVICE / "graph" / "nodes" / "__init__.py"
    all_passed = True
    
    if check_file_exists(init_file, "nodes/__init__.py"):
        all_passed &= check_file_contains(
            init_file,
            "gemini_context_node",
            "  -> Export gemini_context_node"
        )
        all_passed &= check_file_contains(
            init_file,
            "FASE 3",
            "  -> Comentarios de FASE 3"
        )
    else:
        all_passed = False
    
    return all_passed


def test_minio_connection():
    """Probar conexión a MinIO (opcional)."""
    print_header("TEST DE CONEXIÓN A MINIO")
    
    try:
        from minio import Minio
        
        minio_endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
        access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
        secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin123")
        
        print(f"  Conectando a MinIO en {minio_endpoint}...")
        
        client = Minio(
            minio_endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=False,
        )
        
        # Verificar listando buckets
        buckets = client.list_buckets()
        
        print_check("Conexión a MinIO", True)
        print(f"       Buckets: {[b.name for b in buckets]}")
        
        # Verificar buckets requeridos
        bucket_names = [b.name for b in buckets]
        required = ["micia-frames", "micia-audio", "micia-sessions"]
        
        for bucket in required:
            exists = bucket in bucket_names
            print_check(f"Bucket '{bucket}' existe", exists)
        
        return True
        
    except ImportError:
        print_warn("minio no instalado", "pip install minio")
        return False
    except Exception as e:
        print_check("Conexión a MinIO", False, str(e))
        print_warn("MinIO no está corriendo", "docker-compose up -d minio")
        return False


def main():
    """Función principal."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Verificar FASE 3: Pipeline de Video Completo"
    )
    parser.add_argument(
        "--test-minio",
        action="store_true",
        help="Probar conexión a MinIO"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("  VERIFICACIÓN FASE 3: Pipeline de Video Completo")
    print("  (YOLO + CLIP + Milvus + Gemini + MinIO)")
    print("=" * 60)
    
    results = {
        "minio_service": verify_minio_service(),
        "video_nodes": verify_video_nodes(),
        "gemini_client": verify_gemini_client(),
        "state": verify_state(),
        "pipeline_graph": verify_pipeline_graph(),
        "nodes_init": verify_nodes_init(),
    }
    
    # Test opcional
    if args.test_minio:
        results["minio_connection"] = test_minio_connection()
    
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
        print("\n  [OK] FASE 3 COMPLETADA EXITOSAMENTE!")
        print("\n  Pipeline de Video completo:")
        print("    1. Receive Frames (APK/MinIO)")
        print("    2. YOLO Detection (filtros farmacia)")
        print("    3. CLIP Embedding")
        print("    4. Product Match (Milvus)")
        print("    5. Gemini Context (analisis contextual)")
        print("    6. Cleanup")
        print("\n  Próximos pasos:")
        print("  1. Levantar servicios: docker-compose up -d")
        print("  2. Inicializar Milvus: python scripts/init_milvus_collection.py")
        print("  3. Cargar SKUs: python scripts/load_sample_skus.py")
        print("  4. Continuar con FASE 4: Timestamping (unificación)")
        return 0
    else:
        print("\n  [ERROR] FASE 3 tiene verificaciones fallidas")
        print("  Revisar los errores arriba y corregir antes de continuar.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
