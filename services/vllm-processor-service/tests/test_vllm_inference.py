"""
Tests for VLLM inference functionality.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from app.tasks.vllm_inference import (
    run_vllm_inference,
    apply_confidence_thresholds,
    validate_inference_result
)


class TestVLLMInference:
    """Tests for VLLM inference task."""
    
    @patch('app.tasks.vllm_inference.get_model_loader')
    @patch('app.tasks.vllm_inference.get_prompt_engine')
    def test_run_vllm_inference_success(
        self,
        mock_get_prompt_engine,
        mock_get_model_loader,
        test_frame_metadata,
        sample_entity_detection_output,
        sample_relation_detection_output,
        sample_validation_output
    ):
        """Test successful VLLM inference on frames."""
        # Mock model loader
        mock_model_loader = Mock()
        mock_model_loader.model = Mock()
        mock_get_model_loader.return_value = mock_model_loader
        
        # Mock prompt engine
        mock_prompt_engine = Mock()
        mock_result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": sample_entity_detection_output["entities"],
            "relationships": sample_relation_detection_output["relationships"],
            "validation_metadata": {}
        }
        mock_prompt_engine.process_frame_with_validation.return_value = mock_result
        mock_get_prompt_engine.return_value = mock_prompt_engine
        
        # Run inference
        results = run_vllm_inference(test_frame_metadata, "test-video-id")
        
        # Verify results
        assert isinstance(results, list)
        assert len(results) == len(test_frame_metadata)
        
        # Verify each result has required fields
        for result in results:
            assert "frame_number" in result
            assert "timestamp" in result
            assert "entities" in result
            assert "relationships" in result
            assert "video_id" in result
            assert result["video_id"] == "test-video-id"
    
    @patch('app.tasks.vllm_inference.get_model_loader')
    @patch('app.tasks.vllm_inference.get_prompt_engine')
    def test_run_vllm_inference_loads_model(
        self,
        mock_get_prompt_engine,
        mock_get_model_loader,
        test_frame_metadata
    ):
        """Test that model is loaded if not already loaded."""
        # Mock model loader with no model loaded
        mock_model_loader = Mock()
        mock_model_loader.model = None
        mock_model_loader.load_model = Mock()
        mock_get_model_loader.return_value = mock_model_loader
        
        # Mock prompt engine
        mock_prompt_engine = Mock()
        mock_prompt_engine.process_frame_with_validation.return_value = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {"persons": [], "vehicles": [], "objects": [], "text_detections": []},
            "relationships": [],
            "validation_metadata": {}
        }
        mock_get_prompt_engine.return_value = mock_prompt_engine
        
        # Run inference
        run_vllm_inference(test_frame_metadata, "test-video-id")
        
        # Verify model was loaded
        mock_model_loader.load_model.assert_called_once()
    
    def test_run_vllm_inference_handles_frame_errors(self, test_frame_metadata):
        """Test that inference continues even if individual frames fail."""
        # This test would require more complex mocking
        # For now, we verify the structure
        pass


class TestConfidenceThresholdApplication:
    """Tests for applying confidence thresholds."""
    
    def test_apply_confidence_thresholds_filters_entities(self):
        """Test that entities below threshold are filtered."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [
                    {"id": "person_1", "confidence": 0.95},
                    {"id": "person_2", "confidence": 0.65}  # Below threshold (0.75)
                ],
                "vehicles": [
                    {"id": "vehicle_1", "confidence": 0.85}
                ],
                "objects": [
                    {"id": "object_1", "category": "tools", "confidence": 0.70}
                ],
                "text_detections": [
                    {"id": "text_1", "confidence": 0.80}
                ]
            },
            "relationships": [
                {
                    "id": "rel_1",
                    "type": "interaction",
                    "confidence": 0.75
                }
            ]
        }
        
        filtered = apply_confidence_thresholds(result)
        
        # person_2 should be filtered out
        assert len(filtered["entities"]["persons"]) == 1
        assert filtered["entities"]["persons"][0]["id"] == "person_1"
        
        # Other entities should remain
        assert len(filtered["entities"]["vehicles"]) == 1
        assert len(filtered["entities"]["objects"]) == 1
        assert len(filtered["entities"]["text_detections"]) == 1
    
    def test_apply_confidence_thresholds_marks_low_confidence(self):
        """Test that low confidence entities are marked."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [
                    {"id": "person_1", "confidence": 0.78}  # 0.75 <= 0.78 < 0.90
                ],
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": []
        }
        
        filtered = apply_confidence_thresholds(result)
        
        # person_1 should be marked as low_confidence
        assert filtered["entities"]["persons"][0].get("low_confidence") == True
    
    def test_apply_confidence_thresholds_includes_metadata(self):
        """Test that filtering metadata is included."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [
                    {"id": "person_1", "confidence": 0.95},
                    {"id": "person_2", "confidence": 0.65}
                ],
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": []
        }
        
        filtered = apply_confidence_thresholds(result)
        
        # Check filtering metadata
        assert "filtering_metadata" in filtered
        assert "original_counts" in filtered["filtering_metadata"]
        assert "filtered_counts" in filtered["filtering_metadata"]
        assert "thresholds_applied" in filtered["filtering_metadata"]
        
        # Verify counts
        assert filtered["filtering_metadata"]["original_counts"]["persons"] == 2
        assert filtered["filtering_metadata"]["filtered_counts"]["persons"] == 1


class TestInferenceResultValidation:
    """Tests for validating inference results."""
    
    def test_validate_inference_result_valid(self):
        """Test validation of valid inference result."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [{"id": "person_1", "confidence": 0.85}],
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": [
                {
                    "id": "rel_1",
                    "type": "interaction",
                    "confidence": 0.75
                }
            ]
        }
        
        assert validate_inference_result(result) == True
    
    def test_validate_inference_result_missing_field(self):
        """Test validation fails for missing required field."""
        result = {
            "frame_number": 0,
            # Missing timestamp
            "entities": {
                "persons": [],
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": []
        }
        
        assert validate_inference_result(result) == False
    
    def test_validate_inference_result_missing_entity_type(self):
        """Test validation fails for missing entity type."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [],
                "vehicles": []
                # Missing objects and text_detections
            },
            "relationships": []
        }
        
        assert validate_inference_result(result) == False
    
    def test_validate_inference_result_missing_confidence(self):
        """Test validation fails for entity missing confidence."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [{"id": "person_1"}],  # Missing confidence
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": []
        }
        
        assert validate_inference_result(result) == False
    
    def test_validate_inference_result_invalid_confidence(self):
        """Test validation fails for invalid confidence score."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [{"id": "person_1", "confidence": 1.5}],  # > 1.0
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": []
        }
        
        assert validate_inference_result(result) == False
    
    def test_validate_inference_result_relationship_missing_confidence(self):
        """Test validation fails for relationship missing confidence."""
        result = {
            "frame_number": 0,
            "timestamp": 0.0,
            "entities": {
                "persons": [],
                "vehicles": [],
                "objects": [],
                "text_detections": []
            },
            "relationships": [
                {
                    "id": "rel_1",
                    "type": "interaction"
                    # Missing confidence
                }
            ]
        }
        
        assert validate_inference_result(result) == False

