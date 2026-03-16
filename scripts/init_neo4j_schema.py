#!/usr/bin/env python3
"""
Inicialización del Esquema de Neo4j - FASE 4

Este script crea los índices y constraints necesarios en Neo4j
para el almacenamiento eficiente del timeline unificado.

Modelo de datos:
    (Session) -[:HAS_SEGMENT]-> (TimelineSegment) -[:HAS_PRODUCT]-> (Product)
                                                  -[:HAS_AUDIO]-> (AudioSegment)
                                                  -[:HAS_CORRELATION]-> (Correlation)
    (Session) -[:RECORDED_AT]-> (Location)

USO:
    python scripts/init_neo4j_schema.py
    python scripts/init_neo4j_schema.py --drop-existing
"""

import os
import sys
import argparse
import logging

# Configurar encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuración de Neo4j desde variables de entorno
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4jpassword123")


# ============================================================================
# SCHEMA DEFINITIONS
# ============================================================================

# Constraints (aseguran unicidad y crean índice automáticamente)
CONSTRAINTS = [
    {
        "name": "session_unique_id",
        "query": "CREATE CONSTRAINT session_unique_id IF NOT EXISTS FOR (s:Session) REQUIRE s.session_id IS UNIQUE",
        "description": "Unicidad de session_id en Session",
    },
    {
        "name": "segment_unique_id",
        "query": "CREATE CONSTRAINT segment_unique_id IF NOT EXISTS FOR (seg:TimelineSegment) REQUIRE seg.segment_id IS UNIQUE",
        "description": "Unicidad de segment_id en TimelineSegment",
    },
    {
        "name": "product_unique_sku",
        "query": "CREATE CONSTRAINT product_unique_sku IF NOT EXISTS FOR (p:Product) REQUIRE p.sku IS UNIQUE",
        "description": "Unicidad de sku en Product",
    },
    {
        "name": "location_unique_id",
        "query": "CREATE CONSTRAINT location_unique_id IF NOT EXISTS FOR (l:Location) REQUIRE l.location_id IS UNIQUE",
        "description": "Unicidad de location_id en Location",
    },
]

# Índices adicionales para búsquedas eficientes
INDEXES = [
    {
        "name": "idx_session_location",
        "query": "CREATE INDEX idx_session_location IF NOT EXISTS FOR (s:Session) ON (s.location_id)",
        "description": "Índice para búsqueda por ubicación",
    },
    {
        "name": "idx_session_type",
        "query": "CREATE INDEX idx_session_type IF NOT EXISTS FOR (s:Session) ON (s.session_type)",
        "description": "Índice para búsqueda por tipo de sesión",
    },
    {
        "name": "idx_session_created",
        "query": "CREATE INDEX idx_session_created IF NOT EXISTS FOR (s:Session) ON (s.created_at)",
        "description": "Índice para búsqueda temporal de sesiones",
    },
    {
        "name": "idx_segment_timestamp_start",
        "query": "CREATE INDEX idx_segment_timestamp_start IF NOT EXISTS FOR (seg:TimelineSegment) ON (seg.timestamp_start_ms)",
        "description": "Índice para consultas temporales de segmentos",
    },
    {
        "name": "idx_segment_timestamp_end",
        "query": "CREATE INDEX idx_segment_timestamp_end IF NOT EXISTS FOR (seg:TimelineSegment) ON (seg.timestamp_end_ms)",
        "description": "Índice para consultas temporales de segmentos",
    },
    {
        "name": "idx_segment_has_correlation",
        "query": "CREATE INDEX idx_segment_has_correlation IF NOT EXISTS FOR (seg:TimelineSegment) ON (seg.has_correlation)",
        "description": "Índice para filtrar segmentos con correlación",
    },
    {
        "name": "idx_product_nombre",
        "query": "CREATE INDEX idx_product_nombre IF NOT EXISTS FOR (p:Product) ON (p.nombre)",
        "description": "Índice para búsqueda de productos por nombre",
    },
    {
        "name": "idx_product_categoria",
        "query": "CREATE INDEX idx_product_categoria IF NOT EXISTS FOR (p:Product) ON (p.categoria)",
        "description": "Índice para búsqueda de productos por categoría",
    },
    {
        "name": "idx_correlation_tipo",
        "query": "CREATE INDEX idx_correlation_tipo IF NOT EXISTS FOR (c:Correlation) ON (c.tipo)",
        "description": "Índice para filtrar correlaciones por tipo",
    },
    {
        "name": "idx_correlation_confianza",
        "query": "CREATE INDEX idx_correlation_confianza IF NOT EXISTS FOR (c:Correlation) ON (c.confianza)",
        "description": "Índice para filtrar correlaciones por nivel de confianza",
    },
]

# Queries para eliminar esquema existente
DROP_CONSTRAINTS = [
    "DROP CONSTRAINT session_unique_id IF EXISTS",
    "DROP CONSTRAINT segment_unique_id IF EXISTS",
    "DROP CONSTRAINT product_unique_sku IF EXISTS",
    "DROP CONSTRAINT location_unique_id IF EXISTS",
]

DROP_INDEXES = [
    "DROP INDEX idx_session_location IF EXISTS",
    "DROP INDEX idx_session_type IF EXISTS",
    "DROP INDEX idx_session_created IF EXISTS",
    "DROP INDEX idx_segment_timestamp_start IF EXISTS",
    "DROP INDEX idx_segment_timestamp_end IF EXISTS",
    "DROP INDEX idx_segment_has_correlation IF EXISTS",
    "DROP INDEX idx_product_nombre IF EXISTS",
    "DROP INDEX idx_product_categoria IF EXISTS",
    "DROP INDEX idx_correlation_tipo IF EXISTS",
    "DROP INDEX idx_correlation_confianza IF EXISTS",
]


# ============================================================================
# MAIN FUNCTIONS
# ============================================================================

def get_driver():
    """Obtiene el driver de Neo4j"""
    try:
        from neo4j import GraphDatabase
        
        driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            encrypted=False,
        )
        
        # Verificar conexión
        driver.verify_connectivity()
        logger.info(f"[OK] Conectado a Neo4j: {NEO4J_URI}")
        return driver
        
    except ImportError:
        logger.error("[ERROR] Paquete 'neo4j' no instalado. Ejecuta: pip install neo4j")
        return None
    except Exception as e:
        logger.error(f"[ERROR] No se pudo conectar a Neo4j: {e}")
        return None


def run_query(driver, query: str, description: str = "") -> bool:
    """Ejecuta una query y reporta resultado"""
    try:
        with driver.session() as session:
            session.run(query)
        logger.info(f"  [OK] {description}")
        return True
    except Exception as e:
        logger.warning(f"  [WARN] {description}: {e}")
        return False


def drop_existing_schema(driver):
    """Elimina el esquema existente"""
    logger.info("\n--- Eliminando esquema existente ---")
    
    for query in DROP_CONSTRAINTS:
        run_query(driver, query, f"Drop constraint: {query.split()[2]}")
    
    for query in DROP_INDEXES:
        run_query(driver, query, f"Drop index: {query.split()[2]}")


def create_constraints(driver) -> int:
    """Crea constraints"""
    logger.info("\n--- Creando constraints ---")
    success = 0
    
    for constraint in CONSTRAINTS:
        if run_query(driver, constraint["query"], constraint["description"]):
            success += 1
    
    return success


def create_indexes(driver) -> int:
    """Crea índices"""
    logger.info("\n--- Creando índices ---")
    success = 0
    
    for index in INDEXES:
        if run_query(driver, index["query"], index["description"]):
            success += 1
    
    return success


def verify_schema(driver):
    """Verifica el esquema creado"""
    logger.info("\n--- Verificando esquema ---")
    
    try:
        with driver.session() as session:
            # Verificar constraints
            result = session.run("SHOW CONSTRAINTS")
            constraints = list(result)
            logger.info(f"  Constraints encontrados: {len(constraints)}")
            
            # Verificar índices
            result = session.run("SHOW INDEXES")
            indexes = list(result)
            logger.info(f"  Índices encontrados: {len(indexes)}")
            
            # Verificar labels existentes (si hay datos)
            result = session.run("CALL db.labels()")
            labels = [r[0] for r in result]
            if labels:
                logger.info(f"  Labels en uso: {', '.join(labels)}")
            else:
                logger.info("  No hay labels en uso (base de datos vacía)")
                
        return True
    except Exception as e:
        logger.error(f"  [ERROR] Verificación fallida: {e}")
        return False


def print_summary(constraints_created: int, indexes_created: int):
    """Imprime resumen de la inicialización"""
    print("\n" + "=" * 50)
    print("RESUMEN DE INICIALIZACION NEO4J")
    print("=" * 50)
    print(f"  Constraints creados: {constraints_created}/{len(CONSTRAINTS)}")
    print(f"  Indices creados:     {indexes_created}/{len(INDEXES)}")
    print(f"  URI:                 {NEO4J_URI}")
    print("=" * 50)
    
    if constraints_created == len(CONSTRAINTS) and indexes_created == len(INDEXES):
        print("\n[OK] Esquema Neo4j inicializado correctamente")
        return True
    else:
        print("\n[WARN] Esquema parcialmente inicializado")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Inicializa el esquema de Neo4j para MicIA Timeline"
    )
    parser.add_argument(
        "--drop-existing",
        action="store_true",
        help="Elimina constraints e índices existentes antes de crear"
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Solo verifica el esquema existente sin modificar"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 50)
    print("INICIALIZACION ESQUEMA NEO4J - FASE 4")
    print("=" * 50)
    print(f"URI: {NEO4J_URI}")
    print(f"User: {NEO4J_USER}")
    print("=" * 50)
    
    # Conectar a Neo4j
    driver = get_driver()
    if not driver:
        sys.exit(1)
    
    try:
        if args.verify_only:
            verify_schema(driver)
            return
        
        if args.drop_existing:
            drop_existing_schema(driver)
        
        # Crear esquema
        constraints_created = create_constraints(driver)
        indexes_created = create_indexes(driver)
        
        # Verificar
        verify_schema(driver)
        
        # Resumen
        success = print_summary(constraints_created, indexes_created)
        
        sys.exit(0 if success else 1)
        
    finally:
        driver.close()


if __name__ == "__main__":
    main()
