"""
Tests for confidence filtering functionality.
"""

import pytest
from app.services.confidence_filter import (
    filter_by_confidence,
    validate_entity_confidence,
    validate_relationship_confidence,
    validate_all_entities_have_confidence,
    ValidationError
)
from app.config.vllm_config import CONFIDENCE_THRESHOLDS


class TestConfidenceFiltering:
    """Tests for confidence filtering."""
    
    def test_filter_below_threshold(self, entities_with_various_confidences, relationships_with_various_confidences):
        """Test that entities below threshold are filtered out."""
        result = filter_by_confidence(
            entities_with_various_confidences,
            relationships_with_various_confidences
        )
        
        # Check persons (threshold=0.75)
        filtered_persons = result.filtered_entities["persons"]
        assert len(filtered_persons) == 2  # person_1 (0.95) and person_2 (0.78)
        assert all(p["confidence"] >= 0.75 for p in filtered_persons)
        
        # Check vehicles (threshold=0.70)
        filtered_vehicles = result.filtered_entities["vehicles"]
        assert len(filtered_vehicles) == 2  # vehicle_1 (0.85) and vehicle_2 (0.72)
        assert all(v["confidence"] >= 0.70 for v in filtered_vehicles)
        
        # Check objects (safety_equipment threshold=0.80, tools threshold=0.65)
        filtered_objects = result.filtered_entities["objects"]
        assert len(filtered_objects) == 2  # object_1 (0.90) and object_2 (0.68)
        
        # Check text detections (threshold=0.75)
        filtered_text = result.filtered_entities["text_detections"]
        assert len(filtered_text) == 1  # text_1 (0.92)
    
    def test_low_confidence_marking(self, entities_with_various_confidences, relationships_with_various_confidences):
        """Test that entities in low confidence range are marked."""
        result = filter_by_confidence(
            entities_with_various_confidences,
            relationships_with_various_confidences
        )
        
        # person_2 (0.78) should be marked as low_confidence (0.75 <= 0.78 < 0.90)
        filtered_persons = result.filtered_entities["persons"]
        person_2 = next((p for p in filtered_persons if p["id"] == "person_2"), None)
        assert person_2 is not None
        assert person_2.get("low_confidence") == True
        
        # person_1 (0.95) should NOT be marked as low_confidence
        person_1 = next((p for p in filtered_persons if p["id"] == "person_1"), None)
        assert person_1 is not None
        assert person_1.get("low_confidence") != True
    
    def test_filter_counts(self, entities_with_various_confidences, relationships_with_various_confidences):
        """Test that filtering counts are accurate."""
        result = filter_by_confidence(
            entities_with_various_confidences,
            relationships_with_various_confidences
        )
        
        # Check original counts
        assert result.original_counts["persons"] == 3
        assert result.original_counts["vehicles"] == 3
        assert result.original_counts["objects"] == 3
        assert result.original_counts["text_detections"] == 2
        assert result.original_counts["relationships"] == 3
        
        # Check filtered counts
        assert result.filtered_counts["persons"] == 2
        assert result.filtered_counts["vehicles"] == 2
        assert result.filtered_counts["objects"] == 2
        assert result.filtered_counts["text_detections"] == 1
        assert result.filtered_counts["relationships"] == 2  # rel_3 below threshold
        
        # Check removed count
        assert result.removed_count > 0
    
    def test_relationship_filtering_by_entity_validity(self):
        """Test that relationships are filtered if entities are removed."""
        entities = {
            "persons": [
                {"id": "person_1", "confidence": 0.95}
            ],
            "vehicles": [],
            "objects": [
                {"id": "object_1", "category": "tools", "confidence": 0.50}  # Below threshold
            ],
            "text_detections": []
        }
        
        relationships = [
            {
                "id": "rel_1",
                "type": "interaction",
                "subject_id": "person_1",
                "object_id": "object_1",  # This object will be filtered out
                "confidence": 0.85
            }
        ]
        
        result = filter_by_confidence(entities, relationships)
        
        # Relationship should be filtered because object_1 was removed
        assert len(result.filtered_relationships) == 0
    
    def test_thresholds_applied(self, entities_with_various_confidences, relationships_with_various_confidences):
        """Test that correct thresholds are applied."""
        result = filter_by_confidence(
            entities_with_various_confidences,
            relationships_with_various_confidences
        )
        
        assert result.thresholds_applied == CONFIDENCE_THRESHOLDS


class TestEntityValidation:
    """Tests for entity confidence validation."""
    
    def test_validate_entity_with_confidence(self):
        """Test validation of entity with valid confidence."""
        entity = {"id": "person_1", "confidence": 0.85}
        
        assert validate_entity_confidence(entity, "person") == True
    
    def test_validate_entity_missing_confidence(self):
        """Test validation fails for entity missing confidence."""
        entity = {"id": "person_1"}
        
        with pytest.raises(ValidationError) as exc_info:
            validate_entity_confidence(entity, "person")
        
        assert "missing confidence score" in str(exc_info.value).lower()
    
    def test_validate_entity_invalid_confidence_type(self):
        """Test validation fails for non-numeric confidence."""
        entity = {"id": "person_1", "confidence": "high"}
        
        with pytest.raises(ValidationError) as exc_info:
            validate_entity_confidence(entity, "person")
        
        assert "non-numeric" in str(exc_info.value).lower()
    
    def test_validate_entity_confidence_out_of_range(self):
        """Test validation fails for confidence out of range."""
        entity = {"id": "person_1", "confidence": 1.5}
        
        with pytest.raises(ValidationError) as exc_info:
            validate_entity_confidence(entity, "person")
        
        assert "invalid confidence score" in str(exc_info.value).lower()


class TestRelationshipValidation:
    """Tests for relationship confidence validation."""
    
    def test_validate_relationship_with_confidence(self):
        """Test validation of relationship with valid confidence."""
        relationship = {
            "id": "rel_1",
            "type": "interaction",
            "subject_id": "person_1",
            "object_id": "object_1",
            "confidence": 0.85
        }
        
        assert validate_relationship_confidence(relationship) == True
    
    def test_validate_relationship_missing_confidence(self):
        """Test validation fails for relationship missing confidence."""
        relationship = {
            "id": "rel_1",
            "type": "interaction",
            "subject_id": "person_1",
            "object_id": "object_1"
        }
        
        with pytest.raises(ValidationError) as exc_info:
            validate_relationship_confidence(relationship)
        
        assert "missing confidence score" in str(exc_info.value).lower()


class TestAllEntitiesValidation:
    """Tests for validating all entities have confidence scores."""
    
    def test_validate_all_entities_valid(self, sample_entity_detection_output, sample_relation_detection_output):
        """Test validation passes when all entities have confidence."""
        entities = sample_entity_detection_output["entities"]
        relationships = sample_relation_detection_output["relationships"]
        
        assert validate_all_entities_have_confidence(entities, relationships) == True
    
    def test_validate_all_entities_missing_confidence(self):
        """Test validation fails when any entity missing confidence."""
        entities = {
            "persons": [
                {"id": "person_1", "confidence": 0.85},
                {"id": "person_2"}  # Missing confidence
            ],
            "vehicles": [],
            "objects": [],
            "text_detections": []
        }
        
        relationships = []
        
        with pytest.raises(ValidationError):
            validate_all_entities_have_confidence(entities, relationships)
    
    def test_validate_all_relationships_missing_confidence(self):
        """Test validation fails when any relationship missing confidence."""
        entities = {
            "persons": [{"id": "person_1", "confidence": 0.85}],
            "vehicles": [],
            "objects": [],
            "text_detections": []
        }
        
        relationships = [
            {
                "id": "rel_1",
                "type": "interaction",
                "subject_id": "person_1",
                "object_id": "object_1"
                # Missing confidence
            }
        ]
        
        with pytest.raises(ValidationError):
            validate_all_entities_have_confidence(entities, relationships)


class TestCategorySpecificThresholds:
    """Tests for category-specific thresholds."""
    
    def test_safety_equipment_higher_threshold(self):
        """Test that safety equipment has higher threshold (0.80)."""
        entities = {
            "persons": [],
            "vehicles": [],
            "objects": [
                {"id": "object_1", "category": "safety_equipment", "confidence": 0.75}  # Below 0.80
            ],
            "text_detections": []
        }
        
        result = filter_by_confidence(entities, [])
        
        # Should be filtered out (0.75 < 0.80)
        assert len(result.filtered_entities["objects"]) == 0
    
    def test_tools_lower_threshold(self):
        """Test that tools have lower threshold (0.65)."""
        entities = {
            "persons": [],
            "vehicles": [],
            "objects": [
                {"id": "object_1", "category": "tools", "confidence": 0.68}  # Above 0.65
            ],
            "text_detections": []
        }
        
        result = filter_by_confidence(entities, [])
        
        # Should NOT be filtered out (0.68 >= 0.65)
        assert len(result.filtered_entities["objects"]) == 1

