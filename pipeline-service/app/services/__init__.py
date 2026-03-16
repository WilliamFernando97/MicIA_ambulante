"""
Services - Clientes y Servicios del Pipeline

Este módulo exporta todos los servicios disponibles:
- Anonimización (LOPDP)
- Encriptación (EAAS)
- Gemini (Vision LLM - reemplaza LLaVA)
- CLIP (Embeddings de imágenes)
- Milvus (Base de datos vectorial)
- MinIO (Almacenamiento de frames y audio) - FASE 3
- Neo4j (Base de datos de grafos para timeline) - FASE 4
"""

from .anon_client import AnonymizationClient, get_anon_client
from .eaas_client import EAASClient, get_eaas_client
from .gemini_client import GeminiClient, get_gemini_client
from .clip_service import CLIPService, get_clip_service, check_clip_availability
from .milvus_client import MilvusClient, get_milvus_client, check_milvus_connection
from .minio_service import MinIOService, get_minio_service, check_minio_connection
from .neo4j_service import Neo4jService, get_neo4j_service, check_neo4j_connection

# Legacy: LLaVA ahora redirige a Gemini
from .llava_client import LLaVAClient, get_llava_client

__all__ = [
    # Anonimización
    "AnonymizationClient",
    "get_anon_client",
    # Encriptación
    "EAASClient",
    "get_eaas_client",
    # Gemini (Vision LLM)
    "GeminiClient",
    "get_gemini_client",
    # CLIP (Embeddings)
    "CLIPService",
    "get_clip_service",
    "check_clip_availability",
    # Milvus (Vector DB)
    "MilvusClient",
    "get_milvus_client",
    "check_milvus_connection",
    # MinIO (Storage) - FASE 3
    "MinIOService",
    "get_minio_service",
    "check_minio_connection",
    # Neo4j (Graph DB) - FASE 4
    "Neo4jService",
    "get_neo4j_service",
    "check_neo4j_connection",
    # Legacy
    "LLaVAClient",
    "get_llava_client",
]
