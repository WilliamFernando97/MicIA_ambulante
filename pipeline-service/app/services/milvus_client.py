"""
Milvus Client - Servicio para Base de Datos Vectorial de SKUs

Este servicio maneja la conexión y operaciones con Milvus para:
- Almacenar embeddings de productos (SKUs)
- Buscar productos similares por vector
- Gestionar la colección de productos de farmacia

Configuración vía variables de entorno:
- MILVUS_HOST: Host del servidor Milvus (default: localhost)
- MILVUS_PORT: Puerto del servidor Milvus (default: 19530)
- MILVUS_COLLECTION: Nombre de la colección (default: productos_farmacia)
"""

import os
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = int(os.getenv("MILVUS_PORT", "19530"))
MILVUS_COLLECTION = os.getenv("MILVUS_COLLECTION", "productos_farmacia")

# Dimensión del embedding de CLIP (ViT-B/32 = 512 dimensiones)
EMBEDDING_DIMENSION = 512

# Threshold de similitud para considerar un match válido
SIMILARITY_THRESHOLD = float(os.getenv("MILVUS_SIMILARITY_THRESHOLD", "0.7"))


# ============================================================================
# ESQUEMA DE LA COLECCIÓN
# ============================================================================

COLLECTION_SCHEMA = {
    "name": MILVUS_COLLECTION,
    "description": "Productos de farmacia con embeddings CLIP para búsqueda visual",
    "fields": [
        {
            "name": "id",
            "dtype": "INT64",
            "is_primary": True,
            "auto_id": True,
        },
        {
            "name": "sku",
            "dtype": "VARCHAR",
            "max_length": 100,
            "description": "Código SKU único del producto",
        },
        {
            "name": "nombre",
            "dtype": "VARCHAR",
            "max_length": 500,
            "description": "Nombre del producto",
        },
        {
            "name": "categoria",
            "dtype": "VARCHAR",
            "max_length": 200,
            "description": "Categoría del producto (medicamento, higiene, etc.)",
        },
        {
            "name": "subcategoria",
            "dtype": "VARCHAR",
            "max_length": 200,
            "description": "Subcategoría del producto",
        },
        {
            "name": "marca",
            "dtype": "VARCHAR",
            "max_length": 200,
            "description": "Marca del producto",
        },
        {
            "name": "precio",
            "dtype": "FLOAT",
            "description": "Precio del producto",
        },
        {
            "name": "descripcion",
            "dtype": "VARCHAR",
            "max_length": 2000,
            "description": "Descripción del producto",
        },
        {
            "name": "embedding",
            "dtype": "FLOAT_VECTOR",
            "dim": EMBEDDING_DIMENSION,
            "description": "Embedding CLIP de la imagen del producto",
        },
    ],
    "index": {
        "field_name": "embedding",
        "index_type": "IVF_FLAT",
        "metric_type": "IP",  # Inner Product (similitud coseno normalizada)
        "params": {"nlist": 128},
    },
}


# ============================================================================
# CLIENTE MILVUS
# ============================================================================

class MilvusClient:
    """
    Cliente para operaciones con Milvus.
    
    Uso:
        client = MilvusClient()
        client.connect()
        
        # Buscar productos similares
        productos = client.search_products(embedding_vector)
        
        # Insertar nuevo producto
        client.insert_product(sku="ABC123", nombre="Ibuprofeno", ...)
        
        client.disconnect()
    """
    
    def __init__(
        self,
        host: str = MILVUS_HOST,
        port: int = MILVUS_PORT,
        collection_name: str = MILVUS_COLLECTION,
    ):
        self.host = host
        self.port = port
        self.collection_name = collection_name
        self._connected = False
        self._collection = None
        
    def connect(self) -> bool:
        """
        Conectar a Milvus.
        
        Returns:
            bool: True si la conexión fue exitosa
        """
        try:
            from pymilvus import connections
            
            connections.connect(
                alias="default",
                host=self.host,
                port=self.port,
            )
            self._connected = True
            logger.info(f"Conectado a Milvus en {self.host}:{self.port}")
            return True
            
        except Exception as e:
            logger.error(f"Error conectando a Milvus: {e}")
            self._connected = False
            return False
    
    def disconnect(self):
        """Desconectar de Milvus."""
        try:
            from pymilvus import connections
            connections.disconnect("default")
            self._connected = False
            logger.info("Desconectado de Milvus")
        except Exception as e:
            logger.warning(f"Error desconectando de Milvus: {e}")
    
    def is_connected(self) -> bool:
        """Verificar si está conectado a Milvus."""
        return self._connected
    
    def collection_exists(self) -> bool:
        """Verificar si la colección existe."""
        try:
            from pymilvus import utility
            return utility.has_collection(self.collection_name)
        except Exception as e:
            logger.error(f"Error verificando colección: {e}")
            return False
    
    def create_collection(self, drop_existing: bool = False) -> bool:
        """
        Crear la colección de productos.
        
        Args:
            drop_existing: Si True, elimina la colección existente
            
        Returns:
            bool: True si se creó correctamente
        """
        try:
            from pymilvus import (
                Collection, FieldSchema, CollectionSchema,
                DataType, utility
            )
            
            # Verificar si existe
            if utility.has_collection(self.collection_name):
                if drop_existing:
                    logger.warning(f"Eliminando colección existente: {self.collection_name}")
                    utility.drop_collection(self.collection_name)
                else:
                    logger.info(f"Colección ya existe: {self.collection_name}")
                    self._load_collection()
                    return True
            
            # Definir campos
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
                FieldSchema(name="sku", dtype=DataType.VARCHAR, max_length=100),
                FieldSchema(name="nombre", dtype=DataType.VARCHAR, max_length=500),
                FieldSchema(name="categoria", dtype=DataType.VARCHAR, max_length=200),
                FieldSchema(name="subcategoria", dtype=DataType.VARCHAR, max_length=200),
                FieldSchema(name="marca", dtype=DataType.VARCHAR, max_length=200),
                FieldSchema(name="precio", dtype=DataType.FLOAT),
                FieldSchema(name="descripcion", dtype=DataType.VARCHAR, max_length=2000),
                FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=EMBEDDING_DIMENSION),
            ]
            
            # Crear esquema
            schema = CollectionSchema(
                fields=fields,
                description="Productos de farmacia con embeddings CLIP",
            )
            
            # Crear colección
            collection = Collection(
                name=self.collection_name,
                schema=schema,
            )
            
            # Crear índice para búsqueda rápida
            index_params = {
                "index_type": "IVF_FLAT",
                "metric_type": "IP",
                "params": {"nlist": 128},
            }
            collection.create_index(
                field_name="embedding",
                index_params=index_params,
            )
            
            self._collection = collection
            logger.info(f"Colección creada: {self.collection_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creando colección: {e}")
            return False
    
    def _load_collection(self):
        """Cargar colección existente."""
        try:
            from pymilvus import Collection
            self._collection = Collection(self.collection_name)
            self._collection.load()
            logger.info(f"Colección cargada: {self.collection_name}")
        except Exception as e:
            logger.error(f"Error cargando colección: {e}")
            self._collection = None
    
    def get_collection(self):
        """Obtener la colección actual."""
        if self._collection is None:
            self._load_collection()
        return self._collection
    
    def insert_product(
        self,
        sku: str,
        nombre: str,
        embedding: List[float],
        categoria: str = "",
        subcategoria: str = "",
        marca: str = "",
        precio: float = 0.0,
        descripcion: str = "",
    ) -> Optional[int]:
        """
        Insertar un producto en la colección.
        
        Args:
            sku: Código SKU único
            nombre: Nombre del producto
            embedding: Vector CLIP de 512 dimensiones
            categoria: Categoría del producto
            subcategoria: Subcategoría
            marca: Marca del producto
            precio: Precio
            descripcion: Descripción
            
        Returns:
            int: ID del producto insertado, o None si falló
        """
        try:
            collection = self.get_collection()
            if collection is None:
                logger.error("No hay colección cargada")
                return None
            
            # Validar embedding
            if len(embedding) != EMBEDDING_DIMENSION:
                logger.error(
                    f"Embedding tiene {len(embedding)} dimensiones, "
                    f"se esperaban {EMBEDDING_DIMENSION}"
                )
                return None
            
            # Preparar datos
            data = [
                [sku],
                [nombre],
                [categoria],
                [subcategoria],
                [marca],
                [precio],
                [descripcion],
                [embedding],
            ]
            
            # Insertar
            result = collection.insert(data)
            
            logger.info(f"Producto insertado: {sku} - {nombre}")
            return result.primary_keys[0] if result.primary_keys else None
            
        except Exception as e:
            logger.error(f"Error insertando producto: {e}")
            return None
    
    def insert_products_batch(
        self,
        products: List[Dict[str, Any]],
    ) -> Tuple[int, int]:
        """
        Insertar múltiples productos en batch.
        
        Args:
            products: Lista de diccionarios con datos de productos
                      Cada dict debe tener: sku, nombre, embedding
                      Opcionales: categoria, subcategoria, marca, precio, descripcion
                      
        Returns:
            Tuple[int, int]: (productos insertados, productos fallidos)
        """
        try:
            collection = self.get_collection()
            if collection is None:
                logger.error("No hay colección cargada")
                return 0, len(products)
            
            # Preparar datos en columnas
            skus = []
            nombres = []
            categorias = []
            subcategorias = []
            marcas = []
            precios = []
            descripciones = []
            embeddings = []
            
            skipped = 0
            for p in products:
                # Validar embedding
                emb = p.get("embedding", [])
                if len(emb) != EMBEDDING_DIMENSION:
                    logger.warning(f"SKU {p.get('sku')} tiene embedding inválido, saltando")
                    skipped += 1
                    continue
                
                skus.append(p.get("sku", ""))
                nombres.append(p.get("nombre", ""))
                categorias.append(p.get("categoria", ""))
                subcategorias.append(p.get("subcategoria", ""))
                marcas.append(p.get("marca", ""))
                precios.append(float(p.get("precio", 0.0)))
                descripciones.append(p.get("descripcion", ""))
                embeddings.append(emb)
            
            if not skus:
                logger.warning("No hay productos válidos para insertar")
                return 0, len(products)
            
            # Insertar en batch
            data = [
                skus,
                nombres,
                categorias,
                subcategorias,
                marcas,
                precios,
                descripciones,
                embeddings,
            ]
            
            result = collection.insert(data)
            inserted = len(result.primary_keys)
            
            logger.info(f"Batch insertado: {inserted} productos, {skipped} saltados")
            return inserted, skipped
            
        except Exception as e:
            logger.error(f"Error en batch insert: {e}")
            return 0, len(products)
    
    def search_products(
        self,
        embedding: List[float],
        top_k: int = 5,
        threshold: float = SIMILARITY_THRESHOLD,
        output_fields: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Buscar productos similares por embedding.
        
        Args:
            embedding: Vector CLIP de búsqueda
            top_k: Cantidad máxima de resultados
            threshold: Umbral mínimo de similitud (0-1)
            output_fields: Campos a retornar (default: todos)
            
        Returns:
            Lista de productos con score de similitud
        """
        try:
            collection = self.get_collection()
            if collection is None:
                logger.error("No hay colección cargada")
                return []
            
            # Validar embedding
            if len(embedding) != EMBEDDING_DIMENSION:
                logger.error(f"Embedding inválido: {len(embedding)} dimensiones")
                return []
            
            # Campos a retornar
            if output_fields is None:
                output_fields = [
                    "sku", "nombre", "categoria", "subcategoria",
                    "marca", "precio", "descripcion"
                ]
            
            # Parámetros de búsqueda
            search_params = {
                "metric_type": "IP",
                "params": {"nprobe": 10},
            }
            
            # Ejecutar búsqueda
            results = collection.search(
                data=[embedding],
                anns_field="embedding",
                param=search_params,
                limit=top_k,
                output_fields=output_fields,
            )
            
            # Procesar resultados
            products = []
            for hits in results:
                for hit in hits:
                    score = float(hit.score)
                    if score >= threshold:
                        product = {
                            "id": hit.id,
                            "similarity_score": score,
                        }
                        # Agregar campos
                        for field in output_fields:
                            product[field] = hit.entity.get(field, None)
                        products.append(product)
            
            logger.info(f"Búsqueda: {len(products)} productos encontrados (threshold={threshold})")
            return products
            
        except Exception as e:
            logger.error(f"Error en búsqueda: {e}")
            return []
    
    def search_by_sku(self, sku: str) -> Optional[Dict[str, Any]]:
        """
        Buscar producto por SKU exacto.
        
        Args:
            sku: Código SKU a buscar
            
        Returns:
            Datos del producto o None si no existe
        """
        try:
            collection = self.get_collection()
            if collection is None:
                return None
            
            results = collection.query(
                expr=f'sku == "{sku}"',
                output_fields=["sku", "nombre", "categoria", "precio"],
            )
            
            if results:
                return results[0]
            return None
            
        except Exception as e:
            logger.error(f"Error buscando SKU: {e}")
            return None
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Obtener estadísticas de la colección."""
        try:
            collection = self.get_collection()
            if collection is None:
                return {"error": "No collection loaded"}
            
            return {
                "name": self.collection_name,
                "num_entities": collection.num_entities,
                "schema": str(collection.schema),
            }
        except Exception as e:
            return {"error": str(e)}
    
    def delete_by_sku(self, sku: str) -> bool:
        """Eliminar producto por SKU."""
        try:
            collection = self.get_collection()
            if collection is None:
                return False
            
            expr = f'sku == "{sku}"'
            collection.delete(expr)
            logger.info(f"Producto eliminado: {sku}")
            return True
            
        except Exception as e:
            logger.error(f"Error eliminando producto: {e}")
            return False


# ============================================================================
# IN-MEMORY PRODUCT MATCHER (FALLBACK WHEN MILVUS IS UNAVAILABLE)
# ============================================================================

class InMemoryProductMatcher:
    """
    Fallback for product search when Milvus is unavailable.
    Loads pre-computed CLIP embeddings from a JSON file and performs
    cosine similarity search using numpy.

    Implements the same interface as MilvusClient (search_products,
    is_connected) so callers don't need changes.
    """

    _PRODUCTS_FILE = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "..", "config", "productos_embeddings.json",
    )

    def __init__(self):
        self._products: List[Dict[str, Any]] = []
        self._embeddings = None  # numpy array (N, dim)
        self._connected = False
        self._load()

    def _load(self):
        import json as _json
        path = os.path.normpath(self._PRODUCTS_FILE)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = _json.load(f)
            self._products = data.get("products", [])
            if not self._products:
                logger.warning("InMemoryProductMatcher: no products in JSON")
                return
            import numpy as np
            self._embeddings = np.array(
                [p["embedding"] for p in self._products], dtype=np.float32
            )
            self._connected = True
            logger.info(
                f"InMemoryProductMatcher loaded {len(self._products)} products "
                f"from {path}"
            )
        except FileNotFoundError:
            logger.warning(
                f"InMemoryProductMatcher: file not found {path}. "
                "Run scripts/load_test_products.py to generate it."
            )
        except Exception as e:
            logger.error(f"InMemoryProductMatcher load error: {e}")

    def is_connected(self) -> bool:
        return self._connected

    def connect(self) -> bool:
        return self._connected

    def disconnect(self):
        pass

    def search_products(
        self,
        embedding: List[float],
        top_k: int = 5,
        threshold: float = SIMILARITY_THRESHOLD,
        output_fields: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        if self._embeddings is None or len(self._products) == 0:
            return []
        try:
            import numpy as np
            query = np.array(embedding, dtype=np.float32)
            query = query / (np.linalg.norm(query) + 1e-10)
            scores = self._embeddings @ query  # inner product (already normalized)
            top_indices = np.argsort(-scores)[:top_k]
            results = []
            for idx in top_indices:
                score = float(scores[idx])
                if score < threshold:
                    continue
                p = self._products[idx]
                results.append({
                    "id": idx,
                    "similarity_score": score,
                    "sku": p.get("sku", ""),
                    "nombre": p.get("nombre", ""),
                    "categoria": p.get("categoria", ""),
                    "subcategoria": p.get("subcategoria", ""),
                    "marca": p.get("marca", ""),
                    "precio": p.get("precio", 0.0),
                    "descripcion": p.get("descripcion", ""),
                })
            logger.info(
                f"InMemoryMatcher: {len(results)} results "
                f"(threshold={threshold})"
            )
            return results
        except Exception as e:
            logger.error(f"InMemoryProductMatcher search error: {e}")
            return []

    def search_by_sku(self, sku: str) -> Optional[Dict[str, Any]]:
        for p in self._products:
            if p.get("sku") == sku:
                return {k: v for k, v in p.items() if k != "embedding"}
        return None

    def get_collection_stats(self) -> Dict[str, Any]:
        return {
            "name": "in_memory_fallback",
            "num_entities": len(self._products),
            "mode": "in_memory",
        }

    def collection_exists(self) -> bool:
        return len(self._products) > 0


# ============================================================================
# SINGLETON PARA USO GLOBAL
# ============================================================================

_milvus_client = None


def get_milvus_client():
    """
    Obtener instancia singleton del cliente Milvus.
    Falls back to InMemoryProductMatcher when Milvus is unavailable.
    """
    global _milvus_client

    if _milvus_client is not None:
        return _milvus_client

    client = MilvusClient()
    if client.connect():
        _milvus_client = client
        logger.info("Using Milvus server for product search")
        return _milvus_client

    logger.warning(
        "Milvus unavailable, falling back to InMemoryProductMatcher"
    )
    fallback = InMemoryProductMatcher()
    if fallback.is_connected():
        _milvus_client = fallback
        return _milvus_client

    logger.error("Neither Milvus nor InMemoryProductMatcher available")
    _milvus_client = client
    return _milvus_client


def close_milvus_client():
    """Cerrar conexión del cliente singleton."""
    global _milvus_client

    if _milvus_client is not None:
        if hasattr(_milvus_client, "disconnect"):
            _milvus_client.disconnect()
        _milvus_client = None


# ============================================================================
# FUNCIONES DE UTILIDAD
# ============================================================================

def check_milvus_connection() -> Dict[str, Any]:
    """
    Verificar conexión a Milvus y estado de la colección.
    
    Returns:
        Dict con estado de conexión y colección
    """
    status = {
        "connected": False,
        "collection_exists": False,
        "collection_stats": None,
        "error": None,
    }
    
    try:
        client = MilvusClient()
        status["connected"] = client.connect()
        
        if status["connected"]:
            status["collection_exists"] = client.collection_exists()
            
            if status["collection_exists"]:
                client.get_collection()
                status["collection_stats"] = client.get_collection_stats()
        
        client.disconnect()
        
    except Exception as e:
        status["error"] = str(e)
    
    return status
