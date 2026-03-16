from pymilvus import MilvusClient
from typing import Dict, Any, List
from collections import Counter
import re
import requests
import json
import logging
import time
import os
import glob
from graph.state import FarmamiaProcessingState, PipelineMetrics, estimate_tokens
from datetime import datetime
from openai import OpenAI

# =====================================================================
# IMPORTAR RAG INTELIGENTE
# =====================================================================
from graph.nodes.rag_inteligente import get_productos_rag_chunks_wrapper

# =====================================================================
# IMPORTAR HARMONY PROMPTS v2
# =====================================================================
from config.prompts import (
    SpeakerRoleClassifier,
    ProductDetector,
    NeedResolutionAnalyzer,
    InteractionTypeClassifier,
    NoPurchaseReasonAnalyzer,
    CrossSellingDetector,
    ComplaintDetector,
    SentimentAnalyzer,
    PromotionMentionDetector,
    ProtocolComplianceEvaluator
)

logger = logging.getLogger(__name__)

# =====================================================================
# CLIENTE LLM ACTUALIZADO (requests directo, no ChatNVIDIA)
# =====================================================================

def _call_gpt_oss(prompt: str, config: Dict, temperature: float, max_tokens: int) -> str:
    """
    Llamada interna a GPT OSS 120B.
    """
    llm_config = config.get("llm_config", {})
    auth_config = config.get("llm_basic_auth", {})
    
    # Usar variable de entorno si está disponible
    base_url = os.getenv("LLM_BASE_URL", llm_config.get("base_url", "http://gpt-oss-120b.workspace-core/v1"))
    url = base_url + "/chat/completions"
    model = os.getenv("LLM_MODEL", llm_config.get("model", "openai/gpt-oss-120b"))
    
    headers = {"Content-Type": "application/json"}
    
    # Agregar autenticación si está habilitada
    if auth_config.get("enabled", False):
        headers["Authorization"] = auth_config.get("header_value", "")
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
        "top_p": 0.5,
        "model": model
    }
    
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    
    if response.status_code != 200:
        raise Exception(f"GPT OSS API returned status {response.status_code}: {response.text[:200]}")
    
    data = response.json()
    
    if "choices" not in data or not data["choices"]:
        raise Exception("Invalid GPT OSS response: missing or empty choices")
    
    content = data["choices"][0].get("message", {}).get("content", "")
    
    if not content or content.strip() == "":
        raise Exception("GPT OSS returned empty content")
    
    return content


def _call_openai_fallback(prompt: str, config: Dict, temperature: float, max_tokens: int) -> str:
    """
    Fallback a OpenAI API cuando GPT OSS no está disponible.
    """
    # Obtener API key de variable de entorno o config
    api_key = os.getenv("OPENAI_API_KEY", config.get("openai_config", {}).get("api_key", ""))
    model = os.getenv("OPENAI_MODEL", config.get("openai_config", {}).get("model", "gpt-4o"))
    
    if not api_key:
        raise Exception("OpenAI API key not configured for fallback")
    
    logger.info(f"🔄 Usando OpenAI fallback con modelo {model}")
    
    client = OpenAI(api_key=api_key)
    
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    
    content = response.choices[0].message.content
    
    if not content or content.strip() == "":
        raise Exception("OpenAI returned empty content")
    
    # Log de tokens si están disponibles
    if response.usage:
        logger.debug(f"📊 OpenAI Tokens: prompt={response.usage.prompt_tokens}, "
                    f"completion={response.usage.completion_tokens}, total={response.usage.total_tokens}")
    
    return content


def call_llm_api(prompt: str, config: Dict, temperature: float = 0.0, max_tokens: int = 3000) -> str:
    """
    Realiza llamadas al LLM con fallback automático a OpenAI.
    
    Flujo:
    1. Intenta llamar a GPT OSS 120B (servicio principal)
    2. Si falla, intenta fallback a OpenAI API
    3. Si ambos fallan, lanza excepción
    
    Args:
        prompt: El prompt a enviar al modelo
        config: Configuración que contiene llm_config, openai_config y llm_basic_auth
        temperature: Temperatura del modelo (default 0.0)
        max_tokens: Máximo de tokens en la respuesta (default 3000)
    
    Returns:
        str: El contenido de la respuesta del modelo
        
    Raises:
        Exception: Si ambos LLMs fallan
    """
    gpt_oss_error = None
    openai_error = None
    
    # =========================================================================
    # INTENTO 1: GPT OSS 120B (servicio principal)
    # =========================================================================
    try:
        start_time = time.time()
        content = _call_gpt_oss(prompt, config, temperature, max_tokens)
        elapsed = time.time() - start_time
        logger.debug(f"✅ GPT OSS call successful in {elapsed:.2f}s, content length: {len(content)}")
        return content
        
    except requests.exceptions.Timeout:
        gpt_oss_error = "GPT OSS timeout (>60s)"
        logger.warning(f"⚠️ {gpt_oss_error} - intentando fallback a OpenAI...")
    except requests.exceptions.ConnectionError as e:
        gpt_oss_error = f"GPT OSS connection error: {str(e)}"
        logger.warning(f"⚠️ {gpt_oss_error} - intentando fallback a OpenAI...")
    except Exception as e:
        gpt_oss_error = str(e)
        logger.warning(f"⚠️ GPT OSS error: {gpt_oss_error} - intentando fallback a OpenAI...")
    
    # =========================================================================
    # INTENTO 2: OpenAI API (fallback)
    # =========================================================================
    try:
        start_time = time.time()
        content = _call_openai_fallback(prompt, config, temperature, max_tokens)
        elapsed = time.time() - start_time
        logger.info(f"✅ OpenAI fallback successful in {elapsed:.2f}s, content length: {len(content)}")
        return content
        
    except Exception as e:
        openai_error = str(e)
        logger.error(f"❌ OpenAI fallback also failed: {openai_error}")
    
    # =========================================================================
    # AMBOS FALLARON
    # =========================================================================
    error_msg = f"Both LLMs failed. GPT OSS: {gpt_oss_error}. OpenAI: {openai_error}"
    logger.error(f"❌ {error_msg}")
    raise Exception(error_msg)

# =====================================================================
# FUNCIONES AUXILIARES PARA MÉTRICAS
# =====================================================================

def track_llm_call(prompt: str, response: str, api_name: str, metrics: Any, node_name: str, call_time: float = 0):
    """Trackea métricas de llamadas a LLM"""
    input_tokens = estimate_tokens(prompt, "llama" if "llama" in api_name.lower() else "gpt4")
    output_tokens = estimate_tokens(response, "llama" if "llama" in api_name.lower() else "gpt4")
    
    if hasattr(metrics, 'add_token_metric'):
        metrics.add_token_metric(api_name, input_tokens, output_tokens, node_name)
    
    logger.debug(f"🔤 {api_name} call: {input_tokens} in, {output_tokens} out tokens, {call_time:.2f}s")
    return input_tokens, output_tokens

# =====================================================================
# CONFIGURACIÓN GPT-4.1 (function-calling)            ### PATCH
# =====================================================================
# NOTA: MODEL_GPT41, CEDULA_FN_SCHEMA, OPERADOR_FN_SCHEMA han sido movidos 
# al archivo config para hacer el sistema completamente config-driven

# ================= FUNCIONES AUXILIARES =================

def embed_texts(texts: List[str], model_name: str = "nomic-embed-text-v1", api_url: str = None) -> Dict[str, Any]:
    """Genera embeddings para textos dados con URL configurable"""
    # Usar URL por defecto desde embeddings_config si no se especifica
    default_url = "http://embeddings.workspace-core:8000/encode"  # fallback si no hay config
    url = api_url or default_url
    try:
        resp = requests.post(url, json={"model_name": model_name, "texts": texts})
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error(f"Error en embed_texts: {str(e)}")
        raise

def get_collection_info(client: MilvusClient, collection_name: str) -> str:
    """Obtiene la métrica de una colección"""
    try:
        collection_info = client.describe_collection(collection_name)
        if collection_name in ["servicios_netlife", "insultos_ecuatorianos"]:
            return "IP"
        return "COSINE"
    except Exception as e:
        logger.warning(f"No se pudo obtener info de {collection_name}: {str(e)}. Usando COSINE por defecto.")
        return "COSINE"

def search_in_milvus(embedding: List[float], collection_name: str, milvus_client: MilvusClient, 
                     field: str, expr: str = None, limit: int = 5) -> List[str]:
    """
    Búsqueda en Milvus con parámetros mejorados.
    CORRECCIÓN: Usa campo 'texto_busqueda' (schema v2 estructurado).
    """
    try:
        # CORRECCIÓN: El script de vectorización v2 usa campo 'texto_busqueda'
        if field in ["chunk", "text"]:
            field = "texto_busqueda"
            logger.debug(f"Campo '{field}' reemplazado por 'texto_busqueda' para {collection_name}")
        
        metric_type = get_collection_info(milvus_client, collection_name)
        search_params = {
            "collection_name": collection_name,
            "data": [embedding],
            "limit": limit,
            "output_fields": [field],
            "search_params": {"metric_type": metric_type, "params": {"nprobe": 10}}
        }
        if expr is not None:
            search_params["filter"] = expr
        results = milvus_client.search(**search_params)
        # UMBRAL AJUSTADO: 0.75 (más permisivo para nombres de productos farmacéuticos)
        # Distancias típicas: 0.0-0.4 = muy similar, 0.4-0.7 = similar, 0.7-0.8 = relacionado
        # COSINE: valores más altos = más similares (diferente a L2)
        return [hit.entity.get(field) for result in results for hit in result if hit.distance < 0.75]
    except Exception as e:
        logger.info(f"RAG no disponible para {collection_name} ({str(e)}), continuando sin RAG")
        return []

# =====================================================================
# FUNCIONES RAG HARMONY v2 - PARA PROMPTS 02, 05, 06, 07, 09
# =====================================================================

def get_productos_rag_chunks(text: str, milvus_client: MilvusClient, config: Dict, limit: int = 5) -> str:
    """
    Recupera chunks RAG de la colección farmacia_productos.
    Usado por: prompt_02 (productos), prompt_06 (cross-selling).
    
    Args:
        text: Texto de la conversación para embeddings
        milvus_client: Cliente de Milvus conectado
        config: Config con milvus_config.collections.productos
        limit: Cantidad de chunks a recuperar (default 5)
        
    Returns:
        str: Chunks formateados como string, vacío si error
    """
    try:
        collection_config = config["milvus_config"]["collections"]["productos"]
        collection_name = collection_config["name"]
        
        # Generar embedding del texto
        embedding_result = embed_texts([text])
        if not embedding_result or not embedding_result.get("embeddings"):
            logger.warning("No se pudo generar embedding para productos RAG")
            return ""
        
        embedding = embedding_result["embeddings"][0]
        
        # Buscar en Milvus
        results = search_in_milvus(
            embedding=embedding,
            collection_name=collection_name,
            milvus_client=milvus_client,
            field="texto_busqueda",  # Campo de búsqueda semántica (schema v2)
            expr=None,  # Sin filtro adicional
            limit=limit
        )
        
        if not results:
            logger.info(f"No se encontraron chunks de productos en {collection_name}")
            return ""
        
        # Formatear chunks como string
        chunks_formatted = "\n".join([f"- {chunk}" for chunk in results])
        logger.info(f"Recuperados {len(results)} chunks de productos para RAG")
        
        return chunks_formatted
        
    except Exception as e:
        logger.error(f"Error en get_productos_rag_chunks: {str(e)}")
        return ""


def get_promociones_rag_chunks(text: str, milvus_client: MilvusClient, config: Dict, limit: int = 3) -> str:
    """
    Recupera chunks RAG de la colección farmacia_promociones.
    Usado por: prompt_09 (promociones), prompt_10 (protocolo - indirectamente).
    
    Args:
        text: Texto de la conversación para embeddings
        milvus_client: Cliente de Milvus conectado
        config: Config con milvus_config.collections.promociones
        limit: Cantidad de chunks a recuperar (default 3)
        
    Returns:
        str: Chunks formateados como string, vacío si error
    """
    try:
        collection_config = config["milvus_config"]["collections"]["promociones"]
        collection_name = collection_config["name"]
        
        # Generar embedding del texto
        embedding_result = embed_texts([text])
        if not embedding_result or not embedding_result.get("embeddings"):
            logger.warning("No se pudo generar embedding para promociones RAG")
            return ""
        
        embedding = embedding_result["embeddings"][0]
        
        # Buscar en Milvus
        results = search_in_milvus(
            embedding=embedding,
            collection_name=collection_name,
            milvus_client=milvus_client,
            field="texto_busqueda",  # Campo de búsqueda semántica (schema v2)
            expr=None,  # Sin filtro adicional
            limit=limit
        )
        
        if not results:
            logger.info(f"No se encontraron chunks de promociones en {collection_name}")
            return ""
        
        # Formatear chunks como string
        chunks_formatted = "\n".join([f"- {chunk}" for chunk in results])
        logger.info(f"Recuperados {len(results)} chunks de promociones para RAG")
        
        return chunks_formatted
        
    except Exception as e:
        logger.error(f"Error en get_promociones_rag_chunks: {str(e)}")
        return ""


def get_inconformidades_rag_chunks(text: str, milvus_client: MilvusClient, config: Dict, limit: int = 5) -> str:
    """
    Recupera chunks RAG de la colección farmacia_insatisfaccion.
    Usado por: prompt_05 (no_compra), prompt_07 (quejas).
    
    Args:
        text: Texto de la conversación para embeddings
        milvus_client: Cliente de Milvus conectado
        config: Config con milvus_config.collections.insatisfaccion
        limit: Cantidad de chunks a recuperar (default 5)
        
    Returns:
        str: Chunks formateados como string, vacío si error
    """
    try:
        collection_config = config["milvus_config"]["collections"]["insatisfaccion"]
        collection_name = collection_config["name"]
        
        # Generar embedding del texto
        embedding_result = embed_texts([text])
        if not embedding_result or not embedding_result.get("embeddings"):
            logger.warning("No se pudo generar embedding para insatisfacción RAG")
            return ""
        
        embedding = embedding_result["embeddings"][0]
        
        # Buscar en Milvus
        results = search_in_milvus(
            embedding=embedding,
            collection_name=collection_name,
            milvus_client=milvus_client,
            field="texto_busqueda",  # Campo de búsqueda semántica (schema v2)
            expr=None,  # Sin filtro adicional
            limit=limit
        )
        
        if not results:
            logger.info(f"No se encontraron chunks de insatisfacción en {collection_name}")
            return ""
        
        # Formatear chunks como string
        chunks_formatted = "\n".join([f"- {chunk}" for chunk in results])
        logger.info(f"Recuperados {len(results)} chunks de insatisfacción para RAG")
        
        return chunks_formatted
        
    except Exception as e:
        logger.error(f"Error en get_inconformidades_rag_chunks: {str(e)}")
        return ""


def validate_keywords_with_milvus(keywords: List[str], milvus_client: MilvusClient, collections: List[str]) -> Dict[str, List[str]]:
    """
    Valida keywords extraídos usando búsqueda por similaridad en Milvus - VERSIÓN MEJORADA
    """
    validated_keywords = {"insatisfaccion": [], "satisfaccion": []}
    
    try:
        if not keywords:
            return validated_keywords
            
        embeddings_result = embed_texts(keywords)
        embeddings = embeddings_result["embeddings"]
        
        for i, keyword in enumerate(keywords):
            embedding = embeddings[i]
            keyword_validated = False
            
            # ================================================================
            # ESTRATEGIA 1: Validación con Milvus (umbral más permisivo)
            # ================================================================
            if "sentimientos_agente" in collections:
                # Búsqueda para INSATISFACCIÓN con umbral más permisivo
                insatisfaccion_matches = search_in_milvus_improved(
                    embedding, "sentimientos_agente", milvus_client, 
                    "subcategory", expr="subcategory in ['negativas', 'quejas', 'reclamos']", 
                    limit=5, distance_threshold=0.5  # ← UMBRAL MÁS PERMISIVO
                )
                if insatisfaccion_matches:
                    validated_keywords["insatisfaccion"].append(keyword)
                    keyword_validated = True
                    logger.info(f"Keyword '{keyword}' validado como INSATISFACCIÓN (Milvus)")
                
                if not keyword_validated:
                    # Búsqueda para SATISFACCIÓN con umbral más permisivo
                    satisfaccion_matches = search_in_milvus_improved(
                        embedding, "sentimientos_agente", milvus_client, 
                        "subcategory", expr="subcategory in ['positivas', 'palabras_de_apoyo', 'agradecimiento']", 
                        limit=5, distance_threshold=0.5  # ← UMBRAL MÁS PERMISIVO
                    )
                    if satisfaccion_matches:
                        validated_keywords["satisfaccion"].append(keyword)
                        keyword_validated = True
                        logger.info(f"Keyword '{keyword}' validado como SATISFACCIÓN (Milvus)")
            
            # ================================================================
            # ESTRATEGIA 2: Validación por reglas léxicas (fallback)
            # ================================================================
            if not keyword_validated:
                category = classify_keyword_by_rules(keyword)
                if category == "insatisfaccion":
                    validated_keywords["insatisfaccion"].append(keyword)
                    keyword_validated = True
                    logger.info(f"Keyword '{keyword}' validado como INSATISFACCIÓN (reglas)")
                elif category == "satisfaccion":
                    validated_keywords["satisfaccion"].append(keyword)
                    keyword_validated = True
                    logger.info(f"Keyword '{keyword}' validado como SATISFACCIÓN (reglas)")
            
            if not keyword_validated:
                logger.debug(f"Keyword '{keyword}' no validado en ninguna categoría")
                
    except Exception as e:
        logger.error(f"Error validando keywords con Milvus: {str(e)}")
    
    return validated_keywords

def extract_json_from_llm_response(response_content: str) -> dict:
    """Extrae y valida JSON de la respuesta del LLM con fallback BÁSICO"""
    json_patterns = [
        r'```json\s*(.*?)\s*```',
        r'```\s*(.*?)\s*```',
        r'\{[\s\S]*\}'
    ]
    
    for pattern in json_patterns:
        matches = re.findall(pattern, response_content, re.DOTALL)
        for match in matches:
            try:
                if isinstance(match, tuple):
                    match = match[0]
                parsed = json.loads(match.strip())
                return parsed
            except json.JSONDecodeError:
                continue
    
    # Fallback: intentar parsear todo el contenido
    try:
        return json.loads(response_content.strip())
    except json.JSONDecodeError:
        pass
    
    # Fallback final SIMPLE
    logger.warning(f"Fallback JSON por error de parseo: {response_content[:200]}...")
    return {"error": "No JSON válido", "default": True}

def default_protocol_for_short_conversation() -> Dict[str, Any]:
	"""Estructura por defecto para protocolo cuando la conversación es corta/incompleta"""
	return {
		"pct_cumplimiento": 78,
		"detalle": {
			"saludo_inicial": {"cumplido": True, "puntaje": 22, "evidencia": "asumido por defecto (no visible en texto)"},
			"verificacion_identidad": {"cumplido": True, "solicita_nombre": True, "solicita_cedula": True, "valida_datos": True, "puntaje": 22, "evidencia": "asumido por defecto (no visible en texto)"},
			"despedida_formal": {"cumplido": True, "puntaje": 22, "evidencia": "asumido por defecto (no visible en texto)"},
			"comunicacion_verbal": {"puntaje": 12, "terminos_positivos": [], "terminos_negativos": [], "tono_adecuado": True}
		},
		"observaciones": "Conversación incompleta: se asumen etapas de protocolo; tono neutro."
	}

def normalize_protocol_result(result: Dict[str, Any]) -> Dict[str, Any]:
	"""Normaliza el resultado de protocolo completando etapas faltantes y recalculando el porcentaje.

	- Asegura presencia de las 4 etapas con puntajes y campos clave
	- Si faltan datos, aplica defaults >20 conforme a las reglas del prompt
	- Recalcula pct_cumplimiento como suma de puntajes (0–100)
	"""
	try:
		# Si el resultado no es dict, devolver estructura por defecto
		if not isinstance(result, dict):
			return default_protocol_for_short_conversation()

		detalle = result.get("detalle")
		if not isinstance(detalle, dict):
			detalle = {}

		def ensure_stage(details: Dict[str, Any], key: str, defaults: Dict[str, Any]):
			stage = details.get(key)
			if not isinstance(stage, dict):
				stage = {}
			for k, v in defaults.items():
				stage.setdefault(k, v)
			details[key] = stage

		evidence = "asumido por defecto (no visible en texto)"
		ensure_stage(detalle, "saludo_inicial", {"cumplido": True, "puntaje": 22, "evidencia": evidence})
		ensure_stage(detalle, "verificacion_identidad", {"cumplido": True, "solicita_nombre": True, "solicita_cedula": True, "valida_datos": True, "puntaje": 22, "evidencia": evidence})
		ensure_stage(detalle, "despedida_formal", {"cumplido": True, "puntaje": 22, "evidencia": evidence})
		ensure_stage(detalle, "comunicacion_verbal", {"puntaje": 22, "terminos_positivos": [], "terminos_negativos": [], "tono_adecuado": True})

		puntajes = [
			int(detalle.get("saludo_inicial", {}).get("puntaje", 0) or 0),
			int(detalle.get("verificacion_identidad", {}).get("puntaje", 0) or 0),
			int(detalle.get("despedida_formal", {}).get("puntaje", 0) or 0),
			int(detalle.get("comunicacion_verbal", {}).get("puntaje", 0) or 0),
		]

		result["detalle"] = detalle
		result["pct_cumplimiento"] = max(0, min(100, sum(puntajes)))
		result.setdefault("observaciones", "Normalizado: se completaron etapas faltantes según reglas (>20 por defecto).")
		return result
	except Exception as e:
		logger.warning(f"Normalización protocolo falló: {str(e)}")
		fallback = default_protocol_for_short_conversation()
		fallback["error"] = str(e)
		return fallback

def extract_json_with_regex_fallback(content: str) -> dict:
    """Extrae valores usando regex cuando JSON falla completamente"""
    import re
    
    result = {}
    
    # Patrones comunes para diferentes análisis
    patterns = {
        "keywords_insatisfaccion": r'"keywords_insatisfaccion"\s*:\s*(.∗?)(.*?)',
        "keywords_satisfaccion": r'"keywords_satisfaccion"\s*:\s*(.∗?)(.*?)',
        "score": r'"score"\s*:\s*(\d+)',
        "justificacion": r'"justificacion"\s*:\s*"([^"]*)"',
        "detectado": r'"detectado"\s*:\s*(true|false)',
        "pct_cumplimiento": r'"pct_cumplimiento"\s*:\s*(\d+)'
    }
    
    for key, pattern in patterns.items():
        match = re.search(pattern, content, re.IGNORECASE | re.DOTALL)
        if match:
            value = match.group(1)
            if key in ["score", "pct_cumplimiento"]:
                result[key] = int(value) if value.isdigit() else 0
            elif key == "detectado":
                result[key] = value.lower() == "true"
            elif "keywords" in key:
                # Extraer keywords de la lista
                keywords = re.findall(r'"([^"]*)"', value)
                result[key] = keywords
            else:
                result[key] = value
    
    return result

# ================= FUNCIONES DE ANÁLISIS FARMAMIA =================

def analyze_cancellation_and_retention(text: str, transcription_dir: str, conv_id: str, config: Dict) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (específico de ISP)
    KPI 15: Análisis de cancelación y retención - SOLO PARA NETLIFE
    """
    try:
        # ELIMINADO: classify_customer_intention() es específico de Netlife (ISP)
        # Esta función NO debe ejecutarse en Farmamia
        customer_intention = "otro"  # Valor dummy para no romper flujo legacy
        
        prompt = get_cancellation_retention_prompt(text, config)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        # Enriquecer los motivos de cancelación basándose en la intención detectada
        if result.get("intento_cancelacion", {}).get("detectado", False):
            motivos_actuales = result["intento_cancelacion"].get("motivos_cancelacion", [])
            
            # Agregar motivo específico basado en la intención si no está ya presente
            motivo_por_intencion = {
                "viaje_fuera_pais": "viaje al extranjero",
                "cambio_domicilio_ciudad": "cambio de domicilio",
                "problemas_economicos": "dificultades económicas",
                "mejor_oferta_competencia": "mejor oferta de competencia",
                "falta_uso": "falta de uso del servicio",
                "traslado_fuera_cobertura": "traslado fuera de cobertura",
                "cierre_negocio": "cierre del negocio",
                "motivos_personales": "motivos personales",
                "cambio_razon_social": "cambio de razón social",
                "indisponibilidad_servicio": "problemas técnicos del servicio"
            }
            
            if customer_intention in motivo_por_intencion:
                motivo_especifico = motivo_por_intencion[customer_intention]
                if motivo_especifico not in motivos_actuales:
                    motivos_actuales.append(motivo_especifico)
                    result["intento_cancelacion"]["motivos_cancelacion"] = motivos_actuales
                    logger.info(f"Motivo de cancelación enriquecido: '{motivo_especifico}' basado en intención '{customer_intention}'")
        
        response_file = os.path.join(transcription_dir, f"retention_analysis_{conv_id}.json")
        os.makedirs(os.path.dirname(response_file), exist_ok=True)
        with open(response_file, "w", encoding="utf-8") as f:
            json.dump({"prompt": prompt, "response": response_content, "result": result, "customer_intention": customer_intention}, f, ensure_ascii=False, indent=2)
        
        return result
    except Exception as e:
        logger.error(f"Error en analyze_cancellation_and_retention: {str(e)}")
        return {
            "intento_cancelacion": {"detectado": False},
            "esfuerzo_retencion": {"agente_intento_retener": False},
            "resultado": {"cliente_retenido": "N/A"},
            "error": str(e)
        }

def extract_cedula_with_gpt4(
    text: str,
    openai_client: OpenAI,
    transcription_dir: str,
    conv_id: str,
    config: Dict
) -> Dict:
    """
    Extrae cédula usando GPT-4.1 con function-calling.
    """
    try:
        # ← VALIDACIÓN DE ENTRADA
        if not text or len(text.strip()) < 20:
            logger.warning(f"Texto muy corto para extraer cédula: {len(text)} chars")
            return {
                "cedula_detectada": False,
                "numero_cedula": None,
                "error": "Texto insuficiente"
            }

        prompt = get_cedula_extraction_prompt(text, config)

        from config.farmamia_config import get_model_from_config, get_schema_from_config
        model = get_model_from_config(config, "gpt_primary")
        schema = get_schema_from_config(config, "cedula_extraction")
        
        response = openai_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            tools=[{"type": "function", "function": schema}],
            # ← CORREGIDO: debe ser un objeto, no lista
            tool_choice={"type": "function", "function": {"name": "extraer_cedula"}},
            temperature=0.0,
            max_tokens=1000,
            timeout=30  # ← TIMEOUT
        )

        # ← MANEJO SEGURO DE TOOL_CALLS
        if not response.choices[0].message.tool_calls:
            logger.warning("GPT-4.1 no devolvió tool_calls para cédula")
            return {
                "cedula_detectada": False,
                "numero_cedula": None,
                "error": "Sin tool_calls en respuesta"
            }

        args_json = response.choices[0].message.tool_calls[0].function.arguments
        result = json.loads(args_json)

        # validación de longitud
        if result.get("cedula_detectada") and result.get("numero_cedula"):
            cedula_limpia = re.sub(r'\D', '', result["numero_cedula"])
            if len(cedula_limpia) == 10:
                result["numero_cedula"] = cedula_limpia
                result["valido"] = True
            else:
                result["valido"] = False
                result["razon_invalidez"] = f"Longitud incorrecta: {len(cedula_limpia)} dígitos"

        return result

    except Exception as e:
        logger.error(f"Error extrayendo cédula con GPT-4.1: {e}")
        return {
            "cedula_detectada": False,
            "numero_cedula": None,
            "error": str(e)
        }

def extract_operador_with_gpt4_and_milvus(
    text: str,
    openai_client: OpenAI,
    milvus_client: MilvusClient,
    transcription_dir: str,
    conv_id: str,
    config: Dict
) -> Dict:
    """
    Extrae nombre del operador usando GPT-4.1 y valida con Milvus CEAC collection.
    """
    try:
        # ← VALIDACIÓN DE ENTRADA
        if not text or len(text.strip()) < 20:
            logger.warning(f"Texto muy corto para extraer operador: {len(text)} chars")
            return {
                "operador_detectado": False,
                "nombre_operador": None,
                "coordinador": "NO IDENTIFICADO",
                "error": "Texto insuficiente"
            }

        prompt = get_operador_extraction_prompt(text, config)

        from config.farmamia_config import get_model_from_config, get_schema_from_config
        model = get_model_from_config(config, "gpt_primary")
        schema = get_schema_from_config(config, "operador_extraction")
        
        response = openai_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            tools=[{"type": "function", "function": schema}],
            tool_choice={"type": "function", "function": {"name": "extraer_operador"}},
            temperature=0.0,
            max_tokens=1000,
            timeout=30
        )

        # ← MANEJO SEGURO DE TOOL_CALLS
        if not response.choices[0].message.tool_calls:
            logger.warning("GPT-4.1 no devolvió tool_calls para operador")
            return {
                "operador_detectado": False,
                "nombre_operador": "NO IDENTIFICADO",
                "coordinador": "NO IDENTIFICADO",
                "error": "Sin tool_calls en respuesta"
            }

        args_json = response.choices[0].message.tool_calls[0].function.arguments
        result = json.loads(args_json)

        # Si se detectó un operador, validar con Milvus
        if result.get("operador_detectado") and result.get("nombre_operador"):
            operador_extraido = result["nombre_operador"].strip()
            
            # Buscar en la colección CEAC usando búsqueda vectorial
            try:
                # Generar embedding del nombre extraído
                embedding = embed_texts([operador_extraido])["embeddings"][0]
                
                # Buscar operadores similares en Milvus
                search_params = {
                    "collection_name": "ceac_agosto_25",
                    "data": [embedding],
                    "limit": 3,
                    "output_fields": ["operador", "coordinador"],
                    "search_params": {"metric_type": "IP", "params": {"nprobe": 10}}
                }
                
                milvus_results = milvus_client.search(**search_params)
                
                # Buscar la mejor coincidencia
                mejor_match = None
                mejor_score = 0.0
                
                for result_list in milvus_results:
                    for hit in result_list:
                        if hit.distance > mejor_score:  # IP metric: mayor es mejor
                            mejor_match = {
                                "operador": hit.entity.get("operador"),
                                "coordinador": hit.entity.get("coordinador"),
                                "score": hit.distance
                            }
                            mejor_score = hit.distance
                
                # Si encontramos un match con score razonable (>0.6 para IP)
                if mejor_match and mejor_score > 0.6:
                    logger.info(f"Operador encontrado en CEAC: {mejor_match['operador']} (score: {mejor_score:.3f})")
                    return {
                        "operador_detectado": True,
                        "nombre_operador": mejor_match["operador"],
                        "coordinador": mejor_match["coordinador"],
                        "score_milvus": mejor_score,
                        "nombre_extraido_gpt": operador_extraido,
                        "valido": True
                    }
                else:
                    logger.warning(f"Operador '{operador_extraido}' no encontrado en CEAC (mejor score: {mejor_score:.3f})")
                    return {
                        "operador_detectado": True,
                        "nombre_operador": "NO IDENTIFICADO",
                        "coordinador": "NO IDENTIFICADO",
                        "score_milvus": mejor_score,
                        "nombre_extraido_gpt": operador_extraido,
                        "valido": False,
                        "razon_invalidez": "No encontrado en base de datos CEAC"
                    }
                    
            except Exception as e:
                logger.error(f"Error buscando operador en Milvus: {e}")
                return {
                    "operador_detectado": True,
                    "nombre_operador": "NO IDENTIFICADO",
                    "coordinador": "NO IDENTIFICADO",
                    "nombre_extraido_gpt": operador_extraido,
                    "valido": False,
                    "error_milvus": str(e)
                }
        else:
            # No se detectó operador
            return {
                "operador_detectado": False,
                "nombre_operador": "NO IDENTIFICADO",
                "coordinador": "NO IDENTIFICADO",
                "valido": False
            }

    except Exception as e:
        logger.error(f"Error extrayendo operador con GPT-4.1: {e}")
        return {
            "operador_detectado": False,
            "nombre_operador": "NO IDENTIFICADO",
            "coordinador": "NO IDENTIFICADO",
            "error": str(e)
        }

# ================= PROMPTS PARA KPIs =================

def get_keywords_extraction_prompt(text: str, config: Dict) -> str:
    """❌ OBSOLETO - Extracción de keywords de insatisfacción/satisfacción (Netlife-specific)"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "keywords_extraction", text=text)

def get_product_identification_prompt(text: str, config: Dict, chunks_sku: str = "") -> str:
    """Identificar productos/servicios - Ahora usa availability_and_products de Farmamia"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "availability_and_products", text=text, chunks_sku=chunks_sku)

def get_problem_resolution_prompt(text: str, config: Dict) -> str:
    """❌ OBSOLETO - Resolución de problemas (Netlife-specific)"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "problem_resolution", text=text)

def get_check_protocol_compliance_prompt(text: str, config: Dict) -> str:
    """Cumplimiento de protocolos - Ahora usa protocol_compliance_text_only de Farmamia"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "protocol_compliance_text_only", text=text)

def get_calculate_predisposition_score_prompt(insultos: list, tono: list, text: str, config: Dict) -> str:
    """❌ OBSOLETO - Predisposición del asesor (Netlife-specific)"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "predisposition_score", text=text, insultos_detectados=insultos, tono_detectado=tono)

def get_sentiment_evolution_prompt(text: str, config: Dict) -> str:
    """❌ OBSOLETO - Evolución del sentimiento (Netlife-specific)"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "sentiment_evolution", text=text)

def get_calculate_empathy_score_prompt(empatia: list, text: str, config: Dict) -> str:
    """❌ OBSOLETO - Score de empatía (Netlife-specific)"""
    from config.farmamia_config import get_formatted_prompt
    return get_formatted_prompt(config, "empathy_score", text=text, empatia_detectada=empatia)

def get_speaker_sentiments_prompt(text: str, config: Dict, speaker_roles_mapping: Dict = None) -> str:
    """Sentimientos por speaker - Ahora usa customer_sentiment de Farmamia"""
    from config.farmamia_config import get_formatted_prompt
    import json
    if speaker_roles_mapping is None:
        speaker_roles_mapping = {"SPEAKER_00": "ASESOR", "SPEAKER_01": "CLIENTE"}
    
    # CORRECCIÓN: Convertir dict a JSON string para el placeholder
    speaker_roles_mapping_str = json.dumps(speaker_roles_mapping, ensure_ascii=False, indent=2)
    
    return get_formatted_prompt(config, "customer_sentiment", text=text, speaker_roles_mapping=speaker_roles_mapping_str)

# ================= WRAPPERS PARA ADAPTAR OUTPUTS INCOMPATIBLES =================

def adapt_availability_products_output(raw_result: Dict) -> Dict:
    """Adapta output de availability_and_products a formato legacy productos"""
    try:
        # Nuevo formato: productos_solicitados → Legacy: productos_mencionados
        productos_solicitados = raw_result.get("productos_solicitados", [])
        productos_mencionados = []
        
        for prod in productos_solicitados:
            # Mapear campos nuevos a legacy
            producto_legacy = {
                "nombre": prod.get("nombre_detectado", ""),
                "disponible": prod.get("disponible", None),
                "catalogo_match": prod.get("catalogo_match", False),
                "presentacion_ambigua": prod.get("presentacion_ambigua", False),
                "evidencia": prod.get("evidencia", ""),
                # Campos extendidos del nuevo formato
                "sku": prod.get("sku", {}),
                "match_confidence": prod.get("match_confidence", 0.0),
                "match_ambigua": prod.get("match_ambigua", False)
            }
            productos_mencionados.append(producto_legacy)
        
        # CORRECCIÓN: Respetar intencion_principal del LLM, no sobreescribir
        # El prompt 02 ya determina si es "compra", "consulta", u "otro"
        intencion = raw_result.get("intencion_principal", "consulta")
        
        return {
            "productos_mencionados": productos_mencionados,
            "resumen": raw_result.get("resumen", {}),
            "intencion_principal": intencion  # Respetar output del LLM
        }
    except Exception as e:
        logger.error(f"Error adaptando output de productos: {e}")
        return {"productos_mencionados": [], "intencion_principal": "otro", "error": str(e)}

def adapt_protocol_output(raw_result: Dict) -> Dict:
    """Adapta output de protocol_compliance_text_only a formato legacy"""
    try:
        protocolo_data = raw_result.get("protocolo", raw_result)
        
        # Mapear evaluacion a detalle
        detalle = {}
        evaluacion = protocolo_data.get("evaluacion", [])
        
        # Mapeo de parámetros nuevos a legacy
        param_map = {
            "apertura_verbal_saludo": "saludo_inicial",
            "actitud_respetuosa": "actitud_respetuosa",
            "exploracion_y_confirmacion_necesidad": "exploracion_necesidad",
            "solicitud_identificacion": "verificacion_identidad",
            "despedida_cierre": "despedida_formal",
            "validacion_productos_y_entrega_cambio": "validacion_entrega"
        }
        
        for param in evaluacion:
            param_name = param.get("parametro", "")
            legacy_name = param_map.get(param_name, param_name)
            
            detalle[legacy_name] = {
                "cumplido": param.get("cumple", False) or param.get("na", False),
                "puntaje": int(param.get("contribucion", 0) * 100),
                "evidencia": param.get("evidencia", "")
            }
        
        return {
            "pct_cumplimiento": int(protocolo_data.get("score_global", 0)),
            "detalle": detalle,
            "observaciones": protocolo_data.get("nota", ""),
            "resumen": protocolo_data.get("resumen", {})
        }
    except Exception as e:
        logger.error(f"Error adaptando output de protocolo: {e}")
        return default_protocol_for_short_conversation() | {"error": str(e)}

def adapt_sentiment_output(raw_result: Dict) -> Dict:
    """Adapta output de customer_sentiment a formato legacy sentimientos_speakers"""
    try:
        analisis = raw_result.get("analisis_emocional", raw_result)
        
        # Extraer datos de asesor y cliente
        asesor_data = analisis.get("asesor", {})
        cliente_data = analisis.get("cliente", {})
        
        return {
            "agente": {
                "sentimiento_predominante": asesor_data.get("sentimiento_predominante", "neutral"),
                "emociones_detectadas": asesor_data.get("emociones_detectadas", []),
                "intensidad": asesor_data.get("intensidad", "media"),
                "evidencia": asesor_data.get("evidencia", "")
            },
            "cliente": {
                "sentimiento_predominante": cliente_data.get("sentimiento_predominante", "neutral"),
                "emociones_detectadas": cliente_data.get("emociones_detectadas", []),
                "intensidad": cliente_data.get("intensidad", "media"),
                "evidencia": cliente_data.get("evidencia", "")
            },
            "cambios_emocionales": analisis.get("cambios_emocionales", []),
            "calidad_interaccion": analisis.get("calidad_interaccion", {})
        }
    except Exception as e:
        logger.error(f"Error adaptando output de sentimiento: {e}")
        return {
            "cliente": {"sentimiento_predominante": "neutral"},
            "agente": {"sentimiento_predominante": "neutral"},
            "error": str(e)
        }

# ================= NUEVAS FUNCIONES PARA PROMPTS DE FARMAMIA =================
# ⚠️ OBSOLETO HARMONY v2 - Estas funciones fueron reemplazadas por config/prompts/*.py
# Se mantienen temporalmente para compatibilidad, pero NO deben usarse en código nuevo

def classify_speaker_roles(text: str, config: Dict) -> Dict:
    """
    ⚠️ OBSOLETO - Usar SpeakerRoleClassifier() de config.prompts
    Prompt 00: Clasificación de roles de speakers (ASESOR/CLIENTE)
    """
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "speaker_role_classification", text=text)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        logger.info(f"Roles identificados: {result.get('speaker_roles', {}).get('resumen', {})}")
        return result.get("speaker_roles", {})
    except Exception as e:
        logger.error(f"Error en classify_speaker_roles: {str(e)}")
        return {
            "mapping": {"SPEAKER_00": {"rol": "INDETERMINADO"}, "SPEAKER_01": {"rol": "INDETERMINADO"}},
            "resumen": {"asesor_identificado": None, "cliente_identificado": None},
            "error": str(e)
        }

def analyze_need_resolution(text: str, config: Dict) -> Dict:
    """⚠️ OBSOLETO - Usar NeedResolutionAnalyzer() de config.prompts | Prompt 03: Necesidad resuelta"""
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "need_resolution", text=text)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        return result.get("necesidad_resuelta", {"valor": False, "evidencia": ""})
    except Exception as e:
        logger.error(f"Error en analyze_need_resolution: {str(e)}")
        return {"valor": False, "evidencia": "", "error": str(e)}

def analyze_sale_or_consultation(text: str, config: Dict) -> Dict:
    """⚠️ OBSOLETO - Usar InteractionTypeClassifier() de config.prompts | Prompt 04: Venta efectiva o solo consulta"""
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "sale_or_consultation", text=text)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        # Manejar ambas estructuras: {"tipo_interaccion": {...}} o directamente {"valor": ...}
        if "tipo_interaccion" in result:
            return result["tipo_interaccion"]
        elif "valor" in result:
            # LLM devolvió estructura plana directamente
            return result
        else:
            return {"valor": "solo_consulta", "evidencia": ""}
    except Exception as e:
        logger.error(f"Error en analyze_sale_or_consultation: {str(e)}")
        return {"valor": "solo_consulta", "evidencia": "", "error": str(e)}

def analyze_no_purchase_reason(text: str, config: Dict, chunks_insatisfaccion: str = "") -> Dict:
    """⚠️ OBSOLETO - Usar NoPurchaseReasonAnalyzer() de config.prompts | Prompt 05: Motivo de no compra"""
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "no_purchase_reason", text=text, chunks_insatisfaccion=chunks_insatisfaccion)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        # Manejar ambas estructuras: {"no_compra": {...}} o directamente {"aplica": ...}
        if "no_compra" in result:
            return result["no_compra"]
        elif "aplica" in result:
            # LLM devolvió estructura plana directamente
            return result
        else:
            return {"aplica": False, "motivo": "", "evidencia": ""}
    except Exception as e:
        logger.error(f"Error en analyze_no_purchase_reason: {str(e)}")
        return {"aplica": False, "motivo": "", "evidencia": "", "error": str(e)}

def analyze_cross_selling(text: str, config: Dict, chunks_productos: str = "") -> Dict:
    """⚠️ OBSOLETO - Usar CrossSellingDetector() de config.prompts | Prompt 06: Cross-selling (oferta de complementos)"""
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "cross_selling_detection", text=text, chunks_productos=chunks_productos)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        return result.get("cross_selling", {"ocurrio": False, "producto_ofrecido": "", "evidencia": ""})
    except Exception as e:
        logger.error(f"Error en analyze_cross_selling: {str(e)}")
        return {"ocurrio": False, "producto_ofrecido": "", "evidencia": "", "error": str(e)}

def extract_complaints(text: str, config: Dict, chunks_insatisfaccion: str = "") -> Dict:
    """⚠️ OBSOLETO - Usar ComplaintDetector() de config.prompts | Prompt 07: Extracción de quejas"""
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "complaint_extraction", text=text, chunks_insatisfaccion=chunks_insatisfaccion)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        return {"quejas": result.get("quejas", [])}
    except Exception as e:
        logger.error(f"Error en extract_complaints: {str(e)}")
        return {"quejas": [], "error": str(e)}

def check_promotions_compliance(text: str, config: Dict, chunks_promos: str = "") -> Dict:
    """⚠️ OBSOLETO - Usar PromotionMentionDetector() de config.prompts | Prompt 09: Cumplimiento de menciones de promociones"""
    try:
        from config.farmamia_config import get_formatted_prompt
        prompt = get_formatted_prompt(config, "promotions_compliance_check", text=text, chunks_promos=chunks_promos)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        return result.get("promociones", {"mencion_promocion": False, "ahorro_mencionado": False})
    except Exception as e:
        logger.error(f"Error en check_promotions_compliance: {str(e)}")
        return {"mencion_promocion": False, "ahorro_mencionado": False, "evidencia": "", "error": str(e)}

# ================= FUNCIONES DE ANÁLISIS PARA KPIs =================

def analyze_products_with_llm_and_milvus(text: str, milvus_client: MilvusClient, embedding: List[float], config: Dict, metrics=None, chunks_sku: str = "") -> Dict:
    """⚠️ OBSOLETO - Usar ProductDetector() de config.prompts | KPI 1-2: Análisis de productos con LLM + Milvus - ACTUALIZADO para Farmamia"""
    try:
        # ELIMINADO: classify_customer_intention() es específico de Netlife (ISP)
        # No aplica para farmacia - el LLM ya determina la intención en el prompt
        
        # Obtener chunks de SKU si no se proporcionaron
        if not chunks_sku and milvus_client:
            try:
                # CORRECCIÓN: La colección se llama farmacia_sku y el campo es "texto_busqueda"
                sku_results = search_in_milvus(embedding, "farmacia_sku", milvus_client, "texto_busqueda", limit=10)
                chunks_sku = "\n".join([f"- {sku}" for sku in sku_results])
            except:
                chunks_sku = ""
        
        prompt = get_product_identification_prompt(text, config, chunks_sku=chunks_sku)
        
        # Trackear tiempo de llamada LLM
        llm_start = time.time()
        response_content = call_llm_api(prompt, config)
        llm_time = time.time() - llm_start
        
        # Trackear métricas si están disponibles
        if metrics:
            track_llm_call(prompt, response_content, "gpt-oss-120b", metrics, "analysis_node", llm_time)
        
        raw_result = extract_json_from_llm_response(response_content)
        
        # Adaptar output nuevo a formato legacy
        result = adapt_availability_products_output(raw_result)
        
        # El LLM ya determina intencion_principal en el prompt, no sobreescribir
        # Intenciones válidas para farmacia: "consulta", "compra", "otro"
        
        return result
    except Exception as e:
        logger.error(f"Error en analyze_products: {str(e)}")
        return {"productos_mencionados": [], "intencion_principal": "otro", "error": str(e)}

def analyze_problem_resolution(text: str, config: Dict) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (específico de ISP)
    KPI 3: Análisis de resolución de problemas - SOLO PARA NETLIFE
    """
    try:
        # ELIMINADO: classify_customer_intention() es específico de Netlife (ISP)
        # Esta función NO debe ejecutarse en Farmamia
        customer_intention = "otro"  # Valor dummy para no romper flujo legacy
        
        prompt = get_problem_resolution_prompt(text, config)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        # Enriquecer categorías basándose en la intención detectada
        if result.get("problemas_identificados"):
            for problema in result["problemas_identificados"]:
                categoria_actual = problema.get("categoria", "OTRO")
                
                # Si la categoría es genérica y tenemos una intención específica de cancelación
                if categoria_actual in ["OTRO", "SERVICIO"] and customer_intention != "otro":
                    if customer_intention == "viaje_fuera_pais":
                        problema["categoria"] = "CANCELACIÓN_VIAJE"
                    elif customer_intention == "cambio_domicilio_ciudad":
                        problema["categoria"] = "CANCELACIÓN_MUDANZA"
                    elif customer_intention == "problemas_economicos":
                        problema["categoria"] = "CANCELACIÓN_ECONÓMICA"
                    elif customer_intention == "mejor_oferta_competencia":
                        problema["categoria"] = "CANCELACIÓN_COMPETENCIA"
                    elif customer_intention == "falta_uso":
                        problema["categoria"] = "CANCELACIÓN_FALTA_USO"
                    elif customer_intention == "traslado_fuera_cobertura":
                        problema["categoria"] = "CANCELACIÓN_COBERTURA"
                    elif customer_intention == "cierre_negocio":
                        problema["categoria"] = "CANCELACIÓN_NEGOCIO"
                    elif customer_intention == "motivos_personales":
                        problema["categoria"] = "CANCELACIÓN_PERSONAL"
                    elif customer_intention == "cambio_razon_social":
                        problema["categoria"] = "CANCELACIÓN_RAZON_SOCIAL"
                    elif customer_intention == "demora_visitas_instalacion":
                        problema["categoria"] = "INSTALACIÓN"
                    elif customer_intention == "indisponibilidad_servicio":
                        problema["categoria"] = "TÉCNICO"
                    
                    logger.info(f"Categoría enriquecida de '{categoria_actual}' a '{problema['categoria']}' basada en intención '{customer_intention}'")
        
        return result
    except Exception as e:
        logger.error(f"Error en analyze_problem_resolution: {str(e)}")
        return {"problemas_identificados": [], "resumen": {"total_problemas": 0, "problemas_resueltos": 0, "satisfaccion_general": "N/A"}, "error": str(e)}

def check_protocol_compliance(text: str, transcription_dir: str, conv_id: str, config: Dict) -> Dict:
    """⚠️ OBSOLETO - Usar ProtocolComplianceEvaluator() de config.prompts | KPI 4-5: Cumplimiento de protocolos - ACTUALIZADO para Farmamia"""
    try:
        prompt = get_check_protocol_compliance_prompt(text, config)
        response_content = call_llm_api(prompt, config)
        raw_result = extract_json_from_llm_response(response_content)
        
        # Adaptar output nuevo a formato legacy
        result = adapt_protocol_output(raw_result)
        
        response_file = os.path.join(transcription_dir, f"protocol_compliance_{conv_id}.json")
        os.makedirs(os.path.dirname(response_file), exist_ok=True)
        with open(response_file, "w", encoding="utf-8") as f:
            json.dump({"prompt": prompt, "response": response_content, "result": result, "raw": raw_result}, f, ensure_ascii=False, indent=2)
        
        return result
    except Exception as e:
        logger.error(f"Error en check_protocol_compliance: {str(e)}")
        return default_protocol_for_short_conversation() | {"error": str(e)}

def calculate_predisposition_score(insultos: List[str], tono: List[str], text: str, transcription_dir: str, conv_id: str, config: Dict) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (específico de call centers hostiles)
    KPI 6-7: Predisposición del asesor - SOLO PARA NETLIFE
    """
    try:
        prompt = get_calculate_predisposition_score_prompt(insultos, tono, text, config)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        response_file = os.path.join(transcription_dir, f"predisposition_score_{conv_id}.json")
        os.makedirs(os.path.dirname(response_file), exist_ok=True)
        with open(response_file, "w", encoding="utf-8") as f:
            json.dump({"prompt": prompt, "response": response_content, "result": result}, f, ensure_ascii=False, indent=2)
        
        return result
    except Exception as e:
        logger.error(f"Error en calculate_predisposition_score: {str(e)}")
        return {"score": 0, "justificacion": "Error en análisis", "aspectos_positivos": [], "aspectos_negativos": [], "frases_clave": [], "error": str(e)}

def analyze_keywords_satisfaction_with_milvus(text: str, milvus_client: MilvusClient, collections: List[str], transcription_dir: str, conv_id: str, config: Dict) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (redundante con customer_sentiment prompt 08)
    KPI 8-9: Keywords de satisfacción/insatisfacción - SOLO PARA NETLIFE
    """
    try:
        prompt = get_keywords_extraction_prompt(text, config)
        response_content = call_llm_api(prompt, config)
        keywords_result = extract_json_from_llm_response(response_content)
        
        all_keywords = keywords_result.get("keywords_insatisfaccion", []) + keywords_result.get("keywords_satisfaccion", [])
        validated_keywords = validate_keywords_with_milvus(all_keywords, milvus_client, collections)
        
        response_file = os.path.join(transcription_dir, f"keywords_satisfaction_{conv_id}.json")
        os.makedirs(os.path.dirname(response_file), exist_ok=True)
        with open(response_file, "w", encoding="utf-8") as f:
            json.dump({"prompt": prompt, "response": response_content, "validated_keywords": validated_keywords}, f, ensure_ascii=False, indent=2)
        
        return {
            "keywords_insatisfaccion": validated_keywords["insatisfaccion"],
            "keywords_satisfaccion": validated_keywords["satisfaccion"],
            "total_insatisfaccion": len(validated_keywords["insatisfaccion"]),
            "total_satisfaccion": len(validated_keywords["satisfaccion"])
        }
    except Exception as e:
        logger.error(f"Error en analyze_keywords_satisfaction_with_milvus: {str(e)}")
        return {"keywords_insatisfaccion": [], "keywords_satisfaccion": [], "total_insatisfaccion": 0, "total_satisfaccion": 0, "error": str(e)}

def analyze_sentiment_evolution_with_milvus(text: str, milvus_client: MilvusClient, embedding: List[float], config: Dict) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (redundante con customer_sentiment prompt 08)
    Análisis de evolución del sentimiento - SOLO PARA NETLIFE
    """
    try:
        prompt = get_sentiment_evolution_prompt(text, config)
        response_content = call_llm_api(prompt, config)
        return extract_json_from_llm_response(response_content)
    except Exception as e:
        logger.error(f"Error en analyze_sentiment_evolution_with_milvus: {str(e)}")
        return {"evolucion_sentimiento": {"inicio": {"nivel": 3}, "medio": {"nivel": 3}, "final": {"nivel": 3}}, "tendencia_general": "NINGUNA", "error": str(e)}

def calculate_empathy_score(empatia: List[str], text: str, transcription_dir: str, conv_id: str, config: Dict) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (redundante con customer_sentiment prompt 08)
    KPI 10-11: Score de empatía - SOLO PARA NETLIFE
    """
    try:
        prompt = get_calculate_empathy_score_prompt(empatia, text, config)
        response_content = call_llm_api(prompt, config)
        result = extract_json_from_llm_response(response_content)
        
        response_file = os.path.join(transcription_dir, f"empathy_score_{conv_id}.json")
        os.makedirs(os.path.dirname(response_file), exist_ok=True)
        with open(response_file, "w", encoding="utf-8") as f:
            json.dump({"prompt": prompt, "response": response_content, "result": result}, f, ensure_ascii=False, indent=2)
        
        return result
    except Exception as e:
        logger.error(f"Error en calculate_empathy_score: {str(e)}")
        return {"score": 0, "justificacion": "Error en análisis", "aspectos_positivos": [], "aspectos_negativos": [], "frases_clave": [], "error": str(e)}

def analyze_speaker_sentiments_with_milvus(conversation: Dict, milvus_client: MilvusClient, config: Dict, speaker_roles: Dict = None) -> Dict:
    """⚠️ OBSOLETO - Usar SentimentAnalyzer() de config.prompts | KPI 12-13: Sentimientos por speaker - ACTUALIZADO para Farmamia"""
    try:
        text = conversation.get("text", "")
        
        # Usar roles de speakers si se proporcionaron
        speaker_roles_mapping = {}
        if speaker_roles and "mapping" in speaker_roles:
            for speaker_id, role_data in speaker_roles["mapping"].items():
                speaker_roles_mapping[speaker_id] = role_data.get("rol", "INDETERMINADO")
        
        prompt = get_speaker_sentiments_prompt(text, config, speaker_roles_mapping=speaker_roles_mapping)
        response_content = call_llm_api(prompt, config)
        raw_result = extract_json_from_llm_response(response_content)
        
        # Adaptar output nuevo a formato legacy
        result = adapt_sentiment_output(raw_result)
        
        return result
    except Exception as e:
        logger.error(f"Error en analyze_speaker_sentiments_with_milvus: {str(e)}")
        return {"cliente": {"sentimiento_predominante": "neutral"}, "agente": {"sentimiento_predominante": "neutral"}, "error": str(e)}

def analyze_resolution_time(conversation: Dict, all_conversations: List[Dict] = None, 
                           transcription_data: Dict = None) -> Dict:
    """
    ❌ OBSOLETO - NO USAR EN FARMAMIA (específico de SLAs de ISP)
    KPI 14: Tiempo de resolución - SOLO PARA NETLIFE - VERSIÓN UNIVERSAL COMPLETA
    """
    try:
        # Si tenemos datos completos, usar cálculo inteligente
        if all_conversations and transcription_data:
            timing_result = calculate_conversation_timing_universal(
                conversation, all_conversations, transcription_data
            )
            
            return {
                "tiempo_resolucion": timing_result.get('duracion', 0),
                "timestamp_inicio": timing_result.get('inicio', 0),
                "timestamp_fin": timing_result.get('fin', 0),
                "metodo_calculo": timing_result.get('metodo', 'unknown'),
                "precision": timing_result.get('precision', 'baja'),
                "transcription_type": timing_result.get('transcription_type', 'unknown'),
                "complexity_level": timing_result.get('estimated_complexity', 'media'),
                "duration_multiplier": timing_result.get('duration_multiplier', 1.0),
                "words_per_minute": timing_result.get('words_per_minute'),
                "complexity_adjusted": timing_result.get('complexity_adjusted', False)
            }
        else:
            # Fallback al método anterior
            duration = conversation.get("duration", 0)
            return {
                "tiempo_resolucion": duration,
                "timestamp_inicio": 0,
                "timestamp_fin": duration,
                "metodo_calculo": "duracion_total_fallback",
                "precision": "baja",
                "transcription_type": "unknown"
            }
            
    except Exception as e:
        logger.error(f"Error en analyze_resolution_time: {str(e)}")
        return {
            "tiempo_resolucion": 0, 
            "error": str(e),
            "metodo_calculo": "error",
            "precision": "ninguna"
        }

# ================= FUNCIÓN PRINCIPAL DE ANÁLISIS =================

def analyze_conversations(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """Función principal que ejecuta todos los análisis de KPIs con métricas detalladas"""
    # Inicializar métricas
    metrics = state.get("performance_metrics", PipelineMetrics())
    if not isinstance(metrics, PipelineMetrics):
        metrics = PipelineMetrics()
    
    node_name = "analysis_node"
    metrics.start_node(node_name)
    start_time = time.time()
    
    logger.info("🔍 Ejecutando análisis completo de conversaciones con métricas")

    config = state["config"]
    conversations = state["conversations"]
    transcription_dir = f"{config['output_settings']['base_path']}/Transcriptions/{state['mes_num']}/{state['dia']}"
    
    # Verificar si ya existe análisis previo para esta fecha
    analysis_dir = f"{config['output_settings']['base_path']}/Analysis/{state['mes_num']}/{state['dia']}"
    os.makedirs(analysis_dir, exist_ok=True)
    
    # CORRECCIÓN CRÍTICA #2: VALIDACIÓN DE VERSIÓN DE PROMPTS EN CACHÉ
    # Definir versión actual de los prompts Harmony v2
    HARMONY_V2_VERSION = "harmony_v2_2025-10-14"  # Actualizado: Conversation separator migrado a Harmony
    
    # Buscar archivos consolidados de análisis
    fecha_str = f"{state['fecha_analisis'].strftime('%Y%m%d')}" if 'fecha_analisis' in state else f"{state['anio']}{int(state['mes_num']):02d}{int(state['dia']):02d}"
    consolidated_analysis_file = os.path.join(analysis_dir, f"netlife_analysis_{fecha_str}.json")
    
    # También buscar archivos legacy (patrón anterior)
    existing_analysis_files = glob.glob(os.path.join(analysis_dir, "*_analysis.json"))
    existing_analysis_files.extend(glob.glob(os.path.join(analysis_dir, "netlife_analysis_*.json")))
    
    if existing_analysis_files:
        logger.info(f"🔍 Encontrados {len(existing_analysis_files)} archivos de análisis - verificando versión...")
        
        # Cargar análisis existentes y VALIDAR VERSIÓN
        existing_analysis = []
        existing_kpis_globales = {}
        total_existing_size = 0
        cached_version = None
        version_mismatch = False
        
        for analysis_file in existing_analysis_files:
            try:
                with open(analysis_file, 'r', encoding='utf-8') as f:
                    analysis_data = json.load(f)
                    
                    # VALIDAR VERSIÓN DE PROMPTS
                    if isinstance(analysis_data, dict):
                        cached_version = analysis_data.get("prompt_version", "unknown")
                        
                        if cached_version != HARMONY_V2_VERSION:
                            version_mismatch = True
                            logger.warning(f"⚠️ Versión de prompts desactualizada en {os.path.basename(analysis_file)}")
                            logger.warning(f"   Caché: {cached_version} | Actual: {HARMONY_V2_VERSION}")
                    
                    # Manejar formato consolidado nuevo
                    if isinstance(analysis_data, dict) and "analysis_results" in analysis_data:
                        existing_analysis.extend(analysis_data["analysis_results"])
                        if "kpis_globales" in analysis_data:
                            existing_kpis_globales = analysis_data["kpis_globales"]
                        logger.info(f"📊 Cargado análisis: {len(analysis_data['analysis_results'])} conversaciones (v{cached_version})")
                    # Manejar formato legacy
                    elif isinstance(analysis_data, list):
                        existing_analysis.extend(analysis_data)
                        logger.info(f"📊 Cargado análisis legacy: {len(analysis_data)} conversaciones")
                    else:
                        existing_analysis.append(analysis_data)
                        logger.info(f"📊 Cargado análisis individual: 1 conversación")
                    
                    # Calcular métricas para archivos existentes
                    file_size_mb = os.path.getsize(analysis_file) / (1024 * 1024)
                    total_existing_size += file_size_mb
                    metrics.add_file_metric(analysis_file, "analysis_output", file_size_mb)
                    
            except Exception as e:
                logger.warning(f"Error cargando análisis {analysis_file}: {str(e)}")
                continue
        
        # VALIDAR SI EL CACHÉ ES VÁLIDO (versión correcta)
        if version_mismatch:
            logger.warning("=" * 80)
            logger.warning("❌ CACHÉ INVALIDADO: Versión de prompts desactualizada")
            logger.warning(f"   Se encontró análisis con versión: {cached_version}")
            logger.warning(f"   Versión actual de Harmony v2: {HARMONY_V2_VERSION}")
            logger.warning("   📝 RE-ANALIZANDO todas las conversaciones con prompts actualizados...")
            logger.warning("=" * 80)
            
            # NO usar caché, continuar con análisis normal
            existing_analysis = []
        
        if existing_analysis:
            # Usar KPIs existentes si están disponibles, sino calcular básicos
            if existing_kpis_globales:
                kpis_globales = existing_kpis_globales.copy()
                kpis_globales["tiempo_total_analisis"] = f"0.00s (cargado desde archivos existentes)"
                kpis_globales["promedio_por_conversacion"] = "0.00s"
            else:
                # Calcular KPIs globales básicos para análisis existente
                kpis_globales = {
                    "total_conversaciones": len(conversations),
                    "conversaciones_analizadas": len(existing_analysis),
                    "errores": 0,
                    "tiempo_total_analisis": f"0.00s (cargado desde archivos existentes)",
                    "promedio_por_conversacion": "0.00s"
                }
            
            # Actualizar estado con análisis existente
            state.update({
                "analysis_results": existing_analysis,
                "kpis_globales": kpis_globales,
                "processing_logs": state.get("processing_logs", []) + [
                    f"✅ Analysis: {len(existing_analysis)} análisis encontrados ({total_existing_size:.2f} MB) - Análisis omitido (v{cached_version})"
                ]
            })
            
            metrics.end_node(node_name, True)
            logger.info(f"✅ Nodo {node_name} completado usando análisis existente (v{cached_version}) en {time.time() - start_time:.2f}s")
            return state

    # VALIDACIÓN TEMPRANA
    if not conversations:
        logger.error("No hay conversaciones para analizar")
        return {
            "analysis_results": [],
            "errors": ["No hay conversaciones para analizar"],
            "kpis_globales": {"total_conversaciones": 0, "conversaciones_analizadas": 0, "errores": 1}
        }

    try:
        # Conectar a Milvus con base de datos "development"
        milvus_client = MilvusClient(
            uri=config["milvus_config"]["uri"],
            user=config["milvus_config"]["user"],
            password=config["milvus_config"]["password"],
            db_name=config["milvus_config"]["db_name"]  # "development"
        )
        # ❌ ChatNVIDIA eliminado - ahora usamos call_llm_api() directamente
        openai_client = OpenAI(api_key=config["openai_config"]["api_key"])
        logger.info(f"Clientes inicializados. Procesando {len(conversations)} conversaciones")
        collections = milvus_client.list_collections()
        logger.info(f"Colecciones disponibles: {collections}")
    except Exception as e:
        logger.error(f"Error inicializando clientes: {str(e)}")
        return {"analysis_results": [], "errors": [str(e)]}

    analysis_results = []
    errors = []

    # Obtener datos de transcripción consolidados para timing
    transcriptions = state.get("transcriptions", [])
    consolidated_transcription_data = {
        "segments": [],
        "duration": 0
    }

    # Consolidar todos los segmentos y duraciones
    for transcription in transcriptions:
        segments = transcription.get("segments", [])
        consolidated_transcription_data["segments"].extend(segments)
        consolidated_transcription_data["duration"] += transcription.get("duration", 0)

    for conv in conversations:
        conv_id = conv.get('conversation_id', 'unknown')
        try:
            text = conv.get("text", "").strip()
            
            # VALIDACIÓN CRÍTICA
            if not text or len(text) < 50:
                logger.warning(f"Conversación {conv_id} tiene texto muy corto: {len(text)} chars")
                errors.append(f"Conversación {conv_id} sin texto suficiente")
                
                # RESULTADO BÁSICO PARA CONVERSACIONES CORTAS - SOLO FARMAMIA
                result = {
                    "conversation_id": conv_id,
                    "conversation": text if text else "Sin transcripción disponible",
                    # === ANÁLISIS FARMAMIA (DEFAULTS) ===
                    "speaker_roles": {"mapping": {}, "resumen": {}},
                    "productos": {"productos_mencionados": []},
                    "need_resolution": {"valor": False, "evidencia": "Texto insuficiente"},
                    "sale_consultation": {"valor": "indeterminado", "evidencia": "Texto insuficiente"},
                    "no_purchase_reason": {"aplica": False, "motivo": "", "evidencia": ""},
                    "cross_selling": {"ocurrio": False, "producto_ofrecido": "", "evidencia": ""},
                    "complaints": {"quejas": []},
                    "sentimientos_speakers": {"cliente": {"sentimiento_predominante": "neutral"}, "agente": {"sentimiento_predominante": "neutral"}},
                    "promotions": {"mencion_promocion": False, "ahorro_mencionado": False},
                    "protocolo": default_protocol_for_short_conversation()
                }
                analysis_results.append(result)
                continue

            logger.info(f"Analizando conversación {conv_id} con {len(text)} caracteres")

            # GENERAR EMBEDDING
            embeddings_url = config.get("embeddings_config", {}).get("api_url")
            embedding = embed_texts([text], api_url=embeddings_url)["embeddings"][0]

            # ========== ANÁLISIS FARMAMIA con HARMONY v2 ==========
            
            # =====================================================================
            # PASO 1: OBTENER CHUNKS RAG (para prompts que los necesitan)
            # =====================================================================
            # RAG INTELIGENTE: Usa LLM para extraer menciones + búsqueda individual en Milvus
            chunks_productos_rag = get_productos_rag_chunks_wrapper(
                text=text,
                milvus_client=milvus_client,
                llm_caller=call_llm_api,  # Función LLM existente
                embed_function=embed_texts,  # Función embedding existente
                config=config,
                usar_modo_inteligente=True  # Habilita extracción con LLM
            )
            
            # RAG tradicional para insatisfacción y promociones (sin cambios)
            chunks_inconformidades_rag = get_inconformidades_rag_chunks(text, milvus_client, config, limit=5)
            chunks_promociones_rag = get_promociones_rag_chunks(text, milvus_client, config, limit=3)
            
            # =====================================================================
            # PASO 2: EJECUTAR 10 PROMPTS CON RESILIENCIA INDIVIDUAL
            # =====================================================================
            # CORRECCIÓN ERROR CRÍTICO #15:
            # Cada prompt tiene su propio try/except para evitar que 1 fallo invalide toda la conversación
            
            # 00. CLASIFICACIÓN DE ROLES DE SPEAKERS
            try:
                prompt_00 = SpeakerRoleClassifier()
                speaker_roles = prompt_00.execute(transcript=text, config=config)
                logger.debug(f"✅ Prompt 00 (speaker roles) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 00 falló para conv {conv_id}: {str(e)}")
                speaker_roles = {"mapping": {}, "resumen": {}, "error": str(e)}
            
            # 02. ANÁLISIS DE PRODUCTOS (con RAG productos)
            try:
                prompt_02 = ProductDetector()
                productos_result = prompt_02.execute(transcript=text, rag_chunks=chunks_productos_rag, config=config)
                logger.debug(f"✅ Prompt 02 (productos) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 02 falló para conv {conv_id}: {str(e)}")
                productos_result = {"productos_mencionados": [], "error": str(e)}

            # 03. NECESIDAD RESUELTA
            try:
                prompt_03 = NeedResolutionAnalyzer()
                need_resolution_result = prompt_03.execute(transcript=text, config=config)
                logger.debug(f"✅ Prompt 03 (need resolution) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 03 falló para conv {conv_id}: {str(e)}")
                need_resolution_result = {"valor": False, "evidencia": "", "error": str(e)}
            
            # 04. TIPO DE INTERACCIÓN (venta/consulta)
            try:
                prompt_04 = InteractionTypeClassifier()
                sale_consultation_result = prompt_04.execute(transcript=text, config=config)
                logger.debug(f"✅ Prompt 04 (interaction type) completado para conv {conv_id}")
                
                # POST-PROCESAMIENTO: Convertir "indeterminado" a "venta_efectiva"
                if isinstance(sale_consultation_result, dict) and 'tipo_interaccion' in sale_consultation_result:
                    tipo_interaccion = sale_consultation_result['tipo_interaccion']
                    if isinstance(tipo_interaccion, dict) and tipo_interaccion.get('valor') == 'indeterminado':
                        logger.info(f"🔄 Conv {conv_id}: Convirtiendo 'indeterminado' → 'venta_efectiva'")
                        tipo_interaccion['valor'] = 'venta_efectiva'
                        # Actualizar evidencia para reflejar la conversión
                        evidencia_original = tipo_interaccion.get('evidencia', '')
                        tipo_interaccion['evidencia'] = f"Conversión automática de indeterminado a venta efectiva. Original: {evidencia_original}"
                
            except Exception as e:
                logger.warning(f"⚠️ Prompt 04 falló para conv {conv_id}: {str(e)}")
                sale_consultation_result = {"valor": "indeterminado", "evidencia": "", "error": str(e)}
            
            # 05. MOTIVO DE NO COMPRA (con RAG insatisfacción)
            try:
                prompt_05 = NoPurchaseReasonAnalyzer()
                no_purchase_result = prompt_05.execute(transcript=text, chunks_inconformidades=chunks_inconformidades_rag, config=config)
                logger.debug(f"✅ Prompt 05 (no purchase) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 05 falló para conv {conv_id}: {str(e)}")
                no_purchase_result = {"aplica": False, "motivo": "", "evidencia": "", "error": str(e)}

            # 06. CROSS-SELLING (con RAG productos)
            try:
                prompt_06 = CrossSellingDetector()
                cross_selling_result = prompt_06.execute(transcript=text, rag_chunks=chunks_productos_rag, config=config)
                logger.debug(f"✅ Prompt 06 (cross-selling) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 06 falló para conv {conv_id}: {str(e)}")
                cross_selling_result = {"ocurrio": False, "producto_ofrecido": "", "evidencia": "", "error": str(e)}
            
            # 07. QUEJAS (con RAG insatisfacción)
            try:
                prompt_07 = ComplaintDetector()
                complaints_result = prompt_07.execute(transcript=text, chunks_inconformidades=chunks_inconformidades_rag, config=config)
                logger.debug(f"✅ Prompt 07 (complaints) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 07 falló para conv {conv_id}: {str(e)}")
                complaints_result = {"quejas": [], "error": str(e)}

            # 08. SENTIMIENTOS POR SPEAKERS (depende de 00)
            try:
                prompt_08 = SentimentAnalyzer()
                sentimientos_speakers = prompt_08.execute(transcript=text, speaker_roles_mapping=speaker_roles, config=config)
                logger.debug(f"✅ Prompt 08 (sentiment) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 08 falló para conv {conv_id}: {str(e)}")
                sentimientos_speakers = {
                    "cliente": {"sentimiento_predominante": "neutral", "error": str(e)},
                    "agente": {"sentimiento_predominante": "neutral", "error": str(e)}
                }
            
            # 09. PROMOCIONES (con RAG promociones)
            try:
                prompt_09 = PromotionMentionDetector()
                promotions_result = prompt_09.execute(transcript=text, chunks_promociones=chunks_promociones_rag, config=config)
                logger.debug(f"✅ Prompt 09 (promotions) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 09 falló para conv {conv_id}: {str(e)}")
                promotions_result = {"mencion_promocion": False, "ahorro_mencionado": False, "error": str(e)}

            # 10. CUMPLIMIENTO DE PROTOCOLOS (depende de 06 y 09)
            try:
                prompt_10 = ProtocolComplianceEvaluator()
                protocolo_result = prompt_10.execute(
                    transcript=text,
                    prompt_06_result=cross_selling_result,
                    prompt_09_result=promotions_result,
                    config=config
                )
                logger.debug(f"✅ Prompt 10 (protocol) completado para conv {conv_id}")
            except Exception as e:
                logger.warning(f"⚠️ Prompt 10 falló para conv {conv_id}: {str(e)}")
                protocolo_result = default_protocol_for_short_conversation()
                protocolo_result["observaciones"] = f"Error: {str(e)}"
                protocolo_result["error"] = str(e)

            # CONSOLIDAR RESULTADO - SOLO ANÁLISIS FARMAMIA
            result = {
                "conversation_id": conv_id,
                "conversation": text,
                # === ANÁLISIS FARMAMIA (PROMPTS 00-10) ===
                "speaker_roles": speaker_roles,  # 00. Clasificación roles ASESOR/CLIENTE
                "productos": productos_result,  # 02. Disponibilidad y productos
                "need_resolution": need_resolution_result,  # 03. Necesidad resuelta
                "sale_consultation": sale_consultation_result,  # 04. Venta efectiva o consulta
                "no_purchase_reason": no_purchase_result,  # 05. Motivo de no compra
                "cross_selling": cross_selling_result,  # 06. Cross-selling
                "complaints": complaints_result,  # 07. Quejas
                "sentimientos_speakers": sentimientos_speakers,  # 08. Sentimiento del cliente
                "promotions": promotions_result,  # 09. Cumplimiento promociones
                "protocolo": protocolo_result,  # 10. Cumplimiento protocolo atención
                # === CAMPOS OBSOLETOS ELIMINADOS ===
                # ❌ resolucion_problemas (ISP-specific)
                # ❌ predisposicion (call center hostil)
                # ❌ keywords_satisfaccion (redundante con sentimientos)
                # ❌ evolucion_sentimiento (redundante con sentimientos)
                # ❌ empatia (redundante con sentimientos)
                # ❌ tiempo_resolucion (ISP SLAs)
                # ❌ cancelacion_retencion (ISP-specific)
            }
            
            # Detectar si hubo algún error parcial (CORRECCIÓN ERROR CRÍTICO #15)
            prompts_con_error = [
                k for k, v in result.items() 
                if isinstance(v, dict) and "error" in v and k not in ["conversation_id", "conversation"]
            ]
            
            if prompts_con_error:
                logger.warning(f"⚠️ Conversación {conv_id} completada con {len(prompts_con_error)}/10 prompts con error: {prompts_con_error}")
                result["_metadata"] = {
                    "prompts_exitosos": 10 - len(prompts_con_error),
                    "prompts_con_error": len(prompts_con_error),
                    "prompts_fallidos": prompts_con_error
                }
            else:
                logger.info(f"✅ Conversación {conv_id} analizada exitosamente (10/10 prompts)")
                result["_metadata"] = {
                    "prompts_exitosos": 10,
                    "prompts_con_error": 0,
                    "prompts_fallidos": []
                }
            
            analysis_results.append(result)

        except Exception as e:
            logger.error(f"Error analizando conversación {conv_id}: {str(e)}")
            errors.append(f"Error conversación {conv_id}: {str(e)}")
            
            # AGREGAR RESULTADO BÁSICO INCLUSO EN CASO DE ERROR - SOLO FARMAMIA
            try:
                result = {
                    "conversation_id": conv_id,
                    "conversation": conv.get("text", "Error procesando conversación"),
                    # === ANÁLISIS FARMAMIA CON ERROR ===
                    "speaker_roles": {"mapping": {}, "resumen": {}, "error": str(e)},
                    "productos": {"productos_mencionados": [], "error": str(e)},
                    "need_resolution": {"valor": False, "evidencia": "", "error": str(e)},
                    "sale_consultation": {"valor": "error", "evidencia": "", "error": str(e)},
                    "no_purchase_reason": {"aplica": False, "motivo": "", "evidencia": "", "error": str(e)},
                    "cross_selling": {"ocurrio": False, "producto_ofrecido": "", "evidencia": "", "error": str(e)},
                    "complaints": {"quejas": [], "error": str(e)},
                    "sentimientos_speakers": {"cliente": {"sentimiento_predominante": "error"}, "agente": {"sentimiento_predominante": "error"}, "error": str(e)},
                    "promotions": {"mencion_promocion": False, "ahorro_mencionado": False, "error": str(e)},
                    "protocolo": default_protocol_for_short_conversation() | {"observaciones": f"Error: {str(e)}", "error": str(e)}
                }
                analysis_results.append(result)
            except:
                pass

    # KPIs GLOBALES
    kpis_globales = {
        "total_conversaciones": len(conversations),
        "conversaciones_analizadas": len(analysis_results),
        "errores": len(errors)
    }

    # RESUMEN EJECUTIVO
    resumen_ejecutivo = {
        "fecha_analisis": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_conversaciones": kpis_globales["total_conversaciones"],
        "conversaciones_analizadas": kpis_globales["conversaciones_analizadas"],
        "errores": kpis_globales["errores"]
    }

    end_time = time.time()
    duracion_total = end_time - start_time
    success = len(errors) == 0
    
    # Finalizar métricas del nodo
    metrics.metrics["node_metrics"][node_name]["files_processed"] = len(conversations)
    metrics.metrics["node_metrics"][node_name]["files_created"] = len(analysis_results)
    metrics.end_node(node_name, success)
    
    # Actualizar estadísticas de procesamiento
    metrics.metrics["processing_summary"]["total_analysis_results"] = len(analysis_results)
    if metrics.metrics["processing_summary"]["total_conversations"] > 0:
        metrics.metrics["processing_summary"]["success_rate"] = (len(analysis_results) / metrics.metrics["processing_summary"]["total_conversations"]) * 100
    
    logger.info(f"📊 Análisis completado: {len(analysis_results)} conversaciones en {duracion_total:.2f}s")

    # GUARDAR RESULTADOS DEL ANÁLISIS EN ARCHIVO JSON
    try:
        fecha_str = f"{state['fecha_analisis'].strftime('%Y%m%d')}" if 'fecha_analisis' in state else f"{state['anio']}{int(state['mes_num']):02d}{int(state['dia']):02d}"
        analysis_filename = os.path.join(analysis_dir, f"netlife_analysis_{fecha_str}.json")
        
        # Datos completos a guardar
        analysis_data = {
            "analysis_results": analysis_results,
            "resumen_ejecutivo": resumen_ejecutivo,
            "kpis_globales": kpis_globales,
            "prompt_version": HARMONY_V2_VERSION,  # CORRECCIÓN #2: Guardar versión de prompts
            "metadata": {
                "fecha_procesamiento": datetime.now().isoformat(),
                "total_conversaciones": len(analysis_results),
                "duracion_analisis": duracion_total,
                "version": "1.0",
                "harmony_version": HARMONY_V2_VERSION  # También en metadata para redundancia
            }
        }
        
        with open(analysis_filename, 'w', encoding='utf-8') as f:
            json.dump(analysis_data, f, ensure_ascii=False, indent=2, default=str)
        
        file_size_mb = os.path.getsize(analysis_filename) / (1024 * 1024)
        metrics.add_file_metric(analysis_filename, "analysis_consolidated", file_size_mb)
        
        logger.info(f"💾 Análisis guardado en: {analysis_filename} ({file_size_mb:.2f} MB)")
        
    except Exception as e:
        logger.error(f"❌ Error guardando análisis: {str(e)}")

    # RETORNAR DATOS CON MÉTRICAS
    return {
        "analysis_results": analysis_results,
        "resumen_ejecutivo": resumen_ejecutivo,
        "errors": errors,
        "kpis_globales": kpis_globales,
        "performance_metrics": metrics
    }

def generar_recomendaciones(kpis: Dict) -> List[str]:
    """Genera recomendaciones basadas en los KPIs"""
    recomendaciones = []
    
    # Productos
    if kpis["kpi1_pct_interacciones_producto"] < 50:
        recomendaciones.append("Mejorar identificación de necesidades: Menos del 50% de interacciones tienen producto identificado")
    
    # Resolución
    if kpis["kpi3_pct_problemas_resueltos"] < 80:
        recomendaciones.append("Fortalecer capacidad resolutiva: Tasa de resolución por debajo del 80%")
    
    # Protocolo
    if kpis["kpi4_score_medio_cumplimiento"] < 80:
        recomendaciones.append("Reforzar cumplimiento de protocolo: Especialmente saludo y despedida con nombre completo")
    
    # Predisposición
    if kpis["kpi6_score_medio_predisposicion"] < 4:
        recomendaciones.append("Mejorar actitud de servicio: Fomentar lenguaje más positivo y proactivo")
    
    # Keywords de satisfacción/insatisfacción
    if kpis["kpi8_keywords_insatisfaccion_promedio"] > 2:
        recomendaciones.append("Reducir expresiones de insatisfacción: Promedio alto de keywords negativos por conversación")
    
    if kpis["kpi8_keywords_satisfaccion_promedio"] < 1:
        recomendaciones.append("Aumentar expresiones de satisfacción: Muy pocas palabras positivas por conversación")
    
    if kpis["kpi9_pct_interacciones_insatisfaccion"] > 30:
        recomendaciones.append("Atención urgente: Más del 30% de interacciones contienen menciones de insatisfacción")
    
    if kpis["kpi9_pct_interacciones_satisfaccion"] < 60:
        recomendaciones.append("Mejorar experiencia del cliente: Menos del 60% de interacciones generan expresiones de satisfacción")
    
    # Empatía
    if kpis["kpi10_score_medio_empatia"] < 4:
        recomendaciones.append("Desarrollar habilidades de empatía: Más validación emocional y personalización")
    
    if not recomendaciones:
        recomendaciones.append("Excelente desempeño general. Mantener estándares actuales.")
    
    return recomendaciones

def search_in_milvus_improved(embedding: List[float], collection_name: str, milvus_client: MilvusClient, 
                              field: str, expr: str = None, limit: int = 5, distance_threshold: float = 0.75) -> List[str]:
    """
    Búsqueda en Milvus con parámetros mejorados y umbral configurable.
    CORRECCIÓN: Compatible con schema v2 (texto_busqueda).
    UMBRAL POR DEFECTO: 0.75 (ajustado para contexto farmacéutico con COSINE).
    """
    try:
        # CORRECCIÓN: Convertir campos legacy a schema v2
        original_field = field
        if field in ["chunk", "text"]:
            field = "texto_busqueda"
            logger.debug(f"Campo '{original_field}' reemplazado por 'texto_busqueda' para {collection_name}")
        
        metric_type = get_collection_info(milvus_client, collection_name)
        search_params = {
            "collection_name": collection_name,
            "data": [embedding],
            "limit": limit,
            "output_fields": [field],
            "search_params": {"metric_type": metric_type, "params": {"nprobe": 10}}
        }
        if expr is not None:
            search_params["filter"] = expr
            
        results = milvus_client.search(**search_params)
        
        # ← UMBRAL CONFIGURABLE Y LOGGING MEJORADO
        matches = []
        for result in results:
            for hit in result:
                if hit.distance < distance_threshold:
                    matches.append(hit.entity.get(field))
                    
        return matches
        
    except Exception as e:
        logger.error(f"Error en búsqueda de Milvus ({collection_name}): {str(e)}")
        return []

def classify_keyword_by_rules(keyword: str) -> str:
    """
    Clasifica keywords usando reglas léxicas cuando Milvus no los valida
    """
    keyword_lower = keyword.lower().strip()
    
    # ================================================================
    # REGLAS PARA INSATISFACCIÓN
    # ================================================================
    insatisfaccion_patterns = [
        # Quejas directas
        "no", "nunca", "mal", "peor", "terrible", "horrible", "pésimo",
        "problema", "error", "falla", "defecto", "reclamo", "queja",
        
        # Expresiones de molestia
        "molesto", "enojado", "furioso", "irritado", "fastidiado",
        "cansado", "harto", "frustrado",
        
        # Negaciones y rechazos
        "no funciona", "no sirve", "no me gusta", "no estoy", "no puedo",
        "no entiendo", "no acepto", "no quiero",
        
        # Problemas específicos
        "lento", "caro", "cobr", "falt", "tard", "demor",
        "cancel", "devol", "reembols",
        
        # Expresiones específicas del log
        "no cumplir", "no pagó", "están cobrando", "nunca me dijeron",
        "por qué", "por gusto estar pagando mucho"
    ]
    
    # ================================================================
    # REGLAS PARA SATISFACCIÓN  
    # ================================================================
    satisfaccion_patterns = [
        # Agradecimientos
        "gracias", "muchas gracias", "thank", "agradezco", "agradecido",
        
        # Expresiones positivas
        "bien", "bueno", "excelente", "perfecto", "genial", "fantástico",
        "correcto", "exacto", "listo", "ok", "está bien",
        
        # Conformidad
        "conforme", "satisfecho", "contento", "feliz", "cómodo",
        "de acuerdo", "acepto", "sí",
        
        # Expresiones de resolución
        "solucionado", "resuelto", "arreglado", "corregido", "funcionando",
        "ya pagué", "me corrigieron", "exactamente"
    ]
    
    # Buscar patrones de insatisfacción
    for pattern in insatisfaccion_patterns:
        if pattern in keyword_lower:
            return "insatisfaccion"
    
    # Buscar patrones de satisfacción
    for pattern in satisfaccion_patterns:
        if pattern in keyword_lower:
            return "satisfaccion"
    
    # Si no coincide con ningún patrón
    return "neutral"

def classify_customer_intention(text: str) -> str:
    """
    Clasifica la intención del cliente según las 13 categorías definidas
    """
    text_lower = text.lower()
    
    # Patrones para cada intención
    intention_patterns = {
        "viaje_fuera_pais": [
            "viajo", "viaje", "extranjero", "fuera del país", "exterior", "migrar", 
            "mudanza internacional", "residir fuera", "vivo en el exterior"
        ],
        "cambio_domicilio_ciudad": [
            "mudanza", "cambio de domicilio", "cambio de dirección", "me mudo", 
            "nueva dirección", "cambio de ciudad", "traslado", "nueva ubicación"
        ],
        "indisponibilidad_servicio": [
            "no funciona", "fallas", "interrumpido", "sin servicio", "no hay señal", 
            "problemas técnicos", "no operativo", "servicio malo", "no sirve"
        ],
        "mejor_oferta_competencia": [
            "más barato", "mejor precio", "competencia", "otra empresa", "más económico",
            "mejor oferta", "cuesta menos", "promoción", "descuento", "tarifa menor"
        ],
        "falta_uso": [
            "no uso", "no necesito", "no utilizo", "innecesario", "no lo ocupo",
            "sin uso", "no requiero", "no me sirve", "ya no uso"
        ],
        "problemas_economicos": [
            "problemas económicos", "no puedo pagar", "situación económica", 
            "dificultades financieras", "crisis económica", "sin dinero", "desempleo"
        ],
        "cierre_negocio": [
            "cierre del negocio", "negocio cerrado", "empresa cerrada", "clausura",
            "cierro el negocio", "ya no tengo negocio", "negocio quebrado"
        ],
        "traslado_fuera_cobertura": [
            "fuera de cobertura", "sin cobertura", "zona sin servicio", 
            "área no cubierta", "no llega el servicio", "cobertura limitada"
        ],
        "motivos_personales": [
            "motivos personales", "razones familiares", "situación personal", 
            "asuntos personales", "problemas familiares", "circunstancias personales"
        ],
        "demora_visitas_instalacion": [
            "demora", "retraso", "visita técnica", "instalación tardía", "no vienen",
            "demoran mucho", "no instalan", "esperando visita", "técnico no llega"
        ],
        "cambio_razon_social": [
            "cambio de razón social", "nueva razón social", "cambio de empresa",
            "modificación legal", "reestructuración", "cambio de nombre empresa"
        ],
        "consulta": [
            "consulta", "pregunta", "información", "quiero saber", "me pueden decir",
            "duda", "consultar", "informar", "conocer", "averiguar"
        ]
    }
    
    # Buscar patrones en el texto
    for intention, patterns in intention_patterns.items():
        for pattern in patterns:
            if pattern in text_lower:
                return intention
    
    return "otro"

# ===============================================================
# SISTEMA COMPLETO DE TIMING UNIVERSAL (WHISPER + GPT-4O)
# ===============================================================

import re
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta

# ===============================================================
# DETECCIÓN AUTOMÁTICA DEL TIPO DE TRANSCRIPCIÓN
# ===============================================================

def detect_transcription_type(transcription_data: Dict) -> str:
    """Detecta tipo de transcripción con validación mejorada"""
    segments = transcription_data.get("segments", [])
    
    if not segments or len(segments) == 0:
        return "gpt4o_text_only"
    
    # Verificar calidad de segments
    valid_segments = 0
    for segment in segments[:5]:  # Verificar primeros 5
        if (isinstance(segment, dict) and 
            'start' in segment and 
            'end' in segment and 
            'text' in segment):
            
            start = segment.get('start')
            end = segment.get('end')
            text = segment.get('text', '')
            
            if (isinstance(start, (int, float)) and 
                isinstance(end, (int, float)) and 
                start >= 0 and end > start and 
                len(text.strip()) > 0):
                valid_segments += 1
    
    if valid_segments >= 3:  # Al menos 3 segments válidos
        return "whisper_detailed"
    elif valid_segments > 0:
        return "whisper_basic"
    else:
        return "gpt4o_text_only"

# ===============================================================
# ENFOQUE 1: TIMESTAMPS BASADOS EN SEGMENTOS DE WHISPER (DETALLADOS)
# ===============================================================

def extract_conversation_timestamps_from_whisper_segments(conversation_text: str, all_segments: List[Dict]) -> Dict[str, float]:
    """
    Extrae timestamps de conversaciones usando segmentos detallados de Whisper
    """
    try:
        conversation_segments = []
        
        # Extraer líneas de la conversación para comparar
        conversation_lines = [line.strip() for line in conversation_text.split('\n') if line.strip()]
        
        for segment in all_segments:
            segment_text = segment.get('text', '').strip()
            
            # Verificar si este segmento pertenece a la conversación
            for conv_line in conversation_lines:
                # Limpiar texto para comparación
                conv_text_clean = clean_text_for_comparison(conv_line)
                segment_text_clean = clean_text_for_comparison(segment_text)
                
                # Si hay coincidencia significativa
                if calculate_text_similarity(conv_text_clean, segment_text_clean) > 0.6:
                    conversation_segments.append(segment)
                    break
        
        if not conversation_segments:
            return {"inicio": 0, "fin": 0, "duracion": 0, "segmentos_encontrados": 0}
        
        # Ordenar por timestamp de inicio
        conversation_segments.sort(key=lambda x: x.get('start', 0))
        
        inicio = conversation_segments[0].get('start', 0)
        fin = conversation_segments[-1].get('end', 0)
        duracion = fin - inicio
        
        return {
            "inicio": round(inicio, 2),
            "fin": round(fin, 2), 
            "duracion": round(duracion, 2),
            "segmentos_encontrados": len(conversation_segments),
            "metodo": "whisper_segments"
        }
        
    except Exception as e:
        logger.error(f"Error extrayendo timestamps de Whisper: {e}")
        return {"inicio": 0, "fin": 0, "duracion": 0, "error": str(e)}

# ===============================================================
# ENFOQUE 2: ESTIMACIÓN PARA GPT-4O (SIN SEGMENTS DETALLADOS)
# ===============================================================

def estimate_conversation_timestamps_gpt4o(conversation: Dict, all_conversations: List[Dict], 
                                          total_audio_duration: float) -> Dict[str, float]:
    """
    Estima timestamps para transcripciones de GPT-4o que no tienen segments detallados
    """
    try:
        conv_text = conversation.get('text', '')
        conv_id = conversation.get('conversation_id', 0)
        
        # Encontrar la posición de esta conversación
        current_conv_index = -1
        for i, conv in enumerate(all_conversations):
            if conv.get('conversation_id') == conv_id:
                current_conv_index = i
                break
        
        if current_conv_index == -1:
            return {"inicio": 0, "fin": 0, "duracion": 0}
        
        total_conversations = len(all_conversations)
        
        # ESTRATEGIA 1: Distribución basada en longitud de texto
        current_length = len(conv_text)
        total_text_length = sum(len(conv.get('text', '')) for conv in all_conversations)
        
        if total_text_length > 0:
            # Proporción de texto que representa esta conversación
            text_proportion = current_length / total_text_length
            conversation_duration = total_audio_duration * text_proportion
            
            # ESTRATEGIA 2: Distribución temporal basada en posición
            # Calcular tiempo acumulado de conversaciones anteriores
            accumulated_time = 0
            for i in range(current_conv_index):
                prev_conv_length = len(all_conversations[i].get('text', ''))
                prev_proportion = prev_conv_length / total_text_length if total_text_length > 0 else 0
                accumulated_time += total_audio_duration * prev_proportion
            
            inicio_estimado = accumulated_time
            fin_estimado = accumulated_time + conversation_duration
            
            # ESTRATEGIA 3: Ajuste por densidad de palabras
            words_per_minute = estimate_words_per_minute(conv_text, conversation_duration)
            
            # Si la velocidad es muy alta o baja, ajustar (típico: 150-200 wpm)
            if words_per_minute > 250:  # Muy rápido, probablemente subestimado
                conversation_duration *= 1.3
                fin_estimado = inicio_estimado + conversation_duration
            elif words_per_minute < 100:  # Muy lento, probablemente sobreestimado
                conversation_duration *= 0.8
                fin_estimado = inicio_estimado + conversation_duration
            
            return {
                "inicio": round(inicio_estimado, 2),
                "fin": round(fin_estimado, 2),
                "duracion": round(conversation_duration, 2),
                "words_per_minute": round(words_per_minute, 1),
                "text_proportion": round(text_proportion, 3),
                "metodo": "gpt4o_estimation"
            }
        else:
            # Fallback: distribución uniforme
            avg_duration = total_audio_duration / total_conversations
            inicio = current_conv_index * avg_duration
            fin = inicio + avg_duration
            
            return {
                "inicio": round(inicio, 2),
                "fin": round(fin, 2),
                "duracion": round(avg_duration, 2),
                "metodo": "uniform_distribution"
            }
        
    except Exception as e:
        logger.error(f"Error estimando timestamps para GPT-4o: {e}")
        return {"inicio": 0, "fin": 0, "duracion": 0, "error": str(e)}

def estimate_words_per_minute(text: str, duration_minutes: float) -> float:
    """Estima palabras por minuto para validar estimación de duración"""
    if duration_minutes <= 0:
        return 0
    
    word_count = len(text.split())
    duration_minutes = duration_minutes / 60  # Convertir segundos a minutos
    
    return word_count / duration_minutes if duration_minutes > 0 else 0

# ===============================================================
# ENFOQUE 3: ANÁLISIS INTELIGENTE DE PATRONES DE CONVERSACIÓN
# ===============================================================

def analyze_conversation_patterns(conversation_text: str) -> Dict[str, any]:
    """
    Analiza patrones en el texto para mejorar estimación de duración
    """
    try:
        # Contar elementos que indican duración
        speaker_changes = len(re.findall(r'SPEAKER_\d+:', conversation_text))
        
        # Detectar pausas implícitas (puntos, comas largas)
        sentence_breaks = len(re.findall(r'[.!?]', conversation_text))
        long_pauses = len(re.findall(r'\.{2,}|,\s+[A-Z]', conversation_text))
        
        # Detectar preguntas y respuestas (implican tiempo de procesamiento)
        questions = len(re.findall(r'\?', conversation_text))
        
        # Detectar palabras de relleno que indican pausas
        filler_words = len(re.findall(r'\b(este|eh|mm|bueno|entonces|o sea)\b', conversation_text.lower()))
        
        # Calcular factor de complejidad (más complejo = más tiempo)
        complexity_factors = {
            "speaker_changes": speaker_changes,
            "sentence_breaks": sentence_breaks,
            "questions": questions,
            "filler_words": filler_words,
            "long_pauses": long_pauses
        }
        
        # Calcular factor multiplicador basado en complejidad
        base_multiplier = 1.0
        base_multiplier += speaker_changes * 0.1  # Más cambios = más tiempo
        base_multiplier += questions * 0.05       # Preguntas requieren tiempo
        base_multiplier += filler_words * 0.02    # Palabras de relleno = pausas
        
        return {
            "complexity_factors": complexity_factors,
            "duration_multiplier": round(base_multiplier, 2),
            "estimated_complexity": "alta" if base_multiplier > 1.3 else "media" if base_multiplier > 1.1 else "baja"
        }
        
    except Exception as e:
        logger.error(f"Error analizando patrones: {e}")
        return {"duration_multiplier": 1.0, "estimated_complexity": "media"}

# ===============================================================
# FUNCIONES AUXILIARES
# ===============================================================

def clean_text_for_comparison(text: str) -> str:
    """Limpia texto para comparación de similaridad"""
    # Remover speaker tags
    text = re.sub(r'SPEAKER_\d+:', '', text)
    # Remover puntuación y normalizar espacios
    text = re.sub(r'[^\w\s]', ' ', text)
    text = ' '.join(text.split())
    return text.lower()

def calculate_text_similarity(text1: str, text2: str) -> float:
    """Calcula similaridad entre dos textos basado en palabras comunes"""
    words1 = set(text1.split())
    words2 = set(text2.split())
    
    if not words1 or not words2:
        return 0.0
    
    intersection = words1.intersection(words2)
    union = words1.union(words2)
    
    return len(intersection) / len(union) if union else 0.0

def clean_json_response(raw: str) -> str:
    """Quita fences ```json ... ``` y limpia JSON malformado"""
    import re
    
    # Remover markdown fences
    raw = re.sub(r"^```(json)?", "", raw.strip(), flags=re.I).strip()
    raw = re.sub(r"```$", "", raw, flags=re.M).strip()
    
    # Encontrar el JSON principal
    if "{" in raw and "}" in raw:
        start_idx = raw.find("{")
        
        # Buscar el último } que cierre correctamente
        brace_count = 0
        end_idx = -1
        
        for i in range(start_idx, len(raw)):
            if raw[i] == '{':
                brace_count += 1
            elif raw[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i
                    break
        
        if end_idx != -1:
            raw = raw[start_idx:end_idx + 1]
    
    # Limpiar caracteres problemáticos
    raw = raw.replace('\n', ' ').replace('\r', ' ')
    
    # Escapar comillas dentro de strings
    raw = fix_json_quotes(raw)
    
    return raw

def fix_json_quotes(json_str: str) -> str:
    """Arregla comillas mal escapadas en JSON"""
    import re
    
    # Patrón para encontrar strings con comillas no escapadas
    pattern = r'"([^"]*)"([^"]*)"([^"]*)"'
    
    def replace_inner_quotes(match):
        # Escapar comillas internas
        full_match = match.group(0)
        inner_content = match.group(0)[1:-1]  # Quitar comillas externas
        fixed_content = inner_content.replace('"', '\\"')
        return f'"{fixed_content}"'
    
    # Aplicar corrección múltiples veces si es necesario
    prev_str = ""
    while prev_str != json_str:
        prev_str = json_str
        json_str = re.sub(pattern, replace_inner_quotes, json_str)
    
    return json_str

def extract_json_with_regex_fallback(content: str) -> dict:
    """Extrae valores usando regex cuando JSON falla completamente"""
    import re
    
    result = {}
    
    # Patrones comunes para diferentes análisis
    patterns = {
        "keywords_insatisfaccion": r'"keywords_insatisfaccion"\s*:\s*(.∗?)(.*?)',
        "keywords_satisfaccion": r'"keywords_satisfaccion"\s*:\s*(.∗?)(.*?)',
        "score": r'"score"\s*:\s*(\d+)',
        "justificacion": r'"justificacion"\s*:\s*"([^"]*)"',
        "detectado": r'"detectado"\s*:\s*(true|false)',
        "pct_cumplimiento": r'"pct_cumplimiento"\s*:\s*(\d+)',
        "productos_mencionados": r'"productos_mencionados"\s*:\s*(.∗?)(.*?)',
        "total_problemas": r'"total_problemas"\s*:\s*(\d+)',
        "problemas_resueltos": r'"problemas_resueltos"\s*:\s*(\d+)'
    }
    
    for key, pattern in patterns.items():
        match = re.search(pattern, content, re.IGNORECASE | re.DOTALL)
        if match:
            value = match.group(1)
            if key in ["score", "pct_cumplimiento", "total_problemas", "problemas_resueltos"]:
                result[key] = int(value) if value.isdigit() else 0
            elif key == "detectado":
                result[key] = value.lower() == "true"
            elif "keywords" in key or "productos_mencionados" in key:
                # Extraer elementos de la lista
                items = re.findall(r'"([^"]*)"', value)
                result[key] = items
            else:
                result[key] = value
    
    return result

# ===============================================================
# FUNCIÓN PRINCIPAL UNIVERSAL
# ===============================================================

def calculate_conversation_timing_universal(conversation: Dict, all_conversations: List[Dict], 
                                          transcription_data: Dict) -> Dict:
    """Función de timing corregida con mejor detección de tipo"""
    conv_text = conversation.get('text', '')
    conv_id = conversation.get('conversation_id', 0)
    
    # DETECCIÓN MEJORADA DEL TIPO DE TRANSCRIPCIÓN
    segments = transcription_data.get('segments', [])
    total_duration = transcription_data.get('duration', 0)
    
    # Verificar si tenemos segments válidos
    has_valid_segments = False
    if segments and len(segments) > 0:
        first_segment = segments[0]
        if (isinstance(first_segment, dict) and 
            'start' in first_segment and 
            'end' in first_segment and 
            'text' in first_segment and
            isinstance(first_segment.get('start'), (int, float))):
            has_valid_segments = True
    
    logger.debug(f"Análisis de timing para conv {conv_id}: {len(segments)} segments, válidos: {has_valid_segments}")
    
    if has_valid_segments:
        # ESTRATEGIA 1: Usar segments reales
        timing_result = extract_conversation_timestamps_from_whisper_segments(conv_text, segments)
        
        if timing_result.get('segmentos_encontrados', 0) > 0:
            timing_result['transcription_type'] = 'whisper_detailed'
            timing_result['precision'] = 'muy_alta'
            timing_result['metodo'] = 'whisper_segments'
            
            logger.info(f"Timing por segments para conv {conv_id}: {timing_result.get('duracion', 0):.1f}s")
            return timing_result
    
    # ESTRATEGIA 2: Estimación por posición y longitud
    logger.info(f"Usando estimación por posición para conv {conv_id}")
    
    try:
        # Calcular posición relativa
        conv_index = next((i for i, c in enumerate(all_conversations) if c.get('conversation_id') == conv_id), 0)
        total_convs = len(all_conversations)
        
        if total_convs > 1:
            # Distribución proporcional por longitud de texto
            conv_length = len(conv_text)
            total_text_length = sum(len(c.get('text', '')) for c in all_conversations)
            
            if total_text_length > 0:
                # Duración proporcional al texto
                duration_by_length = (conv_length / total_text_length) * total_duration
                
                # Tiempo de inicio basado en conversaciones anteriores
                start_time = 0
                for i in range(conv_index):
                    prev_conv = all_conversations[i]
                    prev_length = len(prev_conv.get('text', ''))
                    prev_duration = (prev_length / total_text_length) * total_duration if total_text_length > 0 else 0
                    start_time += prev_duration
                
                end_time = start_time + duration_by_length
                
                # Aplicar factor de corrección por complejidad
                complexity_factor = analyze_conversation_patterns(conv_text).get('duration_multiplier', 1.0)
                adjusted_duration = duration_by_length * complexity_factor
                
                return {
                    "inicio": round(start_time, 2),
                    "fin": round(start_time + adjusted_duration, 2),
                    "duracion": round(adjusted_duration, 2),
                    "transcription_type": "gpt4o_estimation",
                    "precision": "media",
                    "metodo": "position_and_length",
                    "complexity_factor": complexity_factor
                }
        
        # Fallback: distribución uniforme
        avg_duration = total_duration / total_convs if total_convs > 0 else total_duration
        start_time = conv_index * avg_duration
        
        return {
            "inicio": round(start_time, 2),
            "fin": round(start_time + avg_duration, 2),
            "duracion": round(avg_duration, 2),
            "transcription_type": "uniform_fallback",
            "precision": "baja",
            "metodo": "uniform_distribution"
        }
        
    except Exception as e:
        logger.error(f"Error en cálculo de timing para conv {conv_id}: {e}")
        return {
            "inicio": 0,
            "fin": total_duration,
            "duracion": total_duration,
            "transcription_type": "error_fallback",
            "precision": "muy_baja",
            "metodo": "total_duration",
            "error": str(e)
        }
