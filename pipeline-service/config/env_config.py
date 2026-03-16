"""
Configuración dinámica basada en variables de entorno.

Este archivo carga la configuración desde variables de entorno,
permitiendo que Docker/docker-compose sobreescriba los valores por defecto.
"""

import os
from typing import Dict, Any


def get_whisper_config() -> Dict[str, Any]:
    """
    Obtiene la configuración de WhisperX desde variables de entorno.
    
    Variables:
        WHISPERX_ENABLED: "true" o "false"
        WHISPERX_URL: URL del servicio WhisperX
        WHISPERX_LANGUAGE: Idioma de transcripción (default: "es")
        WHISPERX_DIARIZATION: Habilitar diarización (default: "true")
    """
    return {
        "enabled": os.getenv("WHISPERX_ENABLED", "false").lower() == "true",
        "api_url": os.getenv("WHISPERX_URL", ""),
        "language": os.getenv("WHISPERX_LANGUAGE", "es"),
        "diarization": os.getenv("WHISPERX_DIARIZATION", "true").lower() == "true",
        "chunk_duration_ms": int(os.getenv("WHISPERX_CHUNK_DURATION_MS", str(5 * 60 * 1000))),  # 5 minutos
        "timeout": int(os.getenv("WHISPERX_TIMEOUT", "300")),
    }


def get_gemini_config() -> Dict[str, Any]:
    """Configuración de Gemini API"""
    return {
        "enabled": os.getenv("GEMINI_ENABLED", "true").lower() == "true",
        "api_key": os.getenv("GEMINI_API_KEY", ""),
        "model": os.getenv("GEMINI_MODEL", "gemini-1.5-pro"),
        "max_tokens": int(os.getenv("GEMINI_MAX_TOKENS", "2000")),
        "temperature": float(os.getenv("GEMINI_TEMPERATURE", "0")),
    }


def get_openai_config() -> Dict[str, Any]:
    """Configuración de OpenAI (fallback)"""
    return {
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "model": os.getenv("OPENAI_MODEL", "gpt-4o"),
        "enabled": bool(os.getenv("OPENAI_API_KEY", "")),
    }


def get_llm_config() -> Dict[str, Any]:
    """Configuración del LLM principal (GPT OSS 120B)"""
    return {
        "base_url": os.getenv("LLM_BASE_URL", "https://llmcore-workspace-core-gpt-oss-120b.ai-dev.i.telconet.net/v1"),
        "model": os.getenv("LLM_MODEL", "openai/gpt-oss-120b"),
        "api_key": os.getenv("LLM_API_KEY", ""),
        "temperature": float(os.getenv("LLM_TEMPERATURE", "0")),
    }


def get_yolo_config() -> Dict[str, Any]:
    """Configuración de YOLO"""
    return {
        "enabled": os.getenv("YOLO_ENABLED", "true").lower() == "true",
        "model": os.getenv("YOLO_MODEL", "yolov8n.pt"),
        "confidence_threshold": float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", "0.5")),
    }


def get_clip_config() -> Dict[str, Any]:
    """Configuración de CLIP embeddings"""
    return {
        "enabled": os.getenv("CLIP_ENABLED", "true").lower() == "true",
        "model": os.getenv("CLIP_MODEL", "openai/clip-vit-base-patch32"),
    }


def get_milvus_config() -> Dict[str, Any]:
    """Configuración de Milvus"""
    return {
        "host": os.getenv("MILVUS_HOST", "milvus"),
        "port": int(os.getenv("MILVUS_PORT", "19530")),
        "collection": os.getenv("MILVUS_COLLECTION", "productos_farmacia"),
        "similarity_threshold": float(os.getenv("MILVUS_SIMILARITY_THRESHOLD", "0.7")),
    }


def get_minio_config() -> Dict[str, Any]:
    """Configuración de MinIO"""
    return {
        "endpoint": os.getenv("MINIO_ENDPOINT", "minio:9000"),
        "access_key": os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
        "secret_key": os.getenv("MINIO_SECRET_KEY", "minioadmin123"),
        "bucket": os.getenv("MINIO_BUCKET", "micia-sessions"),
        "frames_bucket": os.getenv("MINIO_FRAMES_BUCKET", "micia-frames"),
        "audio_bucket": os.getenv("MINIO_AUDIO_BUCKET", "micia-audio"),
        "secure": os.getenv("MINIO_SECURE", "false").lower() == "true",
    }


def get_neo4j_config() -> Dict[str, Any]:
    """Configuración de Neo4j"""
    return {
        "enabled": os.getenv("NEO4J_ENABLED", "true").lower() == "true",
        "uri": os.getenv("NEO4J_URI", "bolt://neo4j:7687"),
        "user": os.getenv("NEO4J_USER", "neo4j"),
        "password": os.getenv("NEO4J_PASSWORD", "neo4jpassword123"),
    }


def get_mongo_config() -> Dict[str, Any]:
    """Configuración de MongoDB"""
    return {
        "uri": os.getenv("MONGO_URI", "mongodb://localhost:27017/development"),
        "db_name": os.getenv("MONGO_DB", "development"),
    }


def get_redis_config() -> Dict[str, Any]:
    """Configuración de Redis"""
    return {
        "url": os.getenv("REDIS_URL", "redis://redis:6379/0"),
        "queue_name": os.getenv("PIPELINE_QUEUE_NAME", "pipeline_jobs"),
        "results_queue": os.getenv("RESULTS_QUEUE_NAME", "pipeline_results"),
    }


def get_security_config() -> Dict[str, Any]:
    """Configuración de seguridad (Anonimización y Encriptación)"""
    return {
        "anon_enabled": os.getenv("ANON_ENABLED", "false").lower() == "true",
        "anon_service_url": os.getenv("ANON_SERVICE_URL", ""),
        "eaas_enabled": os.getenv("EAAS_ENABLED", "false").lower() == "true",
        "eaas_url": os.getenv("EAAS_URL", ""),
    }


def get_processing_config() -> Dict[str, Any]:
    """Configuración de procesamiento"""
    return {
        "max_frames_to_analyze": int(os.getenv("MAX_FRAMES_TO_ANALYZE", "30")),
        "max_concurrent_jobs": int(os.getenv("MAX_CONCURRENT_JOBS", "2")),
        "job_timeout_seconds": int(os.getenv("JOB_TIMEOUT_SECONDS", "3600")),
        "cleanup_frames_after_processing": os.getenv("CLEANUP_FRAMES_AFTER_PROCESSING", "false").lower() == "true",
    }


def get_full_pipeline_config() -> Dict[str, Any]:
    """
    Obtiene la configuración completa del pipeline.
    
    Usa variables de entorno con fallback a valores por defecto.
    """
    return {
        # Servicios de transcripción/visión
        "whisper_config": get_whisper_config(),
        "gemini_config": get_gemini_config(),
        "openai_config": get_openai_config(),
        "llm_config": get_llm_config(),
        
        # Modelos de visión
        "yolo_config": get_yolo_config(),
        "clip_config": get_clip_config(),
        
        # Bases de datos
        "milvus_config": get_milvus_config(),
        "minio_config": get_minio_config(),
        "neo4j_config": get_neo4j_config(),
        "mongo_config": get_mongo_config(),
        "redis_config": get_redis_config(),
        
        # Seguridad
        "security_config": get_security_config(),
        
        # Procesamiento
        "processing_config": get_processing_config(),
        
        # Flags de debug
        "debug": os.getenv("DEBUG", "false").lower() == "true",
        "testing": os.getenv("TESTING", "false").lower() == "true",
    }


def print_config_summary():
    """Imprime un resumen de la configuración actual (útil para debugging)"""
    config = get_full_pipeline_config()
    
    print("\n" + "="*60)
    print("MICIA PIPELINE - CONFIGURACIÓN ACTUAL")
    print("="*60)
    
    # WhisperX
    whisper = config["whisper_config"]
    print(f"\n📢 WHISPERX:")
    print(f"   Enabled: {whisper['enabled']}")
    print(f"   URL: {whisper['api_url'][:50]}..." if whisper['api_url'] else "   URL: (not configured)")
    print(f"   Language: {whisper['language']}")
    print(f"   Diarization: {whisper['diarization']}")
    
    # Gemini
    gemini = config["gemini_config"]
    print(f"\n🔮 GEMINI:")
    print(f"   Enabled: {gemini['enabled']}")
    print(f"   Model: {gemini['model']}")
    print(f"   API Key: {'✓ configured' if gemini['api_key'] else '✗ NOT configured'}")
    
    # OpenAI
    openai = config["openai_config"]
    print(f"\n🤖 OPENAI (Fallback):")
    print(f"   Enabled: {openai['enabled']}")
    print(f"   Model: {openai['model']}")
    print(f"   API Key: {'✓ configured' if openai['api_key'] else '✗ NOT configured'}")
    
    # LLM
    llm = config["llm_config"]
    print(f"\n💬 LLM (GPT OSS 120B):")
    print(f"   URL: {llm['base_url'][:50]}...")
    print(f"   Model: {llm['model']}")
    
    # YOLO/CLIP
    print(f"\n👁️ VISION:")
    print(f"   YOLO Enabled: {config['yolo_config']['enabled']}")
    print(f"   CLIP Enabled: {config['clip_config']['enabled']}")
    
    # Seguridad
    security = config["security_config"]
    print(f"\n🔒 SECURITY:")
    print(f"   Anonymization: {security['anon_enabled']}")
    print(f"   Encryption: {security['eaas_enabled']}")
    
    print("\n" + "="*60 + "\n")


# Al importar, mostrar resumen si DEBUG está habilitado
if os.getenv("DEBUG", "false").lower() == "true":
    print_config_summary()
