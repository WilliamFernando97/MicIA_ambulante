"""
Entity Detection Prompt Template.
Detects persons, vehicles, objects, and text in video frames with confidence scores.
"""

from typing import Dict, Any


def generate_entity_detection_prompt(frame_number: int, timestamp: float) -> str:
    """
    Generate entity detection prompt for VLLM model.
    
    This prompt instructs the model to detect and classify entities in the video frame
    with confidence scores for each detection.
    
    Args:
        frame_number: Frame number in the video
        timestamp: Timestamp in seconds
    
    Returns:
        Formatted prompt string for entity detection
    """
    
    prompt = f"""You are an expert video analysis AI assistant specialized in detecting entities in law enforcement bodycam footage.

Analyze this video frame (Frame #{frame_number}, Timestamp: {timestamp:.2f}s) and detect ALL visible entities with high precision.

**TASK**: Identify and classify the following entity types:

1. **PERSONS**: Detect all people in the frame
   - Attributes: clothing_description, visible_features, position_in_frame, estimated_distance
   - Safety equipment: hard_hat, safety_vest, gloves, safety_glasses, boots
   - Tools/objects held: specify any tools or objects the person is holding

2. **VEHICLES**: Detect all vehicles in the frame
   - Type: car, truck, van, motorcycle, bicycle, etc.
   - Attributes: color, brand (if visible), license_plate (if visible), position_in_frame

3. **OBJECTS**: Detect significant objects and equipment
   - Categories: tools, safety_equipment, construction_equipment, signage, barriers, containers
   - Attributes: type, color, condition, position_in_frame

4. **TEXT**: Detect any visible text in the frame
   - Text content: exact text visible
   - Location: where the text appears (sign, vehicle, clothing, equipment, etc.)
   - Language: detected language

**OUTPUT FORMAT**: Return ONLY a valid JSON object with this exact structure:

{{
  "frame_number": {frame_number},
  "timestamp": {timestamp},
  "entities": {{
    "persons": [
      {{
        "id": "person_1",
        "clothing_description": "blue shirt, dark pants",
        "visible_features": "wearing hard hat",
        "position_in_frame": "center-left",
        "estimated_distance": "5-10 meters",
        "safety_equipment": ["hard_hat"],
        "tools_held": ["wrench"],
        "confidence": 0.95
      }}
    ],
    "vehicles": [
      {{
        "id": "vehicle_1",
        "type": "truck",
        "color": "white",
        "brand": "Ford",
        "license_plate": "ABC123",
        "position_in_frame": "background-right",
        "confidence": 0.88
      }}
    ],
    "objects": [
      {{
        "id": "object_1",
        "category": "tools",
        "type": "ladder",
        "color": "aluminum",
        "condition": "good",
        "position_in_frame": "center",
        "confidence": 0.92
      }}
    ],
    "text_detections": [
      {{
        "id": "text_1",
        "text": "CAUTION",
        "location": "warning sign",
        "language": "en",
        "confidence": 0.97
      }}
    ]
  }}
}}

**CRITICAL REQUIREMENTS**:
1. ALL confidence scores MUST be between 0.0 and 1.0
2. Only include entities you can actually see in the frame
3. Be conservative with confidence scores - only use >0.9 for very clear detections
4. If no entities of a type are detected, use an empty array []
5. Return ONLY the JSON object, no additional text or explanation

Analyze the frame now and return the JSON:"""

    return prompt


def get_entity_detection_schema() -> Dict[str, Any]:
    """
    Get the expected JSON schema for entity detection output.
    
    Returns:
        Dictionary representing the expected JSON schema
    """
    
    return {
        "type": "object",
        "required": ["frame_number", "timestamp", "entities"],
        "properties": {
            "frame_number": {"type": "integer"},
            "timestamp": {"type": "number"},
            "entities": {
                "type": "object",
                "required": ["persons", "vehicles", "objects", "text_detections"],
                "properties": {
                    "persons": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "confidence"],
                            "properties": {
                                "id": {"type": "string"},
                                "clothing_description": {"type": "string"},
                                "visible_features": {"type": "string"},
                                "position_in_frame": {"type": "string"},
                                "estimated_distance": {"type": "string"},
                                "safety_equipment": {"type": "array", "items": {"type": "string"}},
                                "tools_held": {"type": "array", "items": {"type": "string"}},
                                "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
                            }
                        }
                    },
                    "vehicles": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "type", "confidence"],
                            "properties": {
                                "id": {"type": "string"},
                                "type": {"type": "string"},
                                "color": {"type": "string"},
                                "brand": {"type": "string"},
                                "license_plate": {"type": "string"},
                                "position_in_frame": {"type": "string"},
                                "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
                            }
                        }
                    },
                    "objects": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "category", "type", "confidence"],
                            "properties": {
                                "id": {"type": "string"},
                                "category": {"type": "string"},
                                "type": {"type": "string"},
                                "color": {"type": "string"},
                                "condition": {"type": "string"},
                                "position_in_frame": {"type": "string"},
                                "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
                            }
                        }
                    },
                    "text_detections": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "text", "confidence"],
                            "properties": {
                                "id": {"type": "string"},
                                "text": {"type": "string"},
                                "location": {"type": "string"},
                                "language": {"type": "string"},
                                "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
                            }
                        }
                    }
                }
            }
        }
    }

