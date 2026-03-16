"""
MongoDB Initialization Script

Crea las colecciones necesarias y sus índices para MicIA Multimodal.
Ejecutar una vez durante el despliegue inicial.

Uso:
    python scripts/init_mongodb.py
"""

import os
import asyncio
import logging
from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorClient

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuración de MongoDB
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "micia_multimodal")


async def init_sessions_collection(db):
    """
    Crea la colección 'sessions' con índices optimizados.
    
    Schema:
    {
        "_id": "sess_20260122_143052_abc12345",
        "session_type": "counter_station" | "bodycam",
        "video_path": "videos/sess_xxx.mp4",
        "audio_path": "audios/sess_xxx.wav",
        "location": {
            "id": "farmacia_mia_centro_caja1",
            "name": "Farmacia MIA Centro - Caja 1"
        },
        "gps": {
            "latitude": -0.2145,
            "longitude": -78.5017,
            "accuracy": 10.5
        },
        "sync_timestamp": 1706019052000,
        "duration": 245,
        "status": "pending" | "processing" | "completed" | "failed",
        "progress": 0-100,
        "current_stage": "uploaded" | "transcribing" | "analyzing" | "fusing" | "done",
        "error": null | "error message",
        "created_at": ISODate,
        "updated_at": ISODate,
        "completed_at": ISODate | null
    }
    """
    collection_name = "sessions"
    
    # Verificar si existe
    collections = await db.list_collection_names()
    if collection_name not in collections:
        await db.create_collection(collection_name)
        logger.info(f"Collection '{collection_name}' created")
    
    collection = db[collection_name]
    
    # Crear índices
    indices = [
        # Índice por estado (para consultar sesiones pending/processing)
        {"keys": [("status", 1)], "name": "idx_status"},
        
        # Índice por ubicación (para consultas por sucursal)
        {"keys": [("location.id", 1)], "name": "idx_location_id"},
        
        # Índice por tipo de sesión
        {"keys": [("session_type", 1)], "name": "idx_session_type"},
        
        # Índice por fecha de creación (descendente para más recientes primero)
        {"keys": [("created_at", -1)], "name": "idx_created_at"},
        
        # Índice compuesto para dashboards (ubicación + fecha)
        {"keys": [("location.id", 1), ("created_at", -1)], "name": "idx_location_date"},
        
        # Índice compuesto para filtrar por estado y tipo
        {"keys": [("status", 1), ("session_type", 1)], "name": "idx_status_type"},
    ]
    
    for idx in indices:
        try:
            await collection.create_index(idx["keys"], name=idx["name"])
            logger.info(f"Index '{idx['name']}' created on '{collection_name}'")
        except Exception as e:
            logger.warning(f"Index '{idx['name']}' may already exist: {e}")
    
    return collection


async def init_analyses_collection(db):
    """
    Crea la colección 'analyses' para almacenar resultados del pipeline.
    
    Schema:
    {
        "_id": ObjectId,
        "session_id": "sess_xxx",
        "transcription": {
            "text": "...",
            "segments": [...],
            "language": "es"
        },
        "audio_analysis": {
            "speaker_roles": {...},
            "products": [...],
            "sentiment": {...},
            ...
        },
        "video_analysis": {
            "products_detected": [...],
            "actions": [...],
            "objects": [...]
        },
        "fusion_results": {
            "unified_products": [...],
            "timeline": [...],
            "correlations": [...]
        },
        "created_at": ISODate,
        "processing_time_ms": 12345
    }
    """
    collection_name = "analyses"
    
    collections = await db.list_collection_names()
    if collection_name not in collections:
        await db.create_collection(collection_name)
        logger.info(f"Collection '{collection_name}' created")
    
    collection = db[collection_name]
    
    indices = [
        # Índice único por session_id (1 análisis por sesión)
        {"keys": [("session_id", 1)], "name": "idx_session_id", "unique": True},
        
        # Índice por fecha
        {"keys": [("created_at", -1)], "name": "idx_created_at"},
    ]
    
    for idx in indices:
        try:
            await collection.create_index(
                idx["keys"],
                name=idx["name"],
                unique=idx.get("unique", False)
            )
            logger.info(f"Index '{idx['name']}' created on '{collection_name}'")
        except Exception as e:
            logger.warning(f"Index '{idx['name']}' may already exist: {e}")
    
    return collection


async def init_locations_collection(db):
    """
    Crea la colección 'locations' para almacenar ubicaciones de counters.
    
    Schema:
    {
        "_id": "farmacia_mia_centro_caja1",
        "name": "Farmacia MIA Centro - Caja 1",
        "address": "Av. Principal 123, Centro",
        "type": "farmacia" | "bodega" | "punto_venta",
        "client_id": "farmacia_mia",
        "active": true,
        "created_at": ISODate,
        "updated_at": ISODate
    }
    """
    collection_name = "locations"
    
    collections = await db.list_collection_names()
    if collection_name not in collections:
        await db.create_collection(collection_name)
        logger.info(f"Collection '{collection_name}' created")
    
    collection = db[collection_name]
    
    indices = [
        {"keys": [("client_id", 1)], "name": "idx_client_id"},
        {"keys": [("type", 1)], "name": "idx_type"},
        {"keys": [("active", 1)], "name": "idx_active"},
    ]
    
    for idx in indices:
        try:
            await collection.create_index(idx["keys"], name=idx["name"])
            logger.info(f"Index '{idx['name']}' created on '{collection_name}'")
        except Exception as e:
            logger.warning(f"Index '{idx['name']}' may already exist: {e}")
    
    # Insertar ubicaciones de ejemplo
    sample_locations = [
        {
            "_id": "farmacia_mia_centro_caja1",
            "name": "Farmacia MIA Centro - Caja 1",
            "address": "Av. Principal 123, Centro",
            "type": "farmacia",
            "client_id": "farmacia_mia",
            "active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        },
        {
            "_id": "farmacia_mia_centro_caja2",
            "name": "Farmacia MIA Centro - Caja 2",
            "address": "Av. Principal 123, Centro",
            "type": "farmacia",
            "client_id": "farmacia_mia",
            "active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        },
        {
            "_id": "farmacia_mia_norte_caja1",
            "name": "Farmacia MIA Norte - Caja 1",
            "address": "Av. Norte 456, Zona Norte",
            "type": "farmacia",
            "client_id": "farmacia_mia",
            "active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        },
    ]
    
    for loc in sample_locations:
        try:
            await collection.update_one(
                {"_id": loc["_id"]},
                {"$setOnInsert": loc},
                upsert=True
            )
            logger.info(f"Location '{loc['_id']}' ensured")
        except Exception as e:
            logger.warning(f"Could not insert location '{loc['_id']}': {e}")
    
    return collection


async def main():
    """Inicializa todas las colecciones"""
    logger.info("=" * 60)
    logger.info("MicIA Multimodal - MongoDB Initialization")
    logger.info("=" * 60)
    logger.info(f"MongoDB URI: {MONGO_URI}")
    logger.info(f"Database: {MONGO_DB}")
    logger.info("")
    
    try:
        # Conectar a MongoDB
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[MONGO_DB]
        
        # Verificar conexión
        await client.admin.command('ping')
        logger.info("✅ Connected to MongoDB")
        
        # Inicializar colecciones
        logger.info("")
        logger.info("Creating collections and indices...")
        logger.info("-" * 40)
        
        await init_sessions_collection(db)
        await init_analyses_collection(db)
        await init_locations_collection(db)
        
        logger.info("-" * 40)
        logger.info("")
        logger.info("✅ All collections initialized successfully!")
        logger.info("")
        
        # Mostrar resumen
        collections = await db.list_collection_names()
        logger.info("Collections in database:")
        for coll in collections:
            count = await db[coll].count_documents({})
            logger.info(f"  - {coll}: {count} documents")
        
        # Cerrar conexión
        client.close()
        
    except Exception as e:
        logger.error(f"❌ Error initializing MongoDB: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())

