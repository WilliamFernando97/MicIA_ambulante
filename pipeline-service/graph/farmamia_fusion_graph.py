"""
MicIA Pipeline Graph (Actualizado según reunión)

Pipeline de LangGraph que integra:
- Audio Pipeline (existente)
- Video Pipeline (nuevo flujo: Receive → YOLO → CLIP → Milvus)
- Timestamping (LO MÁS IMPORTANTE - unifica audio y video)

CAMBIOS según reunión:
- ELIMINADO: Fusion Nodes complejos (Product Fusion, Purchase Classifier, Opportunity Detector)
- SIMPLIFICADO: Video Pipeline (sin FFmpeg, recibe frames del APK)
- NUEVO: Timestamping como nodo central de unificación
- NUEVO: Pipeline YOLO → CLIP → Milvus para detección de productos
"""

import logging
from typing import Dict, Any, Literal
from datetime import datetime

from langgraph.graph import StateGraph, START, END

from graph.state import FusionPipelineState, create_initial_state

# ============================================================================
# IMPORTAR NODOS
# ============================================================================

# Nodos de Audio (existentes)
from graph.nodes import (
    download_node,
    audio_cleaning_node,
    transcription_node,
    conversation_separator_node,
    analysis_node,
)

# Nodos de Seguridad
from graph.nodes import (
    anonymize_node,
    encrypt_conversations_node,
    should_anonymize,
    should_encrypt,
)

# Nodos de Video (ACTUALIZADOS FASE 3)
from graph.nodes.video_nodes import (
    receive_frames_node,
    yolo_detection_node,
    clip_embedding_node,
    product_match_node,
    gemini_context_node,  # FASE 3: Análisis contextual con Gemini
    video_cleanup_node,
    should_process_video,
    has_frames,
    has_yolo_detections,
)

# Nodos de Timestamping (NUEVO - Reemplaza Fusion)
from graph.nodes.fusion_nodes import (
    timestamping_node,
    final_consolidation_node,
    should_run_timestamping,
    # FASE 4: Neo4j persistence
    neo4j_persist_node,
    should_persist_neo4j,
)

# Nodos de Persistencia
from graph.nodes import mongo_persist_node

logger = logging.getLogger(__name__)


# ============================================================================
# NODOS WRAPPER CON LOGGING Y MANEJO DE ERRORES
# ============================================================================

def _wrap_node(node_func, node_name: str):
    """
    Wrapper para agregar logging y manejo de errores a cada nodo.
    Implementa patrón similar a AWS Step Functions.
    
    IMPORTANTE: Solo retorna las claves que el nodo modificó/agregó,
    para evitar errores de LangGraph INVALID_CONCURRENT_GRAPH_UPDATE
    cuando nodos corren en paralelo.
    """
    def wrapped(state: FusionPipelineState) -> Dict[str, Any]:
        logger.info(f"▶️  Iniciando nodo: {node_name}")
        start_time = datetime.now()
        
        try:
            # Ejecutar nodo
            result = node_func(state)
            
            processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            logger.info(f"✅ Nodo {node_name} completado ({processing_time_ms:.0f}ms)")
            
            # Filtrar: solo retornar claves nuevas o modificadas
            # Esto evita INVALID_CONCURRENT_GRAPH_UPDATE en nodos paralelos
            changed = {"current_stage": node_name}
            for key, value in result.items():
                if key not in state or state.get(key) is not value:
                    changed[key] = value
            
            return changed
            
        except Exception as e:
            processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            logger.error(f"❌ Error en nodo {node_name}: {str(e)} ({processing_time_ms:.0f}ms)")
            
            # Agregar error al estado pero continuar (patrón AWS)
            errors = list(state.get("errors", []))
            errors.append({
                "node": node_name,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            })
            
            return {
                "errors": errors,
                "current_stage": node_name,
                f"{node_name}_error": str(e),
            }
    
    return wrapped


# ============================================================================
# NODOS DE BIFURCACIÓN/ROUTING
# ============================================================================

def audio_video_router(state: FusionPipelineState) -> Literal["audio_only", "video_only", "both", "none"]:
    """
    Decide qué pipelines ejecutar basado en los datos disponibles.
    """
    has_audio = bool(state.get("audio_path"))
    has_video = bool(state.get("frames_data")) or bool(state.get("video_path"))
    
    if has_audio and has_video:
        logger.info("📌 Router: Ejecutando AUDIO + VIDEO (paralelo)")
        return "both"
    elif has_audio:
        logger.info("📌 Router: Ejecutando solo AUDIO")
        return "audio_only"
    elif has_video:
        logger.info("📌 Router: Ejecutando solo VIDEO")
        return "video_only"
    else:
        logger.warning("📌 Router: No hay audio ni video")
        return "none"


def timestamping_router(state: FusionPipelineState) -> Literal["run_timestamping", "skip_timestamping"]:
    """
    Decide si ejecutar timestamping basado en los análisis disponibles.
    """
    has_audio_data = bool(state.get("transcription_segments")) or bool(state.get("audio_analysis"))
    has_video_data = bool(state.get("detected_products"))
    
    if has_audio_data or has_video_data:
        logger.info("📌 Router: Ejecutando TIMESTAMPING")
        return "run_timestamping"
    else:
        logger.info("📌 Router: Saltando timestamping (sin datos)")
        return "skip_timestamping"


def yolo_result_router(state: FusionPipelineState) -> Literal["continue", "skip", "retry"]:
    """
    Router para resultado de YOLO (patrón AWS Step Functions).
    """
    if state.get("yolo_error"):
        retry_count = state.get("yolo_retry_count", 0)
        if retry_count < 3:
            logger.warning(f"🔄 YOLO retry {retry_count + 1}/3")
            return "retry"
        else:
            logger.error("❌ YOLO max retries exceeded, skipping")
            return "skip"
    
    if has_yolo_detections(state):
        return "continue"
    else:
        logger.info("No se detectaron objetos, continuando sin detecciones")
        return "continue"  # Continuar aunque no haya detecciones


# ============================================================================
# NODO JOIN PARA SINCRONIZAR PIPELINES PARALELOS
# ============================================================================

def join_audio_video_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Nodo de sincronización después de pipelines paralelos.
    Prepara datos para el timestamping.
    
    IMPORTANTE: Retorna dict vacío (no modifica estado) para evitar
    conflictos con actualizaciones concurrentes de LangGraph.
    """
    logger.info("🔀 Join: Audio y Video completados, preparando timestamping...")
    
    # Log resumen
    has_audio = bool(state.get("audio_analysis")) or bool(state.get("transcription_segments"))
    has_video = bool(state.get("detected_products"))
    
    logger.info(f"   Audio disponible: {'✅' if has_audio else '❌'}")
    logger.info(f"   Video disponible: {'✅' if has_video else '❌'}")
    
    # Solo retornar el stage actual, no spread del state completo
    return {"current_stage": "join_av"}


# ============================================================================
# CONSTRUIR EL GRAFO (SIMPLIFICADO)
# ============================================================================

def build_pipeline_graph() -> StateGraph:
    """
    Construye el grafo del pipeline MicIA.
    
    Estructura simplificada:
    
    START
      │
      ▼
    [Router] ──┬──────────────────────────────────┐
               │                                  │
               ▼                                  ▼
    ┌──────────────────────┐         ┌──────────────────────┐
    │   AUDIO PIPELINE     │         │   VIDEO PIPELINE     │
    │ ──────────────────── │         │ ──────────────────── │
    │ 1. Download          │         │ 1. Receive Frames    │
    │ 2. Clean Audio       │         │ 2. YOLO Detection    │
    │ 3. Transcribe        │         │ 3. CLIP Embedding    │
    │ 4. Anonymize         │         │ 4. Product Match     │
    │ 5. Separate Convs    │         │    (Milvus)          │
    │ 6. Analyze           │         │ 5. Cleanup           │
    └──────────────────────┘         └──────────────────────┘
               │                              │
               └──────────┬───────────────────┘
                          ▼
                    [JOIN NODE]
                          │
                          ▼
            ┌─────────────────────────┐
            │     ⏱️ TIMESTAMPING     │ ◄── LO MÁS IMPORTANTE
            │ ─────────────────────── │
            │ Unifica Audio + Video   │
            │ por timestamp           │
            └─────────────────────────┘
                          │
                          ▼
            ┌─────────────────────────┐
            │     OUTPUT PIPELINE     │
            │ ─────────────────────── │
            │ 1. Consolidate          │
            │ 2. Encrypt              │
            │ 3. Persist to MongoDB   │
            └─────────────────────────┘
                          │
                          ▼
                         END
    """
    
    logger.info("🏗️  Construyendo grafo MicIA Pipeline...")
    
    graph = StateGraph(FusionPipelineState)
    
    # ═══════════════════════════════════════════════════════════════════════
    # AGREGAR NODOS
    # ═══════════════════════════════════════════════════════════════════════
    
    # --- AUDIO PIPELINE ---
    graph.add_node("audio_download", _wrap_node(download_node, "audio_download"))
    graph.add_node("audio_clean", _wrap_node(audio_cleaning_node, "audio_clean"))
    graph.add_node("audio_transcribe", _wrap_node(transcription_node, "audio_transcribe"))
    graph.add_node("audio_anonymize", _wrap_node(anonymize_node, "audio_anonymize"))
    graph.add_node("audio_separate", _wrap_node(conversation_separator_node, "audio_separate"))
    graph.add_node("audio_analyze", _wrap_node(analysis_node, "audio_analyze"))
    
    # --- VIDEO PIPELINE (FASE 3: Incluye Gemini) ---
    graph.add_node("video_receive", _wrap_node(receive_frames_node, "video_receive"))
    graph.add_node("video_yolo", _wrap_node(yolo_detection_node, "video_yolo"))
    graph.add_node("video_clip", _wrap_node(clip_embedding_node, "video_clip"))
    graph.add_node("video_match", _wrap_node(product_match_node, "video_match"))
    graph.add_node("video_gemini", _wrap_node(gemini_context_node, "video_gemini"))  # FASE 3
    graph.add_node("video_cleanup", _wrap_node(video_cleanup_node, "video_cleanup"))
    
    # --- JOIN NODE ---
    graph.add_node("join_av", join_audio_video_node)
    
    # --- TIMESTAMPING (LO MÁS IMPORTANTE) ---
    graph.add_node("timestamping", _wrap_node(timestamping_node, "timestamping"))
    
    # --- NEO4J PERSIST (FASE 4) ---
    graph.add_node("neo4j_persist", _wrap_node(neo4j_persist_node, "neo4j_persist"))
    
    # --- OUTPUT PIPELINE ---
    graph.add_node("consolidate", _wrap_node(final_consolidation_node, "consolidate"))
    graph.add_node("encrypt", _wrap_node(encrypt_conversations_node, "encrypt"))
    graph.add_node("persist_mongo", _wrap_node(mongo_persist_node, "persist_mongo"))
    
    # --- NODOS DE BYPASS (retornan solo stage para evitar conflictos concurrentes) ---
    graph.add_node("audio_skip", lambda state: {"current_stage": "audio_skip"})
    graph.add_node("video_skip", lambda state: {"current_stage": "video_skip"})
    graph.add_node("timestamping_skip", lambda state: {"current_stage": "timestamping_skip"})
    graph.add_node("neo4j_skip", lambda state: {"current_stage": "neo4j_skip"})
    
    # ═══════════════════════════════════════════════════════════════════════
    # AGREGAR EDGES
    # ═══════════════════════════════════════════════════════════════════════
    
    # --- ROUTER INICIAL ---
    # Nota: Cuando hay "both", ejecutamos audio y video en SECUENCIA
    # (audio primero, luego video) para evitar INVALID_CONCURRENT_GRAPH_UPDATE.
    # El video se procesa después del audio, antes del join.
    graph.add_conditional_edges(
        START,
        audio_video_router,
        {
            "both": "audio_download",
            "audio_only": "audio_download",
            "video_only": "video_receive",
            "none": "timestamping_skip",
        }
    )
    
    # --- AUDIO PIPELINE EDGES ---
    graph.add_edge("audio_download", "audio_clean")
    graph.add_edge("audio_clean", "audio_transcribe")
    graph.add_edge("audio_transcribe", "audio_anonymize")
    graph.add_edge("audio_anonymize", "audio_separate")
    graph.add_edge("audio_separate", "audio_analyze")
    
    # Después de audio, si hay video, procesarlo; si no, ir a join
    graph.add_conditional_edges(
        "audio_analyze",
        lambda state: "start_video" if (state.get("frames_data") or state.get("video_path")) else "go_join",
        {
            "start_video": "video_receive",
            "go_join": "join_av",
        }
    )
    
    # --- VIDEO PIPELINE EDGES (NUEVO FLUJO) ---
    graph.add_edge("video_receive", "video_yolo")
    
    # YOLO con manejo de errores estilo AWS
    graph.add_conditional_edges(
        "video_yolo",
        yolo_result_router,
        {
            "continue": "video_clip",
            "skip": "join_av",
            "retry": "video_yolo",  # Retry loop
        }
    )
    
    graph.add_edge("video_clip", "video_match")
    graph.add_edge("video_match", "video_gemini")  # FASE 3: Análisis Gemini después de match
    graph.add_edge("video_gemini", "video_cleanup")
    graph.add_edge("video_cleanup", "join_av")
    
    # --- TIMESTAMPING ROUTER ---
    graph.add_conditional_edges(
        "join_av",
        timestamping_router,
        {
            "run_timestamping": "timestamping",
            "skip_timestamping": "timestamping_skip",
        }
    )
    
    # --- TIMESTAMPING → CONSOLIDATE → NEO4J → OUTPUT ---
    graph.add_edge("timestamping", "consolidate")
    graph.add_edge("timestamping_skip", "consolidate")

    graph.add_conditional_edges(
        "consolidate",
        lambda state: "persist_neo4j" if should_persist_neo4j(state) else "skip_neo4j",
        {
            "persist_neo4j": "neo4j_persist",
            "skip_neo4j": "neo4j_skip",
        }
    )

    graph.add_edge("neo4j_persist", "encrypt")
    graph.add_edge("neo4j_skip", "encrypt")

    # Output pipeline
    graph.add_edge("encrypt", "persist_mongo")
    graph.add_edge("persist_mongo", END)
    
    # --- SKIP EDGES ---
    graph.add_edge("audio_skip", "join_av")
    graph.add_edge("video_skip", "join_av")
    
    logger.info("✅ Grafo MicIA Pipeline construido correctamente")
    
    return graph.compile()


# ============================================================================
# INSTANCIA DEL GRAFO
# ============================================================================

# Grafo compilado listo para usar
micia_pipeline = build_pipeline_graph()

# Alias para compatibilidad
fusion_pipeline = micia_pipeline


# ============================================================================
# FUNCIONES DE EJECUCIÓN
# ============================================================================

async def run_pipeline(
    session_id: str,
    frames_data: list = None,
    audio_path: str = None,
    location_id: str = None,
    session_type: str = "counter_station",
    sync_timestamp: int = None,
) -> FusionPipelineState:
    """
    Ejecuta el pipeline MicIA completo.
    
    Args:
        session_id: ID único de la sesión
        frames_data: Lista de frames del APK [{"path": ..., "timestamp": ...}]
        audio_path: Ruta del audio en MinIO
        location_id: ID de ubicación
        session_type: Tipo de sesión
        sync_timestamp: Timestamp de sincronización
        
    Returns:
        Estado final con todos los análisis
    """
    logger.info(f"🚀 Iniciando pipeline MicIA para sesión: {session_id}")
    
    # Crear estado inicial
    initial_state = create_initial_state(
        session_id=session_id,
        video_path=None,  # Ya no usamos video_path, usamos frames_data
        audio_path=audio_path,
        location_id=location_id,
        session_type=session_type,
        sync_timestamp=sync_timestamp,
    )
    
    # Agregar frames_data al estado
    if frames_data:
        initial_state["frames_data"] = frames_data
    
    # Ejecutar el grafo
    try:
        final_state = await micia_pipeline.ainvoke(initial_state)
        
        # Marcar como completado
        final_state["status"] = "completed"
        final_state["completed_at"] = datetime.utcnow().isoformat()
        
        logger.info(f"✅ Pipeline completado para sesión: {session_id}")
        
        return final_state
        
    except Exception as e:
        logger.error(f"❌ Error en pipeline para sesión {session_id}: {str(e)}")
        
        return {
            **initial_state,
            "status": "failed",
            "completed_at": datetime.utcnow().isoformat(),
            "failure_reason": str(e),
        }


def run_pipeline_sync(
    session_id: str,
    frames_data: list = None,
    audio_path: str = None,
    location_id: str = None,
    session_type: str = "counter_station",
    sync_timestamp: int = None,
) -> FusionPipelineState:
    """
    Versión síncrona del pipeline.
    """
    import asyncio
    
    return asyncio.run(run_pipeline(
        session_id=session_id,
        frames_data=frames_data,
        audio_path=audio_path,
        location_id=location_id,
        session_type=session_type,
        sync_timestamp=sync_timestamp,
    ))


# ============================================================================
# ALIASES PARA COMPATIBILIDAD
# ============================================================================

# Mantener nombres anteriores para no romper imports existentes
run_fusion_pipeline = run_pipeline
run_fusion_pipeline_sync = run_pipeline_sync
build_fusion_graph = build_pipeline_graph
