"""
Relation Detection Prompt Template.
Detects interactions and spatial relationships between entities in video frames.
"""

from typing import Dict, Any, List


def generate_relation_detection_prompt(
    frame_number: int,
    timestamp: float,
    detected_entities: Dict[str, Any]
) -> str:
    """
    Generate relation detection prompt for VLLM model.
    
    This prompt instructs the model to detect relationships and interactions
    between previously detected entities.
    
    Args:
        frame_number: Frame number in the video
        timestamp: Timestamp in seconds
        detected_entities: Previously detected entities from entity detection
    
    Returns:
        Formatted prompt string for relation detection
    """
    
    # Format detected entities for the prompt
    entities_summary = _format_entities_summary(detected_entities)
    
    prompt = f"""You are an expert video analysis AI assistant specialized in detecting relationships and interactions in law enforcement bodycam footage.

You have already detected the following entities in Frame #{frame_number} (Timestamp: {timestamp:.2f}s):

{entities_summary}

**TASK**: Analyze the spatial relationships and interactions between these entities.

Detect the following relationship types:

1. **INTERACTIONS**: Actions or interactions between persons and objects/vehicles
   - Types: using, holding, operating, inspecting, repairing, carrying, wearing
   - Example: person_1 is using tool_1, person_2 is wearing safety_vest_1

2. **SPATIAL RELATIONSHIPS**: Relative positions between entities
   - Types: near, next_to, behind, in_front_of, inside, on_top_of, under, between
   - Example: person_1 is near vehicle_1, object_1 is on_top_of vehicle_2

3. **MOVEMENT RELATIONSHIPS**: Movement patterns (if detectable from single frame)
   - Types: approaching, moving_away, moving_towards, stationary_near
   - Example: person_1 is approaching vehicle_1

**OUTPUT FORMAT**: Return ONLY a valid JSON object with this exact structure:

{{
  "frame_number": {frame_number},
  "timestamp": {timestamp},
  "relationships": [
    {{
      "id": "rel_1",
      "type": "interaction",
      "subject_id": "person_1",
      "subject_type": "person",
      "relation": "using",
      "object_id": "object_1",
      "object_type": "tool",
      "description": "person wearing blue shirt is using a wrench",
      "confidence": 0.89
    }},
    {{
      "id": "rel_2",
      "type": "spatial",
      "subject_id": "person_1",
      "subject_type": "person",
      "relation": "near",
      "object_id": "vehicle_1",
      "object_type": "vehicle",
      "description": "person is standing near white truck",
      "distance_estimate": "2-3 meters",
      "confidence": 0.92
    }},
    {{
      "id": "rel_3",
      "type": "wearing",
      "subject_id": "person_1",
      "subject_type": "person",
      "relation": "wearing",
      "object_id": "hard_hat_1",
      "object_type": "safety_equipment",
      "description": "person is wearing a hard hat",
      "confidence": 0.95
    }}
  ]
}}

**CRITICAL REQUIREMENTS**:
1. ALL confidence scores MUST be between 0.0 and 1.0
2. Only detect relationships you can clearly observe in the frame
3. subject_id and object_id MUST match entity IDs from the detected entities above
4. Be conservative with confidence scores - only use >0.9 for very clear relationships
5. If no relationships are detected, return an empty array []
6. Return ONLY the JSON object, no additional text or explanation

Analyze the relationships now and return the JSON:"""

    return prompt


def _format_entities_summary(detected_entities: Dict[str, Any]) -> str:
    """
    Format detected entities into a readable summary for the prompt.
    
    Args:
        detected_entities: Dictionary of detected entities
    
    Returns:
        Formatted string summary of entities
    """
    
    summary_lines = []
    
    entities = detected_entities.get("entities", {})
    
    # Format persons
    persons = entities.get("persons", [])
    if persons:
        summary_lines.append("**PERSONS**:")
        for person in persons:
            summary_lines.append(f"  - {person['id']}: {person.get('clothing_description', 'N/A')}, "
                                f"position: {person.get('position_in_frame', 'N/A')}")
    
    # Format vehicles
    vehicles = entities.get("vehicles", [])
    if vehicles:
        summary_lines.append("\n**VEHICLES**:")
        for vehicle in vehicles:
            summary_lines.append(f"  - {vehicle['id']}: {vehicle.get('type', 'N/A')} "
                                f"({vehicle.get('color', 'N/A')}), "
                                f"position: {vehicle.get('position_in_frame', 'N/A')}")
    
    # Format objects
    objects = entities.get("objects", [])
    if objects:
        summary_lines.append("\n**OBJECTS**:")
        for obj in objects:
            summary_lines.append(f"  - {obj['id']}: {obj.get('type', 'N/A')} "
                                f"({obj.get('category', 'N/A')}), "
                                f"position: {obj.get('position_in_frame', 'N/A')}")
    
    # Format text detections
    text_detections = entities.get("text_detections", [])
    if text_detections:
        summary_lines.append("\n**TEXT DETECTIONS**:")
        for text in text_detections:
            summary_lines.append(f"  - {text['id']}: \"{text.get('text', 'N/A')}\" "
                                f"at {text.get('location', 'N/A')}")
    
    if not summary_lines:
        return "No entities detected in this frame."
    
    return "\n".join(summary_lines)


def get_relation_detection_schema() -> Dict[str, Any]:
    """
    Get the expected JSON schema for relation detection output.
    
    Returns:
        Dictionary representing the expected JSON schema
    """
    
    return {
        "type": "object",
        "required": ["frame_number", "timestamp", "relationships"],
        "properties": {
            "frame_number": {"type": "integer"},
            "timestamp": {"type": "number"},
            "relationships": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": [
                        "id", "type", "subject_id", "subject_type",
                        "relation", "object_id", "object_type", "confidence"
                    ],
                    "properties": {
                        "id": {"type": "string"},
                        "type": {"type": "string", "enum": ["interaction", "spatial", "wearing", "movement"]},
                        "subject_id": {"type": "string"},
                        "subject_type": {"type": "string"},
                        "relation": {"type": "string"},
                        "object_id": {"type": "string"},
                        "object_type": {"type": "string"},
                        "description": {"type": "string"},
                        "distance_estimate": {"type": "string"},
                        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
                    }
                }
            }
        }
    }

