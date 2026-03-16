#!/usr/bin/env python3
"""
Módulo de mapeo de campos MongoDB: Farmamia (español) → Netlife (inglés)

Este módulo permite que la BL API de Farmamia trabaje con campos en español
en MongoDB pero exponga una API compatible con Netlife (campos en inglés).
"""

from typing import Dict, Any, List
from datetime import datetime

# ====================================================================================================
# MAPEOS DE CAMPOS POR COLECCIÓN
# ====================================================================================================

# Mapeo: campo_ingles → campo_español
FIELD_MAPPINGS = {
    "agencies": {
        "name": "nombre",
        "city": "ciudad",
        "active": "activo",
        # Campos que existen en ambas (no requieren mapeo):
        # - clientId
        # - createdAt
        # - login
    },
    
    "points": {
        "name": "nombre",
        "location": "caja",  # o "descripcion" dependiendo del uso
        "active": "activo",
        # Campos que existen en ambas:
        # - agencyId
        # - clientId
        # - createdAt
    },
    
    "microphones": {
        "model": "modelo",
        "serialNumber": "numeroSerie",
        "status": "estado",
        # Campos que existen en ambas:
        # - clientId
        # - pointId
    },
    
    "recordings": {
        "filename": "archivo",
        "filesize_mb": "tamano",      # Requiere conversión bytes → MB
        "duration_seconds": "duracion", # Ya está en segundos
        # Campos que existen en ambas:
        # - agencyId
        # - clientId
        # - microphoneId
        # - pointId
        # - recordedAt
    },
    
    "conversations": {
        # Campos de Farmamia que no existen en Netlife (no mapear):
        # - diarization
        # - transcripcion
        # - calidad
        # - idioma
        # - num_speakers
    },
}

# Campos que DEBEN agregarse a Farmamia (no son mapeo)
MISSING_FIELDS_TO_ADD = {
    "operadores": ["coordinador", "nombre_original", "estado"],
    "charts": ["sankey_flows"],
    "conversations": ["encrypted_conversation", "cedula", "startTime", "endTime"],
    "clients": ["updated_at"],
    "users": ["deletedAt"],
    "recordings": ["day", "month", "year", "hour"],
}

# ====================================================================================================
# FUNCIONES DE MAPEO
# ====================================================================================================

def map_document_to_api(collection_name: str, doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mapea un documento de MongoDB (español) a formato API (inglés)
    
    Args:
        collection_name: Nombre de la colección
        doc: Documento original de MongoDB
    
    Returns:
        Documento con campos mapeados al formato de Netlife
    """
    if collection_name not in FIELD_MAPPINGS:
        return doc  # No hay mapeo para esta colección
    
    mapped_doc = doc.copy()
    mappings = FIELD_MAPPINGS[collection_name]
    
    for english_field, spanish_field in mappings.items():
        if spanish_field in doc:
            # Mapear campo español → inglés
            mapped_doc[english_field] = doc[spanish_field]
            
            # Conversiones especiales
            if collection_name == "recordings" and english_field == "filesize_mb":
                # Convertir bytes a MB si es necesario
                if isinstance(doc[spanish_field], int) and doc[spanish_field] > 1024*1024:
                    mapped_doc[english_field] = round(doc[spanish_field] / (1024*1024), 2)
    
    # Agregar campos calculados si es necesario
    if collection_name == "recordings":
        if "recordedAt" in doc and isinstance(doc["recordedAt"], datetime):
            recorded_at = doc["recordedAt"]
            mapped_doc["day"] = recorded_at.day
            mapped_doc["month"] = recorded_at.month
            mapped_doc["year"] = recorded_at.year
            mapped_doc["hour"] = recorded_at.hour
    
    return mapped_doc

def map_query_to_mongodb(collection_name: str, query: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mapea una query de API (inglés) a formato MongoDB (español)
    
    Args:
        collection_name: Nombre de la colección
        query: Query original con campos en inglés
    
    Returns:
        Query con campos mapeados al formato de MongoDB Farmamia
    """
    if collection_name not in FIELD_MAPPINGS:
        return query  # No hay mapeo para esta colección
    
    mapped_query = {}
    mappings = FIELD_MAPPINGS[collection_name]
    
    # Invertir el mapeo: inglés → español
    reverse_mappings = {v: k for k, v in mappings.items()}
    english_to_spanish = {english: spanish for english, spanish in mappings.items()}
    
    for key, value in query.items():
        # Si el campo está en el mapeo, traducirlo
        if key in english_to_spanish:
            mapped_query[english_to_spanish[key]] = value
        else:
            # Si no está en el mapeo, dejarlo tal cual
            mapped_query[key] = value
    
    return mapped_query

def get_field_mapping_report() -> Dict[str, Any]:
    """
    Genera un reporte de todos los mapeos configurados
    
    Returns:
        Diccionario con el reporte de mapeos
    """
    report = {
        "total_collections_with_mappings": len(FIELD_MAPPINGS),
        "collections": {},
        "missing_fields_to_add": MISSING_FIELDS_TO_ADD
    }
    
    for collection, mappings in FIELD_MAPPINGS.items():
        report["collections"][collection] = {
            "total_fields_mapped": len(mappings),
            "mappings": [
                {"api_field": eng, "mongodb_field": esp}
                for eng, esp in mappings.items()
            ]
        }
    
    return report

# ====================================================================================================
# EJEMPLO DE USO
# ====================================================================================================

if __name__ == "__main__":
    import json
    
    print("="*100)
    print("  📊 REPORTE DE MAPEOS DE CAMPOS: Farmamia → Netlife")
    print("="*100)
    
    report = get_field_mapping_report()
    
    print(f"\n📋 Total de colecciones con mapeo: {report['total_collections_with_mappings']}")
    
    for collection, info in report["collections"].items():
        print(f"\n🔹 Colección: {collection}")
        print(f"   Campos mapeados: {info['total_fields_mapped']}")
        for mapping in info["mappings"]:
            print(f"      {mapping['api_field']:<20} ← {mapping['mongodb_field']}")
    
    print("\n" + "="*100)
    print("  ❌ CAMPOS QUE DEBEN AGREGARSE (no son mapeo)")
    print("="*100)
    
    for collection, fields in report["missing_fields_to_add"].items():
        print(f"\n🔹 Colección: {collection}")
        for field in fields:
            print(f"      - {field}")
    
    # Ejemplo de uso
    print("\n" + "="*100)
    print("  📝 EJEMPLO DE USO")
    print("="*100)
    
    # Documento de MongoDB Farmamia (español)
    farmamia_doc = {
        "_id": "123",
        "nombre": "Agencia Centro",
        "ciudad": "Quito",
        "activo": True,
        "direccion": "Av. Principal 123",
        "clientId": "abc"
    }
    
    print("\n🔸 Documento original (MongoDB Farmamia):")
    print(json.dumps(farmamia_doc, indent=2, ensure_ascii=False))
    
    # Mapear a formato API (inglés)
    api_doc = map_document_to_api("agencies", farmamia_doc)
    
    print("\n🔸 Documento mapeado (API compatible con Netlife):")
    print(json.dumps(api_doc, indent=2, ensure_ascii=False))
    
    # Query de API (inglés)
    api_query = {"name": "Agencia Centro", "active": True}
    
    print("\n🔸 Query de API (inglés):")
    print(json.dumps(api_query, indent=2, ensure_ascii=False))
    
    # Mapear a formato MongoDB (español)
    mongodb_query = map_query_to_mongodb("agencies", api_query)
    
    print("\n🔸 Query mapeada (MongoDB Farmamia):")
    print(json.dumps(mongodb_query, indent=2, ensure_ascii=False))
    
    print("\n" + "="*100)
    print("  ✅ REPORTE COMPLETADO")
    print("="*100)

