# Nodes module - Nodos del pipeline MicIA Multimodal (Actualizado)

# ============================================================================
# Nodos de Audio Pipeline (existentes - usando adaptadores)
# ============================================================================
from .adapters import (
    download_node,
    audio_cleaning_node,
    transcription_node,
    conversation_separator_node,
    analysis_node,
    mongo_persist_node,
    output_node,
    data_visualization_node,
    charts_updater_node,
    metadata_extractor_node,
    rag_inteligente_node,
)

# ============================================================================
# Nodos de Seguridad
# ============================================================================
from .anonymize_node import anonymize_node, should_anonymize
from .encrypt_node import encrypt_conversations_node, should_encrypt

# ============================================================================
# Nodos de Video (ACTUALIZADOS FASE 3)
# ============================================================================
from .video_nodes import (
    # Nodos principales
    receive_frames_node,
    yolo_detection_node,
    clip_embedding_node,
    product_match_node,
    gemini_context_node,  # FASE 3: Análisis contextual con Gemini
    video_cleanup_node,
    # Funciones condicionales
    should_process_video,
    has_frames,
    has_yolo_detections,
    has_clip_embeddings,
    # DEPRECATED (mantener por compatibilidad)
    video_download_node,
    frame_extraction_node,
    product_detection_node,
    action_detection_node,
)

# ============================================================================
# Nodos de Timestamping (ACTUALIZADOS - Reemplaza fusión compleja)
# ============================================================================
from .fusion_nodes import (
    # Nuevos nodos
    timestamping_node,
    final_consolidation_node,
    # FASE 4: Neo4j persist
    neo4j_persist_node,
    # Funciones condicionales
    should_run_timestamping,
    has_unified_timeline,
    should_persist_neo4j,  # FASE 4
    # DEPRECATED (mantener por compatibilidad)
    product_fusion_node,
    purchase_classifier_node,
    opportunity_detector_node,
    should_run_fusion,
    has_fused_products,
)

__all__ = [
    # =========================================================================
    # Audio pipeline
    # =========================================================================
    "download_node",
    "audio_cleaning_node",
    "transcription_node",
    "conversation_separator_node",
    "analysis_node",
    "mongo_persist_node",
    "output_node",
    
    # Visualización
    "data_visualization_node",
    "charts_updater_node",
    "metadata_extractor_node",
    "rag_inteligente_node",
    
    # =========================================================================
    # Seguridad
    # =========================================================================
    "anonymize_node",
    "should_anonymize",
    "encrypt_conversations_node",
    "should_encrypt",
    
    # =========================================================================
    # Video (FASE 3)
    # =========================================================================
    "receive_frames_node",
    "yolo_detection_node",
    "clip_embedding_node",
    "product_match_node",
    "gemini_context_node",  # FASE 3
    "video_cleanup_node",
    "should_process_video",
    "has_frames",
    "has_yolo_detections",
    "has_clip_embeddings",
    
    # Video DEPRECATED
    "video_download_node",
    "frame_extraction_node",
    "product_detection_node",
    "action_detection_node",
    
    # =========================================================================
    # Timestamping (REEMPLAZA FUSIÓN)
    # =========================================================================
    "timestamping_node",
    "final_consolidation_node",
    "should_run_timestamping",
    "has_unified_timeline",
    # FASE 4: Neo4j
    "neo4j_persist_node",
    "should_persist_neo4j",
    
    # Fusión DEPRECATED
    "product_fusion_node",
    "purchase_classifier_node",
    "opportunity_detector_node",
    "should_run_fusion",
    "has_fused_products",
]
