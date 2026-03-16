"""
Pytest Configuration and Fixtures

Configuración compartida para todos los tests del pipeline-service.
"""

import os
import sys
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime
from typing import Dict, Any, List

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
    os.environ["LLAVA_ENABLED"] = "false"
    os.environ["MONGO_URI"] = "mongodb://localhost:27017/test_db"
    os.environ["REDIS_URL"] = "redis://localhost:6379/15"
    os.environ["LLM_BASE_URL"] = "http://localhost:8000/v1"
    yield
    # Cleanup
    os.environ.pop("TESTING", None)


# ============================================================================
# FIXTURES DE ESTADO
# ============================================================================

@pytest.fixture
def sample_session_id():
    """ID de sesión de prueba"""
    return "sess_20260122_143052_test123"


@pytest.fixture
def sample_location_id():
    """ID de ubicación de prueba"""
    return "farmacia_test_caja1"


@pytest.fixture
def sample_audio_path():
    """Ruta de audio de prueba"""
    return "minio://micia-sessions/raw_sessions/test/audio.wav"


@pytest.fixture
def sample_video_path():
    """Ruta de video de prueba"""
    return "minio://micia-sessions/raw_sessions/test/video.mp4"


@pytest.fixture
def sample_initial_state(sample_session_id, sample_audio_path, sample_video_path, sample_location_id):
    """Estado inicial de prueba para el pipeline"""
    return {
        "session_id": sample_session_id,
        "video_path": sample_video_path,
        "audio_path": sample_audio_path,
        "location_id": sample_location_id,
        "session_type": "counter_station",
        "sync_timestamp": 1737560000000,
        "status": "pending",
        "current_stage": "initialized",
        "errors": [],
        "warnings": [],
        "conversations": [],
        "frames": [],
    }


@pytest.fixture
def sample_conversation():
    """Conversación de prueba"""
    return {
        "conversation_id": "conv_001",
        "conversation": """
ASESOR: Buenos días, bienvenido a Farma Mía. ¿En qué puedo ayudarle?
CLIENTE: Hola, necesito paracetamol para el dolor de cabeza.
ASESOR: Claro, tenemos paracetamol de 500mg y 1000mg. ¿Cuál prefiere?
CLIENTE: El de 500mg está bien.
ASESOR: Perfecto. ¿Algo más que necesite?
CLIENTE: No, eso es todo. Mi cédula es 0912345678.
ASESOR: Listo, son $2.50. Gracias por su compra.
""",
        "speaker_roles": {
            "SPEAKER_00": {"rol": "ASESOR"},
            "SPEAKER_01": {"rol": "CLIENTE"},
        },
    }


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
            "despedida": True,
            "algo_mas": True,
            "score_final": 85.0,
        },
        "cross_selling": {
            "detectado": False,
            "intentos": 0,
        },
    }


@pytest.fixture
def sample_video_analysis():
    """Análisis de video de prueba"""
    return {
        "products_detected": [
            {
                "nombre": "Paracetamol 500mg",
                "categoria": "medicamento",
                "ubicaciones_detectadas": ["counter"],
                "tomado_por_cliente": True,
                "dado_por_asesor": True,
                "apariciones": 3,
            },
            {
                "nombre": "Agua Mineral 500ml",
                "categoria": "bebida",
                "ubicaciones_detectadas": ["mano_cliente"],
                "tomado_por_cliente": True,
                "dado_por_asesor": False,
                "apariciones": 2,
            },
        ],
        "actions_detected": [
            {"type": "hand_grab", "actor": "cliente", "product": "Agua Mineral"},
            {"type": "hand_give", "actor": "asesor", "product": "Paracetamol 500mg"},
        ],
        "frames_processed": 120,
        "frames_analyzed": 30,
    }


@pytest.fixture
def sample_fused_products():
    """Productos fusionados de prueba"""
    return [
        {
            "nombre": "Paracetamol 500mg",
            "fuente": "ambos",
            "tipo_compra": "solicitado_verbalmente",
            "mencionado_en_audio": True,
            "visible_en_video": True,
            "tomado_por_cliente": True,
            "dado_por_asesor": True,
            "categoria": "medicamento",
        },
        {
            "nombre": "Agua Mineral 500ml",
            "fuente": "solo_video",
            "tipo_compra": "compra_impulsiva",
            "mencionado_en_audio": False,
            "visible_en_video": True,
            "tomado_por_cliente": True,
            "dado_por_asesor": False,
            "categoria": "bebida",
        },
    ]


# ============================================================================
# FIXTURES DE MOCKS
# ============================================================================

@pytest.fixture
def mock_minio_service():
    """Mock del servicio MinIO"""
    mock = MagicMock()
    mock.upload = AsyncMock(return_value="minio://bucket/path/file.mp4")
    mock.download_file = MagicMock(return_value=b"fake video content")
    mock.delete = AsyncMock()
    return mock


@pytest.fixture
def mock_redis_client():
    """Mock del cliente Redis"""
    mock = MagicMock()
    mock.publish = MagicMock()
    mock.blpop = MagicMock(return_value=None)
    mock.rpush = MagicMock()
    return mock


@pytest.fixture
def mock_mongo_client():
    """Mock del cliente MongoDB"""
    mock = MagicMock()
    mock.get_collection = MagicMock()
    mock.get_collection.return_value.insert_one = AsyncMock()
    mock.get_collection.return_value.find_one = AsyncMock(return_value=None)
    mock.get_collection.return_value.update_one = AsyncMock()
    return mock


@pytest.fixture
def mock_llm_response():
    """Mock de respuesta del LLM"""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = '{"result": "success"}'
    mock_response.choices[0].message.tool_calls = None
    mock_response.usage = MagicMock()
    mock_response.usage.total_tokens = 100
    return mock_response


@pytest.fixture
def mock_llm_client(mock_llm_response):
    """Mock del cliente LLM"""
    mock = MagicMock()
    mock.chat.completions.create = MagicMock(return_value=mock_llm_response)
    return mock


@pytest.fixture
def mock_anon_client():
    """Mock del cliente de anonimización"""
    mock = MagicMock()
    mock.anonymize_text = AsyncMock(return_value={
        "redacted_text": "ASESOR: Buenos días. CLIENTE: Mi cédula es [CEDULA].",
        "spans": [{"start": 45, "end": 55, "type": "cedula"}],
        "stats": {"num_spans": 1, "categories": {"cedula": 1}},
    })
    return mock


@pytest.fixture
def mock_eaas_client():
    """Mock del cliente EAAS"""
    mock = MagicMock()
    mock.encrypt_text = AsyncMock(return_value="encrypted_base64_content")
    mock.decrypt_text = AsyncMock(return_value="decrypted_plain_text")
    mock.health_check = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def mock_llava_client():
    """Mock del cliente LLaVA"""
    mock = MagicMock()
    mock.analyze_image = MagicMock(return_value=MagicMock(
        success=True,
        content='{"products": [{"name": "Test Product", "category": "test"}]}',
        parsed_json={"products": [{"name": "Test Product", "category": "test"}]},
        error=None,
    ))
    mock.detect_products = MagicMock(return_value={
        "products": [{"name": "Test Product", "category": "test"}],
    })
    mock.detect_actions = MagicMock(return_value={
        "actions": [{"type": "hand_grab", "actor": "cliente"}],
    })
    return mock


# ============================================================================
# FIXTURES DE ARCHIVOS TEMPORALES
# ============================================================================

@pytest.fixture
def temp_video_file(tmp_path):
    """Crea un archivo de video temporal de prueba"""
    video_file = tmp_path / "test_video.mp4"
    # Crear un archivo MP4 mínimo (no válido pero suficiente para tests)
    video_file.write_bytes(b"\x00\x00\x00\x1c\x66\x74\x79\x70\x69\x73\x6f\x6d")
    return str(video_file)


@pytest.fixture
def temp_audio_file(tmp_path):
    """Crea un archivo de audio temporal de prueba"""
    audio_file = tmp_path / "test_audio.wav"
    # WAV header mínimo
    audio_file.write_bytes(
        b"RIFF" + b"\x00\x00\x00\x00" + b"WAVE" + 
        b"fmt " + b"\x10\x00\x00\x00" + b"\x01\x00\x01\x00" +
        b"\x44\xac\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00" +
        b"data" + b"\x00\x00\x00\x00"
    )
    return str(audio_file)


@pytest.fixture
def temp_image_file(tmp_path):
    """Crea un archivo de imagen temporal de prueba"""
    image_file = tmp_path / "test_frame.jpg"
    # JPEG mínimo
    image_file.write_bytes(
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t"
        b"\xff\xd9"
    )
    return str(image_file)


@pytest.fixture
def temp_frames_dir(tmp_path, temp_image_file):
    """Crea un directorio con frames de prueba"""
    import shutil
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    
    # Copiar la imagen como múltiples frames
    for i in range(5):
        shutil.copy(temp_image_file, frames_dir / f"frame_{i:04d}.jpg")
    
    return str(frames_dir)


# ============================================================================
# MARKERS DE PYTEST
# ============================================================================

def pytest_configure(config):
    """Configura markers personalizados"""
    config.addinivalue_line("markers", "unit: Tests unitarios")
    config.addinivalue_line("markers", "integration: Tests de integración")
    config.addinivalue_line("markers", "e2e: Tests end-to-end")
    config.addinivalue_line("markers", "slow: Tests que toman más tiempo")

