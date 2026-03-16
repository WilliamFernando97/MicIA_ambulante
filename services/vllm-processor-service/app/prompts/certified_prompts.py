"""
Certified Prompts Engine for VLLM Processor Service.
Orchestrates the three-stage prompt pipeline: entity detection, relation detection, and validation.
"""

import json
import logging
from typing import Dict, Any, Optional, Tuple
from PIL import Image

from .entity_detection import generate_entity_detection_prompt, get_entity_detection_schema
from .relation_detection import generate_relation_detection_prompt, get_relation_detection_schema
from .validation import generate_validation_prompt, get_validation_schema
from ..models.vllm_loader import get_model_loader
from ..config import settings

logger = logging.getLogger(__name__)


class PromptError(Exception):
    """Base exception for prompt-related errors."""
    pass


class JSONParseError(PromptError):
    """Exception raised when JSON parsing fails."""
    pass


class ValidationError(PromptError):
    """Exception raised when validation fails."""
    pass


class CertifiedPromptEngine:
    """
    Certified Prompts Engine implementing the three-stage detection pipeline.
    
    Pipeline stages:
    1. Entity Detection: Detect persons, vehicles, objects, text
    2. Relation Detection: Detect interactions and spatial relationships
    3. Validation: Self-critique to reduce hallucinations
    """
    
    def __init__(self):
        """
        Initialize the Certified Prompts Engine.
        """
        self.model_loader = get_model_loader()
        self.entity_detection_schema = get_entity_detection_schema()
        self.relation_detection_schema = get_relation_detection_schema()
        self.validation_schema = get_validation_schema()
    
    def process_frame_with_validation(
        self,
        image: Image.Image,
        frame_number: int,
        timestamp: float
    ) -> Dict[str, Any]:
        """
        Process a video frame through the complete three-stage pipeline.
        
        Args:
            image: PIL Image object of the video frame
            frame_number: Frame number in the video
            timestamp: Timestamp in seconds
        
        Returns:
            Dictionary containing validated detections with confidence scores
        
        Raises:
            PromptError: If any stage of the pipeline fails
        """
        
        logger.info(f"Processing frame {frame_number} (timestamp: {timestamp:.2f}s) with certified prompts")
        
        try:
            # Stage 1: Entity Detection
            logger.debug(f"Stage 1: Entity detection for frame {frame_number}")
            entity_results = self._run_entity_detection(image, frame_number, timestamp)
            
            # Stage 2: Relation Detection
            logger.debug(f"Stage 2: Relation detection for frame {frame_number}")
            relation_results = self._run_relation_detection(
                image, frame_number, timestamp, entity_results
            )
            
            # Stage 3: Validation
            logger.debug(f"Stage 3: Validation for frame {frame_number}")
            validation_results = self._run_validation(
                image, frame_number, timestamp, entity_results, relation_results
            )
            
            # Combine results
            final_results = self._combine_results(
                entity_results, relation_results, validation_results
            )
            
            logger.info(
                f"Frame {frame_number} processed successfully: "
                f"{len(final_results.get('entities', {}).get('persons', []))} persons, "
                f"{len(final_results.get('entities', {}).get('vehicles', []))} vehicles, "
                f"{len(final_results.get('entities', {}).get('objects', []))} objects, "
                f"{len(final_results.get('relationships', []))} relationships"
            )
            
            return final_results
        
        except Exception as e:
            logger.error(f"Error processing frame {frame_number}: {e}")
            raise PromptError(f"Failed to process frame {frame_number}: {e}")
    
    def _run_entity_detection(
        self,
        image: Image.Image,
        frame_number: int,
        timestamp: float
    ) -> Dict[str, Any]:
        """
        Run entity detection stage.
        
        Args:
            image: PIL Image object
            frame_number: Frame number
            timestamp: Timestamp in seconds
        
        Returns:
            Dictionary with detected entities
        
        Raises:
            PromptError: If entity detection fails
        """
        
        try:
            # Generate prompt
            prompt = generate_entity_detection_prompt(frame_number, timestamp)
            
            # Run VLLM inference
            response = self.model_loader.generate(
                image=image,
                prompt=prompt,
                max_new_tokens=settings.VLLM_MAX_NEW_TOKENS,
                temperature=settings.VLLM_TEMPERATURE,
                top_p=settings.VLLM_TOP_P
            )
            
            # Parse JSON response
            entity_results = self._parse_json_response(response, "entity_detection")
            
            logger.debug(f"Entity detection completed for frame {frame_number}")
            return entity_results
        
        except Exception as e:
            logger.error(f"Entity detection failed for frame {frame_number}: {e}")
            raise PromptError(f"Entity detection failed: {e}")
    
    def _run_relation_detection(
        self,
        image: Image.Image,
        frame_number: int,
        timestamp: float,
        entity_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Run relation detection stage.
        
        Args:
            image: PIL Image object
            frame_number: Frame number
            timestamp: Timestamp in seconds
            entity_results: Results from entity detection
        
        Returns:
            Dictionary with detected relationships
        
        Raises:
            PromptError: If relation detection fails
        """
        
        try:
            # Generate prompt
            prompt = generate_relation_detection_prompt(
                frame_number, timestamp, entity_results
            )
            
            # Run VLLM inference
            response = self.model_loader.generate(
                image=image,
                prompt=prompt,
                max_new_tokens=settings.VLLM_MAX_NEW_TOKENS,
                temperature=settings.VLLM_TEMPERATURE,
                top_p=settings.VLLM_TOP_P
            )
            
            # Parse JSON response
            relation_results = self._parse_json_response(response, "relation_detection")
            
            logger.debug(f"Relation detection completed for frame {frame_number}")
            return relation_results
        
        except Exception as e:
            logger.error(f"Relation detection failed for frame {frame_number}: {e}")
            raise PromptError(f"Relation detection failed: {e}")
    
    def _run_validation(
        self,
        image: Image.Image,
        frame_number: int,
        timestamp: float,
        entity_results: Dict[str, Any],
        relation_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Run validation stage.
        
        Args:
            image: PIL Image object
            frame_number: Frame number
            timestamp: Timestamp in seconds
            entity_results: Results from entity detection
            relation_results: Results from relation detection
        
        Returns:
            Dictionary with validation results
        
        Raises:
            PromptError: If validation fails
        """
        
        try:
            # Generate prompt
            prompt = generate_validation_prompt(
                frame_number, timestamp, entity_results, relation_results
            )
            
            # Run VLLM inference
            response = self.model_loader.generate(
                image=image,
                prompt=prompt,
                max_new_tokens=settings.VLLM_MAX_NEW_TOKENS,
                temperature=settings.VLLM_TEMPERATURE,
                top_p=settings.VLLM_TOP_P
            )
            
            # Parse JSON response
            validation_results = self._parse_json_response(response, "validation")
            
            logger.debug(f"Validation completed for frame {frame_number}")
            return validation_results
        
        except Exception as e:
            logger.error(f"Validation failed for frame {frame_number}: {e}")
            raise PromptError(f"Validation failed: {e}")
    
    def _parse_json_response(self, response: str, stage: str) -> Dict[str, Any]:
        """
        Parse JSON response from VLLM model.
        
        Args:
            response: Raw response string from model
            stage: Stage name for logging
        
        Returns:
            Parsed JSON dictionary
        
        Raises:
            JSONParseError: If JSON parsing fails
        """
        
        try:
            # Try to extract JSON from response
            # Sometimes models include extra text before/after JSON
            response = response.strip()
            
            # Find JSON object boundaries
            start_idx = response.find('{')
            end_idx = response.rfind('}')
            
            if start_idx == -1 or end_idx == -1:
                raise JSONParseError(f"No JSON object found in {stage} response")
            
            json_str = response[start_idx:end_idx + 1]
            
            # Parse JSON
            parsed = json.loads(json_str)
            
            return parsed
        
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error in {stage}: {e}")
            logger.debug(f"Raw response: {response[:500]}...")
            raise JSONParseError(f"Failed to parse JSON in {stage}: {e}")
        
        except Exception as e:
            logger.error(f"Unexpected error parsing {stage} response: {e}")
            raise JSONParseError(f"Failed to parse {stage} response: {e}")
    
    def _combine_results(
        self,
        entity_results: Dict[str, Any],
        relation_results: Dict[str, Any],
        validation_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Combine results from all three stages, applying validation adjustments.
        
        Args:
            entity_results: Results from entity detection
            relation_results: Results from relation detection
            validation_results: Results from validation
        
        Returns:
            Combined and validated results
        """
        
        # Extract validation data
        validation_data = validation_results.get("validation_result", {})
        validated_entities = validation_data.get("validated_entities", {})
        validated_relationships = validation_data.get("validated_relationships", [])
        
        # Apply validation adjustments to entities
        final_entities = self._apply_entity_validation(
            entity_results.get("entities", {}),
            validated_entities
        )
        
        # Apply validation adjustments to relationships
        final_relationships = self._apply_relationship_validation(
            relation_results.get("relationships", []),
            validated_relationships
        )
        
        # Combine into final result
        combined = {
            "frame_number": entity_results.get("frame_number"),
            "timestamp": entity_results.get("timestamp"),
            "entities": final_entities,
            "relationships": final_relationships,
            "validation_metadata": {
                "overall_quality": validation_data.get("overall_quality"),
                "confidence_in_detections": validation_data.get("confidence_in_detections"),
                "issues_found_count": len(validation_data.get("issues_found", [])),
                "recommendations": validation_data.get("recommendations", [])
            }
        }
        
        return combined
    
    def _apply_entity_validation(
        self,
        original_entities: Dict[str, Any],
        validated_entities: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Apply validation adjustments to entities.
        
        Args:
            original_entities: Original detected entities
            validated_entities: Validation adjustments
        
        Returns:
            Validated entities with adjusted confidence scores
        """
        
        final_entities = {}
        
        for entity_type in ["persons", "vehicles", "objects", "text_detections"]:
            original_list = original_entities.get(entity_type, [])
            validated_list = validated_entities.get(entity_type, [])
            
            # Create lookup for validated entities
            validated_lookup = {v["id"]: v for v in validated_list}
            
            # Apply validation
            final_list = []
            for entity in original_list:
                entity_id = entity.get("id")
                
                if entity_id in validated_lookup:
                    validated = validated_lookup[entity_id]
                    
                    # Only keep if validation says to keep
                    if validated.get("keep", True):
                        # Update confidence score
                        entity["confidence"] = validated.get(
                            "validated_confidence",
                            entity.get("confidence")
                        )
                        entity["validation_notes"] = validated.get("validation_notes")
                        final_list.append(entity)
                else:
                    # No validation data, keep original
                    final_list.append(entity)
            
            final_entities[entity_type] = final_list
        
        return final_entities
    
    def _apply_relationship_validation(
        self,
        original_relationships: list,
        validated_relationships: list
    ) -> list:
        """
        Apply validation adjustments to relationships.
        
        Args:
            original_relationships: Original detected relationships
            validated_relationships: Validation adjustments
        
        Returns:
            Validated relationships with adjusted confidence scores
        """
        
        # Create lookup for validated relationships
        validated_lookup = {v["id"]: v for v in validated_relationships}
        
        # Apply validation
        final_relationships = []
        for relationship in original_relationships:
            rel_id = relationship.get("id")
            
            if rel_id in validated_lookup:
                validated = validated_lookup[rel_id]
                
                # Only keep if validation says to keep
                if validated.get("keep", True):
                    # Update confidence score
                    relationship["confidence"] = validated.get(
                        "validated_confidence",
                        relationship.get("confidence")
                    )
                    relationship["validation_notes"] = validated.get("validation_notes")
                    final_relationships.append(relationship)
            else:
                # No validation data, keep original
                final_relationships.append(relationship)
        
        return final_relationships


# Global instance
_prompt_engine: Optional[CertifiedPromptEngine] = None


def get_prompt_engine() -> CertifiedPromptEngine:
    """
    Get the global CertifiedPromptEngine instance.
    
    Returns:
        CertifiedPromptEngine instance
    """
    
    global _prompt_engine
    
    if _prompt_engine is None:
        _prompt_engine = CertifiedPromptEngine()
    
    return _prompt_engine

