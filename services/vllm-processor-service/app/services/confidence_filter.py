"""
Confidence Filtering Service for VLLM Processor.
Filters entities and relationships based on confidence thresholds.
Ensures all entities have valid confidence scores before Neo4j insertion.
"""

import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

from ..config.vllm_config import (
    CONFIDENCE_THRESHOLDS,
    LOW_CONFIDENCE_MARGIN,
    get_entity_threshold,
    get_relationship_threshold,
    is_low_confidence,
    validate_confidence_score,
)

logger = logging.getLogger(__name__)


@dataclass
class ConfidenceFilterResult:
    """
    Result of confidence filtering operation.
    """
    filtered_entities: Dict[str, List[Dict[str, Any]]]
    filtered_relationships: List[Dict[str, Any]]
    original_counts: Dict[str, int]
    filtered_counts: Dict[str, int]
    removed_count: int
    low_confidence_count: int
    thresholds_applied: Dict[str, float]


class ConfidenceFilterError(Exception):
    """Exception raised when confidence filtering fails."""
    pass


class ValidationError(Exception):
    """Exception raised when validation fails."""
    pass


def filter_by_confidence(
    entities: Dict[str, List[Dict[str, Any]]],
    relationships: List[Dict[str, Any]]
) -> ConfidenceFilterResult:
    """
    Filter entities and relationships by confidence thresholds.
    
    This function:
    1. Validates all entities have confidence scores
    2. Removes entities below threshold
    3. Marks entities between threshold and threshold+0.15 as low_confidence
    4. Filters relationships based on entity availability and confidence
    5. Returns filtered results with metadata
    
    Args:
        entities: Dictionary of entities by type (persons, vehicles, objects, text_detections)
        relationships: List of relationship dictionaries
    
    Returns:
        ConfidenceFilterResult with filtered entities and relationships
    
    Raises:
        ConfidenceFilterError: If filtering fails
        ValidationError: If validation fails
    """
    
    logger.info("Starting confidence filtering")
    
    try:
        # Track original counts
        original_counts = {
            "persons": len(entities.get("persons", [])),
            "vehicles": len(entities.get("vehicles", [])),
            "objects": len(entities.get("objects", [])),
            "text_detections": len(entities.get("text_detections", [])),
            "relationships": len(relationships)
        }
        
        # Filter entities by type
        filtered_entities = {}
        removed_count = 0
        low_confidence_count = 0
        
        # Filter persons
        filtered_persons, removed, low_conf = _filter_persons(entities.get("persons", []))
        filtered_entities["persons"] = filtered_persons
        removed_count += removed
        low_confidence_count += low_conf
        
        # Filter vehicles
        filtered_vehicles, removed, low_conf = _filter_vehicles(entities.get("vehicles", []))
        filtered_entities["vehicles"] = filtered_vehicles
        removed_count += removed
        low_confidence_count += low_conf
        
        # Filter objects
        filtered_objects, removed, low_conf = _filter_objects(entities.get("objects", []))
        filtered_entities["objects"] = filtered_objects
        removed_count += removed
        low_confidence_count += low_conf
        
        # Filter text detections
        filtered_text, removed, low_conf = _filter_text_detections(entities.get("text_detections", []))
        filtered_entities["text_detections"] = filtered_text
        removed_count += removed
        low_confidence_count += low_conf
        
        # Create entity ID set for relationship filtering
        valid_entity_ids = _get_valid_entity_ids(filtered_entities)
        
        # Filter relationships
        filtered_relationships, rel_removed, rel_low_conf = _filter_relationships(
            relationships,
            valid_entity_ids
        )
        removed_count += rel_removed
        low_confidence_count += rel_low_conf
        
        # Track filtered counts
        filtered_counts = {
            "persons": len(filtered_persons),
            "vehicles": len(filtered_vehicles),
            "objects": len(filtered_objects),
            "text_detections": len(filtered_text),
            "relationships": len(filtered_relationships)
        }
        
        logger.info(
            f"Confidence filtering completed: "
            f"removed {removed_count} entities/relationships, "
            f"marked {low_confidence_count} as low_confidence"
        )
        
        return ConfidenceFilterResult(
            filtered_entities=filtered_entities,
            filtered_relationships=filtered_relationships,
            original_counts=original_counts,
            filtered_counts=filtered_counts,
            removed_count=removed_count,
            low_confidence_count=low_confidence_count,
            thresholds_applied=CONFIDENCE_THRESHOLDS
        )
    
    except ValidationError:
        raise
    
    except Exception as e:
        logger.error(f"Error during confidence filtering: {e}")
        raise ConfidenceFilterError(f"Confidence filtering failed: {e}")


def _filter_persons(persons: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], int, int]:
    """
    Filter persons by confidence threshold.
    
    Args:
        persons: List of person entities
    
    Returns:
        Tuple of (filtered_persons, removed_count, low_confidence_count)
    """
    
    threshold = CONFIDENCE_THRESHOLDS["person"]
    filtered = []
    removed = 0
    low_conf = 0
    
    for person in persons:
        # Validate confidence score exists
        if "confidence" not in person:
            logger.warning(f"Person {person.get('id')} missing confidence score, skipping")
            removed += 1
            continue
        
        confidence = person["confidence"]
        
        # Validate confidence score is valid
        if not validate_confidence_score(confidence):
            logger.warning(
                f"Person {person.get('id')} has invalid confidence score: {confidence}, skipping"
            )
            removed += 1
            continue
        
        # Filter by threshold
        if confidence >= threshold:
            # Mark as low confidence if in margin
            if is_low_confidence(confidence, threshold):
                person["low_confidence"] = True
                low_conf += 1
            
            filtered.append(person)
        else:
            logger.debug(
                f"Filtered person {person.get('id')} "
                f"(confidence={confidence:.2f} < threshold={threshold})"
            )
            removed += 1
    
    return filtered, removed, low_conf


def _filter_vehicles(vehicles: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], int, int]:
    """
    Filter vehicles by confidence threshold.
    
    Args:
        vehicles: List of vehicle entities
    
    Returns:
        Tuple of (filtered_vehicles, removed_count, low_confidence_count)
    """
    
    threshold = CONFIDENCE_THRESHOLDS["vehicle"]
    filtered = []
    removed = 0
    low_conf = 0
    
    for vehicle in vehicles:
        # Validate confidence score exists
        if "confidence" not in vehicle:
            logger.warning(f"Vehicle {vehicle.get('id')} missing confidence score, skipping")
            removed += 1
            continue
        
        confidence = vehicle["confidence"]
        
        # Validate confidence score is valid
        if not validate_confidence_score(confidence):
            logger.warning(
                f"Vehicle {vehicle.get('id')} has invalid confidence score: {confidence}, skipping"
            )
            removed += 1
            continue
        
        # Filter by threshold
        if confidence >= threshold:
            # Mark as low confidence if in margin
            if is_low_confidence(confidence, threshold):
                vehicle["low_confidence"] = True
                low_conf += 1
            
            filtered.append(vehicle)
        else:
            logger.debug(
                f"Filtered vehicle {vehicle.get('id')} "
                f"(confidence={confidence:.2f} < threshold={threshold})"
            )
            removed += 1
    
    return filtered, removed, low_conf


def _filter_objects(objects: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], int, int]:
    """
    Filter objects by confidence threshold.
    Uses category-specific thresholds (safety_equipment, tools, etc.).
    
    Args:
        objects: List of object entities
    
    Returns:
        Tuple of (filtered_objects, removed_count, low_confidence_count)
    """
    
    filtered = []
    removed = 0
    low_conf = 0
    
    for obj in objects:
        # Validate confidence score exists
        if "confidence" not in obj:
            logger.warning(f"Object {obj.get('id')} missing confidence score, skipping")
            removed += 1
            continue
        
        confidence = obj["confidence"]
        
        # Validate confidence score is valid
        if not validate_confidence_score(confidence):
            logger.warning(
                f"Object {obj.get('id')} has invalid confidence score: {confidence}, skipping"
            )
            removed += 1
            continue
        
        # Get threshold based on category
        category = obj.get("category", "")
        threshold = get_entity_threshold("object", category)
        
        # Filter by threshold
        if confidence >= threshold:
            # Mark as low confidence if in margin
            if is_low_confidence(confidence, threshold):
                obj["low_confidence"] = True
                low_conf += 1
            
            filtered.append(obj)
        else:
            logger.debug(
                f"Filtered object {obj.get('id')} "
                f"(confidence={confidence:.2f} < threshold={threshold}, category={category})"
            )
            removed += 1
    
    return filtered, removed, low_conf


def _filter_text_detections(
    text_detections: List[Dict[str, Any]]
) -> tuple[List[Dict[str, Any]], int, int]:
    """
    Filter text detections by confidence threshold.
    
    Args:
        text_detections: List of text detection entities
    
    Returns:
        Tuple of (filtered_text, removed_count, low_confidence_count)
    """
    
    threshold = CONFIDENCE_THRESHOLDS["text"]
    filtered = []
    removed = 0
    low_conf = 0
    
    for text in text_detections:
        # Validate confidence score exists
        if "confidence" not in text:
            logger.warning(f"Text detection {text.get('id')} missing confidence score, skipping")
            removed += 1
            continue
        
        confidence = text["confidence"]
        
        # Validate confidence score is valid
        if not validate_confidence_score(confidence):
            logger.warning(
                f"Text detection {text.get('id')} has invalid confidence score: {confidence}, skipping"
            )
            removed += 1
            continue
        
        # Filter by threshold
        if confidence >= threshold:
            # Mark as low confidence if in margin
            if is_low_confidence(confidence, threshold):
                text["low_confidence"] = True
                low_conf += 1
            
            filtered.append(text)
        else:
            logger.debug(
                f"Filtered text detection {text.get('id')} "
                f"(confidence={confidence:.2f} < threshold={threshold})"
            )
            removed += 1
    
    return filtered, removed, low_conf


def _filter_relationships(
    relationships: List[Dict[str, Any]],
    valid_entity_ids: set
) -> tuple[List[Dict[str, Any]], int, int]:
    """
    Filter relationships by confidence threshold and entity validity.
    
    Relationships are removed if:
    1. Confidence is below threshold
    2. Subject or object entity was filtered out
    
    Args:
        relationships: List of relationship dictionaries
        valid_entity_ids: Set of valid entity IDs after filtering
    
    Returns:
        Tuple of (filtered_relationships, removed_count, low_confidence_count)
    """
    
    filtered = []
    removed = 0
    low_conf = 0
    
    for rel in relationships:
        # Validate confidence score exists
        if "confidence" not in rel:
            logger.warning(f"Relationship {rel.get('id')} missing confidence score, skipping")
            removed += 1
            continue
        
        confidence = rel["confidence"]
        
        # Validate confidence score is valid
        if not validate_confidence_score(confidence):
            logger.warning(
                f"Relationship {rel.get('id')} has invalid confidence score: {confidence}, skipping"
            )
            removed += 1
            continue
        
        # Check if subject and object entities are valid
        subject_id = rel.get("subject_id")
        object_id = rel.get("object_id")
        
        if subject_id not in valid_entity_ids:
            logger.debug(
                f"Filtered relationship {rel.get('id')} "
                f"(subject entity {subject_id} was filtered out)"
            )
            removed += 1
            continue
        
        if object_id not in valid_entity_ids:
            logger.debug(
                f"Filtered relationship {rel.get('id')} "
                f"(object entity {object_id} was filtered out)"
            )
            removed += 1
            continue
        
        # Get threshold based on relationship type
        rel_type = rel.get("type", "")
        threshold = get_relationship_threshold(rel_type)
        
        # Filter by threshold
        if confidence >= threshold:
            # Mark as low confidence if in margin
            if is_low_confidence(confidence, threshold):
                rel["low_confidence"] = True
                low_conf += 1
            
            filtered.append(rel)
        else:
            logger.debug(
                f"Filtered relationship {rel.get('id')} "
                f"(confidence={confidence:.2f} < threshold={threshold}, type={rel_type})"
            )
            removed += 1
    
    return filtered, removed, low_conf


def _get_valid_entity_ids(entities: Dict[str, List[Dict[str, Any]]]) -> set:
    """
    Get set of valid entity IDs from filtered entities.
    
    Args:
        entities: Dictionary of filtered entities
    
    Returns:
        Set of entity IDs
    """
    
    entity_ids = set()
    
    for entity_type in ["persons", "vehicles", "objects", "text_detections"]:
        for entity in entities.get(entity_type, []):
            entity_id = entity.get("id")
            if entity_id:
                entity_ids.add(entity_id)
    
    return entity_ids


def validate_entity_confidence(entity: Dict[str, Any], entity_type: str) -> bool:
    """
    Validate that an entity has a valid confidence score.
    
    Args:
        entity: Entity dictionary
        entity_type: Type of entity (person, vehicle, object, text_detection)
    
    Returns:
        True if entity has valid confidence score
    
    Raises:
        ValidationError: If validation fails
    """
    
    # Check confidence exists
    if "confidence" not in entity:
        raise ValidationError(
            f"{entity_type} entity {entity.get('id')} missing confidence score"
        )
    
    confidence = entity["confidence"]
    
    # Validate confidence is a number
    if not isinstance(confidence, (int, float)):
        raise ValidationError(
            f"{entity_type} entity {entity.get('id')} has non-numeric confidence: {confidence}"
        )
    
    # Validate confidence is in valid range
    if not validate_confidence_score(confidence):
        raise ValidationError(
            f"{entity_type} entity {entity.get('id')} has invalid confidence score: {confidence}"
        )
    
    return True


def validate_relationship_confidence(relationship: Dict[str, Any]) -> bool:
    """
    Validate that a relationship has a valid confidence score.
    
    Args:
        relationship: Relationship dictionary
    
    Returns:
        True if relationship has valid confidence score
    
    Raises:
        ValidationError: If validation fails
    """
    
    # Check confidence exists
    if "confidence" not in relationship:
        raise ValidationError(
            f"Relationship {relationship.get('id')} missing confidence score"
        )
    
    confidence = relationship["confidence"]
    
    # Validate confidence is a number
    if not isinstance(confidence, (int, float)):
        raise ValidationError(
            f"Relationship {relationship.get('id')} has non-numeric confidence: {confidence}"
        )
    
    # Validate confidence is in valid range
    if not validate_confidence_score(confidence):
        raise ValidationError(
            f"Relationship {relationship.get('id')} has invalid confidence score: {confidence}"
        )
    
    return True


def validate_all_entities_have_confidence(
    entities: Dict[str, List[Dict[str, Any]]],
    relationships: List[Dict[str, Any]]
) -> bool:
    """
    Validate that all entities and relationships have confidence scores.
    
    This is a critical validation before Neo4j insertion to ensure
    data quality and prevent invalid data from entering the graph.
    
    Args:
        entities: Dictionary of entities by type
        relationships: List of relationships
    
    Returns:
        True if all entities and relationships have valid confidence scores
    
    Raises:
        ValidationError: If any entity or relationship is missing confidence score
    """
    
    logger.debug("Validating all entities have confidence scores")
    
    # Validate persons
    for person in entities.get("persons", []):
        validate_entity_confidence(person, "person")
    
    # Validate vehicles
    for vehicle in entities.get("vehicles", []):
        validate_entity_confidence(vehicle, "vehicle")
    
    # Validate objects
    for obj in entities.get("objects", []):
        validate_entity_confidence(obj, "object")
    
    # Validate text detections
    for text in entities.get("text_detections", []):
        validate_entity_confidence(text, "text_detection")
    
    # Validate relationships
    for rel in relationships:
        validate_relationship_confidence(rel)
    
    logger.debug("All entities and relationships have valid confidence scores")
    
    return True

