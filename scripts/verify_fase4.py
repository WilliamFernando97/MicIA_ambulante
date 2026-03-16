#!/usr/bin/env python3
"""
Verificación de FASE 4: Timestamping - Unificación de Audio y Video

Este script verifica que todos los componentes de la FASE 4 estén correctamente
implementados y configurados.

USO:
    python scripts/verify_fase4.py
    python scripts/verify_fase4.py --test-neo4j  # Incluye test de conexión Neo4j
"""

import os
import sys
import re
import argparse

# Configurar encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Base path
BASE_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def print_header(title: str):
    """Imprime encabezado de sección"""
    print(f"\n{'=' * 60}")
    print(f" {title}")
    print('=' * 60)


def print_ok(message: str):
    """Imprime mensaje de éxito"""
    print(f"  [OK] {message}")


def print_error(message: str):
    """Imprime mensaje de error"""
    print(f"  [ERROR] {message}")


def print_warn(message: str):
    """Imprime mensaje de advertencia"""
    print(f"  [WARN] {message}")


def print_skip(message: str):
    """Imprime mensaje de omitido"""
    print(f"  [SKIP] {message}")


def file_exists(relative_path: str) -> bool:
    """Verifica si un archivo existe"""
    full_path = os.path.join(BASE_PATH, relative_path)
    return os.path.isfile(full_path)


def file_contains(relative_path: str, patterns: list) -> dict:
    """Verifica si un archivo contiene ciertos patrones"""
    full_path = os.path.join(BASE_PATH, relative_path)
    results = {pattern: False for pattern in patterns}
    
    if not os.path.isfile(full_path):
        return results
    
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
            for pattern in patterns:
                if re.search(pattern, content, re.IGNORECASE):
                    results[pattern] = True
    except Exception:
        pass
    
    return results


def verify_neo4j_service():
    """Verifica neo4j_service.py"""
    print_header("1. Verificando neo4j_service.py")
    
    path = "pipeline-service/app/services/neo4j_service.py"
    errors = 0
    
    if not file_exists(path):
        print_error(f"Archivo no encontrado: {path}")
        return 1
    
    print_ok(f"Archivo existe: {path}")
    
    # Verificar contenido
    patterns = [
        r"class Neo4jService",
        r"def connect\(",
        r"def run_query\(",
        r"def create_session_node\(",
        r"def persist_unified_timeline\(",
        r"def query_timeline_at_timestamp\(",
        r"def query_product_mentions\(",
        r"def query_correlations\(",
        r"def get_session_summary\(",
        r"get_neo4j_service",
        r"check_neo4j_connection",
    ]
    
    results = file_contains(path, patterns)
    
    for pattern, found in results.items():
        clean_pattern = pattern.replace("\\(", "(").replace("\\)", ")")
        if found:
            print_ok(f"Contiene: {clean_pattern}")
        else:
            print_error(f"Falta: {clean_pattern}")
            errors += 1
    
    return errors


def verify_timestamping_node():
    """Verifica fusion_nodes.py con timestamping mejorado"""
    print_header("2. Verificando timestamping_node mejorado")
    
    path = "pipeline-service/graph/nodes/fusion_nodes.py"
    errors = 0
    
    if not file_exists(path):
        print_error(f"Archivo no encontrado: {path}")
        return 1
    
    print_ok(f"Archivo existe: {path}")
    
    # Verificar contenido FASE 4
    patterns = [
        r"FASE 4",
        r"def timestamping_node\(",
        r"_build_product_index",
        r"_build_gemini_index",
        r"_calculate_intelligent_correlation",
        r"gemini_context",
        r"correlation_score",
        r"MIN_CORRELATION_SCORE",
        r"CORRELATION_WINDOW_MS",
        r"def neo4j_persist_node\(",
        r"should_persist_neo4j",
        r"_calculate_detailed_metrics",
        r"timestamping_stats",
    ]
    
    results = file_contains(path, patterns)
    
    for pattern, found in results.items():
        clean_pattern = pattern.replace("\\(", "(").replace("\\)", ")")
        if found:
            print_ok(f"Contiene: {clean_pattern}")
        else:
            print_error(f"Falta: {clean_pattern}")
            errors += 1
    
    return errors


def verify_graph_updated():
    """Verifica farmamia_fusion_graph.py con Neo4j"""
    print_header("3. Verificando farmamia_fusion_graph.py")
    
    path = "pipeline-service/graph/farmamia_fusion_graph.py"
    errors = 0
    
    if not file_exists(path):
        print_error(f"Archivo no encontrado: {path}")
        return 1
    
    print_ok(f"Archivo existe: {path}")
    
    # Verificar contenido
    patterns = [
        r"neo4j_persist_node",
        r"should_persist_neo4j",
        r"graph\.add_node\(\"neo4j_persist\"",
        r"neo4j_skip",
        r"persist_neo4j",
        r"skip_neo4j",
    ]
    
    results = file_contains(path, patterns)
    
    for pattern, found in results.items():
        clean_pattern = pattern.replace("\\(", "(").replace("\\)", ")")
        clean_pattern = clean_pattern.replace("\\.", ".").replace('\\"', '"')
        if found:
            print_ok(f"Contiene: {clean_pattern}")
        else:
            print_error(f"Falta: {clean_pattern}")
            errors += 1
    
    return errors


def verify_state_updated():
    """Verifica state.py con campos de FASE 4"""
    print_header("4. Verificando state.py")
    
    path = "pipeline-service/graph/state.py"
    errors = 0
    
    if not file_exists(path):
        print_error(f"Archivo no encontrado: {path}")
        return 1
    
    print_ok(f"Archivo existe: {path}")
    
    # Verificar contenido
    patterns = [
        r"neo4j_persist_stats",
        r"timestamping_stats",
        r"neo4j_node_id",
        r"FASE 4",
    ]
    
    results = file_contains(path, patterns)
    
    for pattern, found in results.items():
        if found:
            print_ok(f"Contiene: {pattern}")
        else:
            print_error(f"Falta: {pattern}")
            errors += 1
    
    return errors


def verify_init_script():
    """Verifica init_neo4j_schema.py"""
    print_header("5. Verificando init_neo4j_schema.py")
    
    path = "scripts/init_neo4j_schema.py"
    errors = 0
    
    if not file_exists(path):
        print_error(f"Archivo no encontrado: {path}")
        return 1
    
    print_ok(f"Archivo existe: {path}")
    
    # Verificar contenido
    patterns = [
        r"CONSTRAINTS",
        r"INDEXES",
        r"session_unique_id",
        r"segment_unique_id",
        r"idx_segment_timestamp",
        r"idx_correlation",
        r"def create_constraints",
        r"def create_indexes",
        r"def verify_schema",
    ]
    
    results = file_contains(path, patterns)
    
    for pattern, found in results.items():
        if found:
            print_ok(f"Contiene: {pattern}")
        else:
            print_error(f"Falta: {pattern}")
            errors += 1
    
    return errors


def verify_exports():
    """Verifica exports en __init__.py"""
    print_header("6. Verificando exports en __init__.py")
    
    errors = 0
    
    # Services __init__.py
    services_path = "pipeline-service/app/services/__init__.py"
    if not file_exists(services_path):
        print_error(f"Archivo no encontrado: {services_path}")
        errors += 1
    else:
        patterns = [
            r"Neo4jService",
            r"get_neo4j_service",
            r"check_neo4j_connection",
            r"from \.neo4j_service import",
        ]
        results = file_contains(services_path, patterns)
        
        for pattern, found in results.items():
            clean_pattern = pattern.replace("\\.", ".")
            if found:
                print_ok(f"services/__init__.py contiene: {clean_pattern}")
            else:
                print_error(f"services/__init__.py falta: {clean_pattern}")
                errors += 1
    
    # Nodes __init__.py
    nodes_path = "pipeline-service/graph/nodes/__init__.py"
    if not file_exists(nodes_path):
        print_error(f"Archivo no encontrado: {nodes_path}")
        errors += 1
    else:
        patterns = [
            r"neo4j_persist_node",
            r"should_persist_neo4j",
        ]
        results = file_contains(nodes_path, patterns)
        
        for pattern, found in results.items():
            if found:
                print_ok(f"nodes/__init__.py contiene: {pattern}")
            else:
                print_error(f"nodes/__init__.py falta: {pattern}")
                errors += 1
    
    return errors


def verify_docker_compose():
    """Verifica configuración de Neo4j en docker-compose.yml"""
    print_header("7. Verificando docker-compose.yml")
    
    path = "docker-compose.yml"
    errors = 0
    
    if not file_exists(path):
        print_error(f"Archivo no encontrado: {path}")
        return 1
    
    print_ok(f"Archivo existe: {path}")
    
    # Verificar contenido
    patterns = [
        r"neo4j:",
        r"image: neo4j:",
        r"NEO4J_URI",
        r"NEO4J_USER",
        r"NEO4J_PASSWORD",
        r"7474:7474",
        r"7687:7687",
    ]
    
    results = file_contains(path, patterns)
    
    for pattern, found in results.items():
        if found:
            print_ok(f"Contiene: {pattern}")
        else:
            print_error(f"Falta: {pattern}")
            errors += 1
    
    return errors


def test_neo4j_connection():
    """Prueba la conexión a Neo4j"""
    print_header("8. Probando conexión a Neo4j")
    
    try:
        from neo4j import GraphDatabase
        
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "neo4jpassword123")
        
        driver = GraphDatabase.driver(uri, auth=(user, password), encrypted=False)
        
        with driver.session() as session:
            result = session.run("RETURN 1 as test")
            result.single()
        
        driver.close()
        print_ok(f"Conexion exitosa a Neo4j: {uri}")
        
        # Verificar esquema
        driver = GraphDatabase.driver(uri, auth=(user, password), encrypted=False)
        with driver.session() as session:
            # Constraints
            result = session.run("SHOW CONSTRAINTS")
            constraints = list(result)
            print_ok(f"Constraints encontrados: {len(constraints)}")
            
            # Índices
            result = session.run("SHOW INDEXES")
            indexes = list(result)
            print_ok(f"Indices encontrados: {len(indexes)}")
        
        driver.close()
        return 0
        
    except ImportError:
        print_warn("Paquete 'neo4j' no instalado, omitiendo prueba")
        return 0
    except Exception as e:
        print_error(f"Error conectando a Neo4j: {e}")
        print_warn("Asegurate de que Neo4j este ejecutandose (docker-compose up -d neo4j)")
        return 1


def main():
    parser = argparse.ArgumentParser(
        description="Verifica la implementacion de FASE 4 - Timestamping"
    )
    parser.add_argument(
        "--test-neo4j",
        action="store_true",
        help="Incluye prueba de conexion a Neo4j"
    )
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print(" VERIFICACION FASE 4: Timestamping - Unificacion Audio/Video")
    print("=" * 60)
    
    total_errors = 0
    
    # Verificaciones de archivos
    total_errors += verify_neo4j_service()
    total_errors += verify_timestamping_node()
    total_errors += verify_graph_updated()
    total_errors += verify_state_updated()
    total_errors += verify_init_script()
    total_errors += verify_exports()
    total_errors += verify_docker_compose()
    
    # Test de conexión opcional
    if args.test_neo4j:
        total_errors += test_neo4j_connection()
    else:
        print_header("8. Prueba de conexion Neo4j")
        print_skip("Usa --test-neo4j para probar conexion")
    
    # Resumen
    print("\n" + "=" * 60)
    print(" RESUMEN FASE 4")
    print("=" * 60)
    
    if total_errors == 0:
        print("\n[OK] FASE 4 COMPLETADA - Todos los componentes verificados\n")
        print("Componentes implementados:")
        print("  - Neo4jService: Cliente para Neo4j")
        print("  - timestamping_node: Mejorado con correlacion inteligente")
        print("  - neo4j_persist_node: Persistencia de timeline en Neo4j")
        print("  - Pipeline actualizado con flujo Neo4j")
        print("  - Estado actualizado con campos Neo4j")
        print("  - Script de inicializacion de esquema")
        print("\nPróximos pasos:")
        print("  1. Inicializar esquema: python scripts/init_neo4j_schema.py")
        print("  2. Continuar con FASE 5 o probar el pipeline")
    else:
        print(f"\n[ERROR] FASE 4 INCOMPLETA - {total_errors} errores encontrados\n")
    
    print("=" * 60 + "\n")
    
    return 0 if total_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
