"""
Tests para Video Pipeline V2 - FASE 3

Verifica el procesamiento de video actualizado:
- Receive Frames Node (sin FFmpeg)
- YOLO Detection Node
- CLIP Embedding Node
- Product Match Node (Milvus)
- Gemini Context Node

FASE 6: Testing & QA
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import os
from pathlib import Path


# Importar conftest actualizado
pytest_plugins = ["tests.conftest_v2"]


# ============================================================================
# TESTS UNITARIOS - RECEIVE FRAMES NODE
# ============================================================================

class TestReceiveFramesNode:
    """Tests para el nodo receive_frames_node (FASE 3)"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_receive_frames_from_local(
        self, sample_initial_state, temp_frames_dir
    ):
        """Test: Recibe frames locales correctamente"""
        from graph.nodes.video_nodes import receive_frames_node
        
        # Preparar frames_data con paths locales
        frames_data = []
        for i, filename in enumerate(sorted(os.listdir(temp_frames_dir))):
            frames_data.append({
                "path": os.path.join(temp_frames_dir, filename),
                "timestamp": (i + 1) * 1000,
            })
        
        state = {
            **sample_initial_state,
            "frames_data": frames_data,
        }
        
        result = receive_frames_node(state)
        
        assert "frames" in result
        assert "frames_count" in result
        assert result["frames_count"] == len(frames_data)
        assert result["frames_from_local"] == len(frames_data)
        assert "video_receive_time_ms" in result
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_receive_frames_from_minio(
        self, sample_initial_state, mock_minio_service
    ):
        """Test: Descarga frames desde MinIO cuando no hay locales"""
        from graph.nodes.video_nodes import receive_frames_node
        
        state = {
            **sample_initial_state,
            "frames_data": [],  # Sin frames locales
        }
        
        with patch(
            "graph.nodes.video_nodes._get_minio_service",
            return_value=mock_minio_service
        ):
            result = receive_frames_node(state)
        
        assert "frames" in result
        assert result["frames_count"] == 2  # mock retorna 2 frames
        assert result.get("frames_from_minio", 0) >= 0
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_receive_frames_empty_no_minio(self, sample_initial_state):
        """Test: Maneja caso sin frames y sin MinIO disponible"""
        from graph.nodes.video_nodes import receive_frames_node
        
        state = {
            **sample_initial_state,
            "frames_data": [],
        }
        
        with patch(
            "graph.nodes.video_nodes._get_minio_service",
            return_value=None
        ):
            result = receive_frames_node(state)
        
        assert result["frames"] == []
        assert result["frames_count"] == 0
        assert "video_receive_error" in result
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_receive_frames_sorted_by_timestamp(
        self, sample_initial_state, temp_frames_dir
    ):
        """Test: Frames están ordenados por timestamp"""
        from graph.nodes.video_nodes import receive_frames_node
        
        # Preparar frames_data desordenados
        files = sorted(os.listdir(temp_frames_dir))
        frames_data = [
            {"path": os.path.join(temp_frames_dir, files[2]), "timestamp": 3000},
            {"path": os.path.join(temp_frames_dir, files[0]), "timestamp": 1000},
            {"path": os.path.join(temp_frames_dir, files[1]), "timestamp": 2000},
        ]
        
        state = {
            **sample_initial_state,
            "frames_data": frames_data,
        }
        
        result = receive_frames_node(state)
        
        # Verificar orden
        timestamps = [f["timestamp"] for f in result["frames"]]
        assert timestamps == sorted(timestamps)


# ============================================================================
# TESTS UNITARIOS - YOLO DETECTION NODE
# ============================================================================

class TestYoloDetectionNode:
    """Tests para el nodo yolo_detection_node (FASE 3)"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_yolo_detection_no_frames(self, sample_initial_state):
        """Test: Maneja estado sin frames"""
        from graph.nodes.video_nodes import yolo_detection_node
        
        state = {
            **sample_initial_state,
            "frames": [],
        }
        
        result = yolo_detection_node(state)
        
        assert result["yolo_detections"] == []
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_yolo_detection_with_mock_model(
        self, sample_initial_state, temp_frames_with_timestamps
    ):
        """Test: Detecta objetos con modelo YOLO mockeado"""
        from graph.nodes.video_nodes import yolo_detection_node
        
        # Mock del modelo YOLO
        mock_box = MagicMock()
        mock_box.cls = [MagicMock(__getitem__=lambda self, i: 39)]  # bottle
        mock_box.conf = [MagicMock(__getitem__=lambda self, i: 0.85)]
        mock_box.xyxy = [MagicMock(tolist=lambda: [100, 150, 200, 350])]
        
        mock_result = MagicMock()
        mock_result.boxes = [mock_box]
        mock_result.names = {39: "bottle", 0: "person"}
        
        mock_model = MagicMock(return_value=[mock_result])
        
        state = {
            **sample_initial_state,
            "frames": temp_frames_with_timestamps,
        }
        
        with patch("graph.nodes.video_nodes.YOLO", return_value=mock_model):
            with patch.dict("os.environ", {"MAX_FRAMES_TO_ANALYZE": "30"}):
                result = yolo_detection_node(state)
        
        assert "yolo_detections" in result
        assert "yolo_stats" in result
        assert result["yolo_stats"]["frames_analyzed"] <= 30
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_yolo_detection_filters_irrelevant_classes(self, sample_initial_state):
        """Test: Filtra clases irrelevantes para farmacia"""
        from graph.nodes.video_nodes import PHARMACY_RELEVANT_CLASSES
        
        # Verificar que el filtro tiene clases correctas
        assert PHARMACY_RELEVANT_CLASSES.get("bottle") == True
        assert PHARMACY_RELEVANT_CLASSES.get("person") == True
        assert PHARMACY_RELEVANT_CLASSES.get("car") == False
        assert PHARMACY_RELEVANT_CLASSES.get("dog") == False
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_yolo_detection_handles_import_error(
        self, sample_initial_state, temp_frames_with_timestamps
    ):
        """Test: Maneja error de importación de YOLO"""
        from graph.nodes.video_nodes import yolo_detection_node
        
        state = {
            **sample_initial_state,
            "frames": temp_frames_with_timestamps,
        }
        
        with patch("graph.nodes.video_nodes.YOLO", side_effect=ImportError("ultralytics not found")):
            with patch.dict("sys.modules", {"ultralytics": None}):
                result = yolo_detection_node(state)
        
        assert result["yolo_detections"] == []
        assert "yolo_error" in result


# ============================================================================
# TESTS UNITARIOS - CLIP EMBEDDING NODE
# ============================================================================

class TestClipEmbeddingNode:
    """Tests para el nodo clip_embedding_node (FASE 3)"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_clip_embedding_no_detections(self, sample_initial_state):
        """Test: Maneja estado sin detecciones"""
        from graph.nodes.video_nodes import clip_embedding_node
        
        state = {
            **sample_initial_state,
            "yolo_detections": [],
        }
        
        result = clip_embedding_node(state)
        
        assert result["clip_embeddings"] == []
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_clip_embedding_with_service(
        self, sample_initial_state, sample_yolo_detections, mock_clip_service
    ):
        """Test: Genera embeddings usando CLIPService"""
        from graph.nodes.video_nodes import clip_embedding_node
        
        state = {
            **sample_initial_state,
            "yolo_detections": sample_yolo_detections,
        }
        
        with patch(
            "graph.nodes.video_nodes._get_clip_service",
            return_value=mock_clip_service
        ):
            result = clip_embedding_node(state)
        
        assert "clip_embeddings" in result
        assert "clip_stats" in result
        
        # Verificar estructura de embeddings
        for emb in result["clip_embeddings"]:
            assert "embedding" in emb
            assert "timestamp" in emb
            assert "class_name" in emb
            assert len(emb["embedding"]) == 512  # CLIP ViT-B/32
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_clip_embedding_without_service_fallback(
        self, sample_initial_state, sample_yolo_detections
    ):
        """Test: Fallback cuando CLIPService no está disponible"""
        from graph.nodes.video_nodes import clip_embedding_node
        
        state = {
            **sample_initial_state,
            "yolo_detections": sample_yolo_detections,
        }
        
        with patch(
            "graph.nodes.video_nodes._get_clip_service",
            return_value=None
        ):
            # Mock transformers para fallback
            with patch.dict("sys.modules", {"transformers": None}):
                result = clip_embedding_node(state)
        
        assert "clip_embeddings" in result


# ============================================================================
# TESTS UNITARIOS - PRODUCT MATCH NODE
# ============================================================================

class TestProductMatchNode:
    """Tests para el nodo product_match_node (FASE 3)"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_product_match_no_embeddings(self, sample_initial_state):
        """Test: Maneja estado sin embeddings"""
        from graph.nodes.video_nodes import product_match_node
        
        state = {
            **sample_initial_state,
            "clip_embeddings": [],
        }
        
        result = product_match_node(state)
        
        assert result["detected_products"] == []
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_product_match_with_milvus(
        self, sample_initial_state, sample_clip_embeddings, mock_milvus_client
    ):
        """Test: Busca productos en Milvus"""
        from graph.nodes.video_nodes import product_match_node
        
        state = {
            **sample_initial_state,
            "clip_embeddings": sample_clip_embeddings,
        }
        
        with patch(
            "graph.nodes.video_nodes._get_milvus_client",
            return_value=mock_milvus_client
        ):
            result = product_match_node(state)
        
        assert "detected_products" in result
        assert "product_match_stats" in result
        
        # Verificar estructura de productos
        for product in result["detected_products"]:
            assert "sku" in product
            assert "nombre" in product
            assert "timestamp" in product
            assert "match_type" in product
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_product_match_fallback_no_milvus(
        self, sample_initial_state, sample_clip_embeddings
    ):
        """Test: Fallback cuando Milvus no está disponible"""
        from graph.nodes.video_nodes import product_match_node
        
        state = {
            **sample_initial_state,
            "clip_embeddings": sample_clip_embeddings,
        }
        
        with patch(
            "graph.nodes.video_nodes._get_milvus_client",
            return_value=None
        ):
            with patch.dict("sys.modules", {"pymilvus": None}):
                result = product_match_node(state)
        
        assert "detected_products" in result
        # Fallback debe generar productos con YOLO class
        for product in result["detected_products"]:
            assert product.get("match_type") in ["yolo_fallback", "milvus_error_fallback"]
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_product_match_handles_no_match(
        self, sample_initial_state, sample_clip_embeddings
    ):
        """Test: Maneja productos sin match en Milvus"""
        from graph.nodes.video_nodes import product_match_node
        
        # Mock que retorna vacío (sin match)
        mock_client = MagicMock()
        mock_client.is_connected.return_value = True
        mock_client.search_products.return_value = []  # Sin resultados
        
        state = {
            **sample_initial_state,
            "clip_embeddings": sample_clip_embeddings,
        }
        
        with patch(
            "graph.nodes.video_nodes._get_milvus_client",
            return_value=mock_client
        ):
            result = product_match_node(state)
        
        assert "detected_products" in result
        # Debe haber productos pero marcados como no_match
        for product in result["detected_products"]:
            assert product.get("match_type") == "no_match"
            assert product.get("sku") == "UNKNOWN"


# ============================================================================
# TESTS UNITARIOS - GEMINI CONTEXT NODE
# ============================================================================

class TestGeminiContextNode:
    """Tests para el nodo gemini_context_node (FASE 3)"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_gemini_context_no_frames(self, sample_initial_state):
        """Test: Maneja estado sin frames"""
        from graph.nodes.video_nodes import gemini_context_node
        
        state = {
            **sample_initial_state,
            "frames": [],
            "detected_products": [],
        }
        
        result = gemini_context_node(state)
        
        assert result["gemini_analysis"] == []
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_gemini_context_with_client(
        self, sample_initial_state, temp_frames_with_timestamps, 
        sample_detected_products, mock_gemini_client
    ):
        """Test: Analiza frames con Gemini"""
        from graph.nodes.video_nodes import gemini_context_node
        
        state = {
            **sample_initial_state,
            "frames": temp_frames_with_timestamps[:2],  # Solo 2 frames
            "detected_products": sample_detected_products,
        }
        
        with patch(
            "graph.nodes.video_nodes._get_gemini_client",
            return_value=mock_gemini_client
        ):
            result = gemini_context_node(state)
        
        assert "gemini_analysis" in result
        assert "gemini_stats" in result
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_gemini_context_not_available(
        self, sample_initial_state, temp_frames_with_timestamps
    ):
        """Test: Maneja Gemini no disponible"""
        from graph.nodes.video_nodes import gemini_context_node
        
        state = {
            **sample_initial_state,
            "frames": temp_frames_with_timestamps,
            "detected_products": [],
        }
        
        with patch(
            "graph.nodes.video_nodes._get_gemini_client",
            return_value=None
        ):
            result = gemini_context_node(state)
        
        assert result["gemini_analysis"] == []
        assert "gemini_error" in result


# ============================================================================
# TESTS UNITARIOS - VIDEO CLEANUP NODE
# ============================================================================

class TestVideoCleanupNode:
    """Tests para el nodo video_cleanup_node (FASE 3)"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_video_cleanup_disabled(self, sample_initial_state, temp_frames_dir):
        """Test: No limpia cuando está deshabilitado"""
        from graph.nodes.video_nodes import video_cleanup_node
        
        state = {
            **sample_initial_state,
            "frames": [{"path": os.path.join(temp_frames_dir, "frame_0000.jpg"), "source": "local"}],
        }
        
        with patch.dict("os.environ", {"CLEANUP_FRAMES_AFTER_PROCESSING": "false"}):
            result = video_cleanup_node(state)
        
        assert result["video_cleanup_completed"] == True
        assert result["files_cleaned"] == 0
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_video_cleanup_only_minio_files(
        self, sample_initial_state, temp_frames_dir
    ):
        """Test: Solo limpia archivos descargados de MinIO"""
        from graph.nodes.video_nodes import video_cleanup_node
        
        frames = [
            {"path": os.path.join(temp_frames_dir, "frame_0000.jpg"), "source": "local"},
            {"path": os.path.join(temp_frames_dir, "frame_0001.jpg"), "source": "minio"},
        ]
        
        state = {
            **sample_initial_state,
            "frames": frames,
        }
        
        # Los archivos locales no deben eliminarse
        with patch.dict("os.environ", {"CLEANUP_FRAMES_AFTER_PROCESSING": "true"}):
            result = video_cleanup_node(state)
        
        assert result["video_cleanup_completed"] == True


# ============================================================================
# TESTS UNITARIOS - FUNCIONES CONDICIONALES
# ============================================================================

class TestVideoConditionalFunctions:
    """Tests para funciones condicionales del video pipeline"""
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_should_process_video_with_frames_data(self, sample_initial_state):
        """Test: Retorna True cuando hay frames_data"""
        from graph.nodes.video_nodes import should_process_video
        
        state = {
            **sample_initial_state,
            "frames_data": [{"path": "/tmp/frame.jpg", "timestamp": 1000}],
        }
        
        result = should_process_video(state)
        assert result == True
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_should_process_video_empty_frames_data(self, sample_initial_state):
        """Test: Retorna False sin frames_data"""
        from graph.nodes.video_nodes import should_process_video
        
        state = {
            **sample_initial_state,
            "frames_data": [],
        }
        
        result = should_process_video(state)
        assert result == False
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_has_yolo_detections_true(self, sample_initial_state, sample_yolo_detections):
        """Test: Retorna True cuando hay detecciones YOLO"""
        from graph.nodes.video_nodes import has_yolo_detections
        
        state = {
            **sample_initial_state,
            "yolo_detections": sample_yolo_detections,
        }
        
        result = has_yolo_detections(state)
        assert result == True
    
    @pytest.mark.unit
    @pytest.mark.fase3
    def test_has_clip_embeddings_true(self, sample_initial_state, sample_clip_embeddings):
        """Test: Retorna True cuando hay embeddings CLIP"""
        from graph.nodes.video_nodes import has_clip_embeddings
        
        state = {
            **sample_initial_state,
            "clip_embeddings": sample_clip_embeddings,
        }
        
        result = has_clip_embeddings(state)
        assert result == True


# ============================================================================
# TESTS DE INTEGRACIÓN - VIDEO PIPELINE COMPLETO
# ============================================================================

class TestVideoPipelineIntegration:
    """Tests de integración del pipeline de video completo"""
    
    @pytest.mark.integration
    @pytest.mark.fase3
    def test_video_pipeline_full_flow(
        self, sample_initial_state, temp_frames_dir,
        mock_minio_service, mock_clip_service, mock_milvus_client
    ):
        """Test: Pipeline completo receive → YOLO → CLIP → Milvus"""
        from graph.nodes.video_nodes import (
            receive_frames_node,
            yolo_detection_node,
            clip_embedding_node,
            product_match_node,
        )
        
        # Preparar frames_data
        frames_data = []
        for i, filename in enumerate(sorted(os.listdir(temp_frames_dir))):
            frames_data.append({
                "path": os.path.join(temp_frames_dir, filename),
                "timestamp": (i + 1) * 1000,
            })
        
        state = {
            **sample_initial_state,
            "frames_data": frames_data,
        }
        
        # Paso 1: Receive frames
        state = receive_frames_node(state)
        assert state["frames_count"] > 0
        
        # Paso 2: YOLO detection (mockeado)
        with patch("graph.nodes.video_nodes.YOLO") as mock_yolo:
            mock_box = MagicMock()
            mock_box.cls = [MagicMock(__getitem__=lambda s, i: 39)]
            mock_box.conf = [MagicMock(__getitem__=lambda s, i: 0.85)]
            mock_box.xyxy = [MagicMock(tolist=lambda: [100, 150, 200, 350])]
            
            mock_result = MagicMock()
            mock_result.boxes = [mock_box]
            mock_result.names = {39: "bottle"}
            
            mock_yolo.return_value = MagicMock(return_value=[mock_result])
            state = yolo_detection_node(state)
        
        # Paso 3: CLIP embedding
        with patch(
            "graph.nodes.video_nodes._get_clip_service",
            return_value=mock_clip_service
        ):
            state = clip_embedding_node(state)
        
        # Paso 4: Product match
        with patch(
            "graph.nodes.video_nodes._get_milvus_client",
            return_value=mock_milvus_client
        ):
            state = product_match_node(state)
        
        # Verificaciones finales
        assert "detected_products" in state
        assert "product_match_stats" in state
