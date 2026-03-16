"""
Tests for prompt generation functionality.
"""

import pytest
import json
from app.prompts.entity_detection import generate_entity_detection_prompt, get_entity_detection_schema
from app.prompts.relation_detection import generate_relation_detection_prompt, get_relation_detection_schema
from app.prompts.validation import generate_validation_prompt, get_validation_schema


class TestEntityDetectionPrompt:
    """Tests for entity detection prompt generation."""
    
    def test_entity_detection_prompt_format(self):
        """Test that entity detection prompt has correct format."""
        prompt = generate_entity_detection_prompt(frame_number=0, timestamp=0.0)
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0
        
        # Check for key components
        assert "Frame #0" in prompt
        assert "Timestamp: 0.00s" in prompt
        assert "PERSONS" in prompt
        assert "VEHICLES" in prompt
        assert "OBJECTS" in prompt
        assert "TEXT" in prompt
        assert "confidence" in prompt.lower()
    
    def test_entity_detection_prompt_includes_instructions(self):
        """Test that prompt includes detection instructions."""
        prompt = generate_entity_detection_prompt(frame_number=5, timestamp=5.5)
        
        # Check for instruction keywords
        assert "detect" in prompt.lower() or "identify" in prompt.lower()
        assert "json" in prompt.lower()
        assert "confidence" in prompt.lower()
    
    def test_entity_detection_prompt_frame_number(self):
        """Test that prompt includes correct frame number."""
        prompt = generate_entity_detection_prompt(frame_number=42, timestamp=42.0)
        
        assert "Frame #42" in prompt or "frame_number\": 42" in prompt
    
    def test_entity_detection_prompt_timestamp(self):
        """Test that prompt includes correct timestamp."""
        prompt = generate_entity_detection_prompt(frame_number=10, timestamp=10.5)
        
        assert "10.50" in prompt or "10.5" in prompt
    
    def test_entity_detection_schema(self):
        """Test entity detection schema structure."""
        schema = get_entity_detection_schema()
        
        assert isinstance(schema, dict)
        assert "type" in schema
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "entities" in schema["properties"]
        
        # Check entity types
        entities_schema = schema["properties"]["entities"]["properties"]
        assert "persons" in entities_schema
        assert "vehicles" in entities_schema
        assert "objects" in entities_schema
        assert "text_detections" in entities_schema


class TestRelationDetectionPrompt:
    """Tests for relation detection prompt generation."""
    
    def test_relation_detection_prompt_format(self, sample_entity_detection_output):
        """Test that relation detection prompt has correct format."""
        prompt = generate_relation_detection_prompt(
            frame_number=0,
            timestamp=0.0,
            detected_entities=sample_entity_detection_output
        )
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0
        
        # Check for key components
        assert "Frame #0" in prompt
        assert "Timestamp: 0.00s" in prompt
        assert "relationship" in prompt.lower() or "relation" in prompt.lower()
        assert "confidence" in prompt.lower()
    
    def test_relation_detection_prompt_includes_entities(self, sample_entity_detection_output):
        """Test that prompt includes detected entities."""
        prompt = generate_relation_detection_prompt(
            frame_number=0,
            timestamp=0.0,
            detected_entities=sample_entity_detection_output
        )
        
        # Check that entities are mentioned
        assert "person_1" in prompt
        assert "vehicle_1" in prompt
        assert "object_1" in prompt
    
    def test_relation_detection_prompt_relationship_types(self, sample_entity_detection_output):
        """Test that prompt includes relationship type instructions."""
        prompt = generate_relation_detection_prompt(
            frame_number=0,
            timestamp=0.0,
            detected_entities=sample_entity_detection_output
        )
        
        # Check for relationship types
        assert "interaction" in prompt.lower()
        assert "spatial" in prompt.lower()
    
    def test_relation_detection_schema(self):
        """Test relation detection schema structure."""
        schema = get_relation_detection_schema()
        
        assert isinstance(schema, dict)
        assert "type" in schema
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "relationships" in schema["properties"]
        
        # Check relationship structure
        relationships_schema = schema["properties"]["relationships"]
        assert relationships_schema["type"] == "array"


class TestValidationPrompt:
    """Tests for validation prompt generation."""
    
    def test_validation_prompt_format(
        self,
        sample_entity_detection_output,
        sample_relation_detection_output
    ):
        """Test that validation prompt has correct format."""
        prompt = generate_validation_prompt(
            frame_number=0,
            timestamp=0.0,
            detected_entities=sample_entity_detection_output,
            detected_relationships=sample_relation_detection_output
        )
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0
        
        # Check for key components
        assert "Frame #0" in prompt
        assert "validation" in prompt.lower() or "critique" in prompt.lower()
        assert "confidence" in prompt.lower()
    
    def test_validation_prompt_includes_counts(
        self,
        sample_entity_detection_output,
        sample_relation_detection_output
    ):
        """Test that prompt includes entity and relationship counts."""
        prompt = generate_validation_prompt(
            frame_number=0,
            timestamp=0.0,
            detected_entities=sample_entity_detection_output,
            detected_relationships=sample_relation_detection_output
        )
        
        # Check for count mentions
        assert "person" in prompt.lower()
        assert "vehicle" in prompt.lower()
        assert "relationship" in prompt.lower()
    
    def test_validation_prompt_criteria(
        self,
        sample_entity_detection_output,
        sample_relation_detection_output
    ):
        """Test that prompt includes validation criteria."""
        prompt = generate_validation_prompt(
            frame_number=0,
            timestamp=0.0,
            detected_entities=sample_entity_detection_output,
            detected_relationships=sample_relation_detection_output
        )
        
        # Check for validation criteria
        assert "confidence" in prompt.lower()
        assert "hallucination" in prompt.lower() or "accuracy" in prompt.lower()
    
    def test_validation_schema(self):
        """Test validation schema structure."""
        schema = get_validation_schema()
        
        assert isinstance(schema, dict)
        assert "type" in schema
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "validation_result" in schema["properties"]
        
        # Check validation result structure
        validation_schema = schema["properties"]["validation_result"]["properties"]
        assert "overall_quality" in validation_schema
        assert "confidence_in_detections" in validation_schema
        assert "issues_found" in validation_schema


class TestPromptConsistency:
    """Tests for consistency across prompts."""
    
    def test_all_prompts_include_frame_info(self, sample_entity_detection_output, sample_relation_detection_output):
        """Test that all prompts include frame number and timestamp."""
        entity_prompt = generate_entity_detection_prompt(5, 5.0)
        relation_prompt = generate_relation_detection_prompt(5, 5.0, sample_entity_detection_output)
        validation_prompt = generate_validation_prompt(5, 5.0, sample_entity_detection_output, sample_relation_detection_output)
        
        for prompt in [entity_prompt, relation_prompt, validation_prompt]:
            assert "5" in prompt  # Frame number or timestamp
    
    def test_all_prompts_request_json(self, sample_entity_detection_output, sample_relation_detection_output):
        """Test that all prompts request JSON output."""
        entity_prompt = generate_entity_detection_prompt(0, 0.0)
        relation_prompt = generate_relation_detection_prompt(0, 0.0, sample_entity_detection_output)
        validation_prompt = generate_validation_prompt(0, 0.0, sample_entity_detection_output, sample_relation_detection_output)
        
        for prompt in [entity_prompt, relation_prompt, validation_prompt]:
            assert "json" in prompt.lower()
    
    def test_all_prompts_mention_confidence(self, sample_entity_detection_output, sample_relation_detection_output):
        """Test that all prompts mention confidence scores."""
        entity_prompt = generate_entity_detection_prompt(0, 0.0)
        relation_prompt = generate_relation_detection_prompt(0, 0.0, sample_entity_detection_output)
        validation_prompt = generate_validation_prompt(0, 0.0, sample_entity_detection_output, sample_relation_detection_output)
        
        for prompt in [entity_prompt, relation_prompt, validation_prompt]:
            assert "confidence" in prompt.lower()

