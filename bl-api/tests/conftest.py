"""
Pytest Configuration and Fixtures for BL-API

Configuración compartida para todos los tests de bl-api.
"""

import os
import sys
import pytest
from unittest.mock import MagicMock, AsyncMock
from datetime import datetime

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================================
# CONFIGURACIÓN DE AMBIENTE
# ============================================================================

@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """Configura variables de entorno para tests"""
    os.environ["TESTING"] = "true"
    os.environ["MONGO_URI"] = "mongodb://localhost:27017/test_db"
    os.environ["REDIS_URL"] = "redis://localhost:6379/15"
    os.environ["EAAS_ENABLED"] = "false"
    yield
    os.environ.pop("TESTING", None)


# ============================================================================
# FIXTURES DE FASTAPI
# ============================================================================

@pytest.fixture
def client():
    """Cliente de prueba FastAPI"""
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


# ============================================================================
# FIXTURES DE DATOS
# ============================================================================

@pytest.fixture
def sample_session_id():
    """ID de sesión de prueba"""
    return "sess_20260122_143052_test123"


@pytest.fixture
def sample_session_doc():
    """Documento de sesión de ejemplo"""
    return {
        "_id": "sess_20260122_143052_test123",
        "video_path": "minio://bucket/video.mp4",
        "audio_path": "minio://bucket/audio.wav",
        "location_id": "farmacia_test_caja1",
        "session_type": "counter_station",
        "sync_timestamp": 1737560000000,
        "status": "completed",
        "progress": 100,
        "current_stage": "completed",
        "created_at": datetime.utcnow(),
        "completed_at": datetime.utcnow(),
    }


@pytest.fixture
def sample_analysis_doc():
    """Documento de análisis de ejemplo"""
    return {
        "session_id": "sess_20260122_143052_test123",
        "location_id": "farmacia_test_caja1",
        "audio_analysis": {
            "transcription_available": True,
        },
        "video_analysis": {
            "products_detected": [],
            "frames_processed": 120,
        },
        "fusion_analysis": {
            "productos_fusionados": [],
        },
        "metrics": {
            "total_productos": 2,
            "compras_impulsivas": 1,
        },
        "created_at": datetime.utcnow(),
    }


# ============================================================================
# FIXTURES DE MOCKS
# ============================================================================

@pytest.fixture
def mock_minio_service():
    """Mock del servicio MinIO"""
    mock = MagicMock()
    mock.upload = AsyncMock(return_value="minio://bucket/path/file.mp4")
    mock.download_file = MagicMock(return_value=b"fake content")
    mock.delete = AsyncMock()
    return mock


@pytest.fixture
def mock_redis_queue():
    """Mock de la cola Redis"""
    mock = MagicMock()
    mock.publish = AsyncMock()
    return mock


@pytest.fixture
def mock_mongo_client():
    """Mock del cliente MongoDB"""
    mock = MagicMock()
    
    # Mock collection
    collection_mock = MagicMock()
    collection_mock.insert_one = AsyncMock()
    collection_mock.find_one = AsyncMock(return_value=None)
    collection_mock.update_one = AsyncMock()
    collection_mock.delete_one = AsyncMock()
    collection_mock.find = MagicMock()
    collection_mock.aggregate = MagicMock(return_value=[])
    
    mock.get_collection = MagicMock(return_value=collection_mock)
    mock.get_database = MagicMock(return_value=MagicMock(
        __getitem__=MagicMock(return_value=collection_mock)
    ))
    
    return mock


@pytest.fixture
def mock_eaas_client():
    """Mock del cliente EAAS"""
    mock = MagicMock()
    mock.encrypt_text = AsyncMock(return_value="encrypted_data")
    mock.decrypt_text = AsyncMock(return_value="decrypted_data")
    mock.health_check = AsyncMock(return_value=True)
    return mock


# ============================================================================
# MARKERS
# ============================================================================

def pytest_configure(config):
    """Configura markers personalizados"""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")

