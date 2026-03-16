#!/usr/bin/env python3
"""
Script de verificación para FASE 6: Testing & QA

Verifica que todos los componentes de testing han sido creados:
- Tests unitarios para Video Pipeline (FASE 3)
- Tests unitarios para Timestamping (FASE 4)
- Tests para APIs de Dashboard (FASE 5)
- Tests E2E para pipeline completo
- Configuración de pytest actualizada

Ejecutar: python scripts/verify_fase6.py
"""

import os
import sys
from pathlib import Path

# Configurar encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Colores para output (ASCII compatible)
OK = "[OK]"
ERROR = "[ERROR]"
WARN = "[WARN]"
INFO = "[INFO]"


def print_header(title: str):
    """Imprime encabezado de sección"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_result(name: str, success: bool, details: str = ""):
    """Imprime resultado de verificación"""
    status = OK if success else ERROR
    print(f"  {status} {name}")
    if details:
        print(f"       {details}")


def check_file_exists(filepath: str, description: str) -> bool:
    """Verifica que un archivo existe"""
    exists = Path(filepath).exists()
    print_result(description, exists, filepath if not exists else "")
    return exists


def check_file_content(filepath: str, patterns: list, description: str) -> bool:
    """Verifica que un archivo contiene patrones esperados"""
    path = Path(filepath)
    if not path.exists():
        print_result(description, False, f"Archivo no existe: {filepath}")
        return False
    
    try:
        content = path.read_text(encoding='utf-8')
        missing = [p for p in patterns if p not in content]
        
        if missing:
            print_result(description, False, f"Patrones faltantes: {missing[:3]}")
            return False
        
        print_result(description, True, f"{len(patterns)} patrones verificados")
        return True
    except Exception as e:
        print_result(description, False, str(e))
        return False


def count_test_functions(filepath: str) -> int:
    """Cuenta funciones de test en un archivo"""
    path = Path(filepath)
    if not path.exists():
        return 0
    
    content = path.read_text(encoding='utf-8')
    return content.count("def test_")


def main():
    """Función principal de verificación"""
    print("\n" + "=" * 60)
    print("   FASE 6: Testing & QA - Verificacion de Componentes")
    print("=" * 60)
    
    # Directorio base
    base_dir = Path(__file__).parent.parent
    
    results = {
        "passed": 0,
        "failed": 0,
        "total_tests": 0,
    }
    
    # ================================================================
    # 1. VERIFICAR CONFTEST ACTUALIZADO
    # ================================================================
    print_header("1. CONFTEST ACTUALIZADO")
    
    conftest_path = base_dir / "pipeline-service" / "tests" / "conftest_v2.py"
    conftest_patterns = [
        "sample_yolo_detections",
        "sample_clip_embeddings",
        "sample_detected_products",
        "sample_transcription_segments",
        "sample_unified_timeline",
        "mock_milvus_client",
        "mock_gemini_client",
        "mock_neo4j_service",
        "@pytest.fixture",
    ]
    
    if check_file_content(str(conftest_path), conftest_patterns, "conftest_v2.py - Fixtures actualizados"):
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # ================================================================
    # 2. VERIFICAR TESTS VIDEO PIPELINE (FASE 3)
    # ================================================================
    print_header("2. TESTS VIDEO PIPELINE (FASE 3)")
    
    video_tests_path = base_dir / "pipeline-service" / "tests" / "test_video_pipeline_v2.py"
    video_patterns = [
        "TestReceiveFramesNode",
        "TestYoloDetectionNode",
        "TestClipEmbeddingNode",
        "TestProductMatchNode",
        "TestGeminiContextNode",
        "test_receive_frames_from_local",
        "test_yolo_detection_with_mock_model",
        "test_clip_embedding_with_service",
        "test_product_match_with_milvus",
        "@pytest.mark.fase3",
    ]
    
    if check_file_content(str(video_tests_path), video_patterns, "test_video_pipeline_v2.py"):
        results["passed"] += 1
        test_count = count_test_functions(str(video_tests_path))
        results["total_tests"] += test_count
        print(f"       {INFO} {test_count} funciones de test encontradas")
    else:
        results["failed"] += 1
    
    # ================================================================
    # 3. VERIFICAR TESTS TIMESTAMPING (FASE 4)
    # ================================================================
    print_header("3. TESTS TIMESTAMPING (FASE 4)")
    
    timestamping_tests_path = base_dir / "pipeline-service" / "tests" / "test_timestamping_node.py"
    timestamping_patterns = [
        "TestTimestampingNode",
        "TestIndexingFunctions",
        "TestIntelligentCorrelation",
        "TestDetailedMetrics",
        "TestNeo4jPersistNode",
        "test_timestamping_with_audio_and_video",
        "test_correlation_nombre_directo",
        "test_neo4j_persist_success",
        "@pytest.mark.fase4",
    ]
    
    if check_file_content(str(timestamping_tests_path), timestamping_patterns, "test_timestamping_node.py"):
        results["passed"] += 1
        test_count = count_test_functions(str(timestamping_tests_path))
        results["total_tests"] += test_count
        print(f"       {INFO} {test_count} funciones de test encontradas")
    else:
        results["failed"] += 1
    
    # ================================================================
    # 4. VERIFICAR TESTS TIMELINE API (FASE 5)
    # ================================================================
    print_header("4. TESTS TIMELINE API (FASE 5)")
    
    timeline_tests_path = base_dir / "bl-api" / "tests" / "test_timeline_api.py"
    timeline_patterns = [
        "TestGetTimeline",
        "TestGetSegment",
        "TestGetAtTimestamp",
        "TestGetCorrelations",
        "TestProductSearch",
        "test_get_timeline_success",
        "/api/timeline",
        "@pytest.mark.fase5",
    ]
    
    if check_file_content(str(timeline_tests_path), timeline_patterns, "test_timeline_api.py"):
        results["passed"] += 1
        test_count = count_test_functions(str(timeline_tests_path))
        results["total_tests"] += test_count
        print(f"       {INFO} {test_count} funciones de test encontradas")
    else:
        results["failed"] += 1
    
    # ================================================================
    # 5. VERIFICAR TESTS NEO4J API (FASE 5)
    # ================================================================
    print_header("5. TESTS NEO4J API (FASE 5)")
    
    neo4j_tests_path = base_dir / "bl-api" / "tests" / "test_neo4j_api.py"
    neo4j_patterns = [
        "TestNeo4jHealth",
        "TestSessionSummary",
        "TestListSessions",
        "TestSessionProducts",
        "TestTopProducts",
        "test_health_check_connected",
        "/api/neo4j",
        "@pytest.mark.fase5",
    ]
    
    if check_file_content(str(neo4j_tests_path), neo4j_patterns, "test_neo4j_api.py"):
        results["passed"] += 1
        test_count = count_test_functions(str(neo4j_tests_path))
        results["total_tests"] += test_count
        print(f"       {INFO} {test_count} funciones de test encontradas")
    else:
        results["failed"] += 1
    
    # ================================================================
    # 6. VERIFICAR TESTS CHARTS MULTIMODAL (FASE 5)
    # ================================================================
    print_header("6. TESTS CHARTS MULTIMODAL (FASE 5)")
    
    charts_tests_path = base_dir / "bl-api" / "tests" / "test_charts_multimodal.py"
    charts_patterns = [
        "TestCorrelationDistribution",
        "TestCorrelationScores",
        "TestVideoDetectedProducts",
        "TestTimelineCoverage",
        "TestMultimodalSummary",
        "/api/charts",
        "@pytest.mark.fase5",
    ]
    
    if check_file_content(str(charts_tests_path), charts_patterns, "test_charts_multimodal.py"):
        results["passed"] += 1
        test_count = count_test_functions(str(charts_tests_path))
        results["total_tests"] += test_count
        print(f"       {INFO} {test_count} funciones de test encontradas")
    else:
        results["failed"] += 1
    
    # ================================================================
    # 7. VERIFICAR TESTS E2E
    # ================================================================
    print_header("7. TESTS E2E - PIPELINE COMPLETO")
    
    e2e_tests_path = base_dir / "pipeline-service" / "tests" / "e2e" / "test_multimodal_pipeline_e2e.py"
    e2e_patterns = [
        "TestMultimodalPipelineE2E",
        "TestEdgeCases",
        "test_full_pipeline_audio_video_success",
        "test_pipeline_video_only",
        "test_pipeline_audio_only",
        "test_pipeline_handles_errors_gracefully",
        "@pytest.mark.e2e",
    ]
    
    if check_file_content(str(e2e_tests_path), e2e_patterns, "test_multimodal_pipeline_e2e.py"):
        results["passed"] += 1
        test_count = count_test_functions(str(e2e_tests_path))
        results["total_tests"] += test_count
        print(f"       {INFO} {test_count} funciones de test encontradas")
    else:
        results["failed"] += 1
    
    # ================================================================
    # 8. VERIFICAR ESTRUCTURA DE DIRECTORIOS
    # ================================================================
    print_header("8. ESTRUCTURA DE DIRECTORIOS DE TESTS")
    
    test_dirs = [
        ("pipeline-service/tests", "Pipeline Service Tests"),
        ("pipeline-service/tests/e2e", "E2E Tests Directory"),
        ("bl-api/tests", "BL-API Tests"),
    ]
    
    for dir_path, description in test_dirs:
        full_path = base_dir / dir_path
        if full_path.exists() and full_path.is_dir():
            print_result(description, True, str(full_path))
            results["passed"] += 1
        else:
            print_result(description, False, f"No existe: {full_path}")
            results["failed"] += 1
    
    # ================================================================
    # 9. VERIFICAR __init__.py EN TESTS
    # ================================================================
    print_header("9. ARCHIVOS __init__.py")
    
    init_files = [
        "pipeline-service/tests/__init__.py",
        "pipeline-service/tests/e2e/__init__.py",
        "bl-api/tests/__init__.py",
    ]
    
    for init_file in init_files:
        init_path = base_dir / init_file
        if init_path.exists():
            print_result(init_file, True)
            results["passed"] += 1
        else:
            # Crear si no existe
            try:
                init_path.parent.mkdir(parents=True, exist_ok=True)
                init_path.write_text("# Tests package\n", encoding='utf-8')
                print_result(init_file, True, "Creado automaticamente")
                results["passed"] += 1
            except Exception as e:
                print_result(init_file, False, str(e))
                results["failed"] += 1
    
    # ================================================================
    # RESUMEN FINAL
    # ================================================================
    print("\n" + "=" * 60)
    print("   RESUMEN DE VERIFICACION")
    print("=" * 60)
    
    total_checks = results["passed"] + results["failed"]
    success_rate = (results["passed"] / total_checks * 100) if total_checks > 0 else 0
    
    print(f"\n  Verificaciones pasadas:  {results['passed']}/{total_checks}")
    print(f"  Tasa de exito:           {success_rate:.1f}%")
    print(f"  Total funciones de test: {results['total_tests']}")
    
    if results["failed"] == 0:
        print(f"\n  {OK} FASE 6 COMPLETADA EXITOSAMENTE")
        print("\n  Para ejecutar los tests:")
        print("  - Pipeline Service: cd pipeline-service && pytest tests/ -v")
        print("  - BL-API:          cd bl-api && pytest tests/ -v")
        print("  - Tests E2E:       cd pipeline-service && pytest tests/e2e/ -v --tb=short")
        print("  - Por fase:        pytest -m fase3  (o fase4, fase5)")
        print("=" * 60)
        return 0
    else:
        print(f"\n  {ERROR} FASE 6 INCOMPLETA - {results['failed']} verificaciones fallidas")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
