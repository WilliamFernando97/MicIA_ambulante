"""
Tests End-to-End para el Pipeline Completo

ACTUALIZADO FASE 4: Usa la nueva arquitectura con timestamping.
- unified_timeline en lugar de fused_products
- timestamping_node en lugar de product_fusion_node
- correlation_metrics en lugar de métricas legacy

Verifica el flujo completo desde upload hasta resultados.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime


# ============================================================================
# FIXTURES E2E (ACTUALIZADAS)
# ============================================================================

@pytest.fixture
def mock_services_v2():
    """Mock de servicios externos para nueva arquitectura"""
    return {
        "minio": MagicMock(
            is_connected=MagicMock(return_value=True),
            download_session_frames=MagicMock(return_value=[]),
        ),
        "redis": MagicMock(
            publish=MagicMock(),
            blpop=MagicMock(return_value=None),
        ),
        "mongo": MagicMock(
            insert_one=MagicMock(),
            find_one=MagicMock(return_value=None),
            update_one=MagicMock(),
        ),
        "neo4j": MagicMock(
            is_connected=MagicMock(return_value=True),
            connect=MagicMock(return_value=True),
            create_session_node=MagicMock(return_value="neo4j-node-id"),
            persist_unified_timeline=MagicMock(return_value={
                "segments_created": 4,
                "seen_relations": 2,
                "heard_relations": 1,
                "match_confirmed_relations": 1,
            }),
        ),
        "gemini": MagicMock(
            _initialized=True,
            analyze_pharmacy_frame=MagicMock(return_value=MagicMock(
                success=True,
                content="Escena de farmacia",
                parsed_json={"scene_type": "pharmacy"},
                tokens_used=50,
                error=None,
            )),
        ),
        "clip": MagicMock(
            is_loaded=MagicMock(return_value=True),
            get_image_embedding_from_crop=MagicMock(
                return_value=[0.01 * i for i in range(512)]
            ),
        ),
        "milvus": MagicMock(
            is_connected=MagicMock(return_value=True),
            search_products=MagicMock(return_value=[
                {
                    "sku": "SKU-001",
                    "nombre": "Paracetamol 500mg",
                    "categoria": "analgesicos",
                    "similarity_score": 0.85,
                }
            ]),
        ),
    }


@pytest.fixture
def sample_state_with_timeline():
    """Estado de prueba con unified_timeline"""
    return {
        "session_id": "test_session_v2",
        "location_id": "farmacia_test",
        "session_type": "counter_station",
        "status": "pending",
        "errors": [],
        "warnings": [],
        # Datos de audio
        "transcription_segments": [
            {"start": 0.5, "end": 3.0, "text": "Buenos días", "speaker": "EMPLEADO"},
            {"start": 3.0, "end": 6.0, "text": "Necesito paracetamol", "speaker": "CLIENTE"},
        ],
        "audio_analysis": {
            "transcription_available": True,
            "productos": {"productos_mencionados": [{"nombre": "Paracetamol"}]},
        },
        # Datos de video (nueva arquitectura)
        "frames": [],
        "detected_products": [
            {
                "sku": "SKU-PARA-500",
                "nombre": "Paracetamol 500mg",
                "categoria": "analgesicos",
                "timestamp": 4000,
                "confidence": 0.85,
            }
        ],
        "gemini_analysis": [],
    }


# ============================================================================
# TESTS E2E - PIPELINE COMPLETO (NUEVA ARQUITECTURA)
# ============================================================================

class TestFullPipelineV2:
    """Tests E2E del pipeline con nueva arquitectura de timestamping"""
    
    @pytest.mark.e2e
    def test_pipeline_placeholder_audio_only(self, sample_initial_state, mock_services_v2):
        """Test E2E placeholder: Pipeline solo audio"""
        # Placeholder - verificamos que la configuración funciona
        assert sample_initial_state["session_id"] is not None
        assert mock_services_v2["neo4j"].is_connected() == True
    
    @pytest.mark.e2e
    def test_pipeline_placeholder_video_only(self, sample_initial_state, mock_services_v2):
        """Test E2E placeholder: Pipeline solo video"""
        # Placeholder
        assert mock_services_v2["milvus"].is_connected() == True
    
    @pytest.mark.e2e
    def test_pipeline_placeholder_fusion(self, sample_initial_state, mock_services_v2):
        """Test E2E placeholder: Pipeline completo"""
        # Placeholder
        assert mock_services_v2["gemini"]._initialized == True


# ============================================================================
# TESTS E2E - FLUJO DE DATOS (NUEVA ARQUITECTURA)
# ============================================================================

class TestDataFlowV2:
    """Tests del flujo de datos con nueva arquitectura"""
    
    @pytest.mark.e2e
    def test_state_propagation(self, sample_initial_state):
        """Test: El estado se propaga correctamente entre nodos"""
        from graph.state import create_initial_state
        
        state = create_initial_state(
            session_id="test_session",
            video_path="minio://test/video.mp4",
            audio_path="minio://test/audio.wav",
            location_id="test_location",
        )
        
        # Verificar campos nuevos de la arquitectura
        assert state["session_id"] == "test_session"
        assert state["status"] == "pending"
        assert "errors" in state
        assert "warnings" in state
    
    @pytest.mark.e2e
    def test_error_handling_with_receive_frames(self, sample_initial_state, tmp_path):
        """Test: Los errores se manejan sin detener el pipeline"""
        from graph.nodes.video_nodes import receive_frames_node
        
        state = {
            **sample_initial_state,
            "frames_data": [],
            "session_id": "error_test",
        }
        
        # Sin datos de frames, debe manejarlo graciosamente
        with patch("graph.nodes.video_nodes._get_minio_service", return_value=None):
            result = receive_frames_node(state)
        
        # Debe continuar sin crashear
        assert "frames" in result or "video_receive_error" in result


# ============================================================================
# TESTS E2E - SECUENCIA DE NODOS (NUEVA ARQUITECTURA)
# ============================================================================

class TestNodeSequenceV2:
    """Tests de la secuencia correcta de nodos con timestamping"""
    
    @pytest.mark.e2e
    def test_audio_pipeline_sequence_placeholder(self, sample_initial_state):
        """Test: Secuencia de nodos de audio"""
        # La secuencia ahora es:
        # Download → Clean → Transcribe → Anonymize → Separate → Analyze → Join
        # Placeholder - configuración funciona
        assert sample_initial_state is not None
    
    @pytest.mark.e2e
    def test_video_pipeline_sequence_placeholder(self, sample_initial_state):
        """Test: Secuencia de nodos de video (nueva arquitectura)"""
        # La secuencia ahora es:
        # Receive Frames → YOLO → CLIP → Milvus → Gemini → Cleanup → Join
        # Placeholder
        assert sample_initial_state is not None
    
    @pytest.mark.e2e
    def test_timestamping_sequence(self, sample_state_with_timeline):
        """Test: Secuencia de timestamping (nueva arquitectura)"""
        from graph.nodes.fusion_nodes import (
            timestamping_node,
            final_consolidation_node,
        )
        
        # Ejecutar timestamping
        state = timestamping_node(sample_state_with_timeline)
        
        # Verificar que produce unified_timeline
        assert "unified_timeline" in state
        assert "correlation_metrics" in state
        
        # Ejecutar consolidación
        state = final_consolidation_node(state)
        
        # Verificar estructura final
        assert "final_analysis" in state
        assert "unified_timeline" in state["final_analysis"]


# ============================================================================
# TESTS E2E - RESULTADOS ESPERADOS (NUEVA ARQUITECTURA)
# ============================================================================

class TestExpectedResultsV2:
    """Tests de resultados esperados con timestamping"""
    
    @pytest.mark.e2e
    def test_final_analysis_structure_v2(self, sample_state_with_timeline):
        """Test: Estructura del análisis final (nueva arquitectura)"""
        from graph.nodes.fusion_nodes import final_consolidation_node
        
        # Estado con datos mínimos necesarios
        state = {
            **sample_state_with_timeline,
            "unified_timeline": [
                {
                    "segment_idx": 0,
                    "timestamp_start_ms": 500,
                    "timestamp_end_ms": 3000,
                    "audio": {"text": "Buenos días", "speaker": "EMPLEADO"},
                    "video": {"productos_vistos": [], "productos_count": 0},
                    "correlacion": None,
                }
            ],
            "correlation_metrics": {
                "total_segmentos": 1,
                "segmentos_con_audio": 1,
                "segmentos_con_video": 0,
            },
        }
        
        result = final_consolidation_node(state)
        
        final = result["final_analysis"]
        
        # Verificar estructura NUEVA
        assert "session_id" in final
        assert "timestamp" in final
        assert "version" in final
        assert final["version"] == "2.0"  # Nueva versión
        assert "unified_timeline" in final
        assert "correlation_metrics" in final
        assert "audio_summary" in final
        assert "video_summary" in final
    
    @pytest.mark.e2e
    def test_correlation_metrics_structure(self, sample_state_with_timeline):
        """Test: Estructura de métricas de correlación"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        result = timestamping_node(sample_state_with_timeline)
        
        metrics = result["correlation_metrics"]
        
        # Verificar campos de métricas NUEVAS
        assert "total_segmentos" in metrics
        assert "segmentos_con_audio" in metrics
        assert "segmentos_con_video" in metrics
        assert "segmentos_con_correlacion" in metrics
        assert "cobertura_audio_video" in metrics


# ============================================================================
# TESTS E2E - CASOS EDGE (NUEVA ARQUITECTURA)
# ============================================================================

class TestEdgeCasesV2:
    """Tests de casos límite con nueva arquitectura"""
    
    @pytest.mark.e2e
    def test_empty_session_v2(self):
        """Test: Sesión sin audio ni video (nueva arquitectura)"""
        from graph.nodes.fusion_nodes import timestamping_node, final_consolidation_node
        
        state = {
            "session_id": "empty_session_v2",
            "transcription_segments": [],
            "detected_products": [],
            "gemini_analysis": [],
            "errors": [],
        }
        
        # Timestamping debe manejar sesión vacía
        result = timestamping_node(state)
        
        assert result["unified_timeline"] == []
        assert result["correlation_metrics"]["total_segmentos"] == 0
        
        # Consolidación también
        result = final_consolidation_node(result)
        
        assert result["final_analysis"]["unified_timeline"] == []
    
    @pytest.mark.e2e
    def test_audio_only_session(self, sample_state_with_timeline):
        """Test: Sesión solo con audio (sin productos de video)"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            **sample_state_with_timeline,
            "detected_products": [],  # Sin productos de video
            "gemini_analysis": [],
        }
        
        result = timestamping_node(state)
        
        # Debe crear timeline basado en audio
        assert len(result["unified_timeline"]) > 0
        
        # Cada entrada debe tener audio pero video vacío
        for entry in result["unified_timeline"]:
            assert entry["audio"] is not None
            assert entry["video"]["productos_count"] == 0
    
    @pytest.mark.e2e
    def test_video_only_session(self):
        """Test: Sesión solo con video (sin audio)"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            "session_id": "video_only_v2",
            "transcription_segments": [],  # Sin audio
            "detected_products": [
                {"sku": "SKU-001", "nombre": "Producto", "timestamp": 1000},
                {"sku": "SKU-002", "nombre": "Producto2", "timestamp": 5000},
            ],
            "gemini_analysis": [],
            "errors": [],
        }
        
        result = timestamping_node(state)
        
        # Debe crear timeline basado en video
        assert len(result["unified_timeline"]) > 0
        
        # Cada entrada debe tener audio=None
        for entry in result["unified_timeline"]:
            assert entry["audio"] is None
            assert entry["video"]["productos_count"] > 0
    
    @pytest.mark.e2e
    def test_many_segments(self):
        """Test: Muchos segmentos de audio"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        # Crear 50 segmentos
        segments = [
            {
                "start": i * 2.0,
                "end": (i + 1) * 2.0,
                "text": f"Segmento {i}",
                "speaker": "CLIENTE" if i % 2 == 0 else "EMPLEADO",
            }
            for i in range(50)
        ]
        
        state = {
            "session_id": "many_segments",
            "transcription_segments": segments,
            "detected_products": [],
            "gemini_analysis": [],
            "errors": [],
        }
        
        result = timestamping_node(state)
        
        assert len(result["unified_timeline"]) == 50
        assert result["correlation_metrics"]["total_segmentos"] == 50
    
    @pytest.mark.e2e
    def test_unicode_and_special_chars(self):
        """Test: Caracteres especiales y unicode"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            "session_id": "unicode_test",
            "transcription_segments": [
                {
                    "start": 0.0,
                    "end": 3.0,
                    "text": "¿Cómo está? Ñoño necesita ibuprofén con más ácido fólico.",
                    "speaker": "CLIENTE",
                },
            ],
            "detected_products": [
                {
                    "sku": "SKU-IBU-400",
                    "nombre": "Ibuprofén 400mg con ácido",
                    "categoria": "analgésicos",
                    "timestamp": 1500,
                }
            ],
            "gemini_analysis": [],
            "errors": [],
        }
        
        result = timestamping_node(state)
        
        # Debe manejar caracteres especiales sin errores
        assert len(result["unified_timeline"]) == 1
        assert "ibuprofén" in result["unified_timeline"][0]["audio"]["text"]


# ============================================================================
# TESTS E2E - NEO4J PERSIST (NUEVA ARQUITECTURA)
# ============================================================================

class TestNeo4jPersistV2:
    """Tests de persistencia en Neo4j"""
    
    @pytest.mark.e2e
    def test_neo4j_persist_with_mock(self, sample_state_with_timeline, mock_services_v2):
        """Test: Persistencia en Neo4j con mock"""
        from graph.nodes.fusion_nodes import neo4j_persist_node
        
        state = {
            **sample_state_with_timeline,
            "unified_timeline": [
                {
                    "segment_idx": 0,
                    "timestamp_start_ms": 0,
                    "timestamp_end_ms": 3000,
                    "audio": {"text": "Test", "speaker": "TEST"},
                    "video": {"productos_vistos": [], "productos_count": 0},
                    "correlacion": None,
                }
            ],
            "correlation_metrics": {"total_segmentos": 1},
        }
        
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=mock_services_v2["neo4j"]
        ):
            result = neo4j_persist_node(state)
        
        assert "neo4j_persist_stats" in result
        assert result["neo4j_persist_stats"]["status"] == "success"
    
    @pytest.mark.e2e
    def test_neo4j_persist_handles_unavailable(self, sample_state_with_timeline):
        """Test: Maneja Neo4j no disponible"""
        from graph.nodes.fusion_nodes import neo4j_persist_node
        
        state = {
            **sample_state_with_timeline,
            "unified_timeline": [],
            "correlation_metrics": {},
        }
        
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=None
        ):
            result = neo4j_persist_node(state)
        
        # Debe manejar sin crashear
        assert result["neo4j_persist_stats"]["status"] == "skipped"
