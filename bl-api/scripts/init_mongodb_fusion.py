"""
MongoDB Initialization Script - Fusion Schema

Inicializa MongoDB con las colecciones y esquemas necesarios para
el pipeline de fusión Audio-Video.

Colecciones:
- sessions: Sesiones de grabación (video + audio)
- analyses: Análisis completos (audio + video + fusión)
- fusion_metrics: Métricas agregadas de fusión
- opportunities: Oportunidades de mejora detectadas

Uso:
    python init_mongodb_fusion.py [--drop-existing]
"""

import os
import sys
import argparse
from datetime import datetime
from pymongo import MongoClient, ASCENDING, DESCENDING, TEXT
from pymongo.errors import CollectionInvalid

# Configuración
MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://development:development@localhost:27017/development?authSource=admin"
)
MONGO_DB = os.getenv("MONGO_DB", "development")


# ============================================================================
# SCHEMAS DE VALIDACIÓN
# ============================================================================

SESSIONS_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "status", "created_at"],
        "properties": {
            "_id": {
                "bsonType": "string",
                "description": "ID único de sesión (sess_YYYYMMDD_HHMMSS_xxxx)"
            },
            "video_path": {
                "bsonType": "string",
                "description": "Ruta del video en MinIO"
            },
            "audio_path": {
                "bsonType": "string",
                "description": "Ruta del audio en MinIO"
            },
            "location_id": {
                "bsonType": "string",
                "description": "ID de ubicación del counter"
            },
            "session_type": {
                "enum": ["counter_station", "bodycam"],
                "description": "Tipo de sesión"
            },
            "sync_timestamp": {
                "bsonType": "long",
                "description": "Timestamp de sincronización audio/video"
            },
            "gps": {
                "bsonType": "object",
                "properties": {
                    "lat": {"bsonType": "double"},
                    "lon": {"bsonType": "double"}
                }
            },
            "status": {
                "enum": ["pending", "processing", "completed", "failed"],
                "description": "Estado del procesamiento"
            },
            "progress": {
                "bsonType": "int",
                "minimum": 0,
                "maximum": 100,
                "description": "Progreso del procesamiento (0-100)"
            },
            "current_stage": {
                "bsonType": "string",
                "description": "Etapa actual del pipeline"
            },
            "processing_stages": {
                "bsonType": "object",
                "properties": {
                    "audio_download": {"bsonType": "string"},
                    "audio_transcribe": {"bsonType": "string"},
                    "audio_analyze": {"bsonType": "string"},
                    "video_download": {"bsonType": "string"},
                    "video_frames": {"bsonType": "string"},
                    "video_products": {"bsonType": "string"},
                    "fusion": {"bsonType": "string"},
                    "persist": {"bsonType": "string"}
                }
            },
            "created_at": {
                "bsonType": "date",
                "description": "Fecha de creación"
            },
            "updated_at": {
                "bsonType": "date",
                "description": "Fecha de última actualización"
            },
            "completed_at": {
                "bsonType": "date",
                "description": "Fecha de completado"
            },
            "error_message": {
                "bsonType": "string",
                "description": "Mensaje de error si falló"
            }
        }
    }
}


ANALYSES_FUSION_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["session_id", "created_at"],
        "properties": {
            "_id": {"bsonType": "objectId"},
            "session_id": {
                "bsonType": "string",
                "description": "ID de sesión relacionada"
            },
            "location_id": {
                "bsonType": "string",
                "description": "ID de ubicación"
            },
            
            # === ANÁLISIS DE AUDIO ===
            "audio_analysis": {
                "bsonType": "object",
                "properties": {
                    "transcription_available": {"bsonType": "bool"},
                    "conversation_count": {"bsonType": "int"},
                    "speaker_roles": {"bsonType": "object"},
                    "productos": {"bsonType": "object"},
                    "protocolo": {"bsonType": "object"},
                    "cross_selling": {"bsonType": "object"},
                    "sentimiento": {"bsonType": "object"}
                }
            },
            
            # === ANÁLISIS DE VIDEO ===
            "video_analysis": {
                "bsonType": "object",
                "properties": {
                    "products_detected": {"bsonType": "array"},
                    "actions_detected": {"bsonType": "array"},
                    "frames_processed": {"bsonType": "int"},
                    "frames_analyzed": {"bsonType": "int"}
                }
            },
            
            # === FUSIÓN ===
            "fusion_analysis": {
                "bsonType": "object",
                "properties": {
                    "productos_fusionados": {"bsonType": "array"},
                    "metricas_fusion": {"bsonType": "object"},
                    "purchase_classification": {"bsonType": "array"},
                    "opportunities": {"bsonType": "array"},
                    "aspectos_positivos": {"bsonType": "array"}
                }
            },
            
            # === MÉTRICAS GLOBALES ===
            "metrics": {
                "bsonType": "object",
                "properties": {
                    "total_productos": {"bsonType": "int"},
                    "productos_audio": {"bsonType": "int"},
                    "productos_video": {"bsonType": "int"},
                    "productos_ambos": {"bsonType": "int"},
                    "compras_impulsivas": {"bsonType": "int"},
                    "ventas_consultivas": {"bsonType": "int"},
                    "ventas_directas": {"bsonType": "int"},
                    "cross_selling_exitoso": {"bsonType": "int"},
                    "oportunidades_perdidas": {"bsonType": "int"},
                    "valor_perdido_estimado": {"bsonType": "double"},
                    "score_protocolo": {"bsonType": "double"},
                    "score_oportunidad": {"bsonType": "double"}
                }
            },
            
            # === DATOS ENCRIPTADOS ===
            "encrypted_conversation": {
                "bsonType": "object",
                "properties": {
                    "encrypted_data": {"bsonType": "string"},
                    "encrypted_at": {"bsonType": "string"}
                }
            },
            
            # === TIMESTAMPS ===
            "created_at": {"bsonType": "date"},
            "updated_at": {"bsonType": "date"},
            "processing_time_ms": {"bsonType": "long"}
        }
    }
}


FUSION_METRICS_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["location_id", "date", "metrics"],
        "properties": {
            "_id": {"bsonType": "objectId"},
            "location_id": {"bsonType": "string"},
            "date": {"bsonType": "date"},
            "period": {
                "enum": ["daily", "weekly", "monthly"],
                "description": "Período de agregación"
            },
            "metrics": {
                "bsonType": "object",
                "properties": {
                    "total_sessions": {"bsonType": "int"},
                    "total_productos": {"bsonType": "int"},
                    "compras_impulsivas": {"bsonType": "int"},
                    "compras_impulsivas_pct": {"bsonType": "double"},
                    "ventas_consultivas": {"bsonType": "int"},
                    "ventas_directas": {"bsonType": "int"},
                    "cross_selling_exitoso": {"bsonType": "int"},
                    "cross_selling_rate": {"bsonType": "double"},
                    "oportunidades_perdidas": {"bsonType": "int"},
                    "valor_perdido_total": {"bsonType": "double"},
                    "promedio_productos_sesion": {"bsonType": "double"},
                    "score_protocolo_promedio": {"bsonType": "double"}
                }
            },
            "top_productos_impulso": {"bsonType": "array"},
            "top_oportunidades_perdidas": {"bsonType": "array"},
            "created_at": {"bsonType": "date"}
        }
    }
}


OPPORTUNITIES_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["session_id", "tipo", "created_at"],
        "properties": {
            "_id": {"bsonType": "objectId"},
            "session_id": {"bsonType": "string"},
            "location_id": {"bsonType": "string"},
            "tipo": {
                "enum": ["cross_selling_perdido", "producto_sin_oferta", "cierre_incompleto", "upselling_perdido"],
                "description": "Tipo de oportunidad"
            },
            "prioridad": {
                "enum": ["alta", "media", "baja"],
                "description": "Prioridad de la oportunidad"
            },
            "descripcion": {"bsonType": "string"},
            "producto_relacionado": {"bsonType": "string"},
            "producto_sugerido": {"bsonType": "string"},
            "impacto_estimado_usd": {"bsonType": "double"},
            "accion_recomendada": {"bsonType": "string"},
            "created_at": {"bsonType": "date"}
        }
    }
}


# ============================================================================
# FUNCIONES DE INICIALIZACIÓN
# ============================================================================

def create_collection_with_validation(db, name, schema, drop_existing=False):
    """Crea una colección con validación de schema"""
    try:
        if drop_existing and name in db.list_collection_names():
            print(f"  ⚠️  Eliminando colección existente: {name}")
            db.drop_collection(name)
        
        db.create_collection(
            name,
            validator=schema,
            validationLevel="moderate",  # No rechaza, solo advierte
            validationAction="warn"
        )
        print(f"  ✅ Colección '{name}' creada con validación")
        
    except CollectionInvalid:
        # La colección ya existe
        print(f"  ℹ️  Colección '{name}' ya existe, actualizando validador...")
        db.command({
            "collMod": name,
            "validator": schema,
            "validationLevel": "moderate",
            "validationAction": "warn"
        })
        print(f"  ✅ Validador actualizado para '{name}'")


def create_indexes(db):
    """Crea índices para optimizar consultas"""
    print("\n📇 Creando índices...")
    
    # === SESSIONS ===
    sessions = db["sessions"]
    sessions.create_index([("location_id", ASCENDING)])
    sessions.create_index([("status", ASCENDING)])
    sessions.create_index([("session_type", ASCENDING)])
    sessions.create_index([("created_at", DESCENDING)])
    sessions.create_index([("location_id", ASCENDING), ("created_at", DESCENDING)])
    sessions.create_index([("location_id", ASCENDING), ("status", ASCENDING)])
    print("  ✅ Índices de 'sessions' creados")
    
    # === ANALYSES ===
    analyses = db["analyses"]
    analyses.create_index([("session_id", ASCENDING)], unique=True)
    analyses.create_index([("location_id", ASCENDING)])
    analyses.create_index([("created_at", DESCENDING)])
    analyses.create_index([("location_id", ASCENDING), ("created_at", DESCENDING)])
    
    # Índices para métricas de fusión
    analyses.create_index([("metrics.compras_impulsivas", DESCENDING)])
    analyses.create_index([("metrics.oportunidades_perdidas", DESCENDING)])
    analyses.create_index([("metrics.valor_perdido_estimado", DESCENDING)])
    analyses.create_index([("metrics.score_protocolo", DESCENDING)])
    print("  ✅ Índices de 'analyses' creados")
    
    # === FUSION_METRICS ===
    fusion_metrics = db["fusion_metrics"]
    fusion_metrics.create_index([("location_id", ASCENDING), ("date", DESCENDING)])
    fusion_metrics.create_index([("location_id", ASCENDING), ("period", ASCENDING), ("date", DESCENDING)])
    fusion_metrics.create_index([("date", DESCENDING)])
    print("  ✅ Índices de 'fusion_metrics' creados")
    
    # === OPPORTUNITIES ===
    opportunities = db["opportunities"]
    opportunities.create_index([("session_id", ASCENDING)])
    opportunities.create_index([("location_id", ASCENDING)])
    opportunities.create_index([("tipo", ASCENDING)])
    opportunities.create_index([("prioridad", ASCENDING)])
    opportunities.create_index([("created_at", DESCENDING)])
    opportunities.create_index([("location_id", ASCENDING), ("tipo", ASCENDING), ("created_at", DESCENDING)])
    opportunities.create_index([("impacto_estimado_usd", DESCENDING)])
    print("  ✅ Índices de 'opportunities' creados")


def insert_sample_data(db):
    """Inserta datos de ejemplo para testing"""
    print("\n📝 Insertando datos de ejemplo...")
    
    # Sample session
    sample_session = {
        "_id": "sess_20260122_100000_sample",
        "video_path": "minio://micia-sessions/raw_sessions/sample/video.mp4",
        "audio_path": "minio://micia-sessions/raw_sessions/sample/audio.wav",
        "location_id": "farmacia_demo_caja1",
        "session_type": "counter_station",
        "sync_timestamp": 1737540000000,
        "status": "completed",
        "progress": 100,
        "current_stage": "completed",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "completed_at": datetime.utcnow(),
    }
    
    try:
        db["sessions"].insert_one(sample_session)
        print("  ✅ Sesión de ejemplo insertada")
    except Exception as e:
        print(f"  ℹ️  Sesión de ejemplo ya existe o error: {e}")
    
    # Sample analysis
    sample_analysis = {
        "session_id": "sess_20260122_100000_sample",
        "location_id": "farmacia_demo_caja1",
        "audio_analysis": {
            "transcription_available": True,
            "conversation_count": 1,
        },
        "video_analysis": {
            "products_detected": [
                {"nombre": "Paracetamol 500mg", "categoria": "medicamento"},
                {"nombre": "Agua Mineral", "categoria": "bebida"},
            ],
            "actions_detected": [
                {"type": "hand_grab", "actor": "cliente"},
            ],
            "frames_processed": 120,
            "frames_analyzed": 30,
        },
        "fusion_analysis": {
            "productos_fusionados": [
                {
                    "nombre": "Paracetamol 500mg",
                    "fuente": "ambos",
                    "tipo_compra": "solicitado_verbalmente",
                },
                {
                    "nombre": "Agua Mineral",
                    "fuente": "solo_video",
                    "tipo_compra": "compra_impulsiva",
                },
            ],
            "metricas_fusion": {
                "total_productos": 2,
                "solicitados_verbalmente": 1,
                "compras_impulsivas": 1,
            },
            "opportunities": [
                {
                    "tipo": "cross_selling_perdido",
                    "prioridad": "media",
                    "descripcion": "No ofreció protector gástrico con Paracetamol",
                    "impacto_estimado_usd": 5.00,
                },
            ],
            "aspectos_positivos": [
                {"tipo": "saludo", "descripcion": "Saludo cordial al inicio"},
            ],
        },
        "metrics": {
            "total_productos": 2,
            "productos_audio": 1,
            "productos_video": 2,
            "productos_ambos": 1,
            "compras_impulsivas": 1,
            "ventas_consultivas": 0,
            "ventas_directas": 1,
            "oportunidades_perdidas": 1,
            "valor_perdido_estimado": 5.00,
            "score_protocolo": 75.0,
        },
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "processing_time_ms": 45000,
    }
    
    try:
        db["analyses"].insert_one(sample_analysis)
        print("  ✅ Análisis de ejemplo insertado")
    except Exception as e:
        print(f"  ℹ️  Análisis de ejemplo ya existe o error: {e}")


def main(drop_existing=False, sample_data=False):
    """Función principal de inicialización"""
    print("=" * 60)
    print("🏗️  INICIALIZACIÓN DE MONGODB - FUSION SCHEMA")
    print("=" * 60)
    print(f"\n📍 URI: {MONGO_URI}")
    print(f"📍 Database: {MONGO_DB}")
    print(f"📍 Drop existing: {drop_existing}")
    
    # Conectar
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]
    
    print("\n📦 Creando colecciones...")
    
    # Crear colecciones con validación
    create_collection_with_validation(db, "sessions", SESSIONS_SCHEMA, drop_existing)
    create_collection_with_validation(db, "analyses", ANALYSES_FUSION_SCHEMA, drop_existing)
    create_collection_with_validation(db, "fusion_metrics", FUSION_METRICS_SCHEMA, drop_existing)
    create_collection_with_validation(db, "opportunities", OPPORTUNITIES_SCHEMA, drop_existing)
    
    # Crear índices
    create_indexes(db)
    
    # Insertar datos de ejemplo si se solicita
    if sample_data:
        insert_sample_data(db)
    
    print("\n" + "=" * 60)
    print("✅ INICIALIZACIÓN COMPLETADA")
    print("=" * 60)
    
    # Mostrar resumen
    print("\n📊 Resumen de colecciones:")
    for coll_name in ["sessions", "analyses", "fusion_metrics", "opportunities"]:
        count = db[coll_name].count_documents({})
        print(f"   {coll_name}: {count} documentos")
    
    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inicializa MongoDB para Fusion Pipeline")
    parser.add_argument(
        "--drop-existing",
        action="store_true",
        help="Elimina colecciones existentes antes de crear"
    )
    parser.add_argument(
        "--sample-data",
        action="store_true",
        help="Inserta datos de ejemplo"
    )
    
    args = parser.parse_args()
    main(drop_existing=args.drop_existing, sample_data=args.sample_data)

