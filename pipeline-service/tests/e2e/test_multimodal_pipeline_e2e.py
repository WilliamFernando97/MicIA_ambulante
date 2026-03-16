"""
Tests E2E para Pipeline Multimodal Completo

ACTUALIZADO: Usa nueva arquitectura con timestamping y mocks correctos.

Verifica el flujo completo desde la recepción de frames hasta
el timeline unificado persistido.

Flujo E2E:
1. Receive Frames → 2. YOLO Detection → 3. CLIP Embedding →
4. Product Match (Milvus) → 5. Gemini Context →
6. Timestamping (con audio) → 7. Final Consolidation →
8. Neo4j Persist

FASE 6: Testing & QA (Actualizado para nueva arquitectura)
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import os
import sys
from datetime import datetime


# ============================================================================
# FIXTURES E2E
# ============================================================================

@pytest.fixture
def full_session_state():
    """Estado completo de una sesión para test E2E"""
    return {
        "session_id": "e2e_sess_20260126_test",
        "location_id": "farmacia_e2e_test",
        "session_type": "counter_station",
        "sync_timestamp": 1737900000000,
        "status": "pending",
        "current_stage": "initialized",
        "errors": [],
        "warnings": [],
        
        # Audio disponible
        "transcription_segments": [
            {
                "start": 0.5,
                "end": 3.0,
                "text": "Buenos días, bienvenido a la farmacia.",
                "speaker": "EMPLEADO",
            },
            {
                "start": 3.0,
                "end": 6.0,
                "text": "Hola, necesito paracetamol para el dolor de cabeza.",
                "speaker": "CLIENTE",
            },
            {
                "start": 6.0,
                "end": 9.0,
                "text": "Claro, aquí tiene el paracetamol de 500mg.",
                "speaker": "EMPLEADO",
            },
            {
                "start": 9.0,
                "end": 11.0,
                "text": "Gracias, también quiero una botella de agua.",
                "speaker": "CLIENTE",
            },
        ],
        "transcription": "Buenos días... (full transcription)",
        "audio_analysis": {
            "transcription_available": True,
            "productos": {"productos_mencionados": [{"nombre": "Paracetamol 500mg"}]},
        },
        
        # Frames disponibles (se llenará en test)
        "frames_data": [],
    }


@pytest.fixture
def e2e_mocks():
    """Todos los mocks necesarios para E2E"""
    mocks = {}
    
    # MinIO Service
    minio_mock = MagicMock()
    minio_mock.is_connected.return_value = True
    minio_mock.download_session_frames.return_value = []
    mocks["minio"] = minio_mock
    
    # CLIP Service
    clip_mock = MagicMock()
    clip_mock.is_loaded.return_value = True
    clip_mock.get_image_embedding_from_crop.return_value = [0.01 * i for i in range(512)]
    mocks["clip"] = clip_mock
    
    # Milvus Client
    milvus_mock = MagicMock()
    milvus_mock.is_connected.return_value = True
    milvus_mock.search_products.return_value = [
        {
            "sku": "SKU-PARA-500",
            "nombre": "Paracetamol 500mg",
            "categoria": "analgesicos",
            "precio": 2.50,
            "similarity_score": 0.89,
        }
    ]
    mocks["milvus"] = milvus_mock
    
    # Gemini Client
    gemini_mock = MagicMock()
    gemini_mock._initialized = True
    gemini_mock.analyze_pharmacy_frame.return_value = MagicMock(
        success=True,
        content="Farmacia con cliente en mostrador",
        parsed_json={"scene_type": "pharmacy", "interaction_type": "compra"},
        tokens_used=100,
        error=None,
    )
    mocks["gemini"] = gemini_mock
    
    # Neo4j Service
    neo4j_mock = MagicMock()
    neo4j_mock.is_connected.return_value = True
    neo4j_mock.connect.return_value = True
    neo4j_mock.create_session_node.return_value = "neo4j-e2e-node-id"
    neo4j_mock.persist_unified_timeline.return_value = {
        "segments_created": 4,
        "seen_relations": 2,
        "heard_relations": 1,
        "match_confirmed_relations": 2,
    }
    mocks["neo4j"] = neo4j_mock
    
    # YOLO Model Mock (simulando ultralytics.YOLO)
    def create_yolo_mock():
        mock_box = MagicMock()
        mock_box.cls = [MagicMock(__getitem__=lambda s, i: 39)]
        mock_box.conf = [MagicMock(__getitem__=lambda s, i: 0.85)]
        mock_box.xyxy = [MagicMock(tolist=lambda: [100, 150, 200, 350])]
        
        mock_result = MagicMock()
        mock_result.boxes = [mock_box]
        mock_result.names = {39: "bottle", 0: "person"}
        
        yolo_instance = MagicMock()
        yolo_instance.return_value = [mock_result]
        return yolo_instance
    
    mocks["yolo"] = create_yolo_mock()
    
    return mocks


# ============================================================================
# TESTS E2E - PIPELINE COMPLETO
# ============================================================================

class TestMultimodalPipelineE2E:
    """Tests E2E del pipeline multimodal completo"""
    
    @pytest.mark.e2e
    @pytest.mark.slow
    def test_full_pipeline_audio_video_success(
        self, full_session_state, e2e_mocks, tmp_path
    ):
        """Test E2E: Pipeline completo con audio y video"""
        from graph.nodes.video_nodes import (
            receive_frames_node,
            yolo_detection_node,
            clip_embedding_node,
            product_match_node,
            gemini_context_node,
        )
        from graph.nodes.fusion_nodes import (
            timestamping_node,
            final_consolidation_node,
            neo4j_persist_node,
        )
        
        # Crear frames de prueba
        frames_dir = tmp_path / "frames"
        frames_dir.mkdir()
        
        jpeg_header = (
            b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            b"\xff\xd9"
        )
        
        frames_data = []
        for i in range(5):
            frame_path = frames_dir / f"frame_{i:04d}.jpg"
            frame_path.write_bytes(jpeg_header)
            frames_data.append({
                "path": str(frame_path),
                "timestamp": (i + 1) * 2000,
            })
        
        state = {
            **full_session_state,
            "frames_data": frames_data,
        }
        
        # ================================================================
        # PASO 1: Receive Frames
        # ================================================================
        state = receive_frames_node(state)
        
        assert state["frames_count"] == 5
        assert len(state["frames"]) == 5
        
        # ================================================================
        # PASO 2: YOLO Detection (mock ultralytics import)
        # ================================================================
        # Simular que YOLO no está instalado - el nodo debe manejarlo
        state = yolo_detection_node(state)
        
        # YOLO puede retornar vacío si ultralytics no está instalado
        assert "yolo_detections" in state
        
        # ================================================================
        # PASO 3: CLIP Embedding
        # ================================================================
        with patch(
            "graph.nodes.video_nodes._get_clip_service",
            return_value=e2e_mocks["clip"]
        ):
            state = clip_embedding_node(state)
        
        assert "clip_embeddings" in state
        
        # ================================================================
        # PASO 4: Product Match (Milvus)
        # ================================================================
        with patch(
            "graph.nodes.video_nodes._get_milvus_client",
            return_value=e2e_mocks["milvus"]
        ):
            state = product_match_node(state)
        
        assert "detected_products" in state
        
        # ================================================================
        # PASO 5: Gemini Context
        # ================================================================
        with patch(
            "graph.nodes.video_nodes._get_gemini_client",
            return_value=e2e_mocks["gemini"]
        ):
            state = gemini_context_node(state)
        
        assert "gemini_analysis" in state
        
        # ================================================================
        # PASO 6: Timestamping (CRÍTICO)
        # ================================================================
        state = timestamping_node(state)
        
        assert "unified_timeline" in state
        assert "correlation_metrics" in state
        assert "timestamping_stats" in state
        
        timeline = state["unified_timeline"]
        assert len(timeline) == 4  # 4 segmentos de audio
        
        # Verificar estructura del timeline
        for entry in timeline:
            assert "segment_idx" in entry
            assert "timestamp_start_ms" in entry
            assert "audio" in entry
            assert "video" in entry
        
        metrics = state["correlation_metrics"]
        assert metrics["total_segmentos"] == 4
        
        # ================================================================
        # PASO 7: Final Consolidation
        # ================================================================
        state = final_consolidation_node(state)
        
        assert "final_analysis" in state
        final = state["final_analysis"]
        
        assert final["session_id"] == full_session_state["session_id"]
        assert final["version"] == "2.0"
        assert "unified_timeline" in final
        assert "correlation_metrics" in final
        
        # ================================================================
        # PASO 8: Neo4j Persist
        # ================================================================
        with patch(
            "graph.nodes.fusion_nodes._get_neo4j_service",
            return_value=e2e_mocks["neo4j"]
        ):
            state = neo4j_persist_node(state)
        
        assert state["neo4j_persist_stats"]["status"] == "success"
        assert state["neo4j_node_id"] == "neo4j-e2e-node-id"
        
        # ================================================================
        # VERIFICACIONES FINALES
        # ================================================================
        required_fields = [
            "session_id",
            "frames",
            "unified_timeline",
            "correlation_metrics",
            "final_analysis",
            "neo4j_node_id",
        ]
        
        for field in required_fields:
            assert field in state, f"Missing field: {field}"
    
    @pytest.mark.e2e
    @pytest.mark.slow
    def test_pipeline_video_only(self, full_session_state, e2e_mocks, tmp_path):
        """Test E2E: Pipeline solo con video (sin audio)"""
        from graph.nodes.video_nodes import (
            receive_frames_node,
            clip_embedding_node,
            product_match_node,
        )
        from graph.nodes.fusion_nodes import (
            timestamping_node,
            final_consolidation_node,
        )
        
        # Crear frames
        frames_dir = tmp_path / "frames"
        frames_dir.mkdir()
        
        frames_data = []
        for i in range(3):
            frame_path = frames_dir / f"frame_{i:04d}.jpg"
            frame_path.write_bytes(b"\xff\xd8\xff\xd9")
            frames_data.append({
                "path": str(frame_path),
                "timestamp": (i + 1) * 2000,
            })
        
        state = {
            **full_session_state,
            "frames_data": frames_data,
            "transcription_segments": [],  # Sin audio
            "transcription": None,
            "audio_analysis": {},
        }
        
        # Ejecutar pipeline de video
        state = receive_frames_node(state)
        
        # Simular productos detectados (sin YOLO real)
        state["detected_products"] = [
            {"sku": "SKU-001", "nombre": "Producto Test", "timestamp": 2000}
        ]
        
        # Timestamping solo video
        state = timestamping_node(state)
        
        assert "unified_timeline" in state
        timeline = state["unified_timeline"]
        
        # Timeline debe existir aunque no haya audio
        assert len(timeline) > 0
        
        # Cada entrada debe tener audio=None (video-only)
        for entry in timeline:
            assert entry["audio"] is None
        
        # Consolidación
        state = final_consolidation_node(state)
        
        assert state["final_analysis"]["audio_summary"]["transcription_available"] == False
    
    @pytest.mark.e2e
    @pytest.mark.slow
    def test_pipeline_audio_only(self, full_session_state, e2e_mocks):
        """Test E2E: Pipeline solo con audio (sin video)"""
        from graph.nodes.fusion_nodes import (
            timestamping_node,
            final_consolidation_node,
        )
        
        state = {
            **full_session_state,
            "frames_data": [],
            "frames": [],
            "detected_products": [],
            "gemini_analysis": [],
        }
        
        # Timestamping solo audio
        state = timestamping_node(state)
        
        assert "unified_timeline" in state
        timeline = state["unified_timeline"]
        
        # Timeline basado en segmentos de audio
        assert len(timeline) == 4
        
        for entry in timeline:
            assert entry["audio"] is not None
            assert entry["audio"]["text"] != ""
            assert entry["video"]["productos_count"] == 0
            assert entry["correlacion"] is None
        
        # Consolidación
        state = final_consolidation_node(state)
        
        assert state["final_analysis"]["audio_summary"]["transcription_available"] == True
        assert state["final_analysis"]["video_summary"]["products_detected"] == 0
    
    @pytest.mark.e2e
    def test_pipeline_handles_errors_gracefully(self, full_session_state, tmp_path):
        """Test E2E: Pipeline maneja errores sin crashear"""
        from graph.nodes.video_nodes import (
            receive_frames_node,
            yolo_detection_node,
            clip_embedding_node,
            product_match_node,
        )
        from graph.nodes.fusion_nodes import timestamping_node
        
        # Crear frames
        frames_dir = tmp_path / "frames"
        frames_dir.mkdir()
        
        for i in range(2):
            frame_path = frames_dir / f"frame_{i:04d}.jpg"
            frame_path.write_bytes(b"\xff\xd8\xff\xd9")
        
        state = {
            **full_session_state,
            "frames_data": [
                {"path": str(frames_dir / "frame_0000.jpg"), "timestamp": 1000},
                {"path": str(frames_dir / "frame_0001.jpg"), "timestamp": 2000},
            ],
        }
        
        # Ejecutar receive_frames
        state = receive_frames_node(state)
        
        # YOLO puede fallar (ultralytics no instalado)
        state = yolo_detection_node(state)
        assert "yolo_detections" in state  # Vacío pero no crashea
        
        # CLIP sin servicio
        with patch("graph.nodes.video_nodes._get_clip_service", return_value=None):
            state = clip_embedding_node(state)
        
        # Milvus sin conexión
        with patch("graph.nodes.video_nodes._get_milvus_client", return_value=None):
            state = product_match_node(state)
        
        # Timestamping aún debe funcionar
        state = timestamping_node(state)
        
        # Pipeline no debe crashear
        assert "unified_timeline" in state
        assert "correlation_metrics" in state


# ============================================================================
# TESTS E2E - CASOS EDGE
# ============================================================================

class TestEdgeCases:
    """Tests E2E para casos edge"""
    
    @pytest.mark.e2e
    def test_empty_session(self):
        """Test E2E: Sesión completamente vacía"""
        from graph.nodes.fusion_nodes import timestamping_node, final_consolidation_node
        
        state = {
            "session_id": "empty_session",
            "frames_data": [],
            "frames": [],
            "transcription_segments": [],
            "detected_products": [],
            "gemini_analysis": [],
            "errors": [],
        }
        
        state = timestamping_node(state)
        assert state["unified_timeline"] == []
        
        state = final_consolidation_node(state)
        assert state["final_analysis"]["unified_timeline"] == []
    
    @pytest.mark.e2e
    def test_very_long_session(self, full_session_state, e2e_mocks, tmp_path):
        """Test E2E: Sesión con muchos segmentos"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        # Crear 100 segmentos de audio
        segments = []
        for i in range(100):
            segments.append({
                "start": i * 2.0,
                "end": (i + 1) * 2.0,
                "text": f"Segmento de prueba número {i}",
                "speaker": "CLIENTE" if i % 2 == 0 else "EMPLEADO",
            })
        
        # Crear productos para cada 5to segmento
        products = []
        for i in range(0, 100, 5):
            products.append({
                "sku": f"SKU-{i:03d}",
                "nombre": f"Producto {i}",
                "categoria": "test",
                "timestamp": i * 2000 + 500,
            })
        
        state = {
            **full_session_state,
            "transcription_segments": segments,
            "detected_products": products,
            "gemini_analysis": [],
        }
        
        state = timestamping_node(state)
        
        assert len(state["unified_timeline"]) == 100
        assert state["correlation_metrics"]["total_segmentos"] == 100
    
    @pytest.mark.e2e
    def test_unicode_content(self, full_session_state):
        """Test E2E: Contenido con caracteres especiales"""
        from graph.nodes.fusion_nodes import timestamping_node
        
        state = {
            **full_session_state,
            "transcription_segments": [
                {
                    "start": 0.0,
                    "end": 3.0,
                    "text": "Hola, ¿cómo está? Necesito ibuprofén con más ácido fólico.",
                    "speaker": "CLIENTE",
                },
            ],
            "detected_products": [
                {
                    "sku": "SKU-IBU-400",
                    "nombre": "Ibuprofén 400mg",
                    "categoria": "analgésicos",
                    "timestamp": 1500,
                },
            ],
            "gemini_analysis": [],
        }
        
        state = timestamping_node(state)
        
        # Debe manejar caracteres especiales sin errores
        assert len(state["unified_timeline"]) == 1
        assert "ibuprofén" in state["unified_timeline"][0]["audio"]["text"]
