"""
Migration Script - Fusion Schema

Migra datos existentes al nuevo schema de fusión.
Agrega campos por defecto para análisis que no tienen datos de video/fusión.

Uso:
    python migrate_fusion.py [--dry-run]
"""

import os
import sys
import argparse
from datetime import datetime
from pymongo import MongoClient

# Configuración
MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://development:development@localhost:27017/development?authSource=admin"
)
MONGO_DB = os.getenv("MONGO_DB", "development")


def migrate_analyses(db, dry_run=False):
    """
    Migra documentos de 'analyses' al nuevo schema.
    
    Agrega campos por defecto:
    - video_analysis (vacío si no existe)
    - fusion_analysis (vacío si no existe)
    - metrics (calculados desde audio si es posible)
    """
    print("\n📄 Migrando colección 'analyses'...")
    
    analyses = db["analyses"]
    
    # Encontrar documentos sin campos de fusión
    query = {
        "$or": [
            {"fusion_analysis": {"$exists": False}},
            {"video_analysis": {"$exists": False}},
            {"metrics": {"$exists": False}},
        ]
    }
    
    docs_to_migrate = list(analyses.find(query))
    print(f"   Documentos a migrar: {len(docs_to_migrate)}")
    
    if dry_run:
        print("   [DRY RUN] No se realizarán cambios")
        return
    
    migrated = 0
    errors = 0
    
    for doc in docs_to_migrate:
        try:
            update = {}
            
            # Agregar video_analysis si no existe
            if "video_analysis" not in doc:
                update["video_analysis"] = {
                    "products_detected": [],
                    "actions_detected": [],
                    "frames_processed": 0,
                    "frames_analyzed": 0,
                }
            
            # Agregar fusion_analysis si no existe
            if "fusion_analysis" not in doc:
                # Intentar extraer productos de audio para crear fusión básica
                audio_products = []
                if "audio_analysis" in doc:
                    productos = doc["audio_analysis"].get("productos", {})
                    if isinstance(productos, dict):
                        audio_products = productos.get("productos_mencionados", [])
                
                # Crear productos fusionados desde audio
                productos_fusionados = [
                    {
                        "nombre": p.get("nombre", "unknown"),
                        "fuente": "solo_audio",
                        "tipo_compra": "solicitado_sin_ver",
                        "mencionado_en_audio": True,
                        "visible_en_video": False,
                    }
                    for p in audio_products
                ]
                
                update["fusion_analysis"] = {
                    "productos_fusionados": productos_fusionados,
                    "metricas_fusion": {
                        "total_productos": len(productos_fusionados),
                        "solo_audio": len(productos_fusionados),
                        "solo_video": 0,
                        "ambos": 0,
                    },
                    "purchase_classification": [],
                    "opportunities": [],
                    "aspectos_positivos": [],
                }
            
            # Calcular metrics si no existen
            if "metrics" not in doc:
                audio_analysis = doc.get("audio_analysis", {})
                fusion_analysis = doc.get("fusion_analysis", update.get("fusion_analysis", {}))
                
                productos_audio = 0
                if "productos" in audio_analysis:
                    productos = audio_analysis["productos"]
                    if isinstance(productos, dict):
                        productos_audio = len(productos.get("productos_mencionados", []))
                
                protocolo = audio_analysis.get("protocolo", {})
                score_protocolo = protocolo.get("score_final", 0) if isinstance(protocolo, dict) else 0
                
                update["metrics"] = {
                    "total_productos": fusion_analysis.get("metricas_fusion", {}).get("total_productos", productos_audio),
                    "productos_audio": productos_audio,
                    "productos_video": 0,
                    "productos_ambos": 0,
                    "compras_impulsivas": 0,
                    "ventas_consultivas": 0,
                    "ventas_directas": productos_audio,
                    "cross_selling_exitoso": 0,
                    "oportunidades_perdidas": 0,
                    "valor_perdido_estimado": 0.0,
                    "score_protocolo": float(score_protocolo),
                    "score_oportunidad": 0.0,
                }
            
            # Agregar updated_at
            update["updated_at"] = datetime.utcnow()
            update["migrated_at"] = datetime.utcnow()
            update["migration_version"] = "fusion_v1"
            
            # Aplicar actualización
            if update:
                analyses.update_one(
                    {"_id": doc["_id"]},
                    {"$set": update}
                )
                migrated += 1
                
        except Exception as e:
            print(f"   ❌ Error migrando {doc.get('_id', 'unknown')}: {e}")
            errors += 1
    
    print(f"   ✅ Migrados: {migrated}, Errores: {errors}")


def create_sessions_from_analyses(db, dry_run=False):
    """
    Crea documentos en 'sessions' basados en 'analyses' existentes
    que no tienen sesión asociada.
    """
    print("\n📄 Creando sesiones desde análisis existentes...")
    
    analyses = db["analyses"]
    sessions = db["sessions"]
    
    # Encontrar análisis sin sesión
    pipeline = [
        {
            "$lookup": {
                "from": "sessions",
                "localField": "session_id",
                "foreignField": "_id",
                "as": "session"
            }
        },
        {
            "$match": {
                "session": {"$size": 0}
            }
        }
    ]
    
    analyses_without_session = list(analyses.aggregate(pipeline))
    print(f"   Análisis sin sesión: {len(analyses_without_session)}")
    
    if dry_run:
        print("   [DRY RUN] No se realizarán cambios")
        return
    
    created = 0
    
    for doc in analyses_without_session:
        session_id = doc.get("session_id")
        if not session_id:
            continue
        
        try:
            # Crear sesión básica
            new_session = {
                "_id": session_id,
                "location_id": doc.get("location_id", "unknown"),
                "session_type": "counter_station",
                "status": "completed",
                "progress": 100,
                "current_stage": "completed",
                "created_at": doc.get("created_at", datetime.utcnow()),
                "updated_at": datetime.utcnow(),
                "completed_at": doc.get("created_at", datetime.utcnow()),
                "migrated_from_analysis": True,
            }
            
            sessions.insert_one(new_session)
            created += 1
            
        except Exception as e:
            # Ya existe o error
            pass
    
    print(f"   ✅ Sesiones creadas: {created}")


def extract_opportunities_to_collection(db, dry_run=False):
    """
    Extrae oportunidades de fusion_analysis y las guarda en
    la colección dedicada 'opportunities' para consultas rápidas.
    """
    print("\n📄 Extrayendo oportunidades a colección dedicada...")
    
    analyses = db["analyses"]
    opportunities = db["opportunities"]
    
    # Encontrar análisis con oportunidades
    docs_with_opps = analyses.find({
        "fusion_analysis.opportunities": {"$exists": True, "$ne": []}
    })
    
    if dry_run:
        count = analyses.count_documents({
            "fusion_analysis.opportunities": {"$exists": True, "$ne": []}
        })
        print(f"   [DRY RUN] Documentos con oportunidades: {count}")
        return
    
    extracted = 0
    
    for doc in docs_with_opps:
        session_id = doc.get("session_id")
        location_id = doc.get("location_id")
        opps = doc.get("fusion_analysis", {}).get("opportunities", [])
        
        for opp in opps:
            try:
                # Verificar si ya existe
                existing = opportunities.find_one({
                    "session_id": session_id,
                    "tipo": opp.get("tipo"),
                    "producto_relacionado": opp.get("producto_relacionado"),
                })
                
                if not existing:
                    new_opp = {
                        "session_id": session_id,
                        "location_id": location_id,
                        "tipo": opp.get("tipo", "unknown"),
                        "prioridad": opp.get("prioridad", "media"),
                        "descripcion": opp.get("descripcion", ""),
                        "producto_relacionado": opp.get("producto_relacionado", ""),
                        "producto_sugerido": opp.get("producto_sugerido", ""),
                        "impacto_estimado_usd": float(opp.get("impacto_estimado_usd", 0)),
                        "accion_recomendada": opp.get("accion_recomendada", ""),
                        "created_at": doc.get("created_at", datetime.utcnow()),
                    }
                    
                    opportunities.insert_one(new_opp)
                    extracted += 1
                    
            except Exception as e:
                pass
    
    print(f"   ✅ Oportunidades extraídas: {extracted}")


def main(dry_run=False):
    """Función principal de migración"""
    print("=" * 60)
    print("🔄 MIGRACIÓN DE DATOS - FUSION SCHEMA")
    print("=" * 60)
    print(f"\n📍 URI: {MONGO_URI}")
    print(f"📍 Database: {MONGO_DB}")
    print(f"📍 Dry run: {dry_run}")
    
    # Conectar
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]
    
    # Ejecutar migraciones
    migrate_analyses(db, dry_run)
    create_sessions_from_analyses(db, dry_run)
    extract_opportunities_to_collection(db, dry_run)
    
    print("\n" + "=" * 60)
    print("✅ MIGRACIÓN COMPLETADA")
    print("=" * 60)
    
    # Mostrar resumen
    print("\n📊 Resumen de colecciones:")
    for coll_name in ["sessions", "analyses", "fusion_metrics", "opportunities"]:
        if coll_name in db.list_collection_names():
            count = db[coll_name].count_documents({})
            print(f"   {coll_name}: {count} documentos")
    
    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migra datos al schema de fusión")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula la migración sin hacer cambios"
    )
    
    args = parser.parse_args()
    main(dry_run=args.dry_run)

