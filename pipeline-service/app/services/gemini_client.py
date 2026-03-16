"""
Gemini Client

Cliente para Google Gemini API (reemplaza LLaVA).
Usado para análisis de frames, correlación y preguntas sobre el timeline.

THREAD-SAFETY: google.generativeai (deprecated) NO es thread-safe para
llamadas concurrentes con imágenes.  Se usa un threading.Lock global para
serializar todas las llamadas a generate_content y evitar deadlocks cuando
LangGraph.ainvoke ejecuta nodos en hilos paralelos.
"""

import os
import base64
import json
import logging
import time
import threading
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

_gemini_lock = threading.Lock()

GEMINI_CALL_TIMEOUT = int(os.getenv("GEMINI_CALL_TIMEOUT", "45"))
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "2"))


@dataclass
class GeminiAnalysisResult:
    """Resultado del análisis con Gemini"""
    content: str
    parsed_json: Optional[Dict[str, Any]] = None
    success: bool = True
    error: Optional[str] = None
    tokens_used: int = 0
    latency_ms: float = 0
    retries: int = 0


class GeminiClient:
    """
    Cliente thread-safe para Google Gemini API.
    
    Todas las llamadas a generate_content se serializan con un Lock global
    para evitar deadlocks de la librería google.generativeai (deprecated).
    """
    
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        self.max_tokens = int(os.getenv("GEMINI_MAX_TOKENS", "2000"))
        self.temperature = float(os.getenv("GEMINI_TEMPERATURE", "0"))
        self.enabled = os.getenv("GEMINI_ENABLED", "true").lower() == "true"
        self.call_timeout = GEMINI_CALL_TIMEOUT
        self.max_retries = GEMINI_MAX_RETRIES
        
        self._model = None
        self._initialized = False
        self._total_calls = 0
        self._total_errors = 0
        self._total_timeouts = 0
        
        if self.api_key and self.enabled:
            self._initialize()
        else:
            logger.warning("Gemini no configurado o deshabilitado")
    
    def _initialize(self):
        """Inicializa el cliente de Gemini"""
        try:
            import google.generativeai as genai
            
            genai.configure(api_key=self.api_key)
            self._model = genai.GenerativeModel(self.model_name)
            self._initialized = True
            
            logger.info(
                f"Gemini inicializado - model={self.model_name} "
                f"timeout={self.call_timeout}s retries={self.max_retries}"
            )
            
        except ImportError:
            logger.error("google-generativeai no instalado")
            self._initialized = False
        except Exception as e:
            logger.error(f"Error inicializando Gemini: {e}")
            self._initialized = False
    
    def _safe_generate(self, content, gen_config: dict, call_label: str) -> Any:
        """
        Llama a generate_content de forma thread-safe, con timeout y retry.
        
        Serializa acceso con _gemini_lock para evitar deadlocks de la
        librería deprecated.  Agrega request_options.timeout para que la
        llamada HTTP no cuelgue indefinidamente.
        """
        last_error = None
        
        for attempt in range(1, self.max_retries + 1):
            wait_start = time.time()
            acquired = _gemini_lock.acquire(timeout=self.call_timeout + 10)
            wait_ms = (time.time() - wait_start) * 1000
            
            if not acquired:
                self._total_timeouts += 1
                msg = (
                    f"GEMINI_LOCK_TIMEOUT [{call_label}] "
                    f"attempt={attempt}/{self.max_retries} "
                    f"waited={wait_ms:.0f}ms - could not acquire lock"
                )
                logger.error(msg)
                last_error = Exception(msg)
                continue
            
            try:
                if wait_ms > 1000:
                    logger.warning(
                        f"GEMINI_LOCK_WAIT [{call_label}] "
                        f"waited={wait_ms:.0f}ms before acquiring lock"
                    )
                
                call_start = time.time()
                self._total_calls += 1
                
                response = self._model.generate_content(
                    content,
                    generation_config=gen_config,
                    request_options={"timeout": self.call_timeout},
                )
                
                call_ms = (time.time() - call_start) * 1000
                logger.info(
                    f"GEMINI_OK [{call_label}] "
                    f"attempt={attempt} latency={call_ms:.0f}ms "
                    f"total_calls={self._total_calls}"
                )
                return response
                
            except Exception as e:
                call_ms = (time.time() - call_start) * 1000
                self._total_errors += 1
                error_type = type(e).__name__
                logger.error(
                    f"GEMINI_ERROR [{call_label}] "
                    f"attempt={attempt}/{self.max_retries} "
                    f"latency={call_ms:.0f}ms error={error_type}: {e} "
                    f"total_errors={self._total_errors}"
                )
                last_error = e
                
                if attempt < self.max_retries:
                    backoff = 2 ** (attempt - 1)
                    logger.info(f"GEMINI_RETRY [{call_label}] backoff={backoff}s")
                    time.sleep(backoff)
            finally:
                _gemini_lock.release()
        
        raise last_error
    
    def _encode_image(self, image_path: str) -> str:
        """Codifica imagen a base64"""
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    
    def _get_image_mime_type(self, image_path: str) -> str:
        """Obtiene el MIME type de la imagen"""
        ext = Path(image_path).suffix.lower()
        mime_types = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        return mime_types.get(ext, "image/jpeg")
    
    def _parse_json_response(self, content: str) -> Optional[Dict]:
        """Parsea respuesta JSON del contenido"""
        try:
            clean = content.strip()
            if clean.startswith("```json"):
                clean = clean[7:]
            if clean.startswith("```"):
                clean = clean[3:]
            if clean.endswith("```"):
                clean = clean[:-3]
            return json.loads(clean.strip())
        except Exception:
            return None
    
    def get_stats(self) -> Dict[str, int]:
        """Retorna estadísticas de uso para auditoría"""
        return {
            "total_calls": self._total_calls,
            "total_errors": self._total_errors,
            "total_timeouts": self._total_timeouts,
        }
    
    def analyze_image(
        self,
        image_path: str,
        prompt: str,
        max_tokens: Optional[int] = None,
    ) -> GeminiAnalysisResult:
        """
        Analiza una imagen con un prompt específico.
        Thread-safe: serializada via _gemini_lock.
        """
        if not self._initialized:
            logger.warning("Gemini no inicializado")
            return GeminiAnalysisResult(
                content="", success=False,
                error="Gemini not initialized",
            )
        
        if not self.enabled:
            return GeminiAnalysisResult(
                content="", success=False,
                error="Gemini disabled",
            )
        
        fname = Path(image_path).name
        call_label = f"image:{fname}"
        start = time.time()
        
        try:
            from PIL import Image
            img = Image.open(image_path)
            
            response = self._safe_generate(
                [prompt, img],
                {"max_output_tokens": max_tokens or self.max_tokens,
                 "temperature": self.temperature},
                call_label,
            )
            
            content = response.text
            parsed = self._parse_json_response(content)
            tokens = int(len(content.split()) * 1.3)
            latency = (time.time() - start) * 1000
            
            return GeminiAnalysisResult(
                content=content,
                parsed_json=parsed,
                success=True,
                tokens_used=tokens,
                latency_ms=latency,
            )
            
        except Exception as e:
            latency = (time.time() - start) * 1000
            logger.error(
                f"GEMINI_ANALYZE_FAIL [{call_label}] "
                f"latency={latency:.0f}ms error={e}"
            )
            return GeminiAnalysisResult(
                content="", success=False,
                error=str(e), latency_ms=latency,
            )
    
    def generate_text(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
    ) -> GeminiAnalysisResult:
        """
        Genera texto basado en un prompt.
        Thread-safe: serializada via _gemini_lock.
        """
        if not self._initialized:
            return GeminiAnalysisResult(
                content="", success=False,
                error="Gemini not initialized",
            )
        
        call_label = f"text:{prompt[:40].replace(chr(10),' ')}"
        start = time.time()
        
        try:
            response = self._safe_generate(
                prompt,
                {"max_output_tokens": max_tokens or self.max_tokens,
                 "temperature": self.temperature},
                call_label,
            )
            
            content = response.text
            parsed = self._parse_json_response(content)
            latency = (time.time() - start) * 1000
            
            return GeminiAnalysisResult(
                content=content,
                parsed_json=parsed,
                success=True,
                latency_ms=latency,
            )
            
        except Exception as e:
            latency = (time.time() - start) * 1000
            logger.error(
                f"GEMINI_TEXT_FAIL [{call_label}] "
                f"latency={latency:.0f}ms error={e}"
            )
            return GeminiAnalysisResult(
                content="", success=False,
                error=str(e), latency_ms=latency,
            )
    
    def answer_question(
        self,
        question: str,
        context: str,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Responde una pregunta dado un contexto.
        
        Args:
            question: Pregunta del usuario
            context: Contexto (timeline, análisis, etc.)
            max_tokens: Máximo de tokens
            
        Returns:
            Respuesta en texto
        """
        prompt = f"""Eres un asistente de análisis de interacciones en punto de venta.

CONTEXTO:
{context}

PREGUNTA DEL USUARIO:
{question}

INSTRUCCIONES:
- Responde basándote ÚNICAMENTE en el contexto proporcionado
- Incluye timestamps cuando sea relevante
- Si no hay información suficiente, indícalo
- Sé conciso y directo

Responde en español.
"""
        
        result = self.generate_text(prompt, max_tokens)
        return result.content if result.success else f"Error: {result.error}"
    
    def correlate_audio_video(
        self,
        audio_text: str,
        video_products: List[Dict],
    ) -> GeminiAnalysisResult:
        """
        Correlaciona texto de audio con productos de video.
        
        Args:
            audio_text: Transcripción del audio
            video_products: Productos detectados en video
            
        Returns:
            Resultado con correlaciones
        """
        prompt = f"""Analiza si los productos mencionados en el audio coinciden con los detectados en video.

AUDIO (transcripción):
"{audio_text}"

PRODUCTOS DETECTADOS EN VIDEO:
{json.dumps(video_products, ensure_ascii=False, indent=2)}

TAREA:
1. Identifica productos mencionados en el audio
2. Busca coincidencias con los productos del video
3. Indica si hubo correlación

Responde SOLO en JSON:
{{
  "productos_audio": ["lista de productos mencionados"],
  "correlaciones": [
    {{
      "producto_audio": "nombre mencionado",
      "producto_video": "nombre detectado",
      "confianza": "alta|media|baja"
    }}
  ],
  "productos_sin_correlacion_audio": ["mencionados pero no vistos"],
  "productos_sin_correlacion_video": ["vistos pero no mencionados"]
}}
"""
        
        return self.generate_text(prompt)
    
    def analyze_pharmacy_frame(
        self,
        image_path: str,
        detected_products: Optional[List[Dict]] = None,
    ) -> GeminiAnalysisResult:
        """
        Analiza un frame de farmacia con detección automática de contexto.
        
        Auto-detecta si la imagen es de mostrador (counter) o pasillo/estante
        y adapta el análisis según corresponda. Compatible hacia atrás: los
        campos de counter siguen presentes, se agregan campos de incidencias
        solo cuando el contexto es pasillo/estante.
        """
        products_context = ""
        if detected_products:
            products_context = f"""
PRODUCTOS YA DETECTADOS POR SISTEMA AUTOMÁTICO:
{json.dumps(detected_products, ensure_ascii=False, indent=2)}

"""
        
        prompt = f"""Eres un asistente especializado en análisis visual para farmacias.

PASO 1 - DETECTA EL CONTEXTO de la imagen:
- MOSTRADOR: Área de atención/caja, interacción entre personas, entrega de productos
- PASILLO: Góndolas, estantes con productos, pasillos de la farmacia
- ESTANTE: Vista cercana de un estante o sección de productos

{products_context}

PASO 2 - ANALIZA SEGÚN EL CONTEXTO DETECTADO:

Si es MOSTRADOR:
1. Describe brevemente la escena (1-2 oraciones)
2. Identifica productos visibles (medicamentos, artículos de cuidado personal, etc.)
3. Si detectas personas, describe su rol (cliente, farmacéutico)
4. Identifica acciones relevantes (entrega de producto, señalando estante, pagando, etc.)
5. Evalúa si parece haber una interacción de venta

Si es PASILLO o ESTANTE:
1. Describe la zona y sección visible (ej: "pasillo de analgésicos, segundo estante")
2. Identifica productos visibles en los estantes
3. Detecta INCIDENCIAS si las hay:
   - Espacios vacíos donde debería haber producto (falta de stock)
   - Productos que parecen fuera de su categoría (mal ubicados)
   - Productos con empaque visiblemente dañado o abierto
   - Desorden: productos caídos, apilados incorrectamente
   - Etiquetas de precio faltantes o ilegibles
4. Evalúa el estado general del área

RESPONDE EN JSON:
{{
  "contexto": "mostrador|pasillo|estante|otro",
  "descripcion_escena": "descripción breve",
  "productos_visibles": [
    {{
      "nombre": "nombre del producto",
      "tipo": "medicamento|higiene|vitaminas|bebés|primeros_auxilios|otro",
      "confianza": "alta|media|baja"
    }}
  ],
  "personas": [
    {{
      "rol": "cliente|farmaceutico|agente|desconocido",
      "acciones": ["lista de acciones"]
    }}
  ],
  "tipo_interaccion": "venta|consulta|devolucion|inspeccion|otro|ninguna",
  "incidencias": [
    {{
      "tipo": "sin_stock|fuera_de_lugar|dañado|desorden|etiqueta_faltante",
      "descripcion": "detalle de la incidencia",
      "severidad": "alta|media|baja",
      "producto_afectado": "nombre del producto si aplica"
    }}
  ],
  "estado_area": "ordenado|aceptable|desordenado|critico",
  "observaciones": "cualquier detalle relevante"
}}

REGLAS:
- "incidencias" puede ser lista vacía si no hay problemas
- "estado_area" siempre debe estar presente
- "personas" puede ser lista vacía si no hay personas visibles
- Si es MOSTRADOR y no hay incidencias visibles, "incidencias" = []
- Si es PASILLO/ESTANTE y no hay interacción, "tipo_interaccion" = "inspeccion"
"""
        
        return self.analyze_image(image_path, prompt)
    
    def analyze_product_in_context(
        self,
        image_path: str,
        bbox: List[float],
        product_info: Optional[Dict] = None,
    ) -> GeminiAnalysisResult:
        """
        Analiza un producto específico en contexto.
        
        Args:
            image_path: Ruta a la imagen completa
            bbox: Bounding box del producto [x1, y1, x2, y2]
            product_info: Info del producto de Milvus (opcional)
            
        Returns:
            Resultado con análisis del producto
        """
        context = ""
        if product_info:
            context = f"""
INFORMACIÓN DE BASE DE DATOS:
- SKU: {product_info.get('sku', 'desconocido')}
- Nombre: {product_info.get('nombre', 'desconocido')}
- Categoría: {product_info.get('categoria', 'desconocido')}
- Confianza del match: {product_info.get('confidence', 0):.2%}

"""
        
        prompt = f"""Analiza el producto señalado en la región [{bbox[0]:.0f}, {bbox[1]:.0f}, {bbox[2]:.0f}, {bbox[3]:.0f}].

{context}

TAREAS:
1. Confirma si es el producto indicado en la base de datos
2. Si es diferente, sugiere cuál podría ser
3. Evalúa el estado del producto (empaque, visible, etc.)

RESPONDE EN JSON:
{{
  "producto_confirmado": true/false,
  "producto_detectado": "nombre identificado",
  "tipo_producto": "categoria",
  "confianza_visual": "alta|media|baja",
  "estado": "bueno|regular|dañado|no_visible",
  "notas": "observaciones adicionales"
}}
"""
        
        return self.analyze_image(image_path, prompt)
    
    def describe_interaction_moment(
        self,
        image_path: str,
        timestamp: int,
        audio_text: Optional[str] = None,
    ) -> GeminiAnalysisResult:
        """
        Describe un momento específico de la interacción.
        
        Args:
            image_path: Ruta a la imagen
            timestamp: Timestamp del momento
            audio_text: Texto del audio en ese momento (opcional)
            
        Returns:
            Descripción del momento
        """
        audio_context = ""
        if audio_text:
            audio_context = f"""
AUDIO EN ESTE MOMENTO:
"{audio_text}"

"""
        
        prompt = f"""Describe este momento de la interacción en farmacia.

Timestamp: {timestamp}ms
{audio_context}

DESCRIBE EN JSON:
{{
  "momento": "descripción breve de lo que está pasando",
  "accion_principal": "qué acción se está realizando",
  "correlacion_audio": "si hay audio, cómo se relaciona con lo visual",
  "relevancia": "alta|media|baja",
  "etiquetas": ["lista", "de", "etiquetas"]
}}
"""
        
        return self.analyze_image(image_path, prompt)
    
    async def health_check(self) -> bool:
        """Verifica que el servicio esté disponible"""
        if not self._initialized:
            return False
        
        try:
            # Test simple
            result = self.generate_text("Test", max_tokens=10)
            return result.success
        except Exception:
            return False


# ============================================================================
# SINGLETON
# ============================================================================

_gemini_client: Optional[GeminiClient] = None


def get_gemini_client() -> GeminiClient:
    """Obtiene instancia singleton del cliente Gemini"""
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient()
    return _gemini_client


# ============================================================================
# COMPATIBILIDAD CON LLAVA_CLIENT
# ============================================================================

# Alias para mantener compatibilidad con código que importaba de llava_client
VisionAnalysisResult = GeminiAnalysisResult


def get_llava_client():
    """
    DEPRECATED: Usar get_gemini_client().
    Mantiene compatibilidad con imports existentes.
    """
    logger.warning("⚠️ get_llava_client() está DEPRECATED. Usar get_gemini_client().")
    return get_gemini_client()
