"""
VLLM Inference Task for VLLM Processor Service.
Runs VLLM model inference on video frames with certified prompts.
"""

import logging
import json
from typing import Dict, Any, List
from PIL import Image
import os

from ..celery_app import celery_app
from ..models.vllm_loader import get_model_loader
from ..prompts.certified_prompts import get_prompt_engine
from ..config import settings

logger = logging.getLogger(__name__)


class InferenceError(Exception):
    """Base exception for inference errors."""
    pass


@celery_app.task(
    name="vllm_inference.run_vllm_inference",
    bind=True,
    max_retries=3,
    default_retry_delay=60
)
def run_vllm_inference(
    self,
    frame_metadata: List[Dict[str, Any]],
    video_id: str
) -> List[Dict[str, Any]]:
    """
    Run VLLM inference on extracted video frames.
    
    This task:
    1. Loads each frame image
    2. Runs VLLM model with certified prompts (3-stage pipeline)
    3. Parses JSON output
    4. Applies confidence thresholds
    5. Returns aggregated results
    
    Args:
        frame_metadata: List of frame metadata dictionaries from frame extraction
        video_id: Video ID for logging and tracking
    
    Returns:
        List of inference results for each frame:
        [
            {
                "frame_number": 0,
                "timestamp": 0.0,
                "entities": {...},
                "relationships": [...],
                "validation_metadata": {...}
            },
            ...
        ]
    
    Raises:
        InferenceError: If inference fails
    """
    
    logger.info(f"Starting VLLM inference for video {video_id}: {len(frame_metadata)} frames")
    
    try:
        # Get model loader and prompt engine
        model_loader = get_model_loader()
        prompt_engine = get_prompt_engine()
        
        # Ensure model is loaded
        if not model_loader.model:
            logger.info("Loading VLLM model...")
            model_loader.load_model()
        
        # Process each frame
        inference_results = []
        
        for idx, frame_info in enumerate(frame_metadata):
            frame_number = frame_info["frame_number"]
            timestamp = frame_info["timestamp"]
            frame_path = frame_info["frame_path"]
            
            logger.debug(f"Processing frame {frame_number} (timestamp: {timestamp:.2f}s)")
            
            try:
                # Load frame image
                if not os.path.exists(frame_path):
                    logger.error(f"Frame file not found: {frame_path}")
                    continue
                
                image = Image.open(frame_path)
                
                # Run certified prompts pipeline
                result = prompt_engine.process_frame_with_validation(
                    image=image,
                    frame_number=frame_number,
                    timestamp=timestamp
                )
                
                # Apply confidence thresholds
                filtered_result = apply_confidence_thresholds(result)
                
                # Add video ID
                filtered_result["video_id"] = video_id
                
                inference_results.append(filtered_result)
                
                logger.debug(
                    f"Frame {frame_number} processed: "
                    f"{len(filtered_result.get('entities', {}).get('persons', []))} persons, "
                    f"{len(filtered_result.get('entities', {}).get('vehicles', []))} vehicles, "
                    f"{len(filtered_result.get('entities', {}).get('objects', []))} objects"
                )
            
            except Exception as e:
                logger.error(f"Error processing frame {frame_number}: {e}")
                # Continue with next frame
                continue
        
        logger.info(
            f"VLLM inference completed for video {video_id}: "
            f"processed {len(inference_results)}/{len(frame_metadata)} frames"
        )
        
        return inference_results
    
    except Exception as e:
        logger.error(f"VLLM inference failed for video {video_id}: {e}")
        
        # Retry task
        try:
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for video {video_id}")
            raise InferenceError(f"VLLM inference failed after max retries: {e}")


def apply_confidence_thresholds(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply confidence thresholds to filter entities and relationships.
    
    Removes entities and relationships below configured confidence thresholds.
    Marks entities between threshold and threshold+0.15 as low_confidence.
    
    Args:
        result: Inference result from certified prompts pipeline
    
    Returns:
        Filtered result with entities/relationships above threshold
    """
    
    logger.debug("Applying confidence thresholds")
    
    # Get thresholds from config
    thresholds = settings.CONFIDENCE_THRESHOLDS
    
    # Filter entities
    entities = result.get("entities", {})
    filtered_entities = {}
    
    # Filter persons
    persons = entities.get("persons", [])
    filtered_persons = []
    for person in persons:
        confidence = person.get("confidence", 0.0)
        threshold = thresholds.get("person", 0.75)
        
        if confidence >= threshold:
            # Mark as low_confidence if within threshold to threshold+0.15
            if confidence < threshold + 0.15:
                person["low_confidence"] = True
            filtered_persons.append(person)
        else:
            logger.debug(f"Filtered person {person.get('id')} (confidence={confidence:.2f} < {threshold})")
    
    filtered_entities["persons"] = filtered_persons
    
    # Filter vehicles
    vehicles = entities.get("vehicles", [])
    filtered_vehicles = []
    for vehicle in vehicles:
        confidence = vehicle.get("confidence", 0.0)
        threshold = thresholds.get("vehicle", 0.70)
        
        if confidence >= threshold:
            if confidence < threshold + 0.15:
                vehicle["low_confidence"] = True
            filtered_vehicles.append(vehicle)
        else:
            logger.debug(f"Filtered vehicle {vehicle.get('id')} (confidence={confidence:.2f} < {threshold})")
    
    filtered_entities["vehicles"] = filtered_vehicles
    
    # Filter objects
    objects = entities.get("objects", [])
    filtered_objects = []
    for obj in objects:
        confidence = obj.get("confidence", 0.0)
        category = obj.get("category", "")
        
        # Determine threshold based on category
        if category == "safety_equipment":
            threshold = thresholds.get("safety_equipment", 0.80)
        elif category == "tools":
            threshold = thresholds.get("tool", 0.65)
        else:
            threshold = thresholds.get("tool", 0.65)  # Default to tool threshold
        
        if confidence >= threshold:
            if confidence < threshold + 0.15:
                obj["low_confidence"] = True
            filtered_objects.append(obj)
        else:
            logger.debug(f"Filtered object {obj.get('id')} (confidence={confidence:.2f} < {threshold})")
    
    filtered_entities["objects"] = filtered_objects
    
    # Filter text detections
    text_detections = entities.get("text_detections", [])
    filtered_text = []
    for text in text_detections:
        confidence = text.get("confidence", 0.0)
        threshold = thresholds.get("text", 0.75)
        
        if confidence >= threshold:
            if confidence < threshold + 0.15:
                text["low_confidence"] = True
            filtered_text.append(text)
        else:
            logger.debug(f"Filtered text {text.get('id')} (confidence={confidence:.2f} < {threshold})")
    
    filtered_entities["text_detections"] = filtered_text
    
    # Filter relationships
    relationships = result.get("relationships", [])
    filtered_relationships = []
    
    for rel in relationships:
        confidence = rel.get("confidence", 0.0)
        rel_type = rel.get("type", "")
        
        # Determine threshold based on relationship type
        if rel_type == "interaction":
            threshold = thresholds.get("interaction", 0.70)
        elif rel_type == "spatial":
            threshold = thresholds.get("spatial_relation", 0.60)
        else:
            threshold = thresholds.get("spatial_relation", 0.60)  # Default
        
        if confidence >= threshold:
            if confidence < threshold + 0.15:
                rel["low_confidence"] = True
            filtered_relationships.append(rel)
        else:
            logger.debug(f"Filtered relationship {rel.get('id')} (confidence={confidence:.2f} < {threshold})")
    
    # Create filtered result
    filtered_result = {
        "frame_number": result.get("frame_number"),
        "timestamp": result.get("timestamp"),
        "entities": filtered_entities,
        "relationships": filtered_relationships,
        "validation_metadata": result.get("validation_metadata", {}),
        "filtering_metadata": {
            "original_counts": {
                "persons": len(persons),
                "vehicles": len(vehicles),
                "objects": len(objects),
                "text_detections": len(text_detections),
                "relationships": len(relationships)
            },
            "filtered_counts": {
                "persons": len(filtered_persons),
                "vehicles": len(filtered_vehicles),
                "objects": len(filtered_objects),
                "text_detections": len(filtered_text),
                "relationships": len(filtered_relationships)
            },
            "thresholds_applied": thresholds
        }
    }
    
    logger.debug(
        f"Confidence filtering completed: "
        f"persons {len(persons)}->{len(filtered_persons)}, "
        f"vehicles {len(vehicles)}->{len(filtered_vehicles)}, "
        f"objects {len(objects)}->{len(filtered_objects)}, "
        f"relationships {len(relationships)}->{len(filtered_relationships)}"
    )
    
    return filtered_result


def validate_inference_result(result: Dict[str, Any]) -> bool:
    """
    Validate that inference result has all required fields and confidence scores.
    
    Args:
        result: Inference result to validate
    
    Returns:
        True if valid, False otherwise
    """
    
    try:
        # Check required top-level fields
        required_fields = ["frame_number", "timestamp", "entities", "relationships"]
        for field in required_fields:
            if field not in result:
                logger.warning(f"Missing required field: {field}")
                return False
        
        # Check entities structure
        entities = result.get("entities", {})
        entity_types = ["persons", "vehicles", "objects", "text_detections"]
        
        for entity_type in entity_types:
            if entity_type not in entities:
                logger.warning(f"Missing entity type: {entity_type}")
                return False
            
            # Check each entity has confidence score
            for entity in entities[entity_type]:
                if "confidence" not in entity:
                    logger.warning(f"Entity missing confidence score: {entity.get('id')}")
                    return False
                
                confidence = entity["confidence"]
                if not isinstance(confidence, (int, float)) or confidence < 0.0 or confidence > 1.0:
                    logger.warning(f"Invalid confidence score: {confidence}")
                    return False
        
        # Check relationships have confidence scores
        for rel in result.get("relationships", []):
            if "confidence" not in rel:
                logger.warning(f"Relationship missing confidence score: {rel.get('id')}")
                return False
            
            confidence = rel["confidence"]
            if not isinstance(confidence, (int, float)) or confidence < 0.0 or confidence > 1.0:
                logger.warning(f"Invalid confidence score: {confidence}")
                return False
        
        return True
    
    except Exception as e:
        logger.error(f"Error validating inference result: {e}")
        return False

