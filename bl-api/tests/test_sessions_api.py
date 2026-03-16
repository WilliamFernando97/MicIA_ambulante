"""
Tests para la API de Sessions

Verifica los endpoints de upload, status y resultados de sesiones.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
from datetime import datetime
import io


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

@pytest.fixture
def client():
    """Cliente de prueba FastAPI"""
    from app.main import app
    return TestClient(app)


@pytest.fixture
def mock_storage():
    """Mock del servicio de almacenamiento"""
    mock = MagicMock()
    mock.upload = AsyncMock(return_value="minio://bucket/path/file.mp4")
    return mock


@pytest.fixture
def mock_queue():
    """Mock de la cola Redis"""
    mock = MagicMock()
    mock.publish = AsyncMock()
    return mock


@pytest.fixture
def mock_db():
    """Mock del cliente MongoDB"""
    mock = MagicMock()
    mock.get_collection = MagicMock()
    mock.get_collection.return_value.insert_one = AsyncMock()
    mock.get_collection.return_value.find_one = AsyncMock()
    mock.get_collection.return_value.update_one = AsyncMock()
    mock.get_collection.return_value.find = MagicMock()
    return mock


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


# ============================================================================
# TESTS DE ENDPOINTS
# ============================================================================

class TestUploadSession:
    """Tests para POST /api/sessions/upload"""
    
    @pytest.mark.unit
    def test_upload_session_success(self, client, mock_storage, mock_queue, mock_db):
        """Test: Upload de sesión exitoso"""
        # Crear archivos de prueba
        video_content = b"fake video content"
        audio_content = b"fake audio content"
        
        with patch(
            "app.api.sessions.router.get_storage",
            return_value=mock_storage
        ), patch(
            "app.api.sessions.router.get_queue",
            return_value=mock_queue
        ), patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.post(
                "/api/sessions/upload",
                files={
                    "video_file": ("video.mp4", io.BytesIO(video_content), "video/mp4"),
                    "audio_file": ("audio.wav", io.BytesIO(audio_content), "audio/wav"),
                },
                data={
                    "location_id": "farmacia_test_caja1",
                    "session_type": "counter_station",
                    "sync_timestamp": "1737560000000",
                },
            )
        
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["status"] == "processing"
    
    @pytest.mark.unit
    def test_upload_session_missing_files(self, client):
        """Test: Error cuando faltan archivos"""
        response = client.post(
            "/api/sessions/upload",
            data={
                "location_id": "farmacia_test_caja1",
                "session_type": "counter_station",
                "sync_timestamp": "1737560000000",
            },
        )
        
        assert response.status_code == 422  # Validation error


class TestGetSessionStatus:
    """Tests para GET /api/sessions/{session_id}/status"""
    
    @pytest.mark.unit
    def test_get_session_status_success(self, client, mock_db, sample_session_doc):
        """Test: Obtener status exitoso"""
        mock_db.get_collection.return_value.find_one = AsyncMock(
            return_value=sample_session_doc
        )
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.get("/api/sessions/sess_20260122_143052_test123/status")
        
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "sess_20260122_143052_test123"
        assert data["status"] == "completed"
    
    @pytest.mark.unit
    def test_get_session_status_not_found(self, client, mock_db):
        """Test: Sesión no encontrada"""
        mock_db.get_collection.return_value.find_one = AsyncMock(return_value=None)
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.get("/api/sessions/nonexistent_session/status")
        
        assert response.status_code == 404


class TestGetSessionResults:
    """Tests para GET /api/sessions/{session_id}/results"""
    
    @pytest.mark.unit
    def test_get_session_results_success(self, client, mock_db, sample_session_doc):
        """Test: Obtener resultados exitoso"""
        mock_db.get_collection.return_value.find_one = AsyncMock(
            return_value=sample_session_doc
        )
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.get("/api/sessions/sess_20260122_143052_test123/results")
        
        assert response.status_code == 200
    
    @pytest.mark.unit
    def test_get_session_results_not_completed(self, client, mock_db, sample_session_doc):
        """Test: Error si sesión no completada"""
        sample_session_doc["status"] = "processing"
        mock_db.get_collection.return_value.find_one = AsyncMock(
            return_value=sample_session_doc
        )
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.get("/api/sessions/sess_20260122_143052_test123/results")
        
        assert response.status_code == 409  # Conflict


class TestGetSessionsByLocation:
    """Tests para GET /api/sessions/location/{location_id}"""
    
    @pytest.mark.unit
    def test_get_sessions_by_location_success(self, client, mock_db, sample_session_doc):
        """Test: Obtener sesiones por ubicación"""
        mock_find = MagicMock()
        mock_find.to_list = AsyncMock(return_value=[sample_session_doc])
        mock_db.get_collection.return_value.find = MagicMock(return_value=mock_find)
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.get("/api/sessions/location/farmacia_test_caja1")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestDeleteSession:
    """Tests para DELETE /api/sessions/{session_id}"""
    
    @pytest.mark.unit
    def test_delete_session_success(self, client, mock_db, mock_storage, sample_session_doc):
        """Test: Eliminar sesión exitoso"""
        mock_db.get_collection.return_value.find_one = AsyncMock(
            return_value=sample_session_doc
        )
        mock_db.get_collection.return_value.delete_one = AsyncMock()
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ), patch(
            "app.api.sessions.router.get_storage",
            return_value=mock_storage
        ):
            response = client.delete("/api/sessions/sess_20260122_143052_test123")
        
        assert response.status_code == 200
        data = response.json()
        assert "deleted" in data["message"].lower()
    
    @pytest.mark.unit
    def test_delete_session_not_found(self, client, mock_db):
        """Test: Eliminar sesión no existente"""
        mock_db.get_collection.return_value.find_one = AsyncMock(return_value=None)
        
        with patch(
            "app.api.sessions.router.get_mongo_client",
            return_value=mock_db
        ):
            response = client.delete("/api/sessions/nonexistent_session")
        
        assert response.status_code == 404


# ============================================================================
# TESTS DE CHARTS API
# ============================================================================

class TestChartsAPI:
    """Tests para la API de gráficos"""
    
    @pytest.mark.unit
    def test_list_available_charts(self, client, mock_db):
        """Test: Listar gráficos disponibles"""
        with patch(
            "app.api.charts.router.get_chart_service_dependency",
            return_value=MagicMock(
                get_available_charts=MagicMock(return_value=[
                    {"id": "chart1", "name": "Chart 1"},
                ])
            )
        ):
            response = client.get("/api/charts/")
        
        assert response.status_code == 200
        data = response.json()
        assert "charts" in data
    
    @pytest.mark.unit
    def test_get_chart_data(self, client, mock_db):
        """Test: Obtener datos de gráfico"""
        mock_service = MagicMock()
        mock_service.get_chart_data = MagicMock(return_value={
            "chart_id": "purchase_type_distribution",
            "data": {"labels": [], "datasets": []},
        })
        
        with patch(
            "app.api.charts.router.get_chart_service_dependency",
            return_value=mock_service
        ):
            response = client.get("/api/charts/data/purchase_type_distribution")
        
        assert response.status_code == 200
        data = response.json()
        assert data["chart_id"] == "purchase_type_distribution"
    
    @pytest.mark.unit
    def test_get_dashboard_data(self, client, mock_db):
        """Test: Obtener datos del dashboard completo"""
        mock_service = MagicMock()
        mock_service.get_dashboard_data = MagicMock(return_value={
            "dashboard": "fusion_analytics",
            "charts": {},
        })
        
        with patch(
            "app.api.charts.router.get_chart_service_dependency",
            return_value=mock_service
        ):
            response = client.get("/api/charts/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        assert data["dashboard"] == "fusion_analytics"


# ============================================================================
# TESTS DE DECRYPT API
# ============================================================================

class TestDecryptAPI:
    """Tests para la API de desencriptación"""
    
    @pytest.mark.unit
    def test_decrypt_data_success(self, client):
        """Test: Desencriptar datos exitoso"""
        mock_client = MagicMock()
        mock_client.decrypt_text = AsyncMock(return_value="Texto desencriptado")
        
        with patch(
            "app.api.decrypt.router.get_eaas_client",
            return_value=mock_client
        ):
            response = client.post(
                "/api/decrypt/",
                json={"encrypted_data": "base64_encrypted_string"},
            )
        
        assert response.status_code == 200
        data = response.json()
        assert "decrypted_data" in data
    
    @pytest.mark.unit
    def test_decrypt_conversation_success(self, client):
        """Test: Desencriptar conversación exitoso"""
        mock_client = MagicMock()
        mock_client.decrypt_text = AsyncMock(return_value="Conversación desencriptada")
        
        with patch(
            "app.api.decrypt.router.get_eaas_client",
            return_value=mock_client
        ):
            response = client.post(
                "/api/decrypt/conversation",
                json={"encrypted_conversation": "base64_encrypted_string"},
            )
        
        assert response.status_code == 200
        data = response.json()
        assert "decrypted_conversation" in data

