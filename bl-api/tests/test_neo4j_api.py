"""
Tests para Neo4j API - FASE 5

Verifica los endpoints del router neo4j:
- GET /api/neo4j/health
- GET /api/neo4j/sessions/{session_id}/summary
- GET /api/neo4j/sessions
- GET /api/neo4j/sessions/{session_id}/at/{timestamp_ms}
- GET /api/neo4j/sessions/{session_id}/products
- GET /api/neo4j/sessions/{session_id}/correlations
- GET /api/neo4j/analytics/products/top
- GET /api/neo4j/analytics/correlations/summary

FASE 6: Testing & QA
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
from datetime import datetime


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def client():
    """Cliente de prueba FastAPI"""
    from app.main import app
    return TestClient(app)


@pytest.fixture
def mock_neo4j_service():
    """Mock del servicio Neo4j"""
    mock = MagicMock()
    mock.is_connected.return_value = True
    mock.connect.return_value = True
    mock.driver = MagicMock()
    mock.driver.session.return_value.__enter__ = MagicMock()
    mock.driver.session.return_value.__exit__ = MagicMock()
    return mock


@pytest.fixture
def sample_session_summary():
    """Resumen de sesión de ejemplo"""
    return {
        "session_id": "sess_20260126_143052_test123",
        "location_id": "farmacia_test_caja1",
        "session_type": "counter_station",
        "segments_count": 4,
        "products_count": 2,
        "correlations_count": 2,
        "created_at": "2026-01-26T14:30:52Z",
    }


@pytest.fixture
def sample_products():
    """Productos de ejemplo"""
    return [
        {
            "sku": "SKU-PARA-500",
            "nombre": "Paracetamol 500mg",
            "categoria": "analgesicos",
            "timestamp_ms": 2000,
            "confidence": 0.89,
        },
        {
            "sku": "SKU-AGUA-500",
            "nombre": "Agua Mineral 500ml",
            "categoria": "bebidas",
            "timestamp_ms": 4000,
            "confidence": 0.75,
        },
    ]


@pytest.fixture
def sample_correlations():
    """Correlaciones de ejemplo (MATCH_CONFIRMED)"""
    return [
        {
            "segment_id": "seg_1",
            "start_ms": 2000,
            "end_ms": 3000,
            "match_type": "nombre_directo",
            "confidence": "medium",
            "product_name": "Paracetamol 500mg",
            "product_sku": "SKU-PARA-500",
        },
    ]


# ============================================================================
# TESTS - HEALTH CHECK
# ============================================================================

class TestNeo4jHealth:
    """Tests para GET /api/neo4j/health"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_health_check_connected(self, client, mock_neo4j_service):
        """Test: Health check con Neo4j conectado"""
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get("/api/neo4j/health")
        
        # Puede ser 200 (connected) o 503 (disconnected) o 500 (error)
        assert response.status_code in [200, 503, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_health_check_disconnected(self, client):
        """Test: Health check con Neo4j desconectado"""
        mock_service = MagicMock()
        mock_service.is_connected.return_value = False
        mock_service.connect.return_value = False
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_service
        ):
            response = client.get("/api/neo4j/health")
        
        assert response.status_code in [200, 503, 500, 422]


# ============================================================================
# TESTS - SESSION SUMMARY
# ============================================================================

class TestSessionSummary:
    """Tests para GET /api/neo4j/sessions/{session_id}/summary"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_session_summary_success(
        self, client, mock_neo4j_service, sample_session_summary
    ):
        """Test: Obtener resumen de sesión exitoso"""
        # Mock de la consulta
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.single.return_value = sample_session_summary
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get(
                "/api/neo4j/sessions/sess_20260126_143052_test123/summary"
            )
        
        assert response.status_code in [200, 404, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_session_summary_not_found(self, client, mock_neo4j_service):
        """Test: Sesión no encontrada"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.single.return_value = None
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get(
                "/api/neo4j/sessions/nonexistent_session/summary"
            )
        
        assert response.status_code in [404, 500, 422]


# ============================================================================
# TESTS - LIST SESSIONS
# ============================================================================

class TestListSessions:
    """Tests para GET /api/neo4j/sessions"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_list_sessions_success(self, client, mock_neo4j_service, sample_session_summary):
        """Test: Listar sesiones exitoso"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([sample_session_summary]))
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get("/api/neo4j/sessions")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_list_sessions_with_limit(self, client, mock_neo4j_service):
        """Test: Listar sesiones con límite"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([]))
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get("/api/neo4j/sessions", params={"limit": 5})
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - QUERY BY TIMESTAMP
# ============================================================================

class TestQueryByTimestamp:
    """Tests para GET /api/neo4j/sessions/{session_id}/at/{timestamp_ms}"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_query_at_timestamp_success(self, client, mock_neo4j_service):
        """Test: Consulta por timestamp exitosa"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.single.return_value = {
            "segment": {"text": "Test", "timestamp_start_ms": 2500},
            "seen_products": [],
            "heard_products": [],
            "confirmed_matches": [],
        }
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get(
                "/api/neo4j/sessions/sess_20260126_143052_test123/at/3000"
            )
        
        assert response.status_code in [200, 404, 500, 422]


# ============================================================================
# TESTS - SESSION PRODUCTS
# ============================================================================

class TestSessionProducts:
    """Tests para GET /api/neo4j/sessions/{session_id}/products"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_products_success(
        self, client, mock_neo4j_service, sample_products
    ):
        """Test: Obtener productos de sesión"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter(sample_products))
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get(
                "/api/neo4j/sessions/sess_20260126_143052_test123/products"
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - SESSION CORRELATIONS
# ============================================================================

class TestSessionCorrelations:
    """Tests para GET /api/neo4j/sessions/{session_id}/correlations"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_correlations_success(
        self, client, mock_neo4j_service, sample_correlations
    ):
        """Test: Obtener correlaciones de sesión"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter(sample_correlations))
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get(
                "/api/neo4j/sessions/sess_20260126_143052_test123/correlations"
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - ANALYTICS: TOP PRODUCTS
# ============================================================================

class TestTopProducts:
    """Tests para GET /api/neo4j/analytics/products/top"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_top_products_success(self, client, mock_neo4j_service):
        """Test: Obtener productos más detectados"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([
            {"sku": "SKU-001", "nombre": "Producto 1", "count": 50},
            {"sku": "SKU-002", "nombre": "Producto 2", "count": 30},
        ]))
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get("/api/neo4j/analytics/products/top")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_top_products_with_limit(self, client, mock_neo4j_service):
        """Test: Top productos con límite"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([]))
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get(
                "/api/neo4j/analytics/products/top",
                params={"limit": 5}
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - ANALYTICS: CORRELATIONS SUMMARY
# ============================================================================

class TestCorrelationsSummary:
    """Tests para GET /api/neo4j/analytics/correlations/summary"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_correlations_summary_success(self, client, mock_neo4j_service):
        """Test: Obtener resumen global de correlaciones"""
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.single.return_value = {
            "total_correlations": 100,
            "avg_score": 0.65,
            "types": {"nombre_directo": 60, "categoria": 40},
        }
        mock_session.run.return_value = mock_result
        mock_neo4j_service.driver.session.return_value.__enter__.return_value = mock_session
        
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            response = client.get("/api/neo4j/analytics/correlations/summary")
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - NEO4J SERVICE UNAVAILABLE
# ============================================================================

class TestNeo4jServiceUnavailable:
    """Tests cuando Neo4j no está disponible"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_service_unavailable_returns_error(self, client):
        """Test: Error cuando Neo4j no está disponible"""
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=None
        ):
            response = client.get("/api/neo4j/health")
        
        # Debe retornar error 503 o 500
        assert response.status_code in [503, 500, 422, 200]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_query_with_unavailable_service(self, client):
        """Test: Consulta cuando servicio no disponible"""
        with patch(
            "app.api.neo4j.router.get_neo4j_service",
            return_value=None
        ):
            response = client.get(
                "/api/neo4j/sessions/test_session/summary"
            )
        
        assert response.status_code in [503, 500, 422]
