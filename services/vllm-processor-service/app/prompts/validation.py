"""
Validation Prompt Template.
Self-critique mechanism to reduce hallucinations and improve detection accuracy.
"""

from typing import Dict, Any


def generate_validation_prompt(
    frame_number: int,
    timestamp: float,
    detected_entities: Dict[str, Any],
    detected_relationships: Dict[str, Any]
) -> str:
    """
    Generate validation prompt for VLLM model.
    
    This prompt instructs the model to validate and critique its own detections
    to reduce hallucinations and improve accuracy.
    
    Args:
        frame_number: Frame number in the video
        timestamp: Timestamp in seconds
        detected_entities: Previously detected entities
        detected_relationships: Previously detected relationships
    
    Returns:
        Formatted prompt string for validation
    """
    
    # Format detections for review
    entities_count = _count_entities(detected_entities)
    relationships_count = len(detected_relationships.get("relationships", []))
    
    prompt = f"""You are an expert video analysis AI assistant performing quality assurance on detection results.

You previously analyzed Frame #{frame_number} (Timestamp: {timestamp:.2f}s) and detected:
- {entities_count['persons']} person(s)
- {entities_count['vehicles']} vehicle(s)
- {entities_count['objects']} object(s)
- {entities_count['text_detections']} text detection(s)
- {relationships_count} relationship(s)

**TASK**: Review your detections and perform self-critique to identify potential errors or hallucinations.

**VALIDATION CRITERIA**:

1. **Confidence Score Validation**:
   - Are confidence scores realistic and justified?
   - Are there any detections with suspiciously high confidence (>0.95) that might be overconfident?
   - Are there any detections with very low confidence (<0.60) that should be removed?

2. **Entity Consistency**:
   - Do the detected entities make sense in the context of bodycam footage?
   - Are there any impossible or unlikely combinations?
   - Are entity descriptions consistent and specific?

3. **Relationship Validation**:
   - Do the relationships reference valid entity IDs?
   - Are the spatial relationships physically plausible?
   - Are interaction types appropriate for the entities involved?

4. **Hallucination Detection**:
   - Are there any detections that might be hallucinated (not actually visible)?
   - Are there any overly specific details that cannot be confirmed from the frame?
   - Are there any contradictory detections?

**OUTPUT FORMAT**: Return ONLY a valid JSON object with this exact structure:

{{
  "frame_number": {frame_number},
  "timestamp": {timestamp},
  "validation_result": {{
    "overall_quality": "high|medium|low",
    "confidence_in_detections": 0.85,
    "issues_found": [
      {{
        "severity": "high|medium|low",
        "type": "overconfident|underconfident|hallucination|inconsistency|missing_entity",
        "entity_id": "person_1",
        "description": "Confidence score of 0.98 seems too high for partially occluded person",
        "recommended_action": "reduce_confidence|remove|verify"
      }}
    ],
    "validated_entities": {{
      "persons": [
        {{
          "id": "person_1",
          "original_confidence": 0.98,
          "validated_confidence": 0.85,
          "validation_notes": "Reduced confidence due to partial occlusion",
          "keep": true
        }}
      ],
      "vehicles": [],
      "objects": [],
      "text_detections": []
    }},
    "validated_relationships": [
      {{
        "id": "rel_1",
        "original_confidence": 0.89,
        "validated_confidence": 0.89,
        "validation_notes": "Relationship appears accurate",
        "keep": true
      }}
    ],
    "recommendations": [
      "Consider re-analyzing frame with adjusted confidence thresholds",
      "Verify person_1 detection with additional context from adjacent frames"
    ]
  }}
}}

**CRITICAL REQUIREMENTS**:
1. Be honest and critical in your self-assessment
2. Flag any detections you're uncertain about
3. Adjust confidence scores to be more conservative if needed
4. Mark detections for removal if confidence is too low or detection is questionable
5. overall_quality should be "high" only if >90% of detections are reliable
6. confidence_in_detections should reflect your overall confidence in the entire detection set
7. Return ONLY the JSON object, no additional text or explanation

Perform validation now and return the JSON:"""

    return prompt


def _count_entities(detected_entities: Dict[str, Any]) -> Dict[str, int]:
    """
    Count entities by type.
    
    Args:
        detected_entities: Dictionary of detected entities
    
    Returns:
        Dictionary with counts for each entity type
    """
    
    entities = detected_entities.get("entities", {})
    
    return {
        "persons": len(entities.get("persons", [])),
        "vehicles": len(entities.get("vehicles", [])),
        "objects": len(entities.get("objects", [])),
        "text_detections": len(entities.get("text_detections", []))
    }


def get_validation_schema() -> Dict[str, Any]:
    """
    Get the expected JSON schema for validation output.
    
    Returns:
        Dictionary representing the expected JSON schema
    """
    
    return {
        "type": "object",
        "required": ["frame_number", "timestamp", "validation_result"],
        "properties": {
            "frame_number": {"type": "integer"},
            "timestamp": {"type": "number"},
            "validation_result": {
                "type": "object",
                "required": [
                    "overall_quality", "confidence_in_detections",
                    "issues_found", "validated_entities", "validated_relationships"
                ],
                "properties": {
                    "overall_quality": {"type": "string", "enum": ["high", "medium", "low"]},
                    "confidence_in_detections": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                    "issues_found": {"type": "array"},
                    "validated_entities": {"type": "object"},
                    "validated_relationships": {"type": "array"},
                    "recommendations": {"type": "array", "items": {"type": "string"}}
                }
            }
        }
    }

