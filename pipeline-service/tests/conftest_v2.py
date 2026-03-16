"""
Pytest Configuration and Fixtures - FASE 6: Testing & QA

Configuración actualizada para tests de los componentes nuevos:
- FASE 3: Video Pipeline (YOLO, CLIP, Milvus)
- FASE 4: Timestamping (unificación audio/video)
- FASE 5: Dashboard APIs (Timeline, Neo4j, Charts)
"""

import os
import sys
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timedelta
from typing import Dict, Any, List
import json

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================================
# CONFIGURACIÓN DE AMBIENTE
# ============================================================================

@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """Configura variables de entorno para tests"""
    os.environ["TESTING"] = "true"
    os.environ["ANON_ENABLED"] = "false"
    os.environ["EAAS_ENABLED"] = "false"
    os.environ["NEO4J_ENABLED"] = "false"
    os.environ["MILVUS_HOST"] = "localhost"
    os.environ["MILVUS_PORT"] = "19530"
    os.environ["MONGO_URI"] = "mongodb://localhost:27017/test_db"
    os.environ["REDIS_URL"] = "redis://localhost:6379/15"
    os.environ["GEMINI_API_KEY"] = "test_api_key"
    os.environ["YOLO_CONFIDENCE_THRESHOLD"] = "0.5"
    os.environ["MILVUS_SIMILARITY_THRESHOLD"] = "0.7"
    os.environ["CORRELATION_WINDOW_MS"] = "3000"
    os.environ["MIN_CORRELATION_SCORE"] = "0.3"
    
    # NUEVO: Variables para WhisperX y LLM fallback
    os.environ["WHISPERX_ENABLED"] = "true"
    os.environ["WHISPERX_URL"] = "https://test-whisperx.example.com/transcribe-diarization"
    os.environ["WHISPERX_LANGUAGE"] = "es"
    os.environ["WHISPERX_DIARIZATION"] = "true"
    os.environ["LLM_BASE_URL"] = "https://test-llm.example.com/v1"
    os.environ["LLM_MODEL"] = "openai/gpt-oss-120b"
    os.environ["LLM_API_KEY"] = "test_llm_key"
    os.environ["OPENAI_API_KEY"] = "test_openai_key"
    os.environ["OPENAI_MODEL"] = "gpt-4o"
    
    yield
    # Cleanup
    cleanup_keys = [
        "TESTING", "ANON_ENABLED", "EAAS_ENABLED", "NEO4J_ENABLED",
        "WHISPERX_ENABLED", "WHISPERX_URL", "WHISPERX_LANGUAGE", "WHISPERX_DIARIZATION",
        "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "OPENAI_API_KEY", "OPENAI_MODEL"
    ]
    for key in cleanup_keys:
        os.environ.pop(key, None)


# ============================================================================
# FIXTURES DE ESTADO BASE
# ============================================================================

@pytest.fixture
def sample_session_id():
    """ID de sesión de prueba"""
    return "sess_20260126_143052_test123"


@pytest.fixture
def sample_location_id():
    """ID de ubicación de prueba"""
    return "farmacia_test_caja1"


@pytest.fixture
def sample_initial_state(sample_session_id, sample_location_id):
    """Estado inicial de prueba para el pipeline"""
    return {
        "session_id": sample_session_id,
        "location_id": sample_location_id,
        "session_type": "counter_station",
        "sync_timestamp": 1737560000000,
        "status": "pending",
        "current_stage": "initialized",
        "errors": [],
        "warnings": [],
        "frames": [],
        "frames_data": [],
    }


# ============================================================================
# FIXTURES FASE 3: VIDEO PIPELINE (YOLO, CLIP, MILVUS)
# ============================================================================

@pytest.fixture
def sample_frames_data():
    """Datos de frames de prueba (como vendría del APK)"""
    return [
        {"path": "/tmp/test/frame_0001.jpg", "timestamp": 1000, "minio_path": "sessions/test/frame_0001.jpg"},
        {"path": "/tmp/test/frame_0002.jpg", "timestamp": 2000, "minio_path": "sessions/test/frame_0002.jpg"},
        {"path": "/tmp/test/frame_0003.jpg", "timestamp": 3000, "minio_path": "sessions/test/frame_0003.jpg"},
        {"path": "/tmp/test/frame_0004.jpg", "timestamp": 4000, "minio_path": "sessions/test/frame_0004.jpg"},
        {"path": "/tmp/test/frame_0005.jpg", "timestamp": 5000, "minio_path": "sessions/test/frame_0005.jpg"},
    ]


@pytest.fixture
def sample_yolo_detections():
    """Detecciones de YOLO de prueba"""
    return [
        {
            "frame_path": "/tmp/test/frame_0002.jpg",
            "timestamp": 2000,
            "class_id": 39,
            "class_name": "bottle",
            "confidence": 0.85,
            "bbox": [100, 150, 200, 350],
        },
        {
            "frame_path": "/tmp/test/frame_0003.jpg",
            "timestamp": 3000,
            "class_id": 0,
            "class_name": "person",
            "confidence": 0.95,
            "bbox": [50, 50, 300, 450],
        },
        {
            "frame_path": "/tmp/test/frame_0004.jpg",
            "timestamp": 4000,
            "class_id": 39,
            "class_name": "bottle",
            "confidence": 0.72,
            "bbox": [120, 160, 220, 360],
        },
    ]


@pytest.fixture
def sample_clip_embeddings():
    """Embeddings de CLIP de prueba"""
    # Vector de 512 dimensiones (CLIP ViT-B/32)
    embedding = [0.01 * i for i in range(512)]
    return [
        {
            "frame_path": "/tmp/test/frame_0002.jpg",
            "timestamp": 2000,
            "class_name": "bottle",
            "confidence": 0.85,
            "bbox": [100, 150, 200, 350],
            "embedding": embedding,
        },
        {
            "frame_path": "/tmp/test/frame_0004.jpg",
            "timestamp": 4000,
            "class_name": "bottle",
            "confidence": 0.72,
            "bbox": [120, 160, 220, 360],
            "embedding": embedding,
        },
    ]


@pytest.fixture
def sample_detected_products():
    """Productos detectados de prueba (después de Milvus)"""
    return [
        {
            "sku": "SKU-PARA-500",
            "nombre": "Paracetamol 500mg",
            "categoria": "analgesicos",
            "subcategoria": "dolor",
            "marca": "Generic",
            "precio": 2.50,
            "confidence": 0.89,
            "timestamp": 2000,
            "frame_path": "/tmp/test/frame_0002.jpg",
            "bbox": [100, 150, 200, 350],
            "yolo_class": "bottle",
            "match_type": "milvus_vector_search",
        },
        {
            "sku": "SKU-AGUA-500",
            "nombre": "Agua Mineral 500ml",
            "categoria": "bebidas",
            "subcategoria": "agua",
            "marca": "Dasani",
            "precio": 1.00,
            "confidence": 0.75,
            "timestamp": 4000,
            "frame_path": "/tmp/test/frame_0004.jpg",
            "bbox": [120, 160, 220, 360],
            "yolo_class": "bottle",
            "match_type": "milvus_vector_search",
        },
    ]


# ============================================================================
# FIXTURES FASE 4: TIMESTAMPING (UNIFICACIÓN)
# ============================================================================

@pytest.fixture
def sample_transcription_segments():
    """Segmentos de transcripción de prueba"""
    return [
        {
            "start": 0.5,
            "end": 2.5,
            "text": "Buenos días, bienvenido a la farmacia.",
            "speaker": "EMPLEADO",
        },
        {
            "start": 2.5,
            "end": 4.5,
            "text": "Hola, necesito paracetamol para el dolor de cabeza.",
            "speaker": "CLIENTE",
        },
        {
            "start": 4.5,
            "end": 6.5,
            "text": "Claro, tenemos paracetamol de 500mg. ¿Algo más?",
            "speaker": "EMPLEADO",
        },
        {
            "start": 6.5,
            "end": 8.0,
            "text": "También quiero una botella de agua.",
            "speaker": "CLIENTE",
        },
    ]


@pytest.fixture
def sample_gemini_analysis():
    """Análisis de Gemini de prueba"""
    return [
        {
            "frame_path": "/tmp/test/frame_0002.jpg",
            "timestamp": 2000,
            "description": "Cliente en mostrador de farmacia señalando producto",
            "parsed": {
                "scene_type": "pharmacy_counter",
                "interaction_type": "consulta",
                "detected_elements": {
                    "products": ["medication bottle"],
                    "people": ["customer", "pharmacist"],
                },
            },
            "tokens_used": 150,
        },
        {
            "frame_path": "/tmp/test/frame_0004.jpg",
            "timestamp": 4000,
            "description": "Empleado entregando producto al cliente",
            "parsed": {
                "scene_type": "pharmacy_counter",
                "interaction_type": "compra",
                "detected_elements": {
                    "products": ["water bottle", "medication"],
                    "people": ["customer", "pharmacist"],
                },
            },
            "tokens_used": 145,
        },
    ]


@pytest.fixture
def sample_audio_analysis():
    """Análisis de audio de prueba"""
    return {
        "transcription_available": True,
        "conversation_count": 1,
        "productos": {
            "productos_mencionados": [
                {"nombre": "Paracetamol 500mg", "cantidad": 1, "categoria": "medicamento"},
            ],
            "total_productos": 1,
        },
        "protocolo": {
            "saludo": True,
            "despedida": False,
            "algo_mas": True,
            "score_final": 75.0,
        },
    }


@pytest.fixture
def sample_unified_timeline():
    """Timeline unificado de prueba"""
    return [
        {
            "segment_idx": 0,
            "timestamp_start_ms": 500,
            "timestamp_end_ms": 2500,
            "duration_ms": 2000,
            "audio": {
                "text": "Buenos días, bienvenido a la farmacia.",
                "speaker": "EMPLEADO",
                "word_count": 6,
            },
            "video": {
                "productos_vistos": [],
                "productos_count": 0,
                "productos_unicos": 0,
            },
            "gemini_context": None,
            "correlacion": None,
        },
        {
            "segment_idx": 1,
            "timestamp_start_ms": 2500,
            "timestamp_end_ms": 4500,
            "duration_ms": 2000,
            "audio": {
                "text": "Hola, necesito paracetamol para el dolor de cabeza.",
                "speaker": "CLIENTE",
                "word_count": 8,
            },
            "video": {
                "productos_vistos": [
                    {
                        "sku": "SKU-PARA-500",
                        "nombre": "Paracetamol 500mg",
                        "timestamp": 2000,
                    }
                ],
                "productos_count": 1,
                "productos_unicos": 1,
            },
            "gemini_context": {
                "frame_path": "/tmp/test/frame_0002.jpg",
                "timestamp": 2000,
                "description": "Cliente en mostrador señalando producto",
            },
            "correlacion": {
                "tipo": "nombre_directo",
                "producto_audio": "hola, necesito paracetamol para el dolor de cabeza.",
                "producto_video": "Paracetamol 500mg",
                "producto_sku": "SKU-PARA-500",
                "score": 0.65,
                "confianza": "media",
                "match_details": ["nombre 'paracetamol' mencionado"],
                "timestamp_video": 2000,
            },
        },
    ]


@pytest.fixture
def sample_correlation_metrics():
    """Métricas de correlación de prueba"""
    return {
        "total_segmentos": 4,
        "segmentos_con_audio": 4,
        "segmentos_con_video": 2,
        "segmentos_con_correlacion": 2,
        "segmentos_con_gemini": 2,
        "productos_totales_video": 2,
        "productos_unicos": 2,
        "productos_correlacionados": 2,
        "correlaciones_encontradas": 2,
        "correlation_score_avg": 0.65,
        "correlation_score_max": 0.75,
        "correlation_score_min": 0.55,
        "correlation_types": {"nombre_directo": 1, "categoria": 1},
        "confidence_distribution": {"alta": 0, "media": 2, "baja": 0, "muy_baja": 0},
        "cobertura_audio_video": 50.0,
        "cobertura_gemini": 50.0,
        "gemini_contexts_available": 2,
    }


# ============================================================================
# FIXTURES DE MOCKS - SERVICIOS
# ============================================================================

@pytest.fixture
def mock_minio_service():
    """Mock del servicio MinIO"""
    mock = MagicMock()
    mock.is_connected.return_value = True
    mock.upload = AsyncMock(return_value="minio://bucket/path/file.jpg")
    mock.download_file = MagicMock(return_value=b"fake image content")
    mock.download_session_frames = MagicMock(return_value=[
        {"path": "/tmp/frame_001.jpg", "timestamp": 1000},
        {"path": "/tmp/frame_002.jpg", "timestamp": 2000},
    ])
    mock.delete = AsyncMock()
    mock.cleanup_temp_files = MagicMock()
    return mock


@pytest.fixture
def mock_clip_service():
    """Mock del servicio CLIP"""
    mock = MagicMock()
    mock.is_loaded.return_value = True
    # Embedding de 512 dimensiones
    mock.get_image_embedding.return_value = [0.01 * i for i in range(512)]
    mock.get_image_embedding_from_crop.return_value = [0.01 * i for i in range(512)]
    mock.get_text_embedding.return_value = [0.01 * i for i in range(512)]
    return mock


@pytest.fixture
def mock_milvus_client():
    """Mock del cliente Milvus"""
    mock = MagicMock()
    mock.is_connected.return_value = True
    mock.search_products.return_value = [
        {
            "sku": "SKU-TEST-001",
            "nombre": "Producto Test",
            "categoria": "medicamentos",
            "precio": 5.99,
            "similarity_score": 0.85,
        }
    ]
    mock.add_product.return_value = True
    return mock


@pytest.fixture
def mock_gemini_client():
    """Mock del cliente Gemini"""
    mock = MagicMock()
    mock._initialized = True
    mock.analyze_pharmacy_frame.return_value = MagicMock(
        success=True,
        content="Escena de farmacia con cliente en mostrador",
        parsed_json={
            "scene_type": "pharmacy_counter",
            "interaction_type": "consulta",
            "detected_elements": {"products": ["medication"], "people": ["customer"]},
        },
        tokens_used=150,
        error=None,
    )
    return mock


@pytest.fixture
def mock_neo4j_service():
    """Mock del servicio Neo4j"""
    mock = MagicMock()
    mock.is_connected.return_value = True
    mock.connect.return_value = True
    mock.create_session_node.return_value = "neo4j-node-id-12345"
    mock.persist_unified_timeline.return_value = {
        "segments_created": 4,
        "seen_relations": 2,
        "heard_relations": 1,
        "audio_segments_linked": 4,
        "match_confirmed_relations": 2,
    }
    mock.get_session_timeline.return_value = []
    mock.query_by_timestamp.return_value = {}
    return mock


@pytest.fixture
def mock_yolo_model():
    """Mock del modelo YOLO"""
    mock_result = MagicMock()
    mock_result.boxes = [
        MagicMock(
            cls=[MagicMock(__getitem__=lambda s, i: 39)],  # bottle
            conf=[MagicMock(__getitem__=lambda s, i: 0.85)],
            xyxy=[MagicMock(tolist=lambda: [100, 150, 200, 350])],
        )
    ]
    mock_result.names = {39: "bottle", 0: "person"}
    
    mock_model = MagicMock()
    mock_model.return_value = [mock_result]
    return mock_model


# ============================================================================
# FIXTURES DE ARCHIVOS TEMPORALES
# ============================================================================

@pytest.fixture
def temp_frames_dir(tmp_path):
    """Crea un directorio con frames de prueba"""
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    
    # Crear frames JPG mínimos
    jpeg_header = (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t"
        b"\xff\xd9"
    )
    
    for i in range(5):
        frame_path = frames_dir / f"frame_{i:04d}.jpg"
        frame_path.write_bytes(jpeg_header)
    
    return str(frames_dir)


@pytest.fixture
def temp_frames_with_timestamps(temp_frames_dir):
    """Frames con estructura de timestamps"""
    import os
    frames = []
    for i, filename in enumerate(sorted(os.listdir(temp_frames_dir))):
        frames.append({
            "path": os.path.join(temp_frames_dir, filename),
            "timestamp": (i + 1) * 1000,
            "session_id": "test_session",
            "source": "local",
        })
    return frames


# ============================================================================
# MARKERS DE PYTEST
# ============================================================================

def pytest_configure(config):
    """Configura markers personalizados"""
    config.addinivalue_line("markers", "unit: Tests unitarios")
    config.addinivalue_line("markers", "integration: Tests de integración")
    config.addinivalue_line("markers", "e2e: Tests end-to-end")
    config.addinivalue_line("markers", "slow: Tests que toman más tiempo")
    config.addinivalue_line("markers", "fase3: Tests para FASE 3 - Video Pipeline")
    config.addinivalue_line("markers", "fase4: Tests para FASE 4 - Timestamping")
    config.addinivalue_line("markers", "fase5: Tests para FASE 5 - Dashboard APIs")
