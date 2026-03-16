"""
Tests para los nodos de video

Verifica el procesamiento de video: descarga, extracción de frames,
detección de productos y acciones.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import os


# ============================================================================
# TESTS UNITARIOS - VIDEO DOWNLOAD NODE
# ============================================================================

class TestVideoDownloadNode:
    """Tests para el nodo video_download_node"""
    
    @pytest.mark.unit
    def test_video_download_node_success(
        self, sample_initial_state, mock_minio_service, tmp_path
    ):
        """Test: Descarga video correctamente"""
        from graph.nodes.video_nodes import video_download_node
        
        # Mock MinIOService para retornar bytes de video
        mock_minio_service.download_file = MagicMock(return_value=b"fake video bytes")
        
        state = {
            **sample_initial_state,
            "video_path": "minio://bucket/video.mp4",
        }
        
        with patch(
            "graph.nodes.video_nodes.MinIOService",
            return_value=mock_minio_service
        ), patch.dict("os.environ", {"VIDEO_TEMP_DIR": str(tmp_path)}):
            result = video_download_node(state)
        
        assert "video_local_path" in result
        assert result["video_local_path"] is not None
        assert "video_info" in result
    
    @pytest.mark.unit
    def test_video_download_node_no_path(self, sample_initial_state):
        """Test: Maneja estado sin video_path"""
        from graph.nodes.video_nodes import video_download_node
        
        state = {
            **sample_initial_state,
            "video_path": None,
        }
        
        result = video_download_node(state)
        
        assert result["video_local_path"] is None
        assert "video_download_error" in result
    
    @pytest.mark.unit
    def test_video_download_node_error(
        self, sample_initial_state, tmp_path
    ):
        """Test: Maneja errores de descarga"""
        from graph.nodes.video_nodes import video_download_node
        
        mock_storage = MagicMock()
        mock_storage.download_file = MagicMock(side_effect=Exception("Download failed"))
        
        state = {
            **sample_initial_state,
            "video_path": "minio://bucket/video.mp4",
        }
        
        with patch(
            "graph.nodes.video_nodes.MinIOService",
            return_value=mock_storage
        ), patch.dict("os.environ", {"VIDEO_TEMP_DIR": str(tmp_path)}):
            result = video_download_node(state)
        
        assert result["video_local_path"] is None
        assert "video_download_error" in result


# ============================================================================
# TESTS UNITARIOS - FRAME EXTRACTION NODE
# ============================================================================

class TestFrameExtractionNode:
    """Tests para el nodo frame_extraction_node"""
    
    @pytest.mark.unit
    def test_frame_extraction_node_success(
        self, sample_initial_state, temp_video_file, tmp_path
    ):
        """Test: Extrae frames correctamente"""
        from graph.nodes.video_nodes import frame_extraction_node
        
        state = {
            **sample_initial_state,
            "video_local_path": temp_video_file,
        }
        
        # Mock subprocess.run para simular FFmpeg
        mock_result = MagicMock()
        mock_result.returncode = 0
        
        # Crear algunos frames de prueba
        frames_dir = tmp_path / f"frames_{sample_initial_state['session_id']}"
        frames_dir.mkdir(parents=True)
        for i in range(5):
            (frames_dir / f"frame_{i:04d}.jpg").touch()
        
        with patch(
            "subprocess.run",
            return_value=mock_result
        ), patch.dict("os.environ", {"VIDEO_TEMP_DIR": str(tmp_path)}):
            with patch("os.makedirs"), patch("os.listdir", return_value=[f"frame_{i:04d}.jpg" for i in range(5)]):
                result = frame_extraction_node(state)
        
        assert "frames" in result
        assert "frame_count" in result
    
    @pytest.mark.unit
    def test_frame_extraction_node_no_video(self, sample_initial_state):
        """Test: Maneja estado sin video"""
        from graph.nodes.video_nodes import frame_extraction_node
        
        state = {
            **sample_initial_state,
            "video_local_path": None,
        }
        
        result = frame_extraction_node(state)
        
        assert result["frames"] == []
        assert result["frame_count"] == 0
    
    @pytest.mark.unit
    def test_frame_extraction_node_ffmpeg_error(
        self, sample_initial_state, temp_video_file, tmp_path
    ):
        """Test: Maneja errores de FFmpeg"""
        from graph.nodes.video_nodes import frame_extraction_node
        import subprocess
        
        state = {
            **sample_initial_state,
            "video_local_path": temp_video_file,
        }
        
        with patch(
            "subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="ffmpeg", timeout=300)
        ), patch.dict("os.environ", {"VIDEO_TEMP_DIR": str(tmp_path)}):
            result = frame_extraction_node(state)
        
        assert result["frames"] == []
        assert "frame_extraction_error" in result


# ============================================================================
# TESTS UNITARIOS - PRODUCT DETECTION NODE
# ============================================================================

class TestProductDetectionNode:
    """Tests para el nodo product_detection_node"""
    
    @pytest.mark.unit
    def test_product_detection_node_success(
        self, sample_initial_state, temp_frames_dir, mock_llava_client
    ):
        """Test: Detecta productos correctamente"""
        from graph.nodes.video_nodes import product_detection_node
        
        frames = [os.path.join(temp_frames_dir, f"frame_{i:04d}.jpg") for i in range(5)]
        
        state = {
            **sample_initial_state,
            "frames": frames,
        }
        
        with patch(
            "graph.nodes.video_nodes.get_llava_client",
            return_value=mock_llava_client
        ):
            result = product_detection_node(state)
        
        assert "video_products_raw" in result
        assert "product_detection_stats" in result
    
    @pytest.mark.unit
    def test_product_detection_node_no_frames(self, sample_initial_state):
        """Test: Maneja estado sin frames"""
        from graph.nodes.video_nodes import product_detection_node
        
        state = {
            **sample_initial_state,
            "frames": [],
        }
        
        result = product_detection_node(state)
        
        assert result["video_products_raw"] == []
    
    @pytest.mark.unit
    def test_product_detection_node_samples_frames(
        self, sample_initial_state, mock_llava_client, tmp_path
    ):
        """Test: Muestrea frames cuando hay muchos"""
        from graph.nodes.video_nodes import product_detection_node
        
        # Crear 100 frames
        frames = []
        for i in range(100):
            frame_path = tmp_path / f"frame_{i:04d}.jpg"
            frame_path.touch()
            frames.append(str(frame_path))
        
        state = {
            **sample_initial_state,
            "frames": frames,
        }
        
        with patch(
            "graph.nodes.video_nodes.get_llava_client",
            return_value=mock_llava_client
        ), patch.dict("os.environ", {"MAX_FRAMES_TO_ANALYZE": "30"}):
            result = product_detection_node(state)
        
        # Verificar que no se analizaron todos los frames
        stats = result.get("product_detection_stats", {})
        assert stats.get("frames_analyzed", 0) <= 30


# ============================================================================
# TESTS UNITARIOS - ACTION DETECTION NODE
# ============================================================================

class TestActionDetectionNode:
    """Tests para el nodo action_detection_node"""
    
    @pytest.mark.unit
    def test_action_detection_node_success(
        self, sample_initial_state, temp_frames_dir, mock_llava_client
    ):
        """Test: Detecta acciones correctamente"""
        from graph.nodes.video_nodes import action_detection_node
        
        frames = [os.path.join(temp_frames_dir, f"frame_{i:04d}.jpg") for i in range(5)]
        
        state = {
            **sample_initial_state,
            "frames": frames,
            "video_products_raw": [
                {"name": "Test Product", "frame_index": 2},
            ],
        }
        
        with patch(
            "graph.nodes.video_nodes.get_llava_client",
            return_value=mock_llava_client
        ):
            result = action_detection_node(state)
        
        assert "video_actions_raw" in result
        assert "video_analysis" in result
    
    @pytest.mark.unit
    def test_action_detection_node_focuses_on_product_frames(
        self, sample_initial_state, mock_llava_client, tmp_path
    ):
        """Test: Analiza frames cercanos a productos detectados"""
        from graph.nodes.video_nodes import action_detection_node
        
        # Crear frames
        frames = []
        for i in range(20):
            frame_path = tmp_path / f"frame_{i:04d}.jpg"
            frame_path.touch()
            frames.append(str(frame_path))
        
        state = {
            **sample_initial_state,
            "frames": frames,
            "video_products_raw": [
                {"name": "Product A", "frame_index": 5},
                {"name": "Product B", "frame_index": 15},
            ],
        }
        
        call_count = 0
        def count_calls(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return mock_llava_client.analyze_image(*args, **kwargs)
        
        mock_llava_client.analyze_image = count_calls
        
        with patch(
            "graph.nodes.video_nodes.get_llava_client",
            return_value=mock_llava_client
        ):
            result = action_detection_node(state)
        
        # Debería analizar frames cercanos a los productos (5 y 15)
        # Con ventana de 5, serían frames alrededor de esos índices


# ============================================================================
# TESTS UNITARIOS - CONSOLIDATE PRODUCTS
# ============================================================================

class TestConsolidateProducts:
    """Tests para la función consolidate_products"""
    
    @pytest.mark.unit
    def test_consolidate_products_groups_by_name(self):
        """Test: Agrupa productos por nombre similar"""
        from graph.nodes.video_nodes import consolidate_products
        
        raw_products = [
            {"name": "Paracetamol", "category": "medicamento", "timestamp": 0, "location": "counter"},
            {"name": "paracetamol", "category": "medicamento", "timestamp": 5, "location": "mano_cliente"},
            {"name": "PARACETAMOL", "category": "medicamento", "timestamp": 10, "location": "counter"},
            {"name": "Agua", "category": "bebida", "timestamp": 3, "location": "estante"},
        ]
        
        result = consolidate_products(raw_products)
        
        # Debe haber 2 productos únicos
        assert len(result) == 2
        
        # Paracetamol debe tener 3 apariciones
        paracetamol = next(p for p in result if "paracetamol" in p["nombre"].lower())
        assert paracetamol["apariciones"] == 3
    
    @pytest.mark.unit
    def test_consolidate_products_tracks_locations(self):
        """Test: Rastrea ubicaciones correctamente"""
        from graph.nodes.video_nodes import consolidate_products
        
        raw_products = [
            {"name": "Producto", "timestamp": 0, "location": "counter"},
            {"name": "Producto", "timestamp": 5, "location": "mano_cliente"},
            {"name": "Producto", "timestamp": 10, "location": "mano_asesor"},
        ]
        
        result = consolidate_products(raw_products)
        
        assert len(result) == 1
        product = result[0]
        
        assert "counter" in product["ubicaciones_detectadas"]
        assert product["tomado_por_cliente"] is True
    
    @pytest.mark.unit
    def test_consolidate_products_empty_list(self):
        """Test: Maneja lista vacía"""
        from graph.nodes.video_nodes import consolidate_products
        
        result = consolidate_products([])
        
        assert result == []


# ============================================================================
# TESTS UNITARIOS - VIDEO CLEANUP NODE
# ============================================================================

class TestVideoCleanupNode:
    """Tests para el nodo video_cleanup_node"""
    
    @pytest.mark.unit
    def test_video_cleanup_node_removes_directory(
        self, sample_initial_state, tmp_path
    ):
        """Test: Elimina directorio temporal"""
        from graph.nodes.video_nodes import video_cleanup_node
        
        # Crear directorio temporal
        session_dir = tmp_path / sample_initial_state["session_id"]
        session_dir.mkdir()
        (session_dir / "video.mp4").touch()
        (session_dir / "frames").mkdir()
        
        state = {
            **sample_initial_state,
            "video_session_dir": str(session_dir),
        }
        
        result = video_cleanup_node(state)
        
        assert result["video_cleanup_completed"] is True
        assert not session_dir.exists()
    
    @pytest.mark.unit
    def test_video_cleanup_node_handles_missing_directory(
        self, sample_initial_state
    ):
        """Test: Maneja directorio inexistente"""
        from graph.nodes.video_nodes import video_cleanup_node
        
        state = {
            **sample_initial_state,
            "video_session_dir": "/nonexistent/path",
        }
        
        result = video_cleanup_node(state)
        
        # No debe fallar
        assert "video_cleanup_completed" in result


# ============================================================================
# TESTS UNITARIOS - CONDITIONAL FUNCTIONS
# ============================================================================

class TestConditionalFunctions:
    """Tests para funciones condicionales del grafo"""
    
    @pytest.mark.unit
    def test_should_process_video_with_path(self, sample_initial_state):
        """Test: Retorna True cuando hay video_path"""
        from graph.nodes.video_nodes import should_process_video
        
        result = should_process_video(sample_initial_state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_should_process_video_counter_station(self, sample_initial_state):
        """Test: Retorna True para counter_station"""
        from graph.nodes.video_nodes import should_process_video
        
        state = {
            **sample_initial_state,
            "video_path": None,
            "session_type": "counter_station",
        }
        
        result = should_process_video(state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_has_frames_true(self, sample_initial_state):
        """Test: Retorna True cuando hay frames"""
        from graph.nodes.video_nodes import has_frames
        
        state = {
            **sample_initial_state,
            "frames": ["/path/frame_001.jpg", "/path/frame_002.jpg"],
        }
        
        result = has_frames(state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_has_frames_false(self, sample_initial_state):
        """Test: Retorna False cuando no hay frames"""
        from graph.nodes.video_nodes import has_frames
        
        state = {
            **sample_initial_state,
            "frames": [],
        }
        
        result = has_frames(state)
        
        assert result is False

