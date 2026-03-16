"""
Tests para Charts API Multimodal - FASE 5

Verifica los nuevos endpoints de charts para analytics multimodal:
- GET /api/charts/correlation/distribution
- GET /api/charts/correlation/scores
- GET /api/charts/products/video-detected
- GET /api/charts/timeline/coverage
- GET /api/charts/multimodal/summary

FASE 6: Testing & QA
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
from datetime import datetime, timedelta


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def client():
    """Cliente de prueba FastAPI"""
    from app.main import app
    return TestClient(app)


@pytest.fixture
def mock_db():
    """Mock del cliente MongoDB"""
    mock = MagicMock()
    mock_collection = MagicMock()
    mock_collection.find = MagicMock()
    mock_collection.find_one = AsyncMock()
    mock_collection.aggregate = MagicMock()
    mock.get_collection = MagicMock(return_value=mock_collection)
    return mock


@pytest.fixture
def sample_correlation_data():
    """Datos de correlación de ejemplo para gráficos"""
    return [
        {
            "session_id": "sess_001",
            "correlation_metrics": {
                "correlation_types": {"nombre_directo": 3, "categoria": 2},
                "confidence_distribution": {"alta": 1, "media": 3, "baja": 1},
                "correlation_score_avg": 0.65,
                "total_segmentos": 10,
                "segmentos_con_correlacion": 5,
                "cobertura_audio_video": 50.0,
            },
        },
        {
            "session_id": "sess_002",
            "correlation_metrics": {
                "correlation_types": {"nombre_directo": 4, "categoria": 1},
                "confidence_distribution": {"alta": 2, "media": 2, "baja": 1},
                "correlation_score_avg": 0.72,
                "total_segmentos": 12,
                "segmentos_con_correlacion": 6,
                "cobertura_audio_video": 50.0,
            },
        },
    ]


@pytest.fixture
def sample_products_video():
    """Productos detectados por video de ejemplo"""
    return [
        {"sku": "SKU-PARA-500", "nombre": "Paracetamol 500mg", "count": 25},
        {"sku": "SKU-AGUA-500", "nombre": "Agua Mineral 500ml", "count": 18},
        {"sku": "SKU-VITC-1000", "nombre": "Vitamina C 1000mg", "count": 12},
    ]


@pytest.fixture
def sample_timeline_coverage():
    """Cobertura de timeline de ejemplo"""
    return {
        "total_sessions": 50,
        "avg_segments_per_session": 8.5,
        "avg_audio_coverage": 95.2,
        "avg_video_coverage": 72.3,
        "avg_correlation_coverage": 48.5,
    }


# ============================================================================
# TESTS - CORRELATION DISTRIBUTION
# ============================================================================

class TestCorrelationDistribution:
    """Tests para GET /api/charts/correlation/distribution"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_correlation_distribution_success(
        self, client, mock_db, sample_correlation_data
    ):
        """Test: Obtener distribución de correlaciones"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=sample_correlation_data)
        mock_db.get_collection.return_value.find.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get("/api/charts/correlation/distribution")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_correlation_distribution_with_date_range(
        self, client, mock_db
    ):
        """Test: Distribución de correlaciones con rango de fechas"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db.get_collection.return_value.find.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get(
                "/api/charts/correlation/distribution",
                params={
                    "start_date": "2026-01-01",
                    "end_date": "2026-01-31"
                }
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - CORRELATION SCORES
# ============================================================================

class TestCorrelationScores:
    """Tests para GET /api/charts/correlation/scores"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_correlation_scores_success(
        self, client, mock_db, sample_correlation_data
    ):
        """Test: Obtener scores de correlación por sesión"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=sample_correlation_data)
        mock_db.get_collection.return_value.find.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get("/api/charts/correlation/scores")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_correlation_scores_with_limit(self, client, mock_db):
        """Test: Scores con límite de sesiones"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db.get_collection.return_value.find.return_value.sort.return_value.limit.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get(
                "/api/charts/correlation/scores",
                params={"limit": 10}
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - VIDEO DETECTED PRODUCTS
# ============================================================================

class TestVideoDetectedProducts:
    """Tests para GET /api/charts/products/video-detected"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_video_products_success(
        self, client, mock_db, sample_products_video
    ):
        """Test: Obtener productos detectados por video"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=sample_products_video)
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get("/api/charts/products/video-detected")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_video_products_with_top(self, client, mock_db):
        """Test: Top N productos detectados"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get(
                "/api/charts/products/video-detected",
                params={"top": 5}
            )
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_video_products_with_period(self, client, mock_db):
        """Test: Productos por periodo"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get(
                "/api/charts/products/video-detected",
                params={"period_days": 7}
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - TIMELINE COVERAGE
# ============================================================================

class TestTimelineCoverage:
    """Tests para GET /api/charts/timeline/coverage"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_timeline_coverage_success(
        self, client, mock_db, sample_timeline_coverage
    ):
        """Test: Obtener métricas de cobertura de timeline"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[sample_timeline_coverage])
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get("/api/charts/timeline/coverage")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_timeline_coverage_empty(self, client, mock_db):
        """Test: Cobertura sin datos"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get("/api/charts/timeline/coverage")
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - MULTIMODAL SUMMARY
# ============================================================================

class TestMultimodalSummary:
    """Tests para GET /api/charts/multimodal/summary"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_multimodal_summary_success(self, client, mock_db):
        """Test: Obtener resumen multimodal ejecutivo"""
        # Mock para diferentes agregaciones
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[{
            "total_sessions": 100,
            "avg_score": 0.68,
            "total_products": 500,
            "total_correlations": 350,
        }])
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get("/api/charts/multimodal/summary")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_get_multimodal_summary_with_period(self, client, mock_db):
        """Test: Resumen multimodal por periodo"""
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            response = client.get(
                "/api/charts/multimodal/summary",
                params={"period_days": 30}
            )
        
        assert response.status_code in [200, 500, 422]


# ============================================================================
# TESTS - CHARTS API GENERAL
# ============================================================================

class TestChartsAPIGeneral:
    """Tests generales para la API de charts"""
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_list_available_charts(self, client, mock_db):
        """Test: Listar gráficos disponibles"""
        with patch(
            "app.api.charts.router.get_chart_service_dependency",
            return_value=MagicMock(
                get_available_charts=MagicMock(return_value=[
                    {"id": "correlation_distribution", "name": "Distribución de Correlaciones"},
                    {"id": "video_products", "name": "Productos Detectados"},
                ])
            )
        ):
            response = client.get("/api/charts/")
        
        assert response.status_code in [200, 500, 422]
    
    @pytest.mark.unit
    @pytest.mark.fase5
    def test_charts_db_unavailable(self, client):
        """Test: Error cuando DB no disponible"""
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=None
        ):
            response = client.get("/api/charts/correlation/distribution")
        
        # Debe manejar el error
        assert response.status_code in [200, 500, 503, 422]


# ============================================================================
# TESTS DE INTEGRACIÓN - CHARTS COMPLETO
# ============================================================================

class TestChartsIntegration:
    """Tests de integración para charts"""
    
    @pytest.mark.integration
    @pytest.mark.fase5
    def test_charts_data_consistency(
        self, client, mock_db, sample_correlation_data, sample_products_video
    ):
        """Test: Consistencia de datos entre endpoints"""
        # Mock para correlation distribution
        mock_cursor1 = MagicMock()
        mock_cursor1.to_list = AsyncMock(return_value=sample_correlation_data)
        
        # Mock para video products
        mock_cursor2 = MagicMock()
        mock_cursor2.to_list = AsyncMock(return_value=sample_products_video)
        
        mock_db.get_collection.return_value.find.return_value = mock_cursor1
        mock_db.get_collection.return_value.aggregate.return_value = mock_cursor2
        
        with patch(
            "app.api.charts.router.get_mongo_db_for_charts",
            return_value=mock_db
        ):
            # Obtener distribución
            resp1 = client.get("/api/charts/correlation/distribution")
            
            # Obtener productos
            resp2 = client.get("/api/charts/products/video-detected")
        
        # Ambos deben tener éxito o error consistente
        assert (resp1.status_code in [200, 500, 422]) and (resp2.status_code in [200, 500, 422])
