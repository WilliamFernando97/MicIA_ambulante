"""
Pytest fixtures for VLLM Processor Service tests.
"""

import pytest
import numpy as np
from PIL import Image
from unittest.mock import Mock, MagicMock, patch
import tempfile
import os
import json


@pytest.fixture
def mock_vllm_model():
    """
    Mock VLLM model for testing.
    """
    model = Mock()
    model.generate = Mock(return_value="Mock generated text")
    model.model = Mock()
    model.processor = Mock()
    return model


@pytest.fixture
def mock_model_loader(mock_vllm_model):
    """
    Mock VLLMModelLoader for testing.
    """
    loader = Mock()
    loader.model = mock_vllm_model
    loader.processor = Mock()
    loader.load_model = Mock(return_value=mock_vllm_model)
    loader.generate = Mock(return_value='{"entities": {"persons": [], "vehicles": [], "objects": [], "text_detections": []}, "relationships": []}')
    loader.unload_model = Mock()
    loader.get_model_info = Mock(return_value={
        "model_name": "llava-hf/llava-1.5-7b-hf",
        "device": "cpu",
        "gpu_memory": None
    })
    loader.check_gpu_availability = Mock(return_value={
        "cuda_available": False,
        "device_count": 0
    })
    return loader


@pytest.fixture
def test_video_frame():
    """
    Create a test video frame (PIL Image).
    """
    # Create a simple 640x480 RGB image
    img_array = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    image = Image.fromarray(img_array, 'RGB')
    return image


@pytest.fixture
def test_video_frames():
    """
    Create multiple test video frames.
    """
    frames = []
    for i in range(5):
        img_array = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        image = Image.fromarray(img_array, 'RGB')
        frames.append(image)
    return frames


@pytest.fixture
def test_frame_metadata(tmp_path):
    """
    Create test frame metadata.
    """
    frame_metadata = []
    
    for i in range(5):
        # Create temporary frame file
        frame_path = tmp_path / f"frame_{i:06d}.jpg"
        
        # Create a simple image and save it
        img_array = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        image = Image.fromarray(img_array, 'RGB')
        image.save(frame_path)
        
        frame_metadata.append({
            "frame_number": i,
            "original_frame_number": i * 30,  # Assuming 30 FPS video
            "timestamp": round(i * 1.0, 2),  # 1 second intervals
            "frame_path": str(frame_path),
            "width": 640,
            "height": 480
        })
    
    return frame_metadata


@pytest.fixture
def test_video_file(tmp_path):
    """
    Create a test video file using OpenCV.
    """
    import cv2
    
    video_path = tmp_path / "test_video.mp4"
    
    # Create a simple video with 30 frames (1 second at 30 FPS)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(video_path), fourcc, 30.0, (640, 480))
    
    for i in range(30):
        # Create a frame with random colors
        frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        out.write(frame)
    
    out.release()
    
    return str(video_path)


@pytest.fixture
def mock_redis_client():
    """
    Mock Redis client for testing.
    """
    redis_mock = Mock()
    redis_mock.ping = Mock(return_value=True)
    redis_mock.rpush = Mock(return_value=1)
    redis_mock.llen = Mock(return_value=0)
    redis_mock.time = Mock(return_value=(1234567890, 0))
    return redis_mock


@pytest.fixture
def mock_s3_client():
    """
    Mock S3 client for testing.
    """
    s3_mock = Mock()
    s3_mock.download_file = Mock()
    s3_mock.upload_fileobj = Mock()
    s3_mock.head_bucket = Mock()
    s3_mock.create_bucket = Mock()
    return s3_mock


@pytest.fixture
def mock_database():
    """
    Mock database for testing.
    """
    db_mock = Mock()
    db_mock.update_video_status = Mock()
    db_mock.create_processing_log = Mock()
    db_mock.get_video_info = Mock(return_value={
        "id": "test-video-id",
        "filename": "test_video.mp4",
        "storage_path": "videos/2025/01/12/test-video-id.mp4",
        "processing_status": "PENDING"
    })
    db_mock.health_check = Mock(return_value={"status": "healthy"})
    return db_mock


@pytest.fixture
def sample_entity_detection_output():
    """
    Sample entity detection output from VLLM.
    """
    return {
        "frame_number": 0,
        "timestamp": 0.0,
        "entities": {
            "persons": [
                {
                    "id": "person_1",
                    "clothing_description": "blue shirt, dark pants",
                    "visible_features": "wearing hard hat",
                    "position_in_frame": "center-left",
                    "estimated_distance": "5-10 meters",
                    "safety_equipment": ["hard_hat"],
                    "tools_held": ["wrench"],
                    "confidence": 0.92
                }
            ],
            "vehicles": [
                {
                    "id": "vehicle_1",
                    "type": "truck",
                    "color": "white",
                    "brand": "Ford",
                    "license_plate": "ABC123",
                    "position_in_frame": "background-right",
                    "confidence": 0.85
                }
            ],
            "objects": [
                {
                    "id": "object_1",
                    "category": "tools",
                    "type": "ladder",
                    "color": "aluminum",
                    "condition": "good",
                    "position_in_frame": "center",
                    "confidence": 0.88
                }
            ],
            "text_detections": [
                {
                    "id": "text_1",
                    "text": "CAUTION",
                    "location": "warning sign",
                    "language": "en",
                    "confidence": 0.95
                }
            ]
        }
    }


@pytest.fixture
def sample_relation_detection_output():
    """
    Sample relation detection output from VLLM.
    """
    return {
        "frame_number": 0,
        "timestamp": 0.0,
        "relationships": [
            {
                "id": "rel_1",
                "type": "interaction",
                "subject_id": "person_1",
                "subject_type": "person",
                "relation": "using",
                "object_id": "object_1",
                "object_type": "tool",
                "description": "person wearing blue shirt is using a wrench",
                "confidence": 0.89
            },
            {
                "id": "rel_2",
                "type": "spatial",
                "subject_id": "person_1",
                "subject_type": "person",
                "relation": "near",
                "object_id": "vehicle_1",
                "object_type": "vehicle",
                "description": "person is standing near white truck",
                "distance_estimate": "2-3 meters",
                "confidence": 0.82
            }
        ]
    }


@pytest.fixture
def sample_validation_output():
    """
    Sample validation output from VLLM.
    """
    return {
        "frame_number": 0,
        "timestamp": 0.0,
        "validation_result": {
            "overall_quality": "high",
            "confidence_in_detections": 0.88,
            "issues_found": [],
            "validated_entities": {
                "persons": [
                    {
                        "id": "person_1",
                        "original_confidence": 0.92,
                        "validated_confidence": 0.92,
                        "validation_notes": "Detection appears accurate",
                        "keep": True
                    }
                ],
                "vehicles": [
                    {
                        "id": "vehicle_1",
                        "original_confidence": 0.85,
                        "validated_confidence": 0.85,
                        "validation_notes": "Detection appears accurate",
                        "keep": True
                    }
                ],
                "objects": [
                    {
                        "id": "object_1",
                        "original_confidence": 0.88,
                        "validated_confidence": 0.88,
                        "validation_notes": "Detection appears accurate",
                        "keep": True
                    }
                ],
                "text_detections": [
                    {
                        "id": "text_1",
                        "original_confidence": 0.95,
                        "validated_confidence": 0.95,
                        "validation_notes": "Detection appears accurate",
                        "keep": True
                    }
                ]
            },
            "validated_relationships": [
                {
                    "id": "rel_1",
                    "original_confidence": 0.89,
                    "validated_confidence": 0.89,
                    "validation_notes": "Relationship appears accurate",
                    "keep": True
                },
                {
                    "id": "rel_2",
                    "original_confidence": 0.82,
                    "validated_confidence": 0.82,
                    "validation_notes": "Relationship appears accurate",
                    "keep": True
                }
            ],
            "recommendations": []
        }
    }


@pytest.fixture
def entities_with_various_confidences():
    """
    Entities with various confidence scores for filtering tests.
    """
    return {
        "persons": [
            {"id": "person_1", "confidence": 0.95},  # High confidence
            {"id": "person_2", "confidence": 0.78},  # Above threshold
            {"id": "person_3", "confidence": 0.65},  # Below threshold
        ],
        "vehicles": [
            {"id": "vehicle_1", "confidence": 0.85},  # High confidence
            {"id": "vehicle_2", "confidence": 0.72},  # Above threshold
            {"id": "vehicle_3", "confidence": 0.55},  # Below threshold
        ],
        "objects": [
            {"id": "object_1", "category": "safety_equipment", "confidence": 0.90},  # High
            {"id": "object_2", "category": "tools", "confidence": 0.68},  # Above threshold
            {"id": "object_3", "category": "tools", "confidence": 0.50},  # Below threshold
        ],
        "text_detections": [
            {"id": "text_1", "confidence": 0.92},  # High confidence
            {"id": "text_2", "confidence": 0.60},  # Below threshold
        ]
    }


@pytest.fixture
def relationships_with_various_confidences():
    """
    Relationships with various confidence scores for filtering tests.
    """
    return [
        {
            "id": "rel_1",
            "type": "interaction",
            "subject_id": "person_1",
            "object_id": "object_1",
            "confidence": 0.85
        },
        {
            "id": "rel_2",
            "type": "spatial",
            "subject_id": "person_1",
            "object_id": "vehicle_1",
            "confidence": 0.65
        },
        {
            "id": "rel_3",
            "type": "interaction",
            "subject_id": "person_2",
            "object_id": "object_2",
            "confidence": 0.55  # Below threshold
        }
    ]


@pytest.fixture(autouse=True)
def mock_settings():
    """
    Mock settings for testing.
    """
    with patch('app.config.settings') as mock_settings:
        mock_settings.FRAME_EXTRACTION_FPS = 1.0
        mock_settings.FRAME_EXTRACTION_FORMAT = "jpg"
        mock_settings.FRAME_EXTRACTION_QUALITY = 95
        mock_settings.VLLM_MODEL_NAME = "llava-hf/llava-1.5-7b-hf"
        mock_settings.VLLM_DEVICE = "cpu"
        mock_settings.VLLM_MAX_NEW_TOKENS = 512
        mock_settings.VLLM_TEMPERATURE = 0.2
        mock_settings.VLLM_TOP_P = 0.9
        mock_settings.CONFIDENCE_THRESHOLDS = {
            "person": 0.75,
            "vehicle": 0.70,
            "safety_equipment": 0.80,
            "tool": 0.65,
            "text": 0.75,
            "interaction": 0.70,
            "spatial_relation": 0.60
        }
        yield mock_settings

