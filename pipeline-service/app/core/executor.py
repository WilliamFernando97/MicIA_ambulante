"""
Ejecutor del Pipeline LangGraph
Wrapper que ejecuta el grafo y reporta progreso

Usa copias locales de graph/ y config/ incluidas en pipeline-service/
"""
import os
import asyncio
import logging
from typing import Dict, Any, Callable, Optional
from datetime import datetime

from app.jobs.manager import JobInfo, JobStatus
from app.core.config import settings

logger = logging.getLogger(__name__)

# Mapeo de nodos a porcentaje de progreso
NODE_PROGRESS_MAP = {
    "download": 10,
    "transcription": 40,
    "conversation_separator": 55,
    "analysis": 85,
    "output": 95,
    "data_visualization": 100
}


class PipelineExecutor:
    """
    Ejecutor del pipeline de análisis Farmamia.
    Envuelve el grafo de LangGraph y reporta progreso.
    """
    
    def __init__(self):
        self._graph = None
        self._config = None
        self._imports_loaded = False
    
    def _lazy_load_imports(self):
        """Carga lazy de imports pesados (grafo y config)"""
        if self._imports_loaded:
            return
        
        try:
            from graph.farmamia_graph import build_netlife_graph
            from graph.state import FarmamiaProcessingState, PipelineMetrics
            from config.farmamia_config import FARMAMIA_CONFIG
            
            self._graph = build_netlife_graph()
            self._config = FARMAMIA_CONFIG
            self._FarmamiaProcessingState = FarmamiaProcessingState
            self._PipelineMetrics = PipelineMetrics
            self._imports_loaded = True
            
            logger.info("✅ Pipeline imports cargados correctamente")
            
        except ImportError as e:
            logger.error(f"❌ Error importando módulos del pipeline: {e}")
            raise RuntimeError(f"No se pudieron cargar los módulos del pipeline: {e}")
    
    def _create_initial_state(self, params: dict) -> dict:
        """Crea el estado inicial del pipeline"""
        self._lazy_load_imports()
        
        metrics = self._PipelineMetrics()
        
        # Configurar visualizaciones según parámetro
        config = dict(self._config)  # Copia para no mutar el original
        if "visualization_settings" not in config:
            config["visualization_settings"] = {}
        config["visualization_settings"]["generate_visualizations"] = params.get(
            "generate_visualizations", True
        )
        
        return {
            "dia": params["dia"],
            "mes": params["mes"],
            "mes_num": params["mes_num"],
            "anio": params["anio"],
            "config": config,
            "audio_files_downloaded": [],
            "transcriptions": [],
            "conversations": [],
            "analysis_results": [],
            "final_dataframe": None,
            "errors": [],
            "processing_logs": [],
            "performance_metrics": metrics
        }
    
    async def execute_async(
        self, 
        job: JobInfo,
        on_node_start: Optional[Callable[[str], None]] = None,
        on_node_complete: Optional[Callable[[str, bool], None]] = None
    ) -> Dict[str, Any]:
        """
        Ejecuta el pipeline de forma asíncrona.
        
        Args:
            job: JobInfo con los parámetros y donde reportar progreso
            on_node_start: Callback al iniciar un nodo
            on_node_complete: Callback al completar un nodo
            
        Returns:
            Dict con resultados del pipeline
        """
        self._lazy_load_imports()
        
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now()
        job.add_log(f"🚀 Iniciando pipeline para {job.params['dia']}/{job.params['mes_num']}/{job.params['anio']}")
        
        try:
            # Crear estado inicial
            initial_state = self._create_initial_state(job.params)
            metrics = initial_state["performance_metrics"]
            metrics.start_pipeline()
            
            # Ejecutar grafo en thread separado para no bloquear
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._execute_with_tracking(initial_state, job)
            )
            
            # Finalizar métricas
            metrics.end_pipeline()
            
            # Procesar resultado
            errors = result.get("errors", [])
            success = len(errors) == 0
            
            job.metrics = metrics.get_summary()
            job.result = {
                "output_files": self._extract_output_files(result),
                "final_state": {
                    "audio_files": len(result.get("audio_files_downloaded", [])),
                    "transcriptions": len(result.get("transcriptions", [])),
                    "conversations": len(result.get("conversations", [])),
                    "analyses": len(result.get("analysis_results", []))
                }
            }
            
            if success:
                job.status = JobStatus.COMPLETED
                job.progress_percent = 100
                job.add_log("✅ Pipeline completado exitosamente")
            else:
                job.status = JobStatus.FAILED
                for error in errors:
                    job.add_error(error)
                job.add_log(f"❌ Pipeline fallido con {len(errors)} errores")
            
            job.completed_at = datetime.now()
            
            return {
                "success": success,
                "job_id": job.job_id,
                "metrics": job.metrics,
                "errors": errors
            }
            
        except asyncio.CancelledError:
            job.status = JobStatus.CANCELLED
            job.completed_at = datetime.now()
            job.add_log("⛔ Pipeline cancelado")
            raise
            
        except Exception as e:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.now()
            job.add_error(str(e))
            logger.exception(f"Error ejecutando pipeline: {e}")
            return {
                "success": False,
                "job_id": job.job_id,
                "errors": [str(e)]
            }
    
    def _execute_with_tracking(self, initial_state: dict, job: JobInfo) -> dict:
        """
        Ejecuta el grafo con tracking de progreso.
        Este método corre en un thread separado.
        """
        # Hook para tracking de nodos (si LangGraph lo soporta)
        # Por ahora ejecutamos el grafo completo
        
        job.start_node("download")
        job.progress_percent = NODE_PROGRESS_MAP.get("download", 0)
        
        try:
            result = self._graph.invoke(initial_state)
            
            # Actualizar progreso basado en logs del resultado
            logs = result.get("processing_logs", [])
            for log in logs:
                job.add_log(log)
            
            # Marcar nodos como completados basado en el estado final
            if result.get("audio_files_downloaded"):
                job.complete_node("download", True, len(result["audio_files_downloaded"]))
                job.progress_percent = NODE_PROGRESS_MAP.get("download", 10)
            
            if result.get("transcriptions"):
                job.start_node("transcription")
                job.complete_node("transcription", True, len(result["transcriptions"]))
                job.progress_percent = NODE_PROGRESS_MAP.get("transcription", 40)
            
            if result.get("conversations"):
                job.start_node("conversation_separator")
                job.complete_node("conversation_separator", True, len(result["conversations"]))
                job.progress_percent = NODE_PROGRESS_MAP.get("conversation_separator", 55)
            
            if result.get("analysis_results"):
                job.start_node("analysis")
                job.complete_node("analysis", True, len(result["analysis_results"]))
                job.progress_percent = NODE_PROGRESS_MAP.get("analysis", 85)
            
            if result.get("final_dataframe") is not None:
                job.start_node("output")
                job.complete_node("output", True)
                job.progress_percent = NODE_PROGRESS_MAP.get("output", 95)
            
            return result
            
        except Exception as e:
            job.add_error(f"Error en ejecución del grafo: {str(e)}")
            raise
    
    def _extract_output_files(self, result: dict) -> list:
        """Extrae la lista de archivos de output generados"""
        output_files = []
        
        # Los archivos se generan en el output_node
        config = result.get("config", {})
        output_settings = config.get("output_settings", {})
        results_path = output_settings.get("results_path", "")
        
        if results_path:
            # Listar archivos generados (CSV, XLSX, PDF)
            import glob
            for ext in ["*.csv", "*.xlsx", "*.pdf"]:
                pattern = os.path.join(results_path, "**", ext)
                output_files.extend(glob.glob(pattern, recursive=True))
        
        return output_files


# Instancia global del executor
pipeline_executor = PipelineExecutor()

