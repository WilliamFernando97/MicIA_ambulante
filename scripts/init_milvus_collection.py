#!/usr/bin/env python3
"""
Script de Inicialización de Colección Milvus para SKUs de Farmacia

Este script:
1. Conecta a Milvus
2. Crea la colección 'productos_farmacia' con el esquema correcto
3. Crea índices para búsqueda rápida
4. Opcionalmente carga datos de ejemplo

Uso:
    python scripts/init_milvus_collection.py [--drop-existing] [--load-examples]
    
    --drop-existing: Eliminar colección existente antes de crear
    --load-examples: Cargar productos de ejemplo después de crear
    
Variables de entorno:
    MILVUS_HOST: Host de Milvus (default: localhost)
    MILVUS_PORT: Puerto de Milvus (default: 19530)
    MILVUS_COLLECTION: Nombre de colección (default: productos_farmacia)
"""

import os
import sys
import argparse
import logging
from typing import Dict, Any, List
from pathlib import Path

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Fix encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Configuración
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = int(os.getenv("MILVUS_PORT", "19530"))
MILVUS_COLLECTION = os.getenv("MILVUS_COLLECTION", "productos_farmacia")

# Dimensión del embedding CLIP
EMBEDDING_DIM = 512


def connect_to_milvus() -> bool:
    """Conectar a Milvus."""
    try:
        from pymilvus import connections
        
        logger.info(f"Conectando a Milvus en {MILVUS_HOST}:{MILVUS_PORT}...")
        connections.connect(
            alias="default",
            host=MILVUS_HOST,
            port=MILVUS_PORT,
        )
        logger.info("[OK] Conectado a Milvus")
        return True
        
    except ImportError:
        logger.error("[ERROR] pymilvus no instalado. Ejecutar: pip install pymilvus")
        return False
    except Exception as e:
        logger.error(f"[ERROR] No se pudo conectar a Milvus: {e}")
        return False


def collection_exists() -> bool:
    """Verificar si la colección existe."""
    try:
        from pymilvus import utility
        return utility.has_collection(MILVUS_COLLECTION)
    except Exception as e:
        logger.error(f"Error verificando colección: {e}")
        return False


def drop_collection():
    """Eliminar colección existente."""
    try:
        from pymilvus import utility
        
        if utility.has_collection(MILVUS_COLLECTION):
            logger.warning(f"Eliminando colección existente: {MILVUS_COLLECTION}")
            utility.drop_collection(MILVUS_COLLECTION)
            logger.info("[OK] Colección eliminada")
        else:
            logger.info("Colección no existe, nada que eliminar")
            
    except Exception as e:
        logger.error(f"Error eliminando colección: {e}")


def create_collection() -> bool:
    """Crear la colección de productos."""
    try:
        from pymilvus import (
            Collection, FieldSchema, CollectionSchema,
            DataType, utility
        )
        
        # Verificar si ya existe
        if utility.has_collection(MILVUS_COLLECTION):
            logger.info(f"[SKIP] Colección ya existe: {MILVUS_COLLECTION}")
            return True
        
        logger.info(f"Creando colección: {MILVUS_COLLECTION}...")
        
        # Definir campos
        fields = [
            FieldSchema(
                name="id",
                dtype=DataType.INT64,
                is_primary=True,
                auto_id=True,
                description="ID único auto-generado"
            ),
            FieldSchema(
                name="sku",
                dtype=DataType.VARCHAR,
                max_length=100,
                description="Código SKU del producto"
            ),
            FieldSchema(
                name="nombre",
                dtype=DataType.VARCHAR,
                max_length=500,
                description="Nombre del producto"
            ),
            FieldSchema(
                name="categoria",
                dtype=DataType.VARCHAR,
                max_length=200,
                description="Categoría (medicamento, higiene, etc.)"
            ),
            FieldSchema(
                name="subcategoria",
                dtype=DataType.VARCHAR,
                max_length=200,
                description="Subcategoría del producto"
            ),
            FieldSchema(
                name="marca",
                dtype=DataType.VARCHAR,
                max_length=200,
                description="Marca del producto"
            ),
            FieldSchema(
                name="precio",
                dtype=DataType.FLOAT,
                description="Precio del producto"
            ),
            FieldSchema(
                name="descripcion",
                dtype=DataType.VARCHAR,
                max_length=2000,
                description="Descripción detallada"
            ),
            FieldSchema(
                name="embedding",
                dtype=DataType.FLOAT_VECTOR,
                dim=EMBEDDING_DIM,
                description="Embedding CLIP de la imagen"
            ),
        ]
        
        # Crear esquema
        schema = CollectionSchema(
            fields=fields,
            description="Productos de farmacia con embeddings CLIP para búsqueda visual"
        )
        
        # Crear colección
        collection = Collection(
            name=MILVUS_COLLECTION,
            schema=schema,
        )
        
        logger.info("[OK] Colección creada")
        
        # Crear índice para búsqueda vectorial
        logger.info("Creando índice vectorial...")
        
        index_params = {
            "index_type": "IVF_FLAT",
            "metric_type": "IP",  # Inner Product (similitud coseno con vectores normalizados)
            "params": {
                "nlist": 128,  # Número de clusters
            }
        }
        
        collection.create_index(
            field_name="embedding",
            index_params=index_params,
        )
        
        logger.info("[OK] Índice creado")
        
        # Crear índice para SKU (búsquedas exactas)
        logger.info("Creando índice para SKU...")
        collection.create_index(
            field_name="sku",
            index_name="idx_sku",
        )
        
        logger.info("[OK] Todos los índices creados")
        
        return True
        
    except Exception as e:
        logger.error(f"[ERROR] Error creando colección: {e}")
        return False


def load_collection():
    """Cargar colección en memoria."""
    try:
        from pymilvus import Collection
        
        logger.info("Cargando colección en memoria...")
        collection = Collection(MILVUS_COLLECTION)
        collection.load()
        logger.info("[OK] Colección cargada")
        
    except Exception as e:
        logger.error(f"Error cargando colección: {e}")


def get_collection_info() -> Dict[str, Any]:
    """Obtener información de la colección."""
    try:
        from pymilvus import Collection
        
        collection = Collection(MILVUS_COLLECTION)
        
        return {
            "name": MILVUS_COLLECTION,
            "num_entities": collection.num_entities,
            "schema": str(collection.schema),
            "indexes": [str(idx) for idx in collection.indexes],
        }
        
    except Exception as e:
        return {"error": str(e)}


def print_summary():
    """Imprimir resumen de la colección."""
    print("\n" + "=" * 60)
    print("RESUMEN DE COLECCIÓN MILVUS")
    print("=" * 60)
    
    info = get_collection_info()
    
    if "error" in info:
        print(f"[ERROR] {info['error']}")
        return
    
    print(f"Nombre: {info['name']}")
    print(f"Entidades: {info['num_entities']}")
    print(f"\nEsquema:")
    print(info['schema'])
    print(f"\nÍndices:")
    for idx in info['indexes']:
        print(f"  - {idx}")
    
    print("\n" + "=" * 60)


def main():
    """Función principal."""
    parser = argparse.ArgumentParser(
        description="Inicializar colección Milvus para SKUs de farmacia"
    )
    parser.add_argument(
        "--drop-existing",
        action="store_true",
        help="Eliminar colección existente antes de crear"
    )
    parser.add_argument(
        "--load-examples",
        action="store_true",
        help="Cargar productos de ejemplo (requiere script separado)"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("INICIALIZACIÓN DE MILVUS - SKUs de Farmacia")
    print("=" * 60 + "\n")
    
    # 1. Conectar a Milvus
    if not connect_to_milvus():
        print("\n[ERROR] No se pudo conectar a Milvus")
        print("Asegúrate de que Milvus esté corriendo:")
        print("  docker-compose up -d milvus etcd milvus_minio")
        sys.exit(1)
    
    # 2. Eliminar si se especifica
    if args.drop_existing:
        drop_collection()
    
    # 3. Crear colección
    if not create_collection():
        print("\n[ERROR] No se pudo crear la colección")
        sys.exit(1)
    
    # 4. Cargar colección
    load_collection()
    
    # 5. Mostrar resumen
    print_summary()
    
    # 6. Cargar ejemplos si se especifica
    if args.load_examples:
        print("\n[INFO] Para cargar productos de ejemplo, ejecutar:")
        print("  python scripts/load_sample_skus.py")
    
    print("\n[OK] Inicialización completada exitosamente!")
    print("\nPróximos pasos:")
    print("1. Cargar productos: python scripts/load_sample_skus.py")
    print("2. Verificar: python scripts/verify_fase2.py")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
