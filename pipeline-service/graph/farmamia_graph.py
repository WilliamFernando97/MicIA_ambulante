"""
Grafo principal de Farmamia que define el flujo de procesamiento de conversaciones
"""

from langgraph.graph import StateGraph, END
from typing import Dict, Any
import logging

from graph.state import FarmamiaProcessingState
from graph.nodes.download_node import download_audio_files
from graph.nodes.transcription_node import transcribe_audios
from graph.nodes.conversation_separator_node import separate_conversations
from graph.nodes.analysis_node import analyze_conversations
from graph.nodes.output_node import generate_output
from graph.nodes.data_visualization_node import generate_data_visualizations

logger = logging.getLogger(__name__)

def build_netlife_graph():
    """
    Construye el grafo de procesamiento de Farmamia
    
    Flujo:
    1. Download Node: Descarga archivos de audio desde SFTP
    2. Transcription Node: Transcribe audio usando WhisperX
    3. Conversation Separator: Separa conversaciones individuales
    4. Analysis Node: Analiza KPIs usando LLM + Milvus
    5. Output Node: Genera archivos CSV/XLSX
    6. Data Visualization Node: Genera visualizaciones y reporte PDF (OPCIONAL)
    """
    
    # Crear el grafo
    workflow = StateGraph(FarmamiaProcessingState)
    
    # Agregar nodos
    workflow.add_node("download", download_audio_files)
    workflow.add_node("transcription", transcribe_audios)
    workflow.add_node("conversation_separator", separate_conversations)
    workflow.add_node("analysis", analyze_conversations)
    workflow.add_node("output", generate_output)
    workflow.add_node("data_visualization", generate_data_visualizations)
    
    # Definir el flujo principal
    workflow.set_entry_point("download")
    workflow.add_edge("download", "transcription")
    workflow.add_edge("transcription", "conversation_separator")
    workflow.add_edge("conversation_separator", "analysis")
    workflow.add_edge("analysis", "output")
    
    # El nodo de visualización es opcional y se ejecuta después del output
    # No interfiere con el flujo principal
    workflow.add_conditional_edges(
        "output",
        should_generate_visualizations,
        {
            "visualize": "data_visualization",
            "end": END
        }
    )
    
    # Terminar después de visualizaciones
    workflow.add_edge("data_visualization", END)
    
    return workflow.compile()

def should_generate_visualizations(state: FarmamiaProcessingState) -> str:
    """
    Decide si generar visualizaciones basándose en la configuración
    """
    try:
        config = state.get("config", {})
        
        # Buscar en la configuración de visualizaciones
        viz_settings = config.get("visualization_settings", {})
        generate_viz = viz_settings.get("generate_visualizations", True)
        has_data = state.get("final_dataframe") is not None
        
        if generate_viz and has_data:
            logger.info("🎨 Generando visualizaciones de datos...")
            return "visualize"
        else:
            logger.info("⏭️ Saltando generación de visualizaciones")
            return "end"
            
    except Exception as e:
        logger.error(f"❌ Error decidiendo visualizaciones: {str(e)}")
        return "end" 