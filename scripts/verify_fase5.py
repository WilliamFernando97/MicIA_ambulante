#!/usr/bin/env python3
"""
FASE 5 Verification Script - Dashboard y Graficos

Verifica que todos los componentes de FASE 5 esten correctamente implementados:
- Timeline router con endpoints
- Neo4j router con endpoints
- Charts router actualizado
- Dashboard web frontend
- Sessions router actualizado
"""

import os
import sys

# Fix encoding for Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Base paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BL_API_DIR = os.path.join(BASE_DIR, "bl-api")
STATIC_DIR = os.path.join(BL_API_DIR, "app", "static", "dashboard")

# Indicators (ASCII compatible)
OK = "[OK]"
ERROR = "[ERROR]"
WARN = "[WARN]"
INFO = "[INFO]"


def check_file_exists(path: str, description: str) -> bool:
    """Verifica que un archivo existe"""
    exists = os.path.exists(path)
    status = OK if exists else ERROR
    print(f"  {status} {description}: {os.path.basename(path)}")
    return exists


def check_file_contains(path: str, content: str, description: str) -> bool:
    """Verifica que un archivo contiene cierto contenido"""
    if not os.path.exists(path):
        print(f"  {ERROR} {description}: archivo no existe")
        return False
    
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        file_content = f.read()
    
    contains = content in file_content
    status = OK if contains else ERROR
    print(f"  {status} {description}")
    return contains


def verify_timeline_router():
    """Verifica el timeline router"""
    print("\n" + "=" * 60)
    print("VERIFICANDO TIMELINE ROUTER")
    print("=" * 60)
    
    success = True
    router_path = os.path.join(BL_API_DIR, "app", "api", "timeline", "router.py")
    init_path = os.path.join(BL_API_DIR, "app", "api", "timeline", "__init__.py")
    
    # Verificar archivos
    success &= check_file_exists(init_path, "Init file")
    success &= check_file_exists(router_path, "Router file")
    
    if os.path.exists(router_path):
        # Verificar endpoints
        success &= check_file_contains(router_path, "get_session_timeline", "Endpoint GET /{session_id}")
        success &= check_file_contains(router_path, "get_timeline_segment", "Endpoint GET /{session_id}/segment")
        success &= check_file_contains(router_path, "get_timeline_at_timestamp", "Endpoint GET /{session_id}/at/{timestamp_ms}")
        success &= check_file_contains(router_path, "get_session_correlations", "Endpoint GET /{session_id}/correlations")
        success &= check_file_contains(router_path, "search_products_in_timeline", "Endpoint GET /{session_id}/products/search")
        success &= check_file_contains(router_path, "get_products_summary", "Endpoint GET /{session_id}/products/summary")
        success &= check_file_contains(router_path, "get_timestamping_metrics", "Endpoint GET /{session_id}/metrics")
        
        # Verificar modelos
        success &= check_file_contains(router_path, "class TimelineResponse", "Model TimelineResponse")
        success &= check_file_contains(router_path, "class CorrelationSummary", "Model CorrelationSummary")
    
    return success


def verify_neo4j_router():
    """Verifica el neo4j router"""
    print("\n" + "=" * 60)
    print("VERIFICANDO NEO4J ROUTER")
    print("=" * 60)
    
    success = True
    router_path = os.path.join(BL_API_DIR, "app", "api", "neo4j", "router.py")
    init_path = os.path.join(BL_API_DIR, "app", "api", "neo4j", "__init__.py")
    
    # Verificar archivos
    success &= check_file_exists(init_path, "Init file")
    success &= check_file_exists(router_path, "Router file")
    
    if os.path.exists(router_path):
        # Verificar endpoints
        success &= check_file_contains(router_path, "neo4j_health", "Endpoint GET /health")
        success &= check_file_contains(router_path, "get_session_summary_from_graph", "Endpoint GET /sessions/{session_id}/summary")
        success &= check_file_contains(router_path, "list_sessions_from_graph", "Endpoint GET /sessions")
        success &= check_file_contains(router_path, "query_at_timestamp", "Endpoint GET /sessions/{session_id}/at/{timestamp_ms}")
        success &= check_file_contains(router_path, "get_products_from_graph", "Endpoint GET /sessions/{session_id}/products")
        success &= check_file_contains(router_path, "get_correlations_from_graph", "Endpoint GET /sessions/{session_id}/correlations")
        success &= check_file_contains(router_path, "get_top_products_global", "Endpoint GET /analytics/products/top")
        
        # Verificar funciones de Neo4j
        success &= check_file_contains(router_path, "get_neo4j_service", "Helper get_neo4j_service")
        success &= check_file_contains(router_path, "run_neo4j_query", "Helper run_neo4j_query")
    
    return success


def verify_charts_router():
    """Verifica las actualizaciones del charts router"""
    print("\n" + "=" * 60)
    print("VERIFICANDO CHARTS ROUTER (ACTUALIZACIONES)")
    print("=" * 60)
    
    success = True
    router_path = os.path.join(BL_API_DIR, "app", "api", "charts", "router.py")
    
    success &= check_file_exists(router_path, "Router file")
    
    if os.path.exists(router_path):
        # Verificar nuevos endpoints FASE 5
        success &= check_file_contains(router_path, "get_correlation_distribution", "Endpoint GET /correlation/distribution")
        success &= check_file_contains(router_path, "get_correlation_scores", "Endpoint GET /correlation/scores")
        success &= check_file_contains(router_path, "get_video_detected_products", "Endpoint GET /products/video-detected")
        success &= check_file_contains(router_path, "get_timeline_coverage", "Endpoint GET /timeline/coverage")
        success &= check_file_contains(router_path, "get_multimodal_summary", "Endpoint GET /multimodal/summary")
        
        # Verificar comentario de FASE 5
        success &= check_file_contains(router_path, "FASE 5", "Comentario de FASE 5")
    
    return success


def verify_dashboard_frontend():
    """Verifica el dashboard web frontend"""
    print("\n" + "=" * 60)
    print("VERIFICANDO DASHBOARD FRONTEND")
    print("=" * 60)
    
    success = True
    
    # Verificar directorio
    if not os.path.exists(STATIC_DIR):
        print(f"  {ERROR} Directorio static/dashboard no existe")
        return False
    
    print(f"  {OK} Directorio static/dashboard existe")
    
    # Verificar archivos
    html_path = os.path.join(STATIC_DIR, "index.html")
    css_path = os.path.join(STATIC_DIR, "styles.css")
    js_path = os.path.join(STATIC_DIR, "dashboard.js")
    
    success &= check_file_exists(html_path, "index.html")
    success &= check_file_exists(css_path, "styles.css")
    success &= check_file_exists(js_path, "dashboard.js")
    
    if os.path.exists(html_path):
        # Verificar contenido HTML
        success &= check_file_contains(html_path, "MicIA Multimodal Dashboard", "Titulo del dashboard")
        success &= check_file_contains(html_path, "kpi-grid", "KPI grid")
        success &= check_file_contains(html_path, "timeline", "Seccion timeline")
        success &= check_file_contains(html_path, "correlations", "Seccion correlaciones")
        success &= check_file_contains(html_path, "products", "Seccion productos")
        success &= check_file_contains(html_path, "sessions", "Seccion sesiones")
    
    if os.path.exists(js_path):
        # Verificar funciones JS
        success &= check_file_contains(js_path, "updateDashboard", "Funcion updateDashboard")
        success &= check_file_contains(js_path, "loadTimeline", "Funcion loadTimeline")
        success &= check_file_contains(js_path, "loadCorrelations", "Funcion loadCorrelations")
        success &= check_file_contains(js_path, "loadProducts", "Funcion loadProducts")
        success &= check_file_contains(js_path, "loadSessions", "Funcion loadSessions")
        success &= check_file_contains(js_path, "/api/charts", "Llamadas a API charts")
        success &= check_file_contains(js_path, "/api/timeline", "Llamadas a API timeline")
    
    return success


def verify_main_py():
    """Verifica las actualizaciones en main.py"""
    print("\n" + "=" * 60)
    print("VERIFICANDO MAIN.PY")
    print("=" * 60)
    
    success = True
    main_path = os.path.join(BL_API_DIR, "app", "main.py")
    
    success &= check_file_exists(main_path, "main.py")
    
    if os.path.exists(main_path):
        # Verificar imports de routers
        success &= check_file_contains(main_path, "from app.api.timeline.router import router as timeline_router", "Import timeline_router")
        success &= check_file_contains(main_path, "from app.api.neo4j.router import router as neo4j_router", "Import neo4j_router")
        
        # Verificar include_router
        success &= check_file_contains(main_path, "app.include_router(timeline_router)", "include timeline_router")
        success &= check_file_contains(main_path, "app.include_router(neo4j_router)", "include neo4j_router")
        
        # Verificar static files
        success &= check_file_contains(main_path, "StaticFiles", "StaticFiles import")
        success &= check_file_contains(main_path, "serve_dashboard", "Funcion serve_dashboard")
        success &= check_file_contains(main_path, "/dashboard", "Ruta /dashboard")
    
    return success


def verify_sessions_router():
    """Verifica las actualizaciones en sessions router"""
    print("\n" + "=" * 60)
    print("VERIFICANDO SESSIONS ROUTER (ACTUALIZACIONES)")
    print("=" * 60)
    
    success = True
    router_path = os.path.join(BL_API_DIR, "app", "api", "sessions", "router.py")
    
    success &= check_file_exists(router_path, "router.py")
    
    if os.path.exists(router_path):
        # Verificar nuevos campos en SessionResultsResponse
        success &= check_file_contains(router_path, "timestamping_stats", "Campo timestamping_stats")
        success &= check_file_contains(router_path, "neo4j_persist_stats", "Campo neo4j_persist_stats")
        success &= check_file_contains(router_path, "video_pipeline_metrics", "Campo video_pipeline_metrics")
        success &= check_file_contains(router_path, "gemini_analysis", "Campo gemini_analysis")
    
    return success


def main():
    """Funcion principal de verificacion"""
    print("\n" + "=" * 60)
    print("VERIFICACION FASE 5: DASHBOARD Y GRAFICOS")
    print("=" * 60)
    print(f"Directorio base: {BASE_DIR}")
    
    results = {
        "Timeline Router": verify_timeline_router(),
        "Neo4j Router": verify_neo4j_router(),
        "Charts Router": verify_charts_router(),
        "Dashboard Frontend": verify_dashboard_frontend(),
        "Main.py": verify_main_py(),
        "Sessions Router": verify_sessions_router(),
    }
    
    # Resumen
    print("\n" + "=" * 60)
    print("RESUMEN DE VERIFICACION FASE 5")
    print("=" * 60)
    
    all_passed = True
    for component, passed in results.items():
        status = OK if passed else ERROR
        print(f"  {status} {component}")
        all_passed &= passed
    
    print("\n" + "=" * 60)
    if all_passed:
        print(f"{OK} FASE 5 COMPLETADA EXITOSAMENTE")
    else:
        print(f"{ERROR} FASE 5 TIENE ERRORES - Revisar componentes")
    print("=" * 60)
    
    # Informacion adicional
    print("\n" + "=" * 60)
    print("ENDPOINTS DISPONIBLES (FASE 5)")
    print("=" * 60)
    print("""
Timeline API (/api/timeline):
  GET /{session_id}              - Timeline completo
  GET /{session_id}/segment/{idx} - Segmento especifico
  GET /{session_id}/at/{ts_ms}   - Consulta por timestamp
  GET /{session_id}/correlations - Correlaciones
  GET /{session_id}/products/search - Buscar productos
  GET /{session_id}/products/summary - Resumen productos
  GET /{session_id}/metrics      - Metricas timestamping

Neo4j API (/api/neo4j):
  GET /health                    - Estado Neo4j
  GET /sessions                  - Listar sesiones
  GET /sessions/{id}/summary     - Resumen desde grafo
  GET /sessions/{id}/at/{ts}     - Consulta temporal
  GET /sessions/{id}/products    - Productos en grafo
  GET /sessions/{id}/correlations - Correlaciones en grafo
  GET /analytics/products/top    - Top productos global
  GET /analytics/correlations/summary - Resumen correlaciones

Charts API (nuevos FASE 5):
  GET /correlation/distribution  - Distribucion correlaciones
  GET /correlation/scores        - Scores de correlacion
  GET /products/video-detected   - Productos detectados video
  GET /timeline/coverage         - Cobertura timeline
  GET /multimodal/summary        - Resumen multimodal (KPIs)

Dashboard Web:
  GET /dashboard                 - Acceso al dashboard web
    """)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
