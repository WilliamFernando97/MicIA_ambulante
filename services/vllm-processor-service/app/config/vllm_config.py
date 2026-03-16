"""
VLLM Configuration for confidence thresholds and filtering parameters.
Defines confidence thresholds for entity detection and relationship detection.
"""

from typing import Dict

# Confidence thresholds for entity detection
# Entities with confidence below these thresholds will be filtered out
# Entities between threshold and threshold+0.15 will be marked as low_confidence
CONFIDENCE_THRESHOLDS: Dict[str, float] = {
    # Person detection threshold
    "person": 0.75,
    
    # Vehicle detection threshold
    "vehicle": 0.70,
    
    # Safety equipment detection threshold (hard hats, vests, gloves, etc.)
    "safety_equipment": 0.80,
    
    # Tool detection threshold (wrenches, hammers, drills, etc.)
    "tool": 0.65,
    
    # Text detection threshold (OCR)
    "text": 0.75,
    
    # Interaction relationship threshold (person using tool, etc.)
    "interaction": 0.70,
    
    # Spatial relationship threshold (near, next_to, behind, etc.)
    "spatial_relation": 0.60,
}

# Low confidence margin
# Entities with confidence between threshold and threshold + LOW_CONFIDENCE_MARGIN
# will be marked as low_confidence but still included
LOW_CONFIDENCE_MARGIN: float = 0.15

# Minimum confidence score (absolute minimum, regardless of entity type)
MINIMUM_CONFIDENCE: float = 0.50

# Maximum confidence score (for validation)
MAXIMUM_CONFIDENCE: float = 1.0

# Entity type to threshold mapping for objects
# Used to determine which threshold to apply based on object category
OBJECT_CATEGORY_THRESHOLDS: Dict[str, str] = {
    "safety_equipment": "safety_equipment",
    "tools": "tool",
    "construction_equipment": "tool",
    "signage": "text",
    "barriers": "tool",
    "containers": "tool",
}

# Relationship type to threshold mapping
RELATIONSHIP_TYPE_THRESHOLDS: Dict[str, str] = {
    "interaction": "interaction",
    "spatial": "spatial_relation",
    "wearing": "interaction",
    "movement": "spatial_relation",
}


def get_entity_threshold(entity_type: str, category: str = None) -> float:
    """
    Get confidence threshold for a specific entity type.
    
    Args:
        entity_type: Type of entity (person, vehicle, object, text_detection)
        category: Optional category for objects (safety_equipment, tools, etc.)
    
    Returns:
        Confidence threshold value
    """
    
    if entity_type == "person":
        return CONFIDENCE_THRESHOLDS["person"]
    
    elif entity_type == "vehicle":
        return CONFIDENCE_THRESHOLDS["vehicle"]
    
    elif entity_type == "object":
        if category:
            threshold_key = OBJECT_CATEGORY_THRESHOLDS.get(category, "tool")
            return CONFIDENCE_THRESHOLDS[threshold_key]
        return CONFIDENCE_THRESHOLDS["tool"]
    
    elif entity_type == "text_detection":
        return CONFIDENCE_THRESHOLDS["text"]
    
    else:
        # Default to tool threshold for unknown types
        return CONFIDENCE_THRESHOLDS["tool"]


def get_relationship_threshold(relationship_type: str) -> float:
    """
    Get confidence threshold for a specific relationship type.
    
    Args:
        relationship_type: Type of relationship (interaction, spatial, wearing, movement)
    
    Returns:
        Confidence threshold value
    """
    
    threshold_key = RELATIONSHIP_TYPE_THRESHOLDS.get(relationship_type, "spatial_relation")
    return CONFIDENCE_THRESHOLDS[threshold_key]


def is_low_confidence(confidence: float, threshold: float) -> bool:
    """
    Check if confidence score is in the low confidence range.
    
    Low confidence range is: threshold <= confidence < threshold + LOW_CONFIDENCE_MARGIN
    
    Args:
        confidence: Confidence score to check
        threshold: Threshold value
    
    Returns:
        True if confidence is in low confidence range
    """
    
    return threshold <= confidence < (threshold + LOW_CONFIDENCE_MARGIN)


def validate_confidence_score(confidence: float) -> bool:
    """
    Validate that confidence score is within valid range.
    
    Args:
        confidence: Confidence score to validate
    
    Returns:
        True if confidence is valid (between MINIMUM_CONFIDENCE and MAXIMUM_CONFIDENCE)
    """
    
    return MINIMUM_CONFIDENCE <= confidence <= MAXIMUM_CONFIDENCE

