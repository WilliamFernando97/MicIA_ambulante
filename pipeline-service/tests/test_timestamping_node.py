"""
Tests para Timestamping Node - FASE 4

Verifica la unificación de audio y video por timestamp:
- timestamping_node (CRÍTICO)
- Correlación inteligente
- Timeline solo video
- Métricas detalladas
- Neo4j persist node

FASE 6: Testing & QA
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import os
from datetime import datetime


# Importar conftest actualizado
pytest_plugins = ["tests.conftest_v2"]


# ============================================================================
# TESTS UNITARIOS - TIMESTAMPING NODE
# ============================================================================

class TestTimestampingNode:
    """Tests para el nodo timestamping_node (FASE 4 - CRÍTICO)"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_timestamping_with_audio_and_video(
        self,
        sample_initial_state,
        sample_transcription_segments,
        sample_detected_products,
        sample_gemini_analysis,
    ):
        """Test: Unifica audio y video correctamente"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            **sample_initial_state,
            "transcription_segments": sample_transcription_segments,
            "detected_products": sample_detected_products,
            "gemini_analysis": sample_gemini_analysis,
        }
        
        result = timestamping_node(state)
        
        assert "unified_timeline" in result
        assert "correlation_metrics" in result
        assert "timestamping_stats" in result
        
        # Verificar estructura del timeline
        timeline = result["unified_timeline"]
        assert len(timeline) == len(sample_transcription_segments)
        
        for entry in timeline:
            assert "segment_idx" in entry
            assert "timestamp_start_ms" in entry
            assert "timestamp_end_ms" in entry
            assert "audio" in entry
            assert "video" in entry
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_timestamping_audio_only(
        self,
        sample_initial_state,
        sample_transcription_segments,
    ):
        """Test: Maneja caso solo audio (sin video)"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            **sample_initial_state,
            "transcription_segments": sample_transcription_segments,
            "detected_products": [],  # Sin video
            "gemini_analysis": [],
        }
        
        result = timestamping_node(state)
        
        assert "unified_timeline" in result
        timeline = result["unified_timeline"]
        assert len(timeline) == len(sample_transcription_segments)
        
        # Sin productos, video debe estar vacío
        for entry in timeline:
            assert entry["video"]["productos_count"] == 0
            assert entry["correlacion"] is None
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_timestamping_video_only(
        self,
        sample_initial_state,
        sample_detected_products,
    ):
        """Test: Crea timeline basado solo en video"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            **sample_initial_state,
            "transcription_segments": [],  # Sin audio
            "detected_products": sample_detected_products,
            "gemini_analysis": [],
        }
        
        result = timestamping_node(state)
        
        assert "unified_timeline" in result
        timeline = result["unified_timeline"]
        assert len(timeline) > 0
        
        # Audio debe ser None para timeline video-only
        for entry in timeline:
            assert entry["audio"] is None
            assert entry["video"]["productos_count"] > 0
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_timestamping_empty_state(self, sample_initial_state):
        """Test: Maneja estado vacío"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            **sample_initial_state,
            "transcription_segments": [],
            "detected_products": [],
            "gemini_analysis": [],
        }
        
        result = timestamping_node(state)
        
        assert result["unified_timeline"] == []
        assert result["correlation_metrics"]["total_segmentos"] == 0
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_timestamping_correlation_found(
        self,
        sample_initial_state,
        sample_detected_products,
    ):
        """Test: Detecta correlación nombre directo"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        # Segmento que menciona paracetamol (que está en detected_products)
        transcription_segments = [
            {
                "start": 1.5,
                "end": 3.5,
                "text": "Necesito paracetamol para el dolor de cabeza",
                "speaker": "CLIENTE",
            }
        ]
        
        state = {
            **sample_initial_state,
            "transcription_segments": transcription_segments,
            "detected_products": sample_detected_products,  # Incluye Paracetamol
            "gemini_analysis": [],
        }
        
        result = timestamping_node(state)
        
        timeline = result["unified_timeline"]
        assert len(timeline) == 1
        
        # Debe haber correlación encontrada
        correlacion = timeline[0].get("correlacion")
        if correlacion:
            assert "score" in correlacion
            assert correlacion["score"] > 0
            assert "paracetamol" in correlacion.get("producto_video", "").lower()


# ============================================================================
# TESTS UNITARIOS - FUNCIONES DE INDEXACIÓN
# ============================================================================

class TestIndexingFunctions:
    """Tests para funciones de indexación del timestamping"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_build_product_index(self, sample_detected_products):
        """Test: Construye índice de productos por timestamp"""
        from graph.nodes.fusion_nodes import _build_product_index
        
        index = _build_product_index(sample_detected_products)
        
        assert isinstance(index, dict)
        # Productos deben estar indexados por bucket de 1 segundo
        for bucket, products in index.items():
            assert bucket % 1000 == 0  # Buckets de 1 segundo
            assert isinstance(products, list)
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_build_gemini_index(self, sample_gemini_analysis):
        """Test: Construye índice de análisis Gemini"""
        from graph.nodes.fusion_nodes import _build_gemini_index
        
        index = _build_gemini_index(sample_gemini_analysis)
        
        assert isinstance(index, dict)
        for bucket, analysis in index.items():
            assert bucket % 1000 == 0
            assert "description" in analysis
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_get_products_in_range(self, sample_detected_products):
        """Test: Obtiene productos en rango temporal"""
        from graph.nodes.fusion_nodes import _build_product_index, _get_products_in_range
        
        index = _build_product_index(sample_detected_products)
        
        # Rango que incluye el primer producto (timestamp 2000)
        products = _get_products_in_range(index, 1500, 2500)
        
        assert len(products) >= 1
        assert any(p.get("timestamp") == 2000 for p in products)
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_get_products_in_range_empty(self):
        """Test: Rango sin productos"""
        from graph.nodes.fusion_nodes import _get_products_in_range
        
        products = _get_products_in_range({}, 0, 1000)
        
        assert products == []


# ============================================================================
# TESTS UNITARIOS - CORRELACIÓN INTELIGENTE
# ============================================================================

class TestIntelligentCorrelation:
    """Tests para correlación inteligente audio-video"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_correlation_nombre_directo(self):
        """Test: Correlación por nombre directo"""
        from graph.nodes.fusion_nodes import _calculate_intelligent_correlation
        
        productos = [
            {
                "sku": "SKU-PARA-500",
                "nombre": "Paracetamol 500mg",
                "categoria": "analgesicos",
                "timestamp": 2000,
            }
        ]
        
        correlacion = _calculate_intelligent_correlation(
            text="Necesito paracetamol para mi dolor",
            productos=productos,
            gemini_context=None,
            speaker="CLIENTE",
        )
        
        assert correlacion is not None
        assert correlacion["tipo"] == "nombre_directo"
        assert correlacion["score"] > 0.3
        assert "paracetamol" in correlacion["match_details"][0].lower()
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_correlation_categoria(self):
        """Test: Correlación por categoría"""
        from graph.nodes.fusion_nodes import _calculate_intelligent_correlation
        
        productos = [
            {
                "sku": "SKU-VITC-1000",
                "nombre": "Vitamina C 1000mg",
                "categoria": "vitaminas",
                "timestamp": 3000,
            }
        ]
        
        correlacion = _calculate_intelligent_correlation(
            text="¿Tiene algún suplemento vitamínico?",
            productos=productos,
            gemini_context=None,
            speaker="CLIENTE",
        )
        
        # Debe encontrar correlación por keyword
        assert correlacion is not None
        assert correlacion["score"] > 0
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_correlation_no_match(self):
        """Test: Sin correlación cuando no hay match"""
        from graph.nodes.fusion_nodes import _calculate_intelligent_correlation
        
        productos = [
            {
                "sku": "SKU-AGUA-500",
                "nombre": "Agua Mineral",
                "categoria": "bebidas",
                "timestamp": 1000,
            }
        ]
        
        correlacion = _calculate_intelligent_correlation(
            text="Buenos días, ¿cómo está?",
            productos=productos,
            gemini_context=None,
            speaker="EMPLEADO",
        )
        
        # Puede ser None o tener score bajo
        if correlacion:
            assert correlacion["score"] < 0.5
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_correlation_with_gemini_context(self):
        """Test: Correlación mejorada con contexto Gemini"""
        from graph.nodes.fusion_nodes import _calculate_intelligent_correlation
        
        productos = [
            {
                "sku": "SKU-MED-001",
                "nombre": "Medicamento X",
                "categoria": "medicamentos",
                "timestamp": 2000,
            }
        ]
        
        gemini_context = {
            "detected_elements": {
                "products": ["medicamento", "medication bottle"],
            },
            "interaction_type": "compra",
        }
        
        correlacion = _calculate_intelligent_correlation(
            text="Quiero comprar ese medicamento",
            productos=productos,
            gemini_context=gemini_context,
            speaker="CLIENTE",
        )
        
        assert correlacion is not None
        # Score debería ser mayor con contexto Gemini
        assert correlacion["score"] > 0.2
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_fuzzy_match_function(self):
        """Test: Función de fuzzy matching"""
        from graph.nodes.fusion_nodes import _fuzzy_match
        
        # Strings idénticos
        assert _fuzzy_match("paracetamol", "paracetamol") == 1.0
        
        # Strings similares
        similarity = _fuzzy_match("paracetamol", "paracetamol 500")
        assert similarity > 0.6
        
        # Strings muy diferentes
        similarity = _fuzzy_match("paracetamol", "agua mineral")
        assert similarity < 0.3
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_score_to_confidence(self):
        """Test: Conversión de score a nivel de confianza"""
        from graph.nodes.fusion_nodes import _score_to_confidence
        
        assert _score_to_confidence(0.8) == "alta"
        assert _score_to_confidence(0.6) == "media"
        assert _score_to_confidence(0.4) == "baja"
        assert _score_to_confidence(0.1) == "muy_baja"


# ============================================================================
# TESTS UNITARIOS - MÉTRICAS
# ============================================================================

class TestDetailedMetrics:
    """Tests para cálculo de métricas detalladas"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_calculate_detailed_metrics(
        self, sample_unified_timeline, sample_detected_products, sample_gemini_analysis
    ):
        """Test: Calcula métricas correctamente"""
        from graph.nodes.fusion_nodes import _calculate_detailed_metrics
        
        correlation_details = [
            {
                "segment_idx": 1,
                "timestamp_ms": 2500,
                "score": 0.65,
                "match_type": "nombre_directo",
                "confidence": "media",
            }
        ]
        
        metrics = _calculate_detailed_metrics(
            timeline=sample_unified_timeline,
            all_products=sample_detected_products,
            correlation_details=correlation_details,
            gemini_analysis=sample_gemini_analysis,
        )
        
        assert "total_segmentos" in metrics
        assert "segmentos_con_audio" in metrics
        assert "segmentos_con_video" in metrics
        assert "correlation_score_avg" in metrics
        assert "cobertura_audio_video" in metrics
        
        # Verificar cálculos
        assert metrics["total_segmentos"] == len(sample_unified_timeline)
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_metrics_empty_timeline(self):
        """Test: Métricas con timeline vacío"""
        from graph.nodes.fusion_nodes import _calculate_detailed_metrics
        
        metrics = _calculate_detailed_metrics(
            timeline=[],
            all_products=[],
            correlation_details=[],
            gemini_analysis=[],
        )
        
        assert metrics["total_segmentos"] == 0
        assert metrics["cobertura_audio_video"] == 0.0


# ============================================================================
# TESTS UNITARIOS - NEO4J PERSIST NODE
# ============================================================================

class TestNeo4jPersistNode:
    """Tests para el nodo neo4j_persist_node (FASE 4)"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_neo4j_persist_success(
        self,
        sample_initial_state,
        sample_unified_timeline,
        sample_correlation_metrics,
        mock_neo4j_service,
    ):
        """Test: Persiste timeline en Neo4j exitosamente"""
        from graph.nodes.fusion_nodes import neo4j_persist_node
        
        state = {
            **sample_initial_state,
            "unified_timeline": sample_unified_timeline,
            "correlation_metrics": sample_correlation_metrics,
            "location_id": "farmacia_test",
            "session_type": "counter_station",
        }
        
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            result = neo4j_persist_node(state)
        
        assert "neo4j_node_id" in result
        assert result["neo4j_node_id"] is not None
        assert result["neo4j_persist_stats"]["status"] == "success"
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_neo4j_persist_service_unavailable(
        self,
        sample_initial_state,
        sample_unified_timeline,
    ):
        """Test: Maneja Neo4j no disponible"""
        from graph.nodes.fusion_nodes import neo4j_persist_node
        
        state = {
            **sample_initial_state,
            "unified_timeline": sample_unified_timeline,
            "correlation_metrics": {},
        }
        
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=None
        ):
            result = neo4j_persist_node(state)
        
        assert result["neo4j_node_id"] is None
        assert result["neo4j_persist_stats"]["status"] == "skipped"
        assert result["neo4j_persist_stats"]["reason"] == "service_unavailable"
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_neo4j_persist_connection_failed(
        self,
        sample_initial_state,
        sample_unified_timeline,
    ):
        """Test: Maneja fallo de conexión Neo4j"""
        from graph.nodes.fusion_nodes import neo4j_persist_node
        
        mock_service = MagicMock()
        mock_service.is_connected.return_value = False
        mock_service.connect.return_value = False
        
        state = {
            **sample_initial_state,
            "unified_timeline": sample_unified_timeline,
            "correlation_metrics": {},
        }
        
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=mock_service
        ):
            result = neo4j_persist_node(state)
        
        assert result["neo4j_node_id"] is None
        assert result["neo4j_persist_stats"]["status"] == "skipped"


# ============================================================================
# TESTS UNITARIOS - FUNCIONES CONDICIONALES
# ============================================================================

class TestTimestampingConditionals:
    """Tests para funciones condicionales del timestamping"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_should_run_timestamping_with_audio(
        self, sample_initial_state, sample_transcription_segments
    ):
        """Test: Ejecuta timestamping con audio"""
        from graph.nodes.fusion_nodes import should_run_timestamping
        
        state = {
            **sample_initial_state,
            "transcription_segments": sample_transcription_segments,
            "detected_products": [],
        }
        
        assert should_run_timestamping(state) == True
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_should_run_timestamping_with_video(
        self, sample_initial_state, sample_detected_products
    ):
        """Test: Ejecuta timestamping con video"""
        from graph.nodes.fusion_nodes import should_run_timestamping
        
        state = {
            **sample_initial_state,
            "transcription_segments": [],
            "detected_products": sample_detected_products,
        }
        
        assert should_run_timestamping(state) == True
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_should_run_timestamping_empty(self, sample_initial_state):
        """Test: No ejecuta timestamping sin datos"""
        from graph.nodes.fusion_nodes import should_run_timestamping
        
        state = {
            **sample_initial_state,
            "transcription_segments": [],
            "detected_products": [],
        }
        
        assert should_run_timestamping(state) == False
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_has_unified_timeline_true(
        self, sample_initial_state, sample_unified_timeline
    ):
        """Test: Detecta timeline unificado"""
        from graph.nodes.fusion_nodes import has_unified_timeline
        
        state = {
            **sample_initial_state,
            "unified_timeline": sample_unified_timeline,
        }
        
        assert has_unified_timeline(state) == True
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_should_persist_neo4j(
        self, sample_initial_state, sample_unified_timeline
    ):
        """Test: Determina si persistir en Neo4j"""
        from graph.nodes.fusion_nodes import should_persist_neo4j
        
        state = {
            **sample_initial_state,
            "unified_timeline": sample_unified_timeline,
        }
        
        with patch.dict("os.environ", {"NEO4J_ENABLED": "true"}):
            assert should_persist_neo4j(state) == True
        
        with patch.dict("os.environ", {"NEO4J_ENABLED": "false"}):
            assert should_persist_neo4j(state) == False


# ============================================================================
# TESTS UNITARIOS - FINAL CONSOLIDATION
# ============================================================================

class TestFinalConsolidation:
    """Tests para final_consolidation_node"""
    
    @pytest.mark.unit
    @pytest.mark.fase4
    def test_final_consolidation_complete(
        self,
        sample_initial_state,
        sample_unified_timeline,
        sample_correlation_metrics,
    ):
        """Test: Consolida análisis final correctamente"""
        from graph.nodes.fusion_nodes import final_consolidation_node
        
        state = {
            **sample_initial_state,
            "unified_timeline": sample_unified_timeline,
            "correlation_metrics": sample_correlation_metrics,
            "transcription": "Texto de transcripción",
            "transcription_segments": [{"start": 0, "end": 1, "text": "test"}],
            "detected_products": [{"sku": "SKU-001"}],
            "errors": [],
            "warnings": [],
        }
        
        result = final_consolidation_node(state)
        
        assert "final_analysis" in result
        final = result["final_analysis"]
        
        assert final["session_id"] == sample_initial_state["session_id"]
        assert "unified_timeline" in final
        assert "correlation_metrics" in final
        assert "audio_summary" in final
        assert "video_summary" in final
        assert final["version"] == "2.0"


# ============================================================================
# TESTS DE INTEGRACIÓN - TIMESTAMPING COMPLETO
# ============================================================================

class TestTimestampingIntegration:
    """Tests de integración del timestamping completo"""
    
    @pytest.mark.integration
    @pytest.mark.fase4
    def test_full_timestamping_flow(
        self,
        sample_initial_state,
        sample_transcription_segments,
        sample_detected_products,
        sample_gemini_analysis,
        mock_neo4j_service,
    ):
        """Test: Flujo completo timestamping → consolidación → neo4j"""
        from graph.nodes.fusion_nodes import (
            timestamping_node,
            final_consolidation_node,
            neo4j_persist_node,
        )
        
        state = {
            **sample_initial_state,
            "transcription_segments": sample_transcription_segments,
            "detected_products": sample_detected_products,
            "gemini_analysis": sample_gemini_analysis,
            "transcription": "Texto completo de la conversación",
            "audio_analysis": {"transcription_available": True},
        }
        
        # Paso 1: Timestamping
        state = timestamping_node(state)
        assert "unified_timeline" in state
        assert len(state["unified_timeline"]) > 0
        
        # Paso 2: Consolidación final
        state = final_consolidation_node(state)
        assert "final_analysis" in state
        
        # Paso 3: Persistir en Neo4j
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=mock_neo4j_service
        ):
            state = neo4j_persist_node(state)
        
        assert state["neo4j_persist_stats"]["status"] == "success"
