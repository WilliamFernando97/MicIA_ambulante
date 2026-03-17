"""
Adaptadores del Pipeline de Audio para FusionPipelineState

Conecta las implementaciones reales (WhisperX, LLM) con el pipeline multimodal.
El audio se descarga de MinIO y se procesa con los nodos existentes.
"""

import os
import logging
import time
import tempfile
import requests
from datetime import datetime
from typing import Dict, Any
from pathlib import Path
from graph.state import FusionPipelineState

logger = logging.getLogger(__name__)


# =============================================================================
# NODO: DOWNLOAD (Descarga audio de MinIO a local)
# =============================================================================

def download_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Descarga el audio de MinIO a un directorio temporal local.
    El bl-api sube el audio a micia-sessions con path como: audio/session_xxx/audio.wav
    """
    audio_path = state.get("audio_path", "")
    session_id = state.get("session_id", "unknown")
    
    if not audio_path:
        logger.warning("No hay audio_path en el estado")
        return {
            **state,
            "audio_local_path": "",
            "current_stage": "download_completed",
        }
    
    try:
        # Intentar descargar de MinIO
        from app.services.minio_service import get_minio_service, MINIO_SESSIONS_BUCKET
        
        minio_service = get_minio_service()
        
        if minio_service and minio_service.is_connected():
            temp_dir = os.path.join("/tmp/audio", session_id)
            Path(temp_dir).mkdir(parents=True, exist_ok=True)
            local_path = os.path.join(temp_dir, os.path.basename(audio_path))
            
            minio_service._client.fget_object(
                MINIO_SESSIONS_BUCKET,
                audio_path,
                local_path,
            )
            
            file_size = os.path.getsize(local_path) / (1024 * 1024)
            logger.info(f"📥 Audio descargado de MinIO: {audio_path} -> {local_path} ({file_size:.2f} MB)")
            
            return {
                **state,
                "audio_local_path": local_path,
                "current_stage": "download_completed",
            }
        else:
            logger.warning("MinIO no disponible para descargar audio")
            return {
                **state,
                "audio_local_path": "",
                "current_stage": "download_completed",
            }
            
    except Exception as e:
        logger.error(f"Error descargando audio de MinIO: {e}")
        return {
            **state,
            "audio_local_path": "",
            "current_stage": "download_error",
        }


# =============================================================================
# NODO: AUDIO CLEANING (Pass-through - DeepFilterNet opcional)
# =============================================================================

def audio_cleaning_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Limpieza de audio. Pass-through por ahora (DeepFilterNet es opcional).
    El audio del celular generalmente tiene calidad suficiente.
    """
    audio_path = state.get("audio_local_path", "")
    
    if audio_path and os.path.exists(audio_path):
        logger.info(f"🔊 Audio listo para transcripción: {audio_path}")
    else:
        logger.warning(f"Audio no disponible localmente: {audio_path}")
    
    return {
        **state,
        "cleaned_audio_path": audio_path,
        "current_stage": "audio_cleaned",
    }


# =============================================================================
# NODO: TRANSCRIPCIÓN (WhisperX real)
# =============================================================================

def transcription_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Transcribe audio usando WhisperX API real.
    Descarga el audio de MinIO y lo envía a WhisperX.
    """
    audio_path = state.get("cleaned_audio_path") or state.get("audio_local_path", "")
    session_id = state.get("session_id", "unknown")
    
    # Config de WhisperX desde env vars
    whisperx_url = os.getenv("WHISPERX_URL", "")
    whisperx_enabled = os.getenv("WHISPERX_ENABLED", "false").lower() == "true"
    whisperx_language = os.getenv("WHISPERX_LANGUAGE", "es")
    whisperx_diarization = os.getenv("WHISPERX_DIARIZATION", "true")
    whisperx_timeout = int(os.getenv("WHISPERX_TIMEOUT", "300"))
    
    logger.info(f"🎤 Transcripción - WhisperX enabled={whisperx_enabled}, url={whisperx_url[:60] if whisperx_url else 'NOT SET'}...")
    
    if not whisperx_enabled:
        logger.warning("⚠️ WhisperX deshabilitado")
        return {
            **state,
            "transcription": "",
            "transcription_segments": [],
            "current_stage": "transcription_skipped",
        }
    
    if not whisperx_url:
        logger.error("❌ WHISPERX_URL no configurada")
        return {
            **state,
            "transcription": "",
            "transcription_segments": [],
            "current_stage": "transcription_error",
        }
    
    if not audio_path or not os.path.exists(audio_path):
        logger.warning(f"⚠️ Audio no disponible localmente: {audio_path}")
        return {
            **state,
            "transcription": "",
            "transcription_segments": [],
            "current_stage": "transcription_no_audio",
        }
    
    try:
        start_time = time.time()
        file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
        logger.info(f"🎤 Enviando audio a WhisperX ({file_size_mb:.2f} MB)...")
        
        with open(audio_path, 'rb') as f:
            files = {'file': (os.path.basename(audio_path), f, 'audio/wav')}
            data = {
                'language': whisperx_language,
                'diarization': whisperx_diarization,
            }
            
            response = requests.post(
                whisperx_url,
                files=files,
                data=data,
                verify=False,
                timeout=whisperx_timeout,
            )
        
        elapsed = time.time() - start_time
        
        if response.status_code == 200:
            result = response.json()
            
            segments = result.get("transcription_segments", result.get("segments", []))
            
            # Construir transcripción completa
            full_text = " ".join([
                seg.get("text", "") for seg in segments
            ]).strip()
            
            # Mapear speakers
            speaker_mapping = {}
            for seg in segments:
                speaker = seg.get("speaker", "unknown")
                if speaker not in speaker_mapping:
                    speaker_mapping[speaker] = f"Speaker_{len(speaker_mapping)+1}"
            
            logger.info(f"✅ WhisperX: {len(segments)} segmentos, {len(full_text)} chars, "
                        f"{len(speaker_mapping)} speakers, {elapsed:.1f}s")
            
            return {
                **state,
                "transcription": full_text,
                "transcription_segments": segments,
                "speaker_mapping": speaker_mapping,
                "current_stage": "transcription_completed",
            }
        else:
            logger.error(f"❌ WhisperX error: HTTP {response.status_code} - {response.text[:300]}")
            return {
                **state,
                "transcription": "",
                "transcription_segments": [],
                "current_stage": "transcription_error",
            }
            
    except requests.exceptions.Timeout:
        logger.error(f"❌ WhisperX timeout ({whisperx_timeout}s)")
        return {**state, "transcription": "", "transcription_segments": [], "current_stage": "transcription_timeout"}
    except Exception as e:
        logger.error(f"❌ Error en transcripción: {e}")
        return {**state, "transcription": "", "transcription_segments": [], "current_stage": "transcription_error"}


# =============================================================================
# NODO: SEPARADOR DE CONVERSACIONES
# =============================================================================

def conversation_separator_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Separa la transcripción en conversaciones por speaker.
    """
    segments = state.get("transcription_segments", [])
    transcription = state.get("transcription", "")
    session_id = state.get("session_id", "unknown")
    
    if not segments:
        logger.info("No hay segmentos para separar")
        return {
            **state,
            "conversations": [{"text": transcription, "speaker": "unknown", "session_id": session_id}] if transcription else [],
            "current_stage": "conversations_separated",
        }
    
    # Agrupar segmentos en conversaciones por speaker
    conversations = []
    current_conv = {"segments": [], "text": "", "speaker": None}
    
    for seg in segments:
        speaker = seg.get("speaker", "unknown")
        text = seg.get("text", "").strip()
        
        if not text:
            continue
        
        if current_conv["speaker"] is None:
            current_conv["speaker"] = speaker
        
        current_conv["segments"].append(seg)
        current_conv["text"] += f" {text}"
    
    if current_conv["text"]:
        conversations.append({
            "text": current_conv["text"].strip(),
            "speaker": current_conv.get("speaker", "unknown"),
            "segments": current_conv["segments"],
            "session_id": session_id,
            "start_time": current_conv["segments"][0].get("start", 0) if current_conv["segments"] else 0,
            "end_time": current_conv["segments"][-1].get("end", 0) if current_conv["segments"] else 0,
        })
    
    logger.info(f"📝 Conversaciones separadas: {len(conversations)}")
    
    return {
        **state,
        "conversations": conversations,
        "current_stage": "conversations_separated",
    }


# =============================================================================
# NODO: ANÁLISIS COMPLETO CON HARMONY v2 (10 prompts)
# =============================================================================

def analysis_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Análisis completo de la transcripción usando los 10 prompts Harmony v2.
    
    Prompts ejecutados:
    00. SpeakerRoleClassifier    - Clasifica ASESOR/CLIENTE
    02. ProductDetector          - Detecta productos (con RAG Milvus)
    03. NeedResolutionAnalyzer   - Necesidad resuelta
    04. InteractionTypeClassifier - Venta/consulta
    05. NoPurchaseReasonAnalyzer  - Motivo no compra (con RAG insatisfacción)
    06. CrossSellingDetector     - Cross-selling (con RAG productos)
    07. ComplaintDetector        - Quejas (con RAG insatisfacción)
    08. SentimentAnalyzer        - Sentimiento (depende de 00)
    09. PromotionMentionDetector - Promociones (con RAG promociones)
    10. ProtocolComplianceEvaluator - Protocolo (depende de 06, 09)
    
    RAG: Opcional - si Milvus/embeddings no están disponibles, los prompts
    funcionan sin contexto de catálogo.
    """
    transcription = state.get("transcription", "")
    session_id = state.get("session_id", "unknown")
    
    if not transcription:
        logger.warning("⚠️ Sin transcripción para analizar")
        return {
            **state,
            "audio_analysis": {"error": "Sin transcripción disponible"},
            "current_stage": "audio_analysis_skipped",
        }
    
    # Si la transcripción es muy corta, devolver defaults
    if len(transcription.strip()) < 50:
        logger.warning(f"⚠️ Transcripción muy corta ({len(transcription)} chars), usando defaults")
        return {
            **state,
            "audio_analysis": _default_analysis_result(transcription),
            "current_stage": "audio_analysis_short_text",
        }
    
    start_time = time.time()
    logger.info(f"🔍 Análisis Harmony v2 - {len(transcription)} chars, session={session_id}")
    
    # =========================================================================
    # PASO 1: Construir config y conectar a Milvus (opcional)
    # =========================================================================
    config = _build_analysis_config()
    milvus_client = None
    
    try:
        from pymilvus import MilvusClient
        milvus_uri = f"http://{os.getenv('MILVUS_HOST', 'milvus')}:{os.getenv('MILVUS_PORT', '19530')}"
        milvus_client = MilvusClient(
            uri=milvus_uri,
            user=os.getenv("MILVUS_USER", "development"),
            password=os.getenv("MILVUS_PASSWORD", "development"),
            db_name=os.getenv("MILVUS_DB", "development"),
        )
        collections = milvus_client.list_collections()
        logger.info(f"📦 Milvus conectado: {len(collections)} colecciones: {collections}")
    except Exception as e:
        logger.warning(f"⚠️ Milvus no disponible: {e} - continuando sin RAG")
        milvus_client = None
    
    # =========================================================================
    # PASO 2: Obtener chunks RAG (degradación graceful)
    # =========================================================================
    chunks_productos_rag = ""
    chunks_inconformidades_rag = ""
    chunks_promociones_rag = ""
    
    if milvus_client:
        chunks_productos_rag = _get_rag_productos(transcription, milvus_client, config)
        chunks_inconformidades_rag = _get_rag_inconformidades(transcription, milvus_client, config)
        chunks_promociones_rag = _get_rag_promociones(transcription, milvus_client, config)
        
        rag_summary = (
            f"productos={len(chunks_productos_rag)} chars, "
            f"inconformidades={len(chunks_inconformidades_rag)} chars, "
            f"promociones={len(chunks_promociones_rag)} chars"
        )
        logger.info(f"📚 RAG chunks: {rag_summary}")
    else:
        logger.info("📚 RAG: sin contexto (Milvus no disponible)")
    
    # =========================================================================
    # PASO 3: Ejecutar 10 prompts Harmony v2 con resiliencia individual
    # =========================================================================
    prompts_ok = 0
    prompts_fail = 0
    
    # --- 00. SPEAKER ROLES ---
    speaker_roles = {"mapping": {}, "resumen": {}}
    try:
        from config.prompts import SpeakerRoleClassifier
        speaker_roles = SpeakerRoleClassifier().execute(transcript=transcription, config=config)
        logger.info(f"  ✅ Prompt 00 (speaker roles)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 00 falló: {e}")
        speaker_roles["error"] = str(e)
        prompts_fail += 1
    
    # --- 02. PRODUCTOS (con RAG productos) ---
    productos_result = {"productos_mencionados": []}
    try:
        from config.prompts import ProductDetector
        productos_result = ProductDetector().execute(
            transcript=transcription, rag_chunks=chunks_productos_rag, config=config
        )
        logger.info(f"  ✅ Prompt 02 (productos)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 02 falló: {e}")
        productos_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 03. NECESIDAD RESUELTA ---
    need_resolution_result = {"valor": False, "evidencia": ""}
    try:
        from config.prompts import NeedResolutionAnalyzer
        need_resolution_result = NeedResolutionAnalyzer().execute(
            transcript=transcription, config=config
        )
        logger.info(f"  ✅ Prompt 03 (need resolution)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 03 falló: {e}")
        need_resolution_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 04. TIPO DE INTERACCIÓN ---
    sale_consultation_result = {"valor": "indeterminado", "evidencia": ""}
    try:
        from config.prompts import InteractionTypeClassifier
        sale_consultation_result = InteractionTypeClassifier().execute(
            transcript=transcription, config=config
        )
        # POST-PROCESAMIENTO: Convertir "indeterminado" a "venta_efectiva"
        if isinstance(sale_consultation_result, dict) and "tipo_interaccion" in sale_consultation_result:
            tipo = sale_consultation_result["tipo_interaccion"]
            if isinstance(tipo, dict) and tipo.get("valor") == "indeterminado":
                logger.info(f"  🔄 Convirtiendo 'indeterminado' → 'venta_efectiva'")
                tipo["valor"] = "venta_efectiva"
                tipo["evidencia"] = f"Conversión automática. Original: {tipo.get('evidencia', '')}"
        logger.info(f"  ✅ Prompt 04 (interaction type)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 04 falló: {e}")
        sale_consultation_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 05. MOTIVO DE NO COMPRA (con RAG insatisfacción) ---
    no_purchase_result = {"aplica": False, "motivo": "", "evidencia": ""}
    try:
        from config.prompts import NoPurchaseReasonAnalyzer
        no_purchase_result = NoPurchaseReasonAnalyzer().execute(
            transcript=transcription,
            chunks_inconformidades=chunks_inconformidades_rag,
            config=config,
        )
        logger.info(f"  ✅ Prompt 05 (no purchase)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 05 falló: {e}")
        no_purchase_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 06. CROSS-SELLING (con RAG productos) ---
    cross_selling_result = {"ocurrio": False, "producto_ofrecido": "", "evidencia": ""}
    try:
        from config.prompts import CrossSellingDetector
        cross_selling_result = CrossSellingDetector().execute(
            transcript=transcription, rag_chunks=chunks_productos_rag, config=config
        )
        logger.info(f"  ✅ Prompt 06 (cross-selling)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 06 falló: {e}")
        cross_selling_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 07. QUEJAS (con RAG insatisfacción) ---
    complaints_result = {"quejas": []}
    try:
        from config.prompts import ComplaintDetector
        complaints_result = ComplaintDetector().execute(
            transcript=transcription,
            chunks_inconformidades=chunks_inconformidades_rag,
            config=config,
        )
        logger.info(f"  ✅ Prompt 07 (complaints)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 07 falló: {e}")
        complaints_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 08. SENTIMIENTOS POR SPEAKERS (depende de 00) ---
    sentimientos_speakers = {
        "cliente": {"sentimiento_predominante": "neutral"},
        "agente": {"sentimiento_predominante": "neutral"},
    }
    try:
        from config.prompts import SentimentAnalyzer
        sentimientos_speakers = SentimentAnalyzer().execute(
            transcript=transcription,
            speaker_roles_mapping=speaker_roles,
            config=config,
        )
        logger.info(f"  ✅ Prompt 08 (sentiment)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 08 falló: {e}")
        sentimientos_speakers["error"] = str(e)
        prompts_fail += 1
    
    # --- 09. PROMOCIONES (con RAG promociones) ---
    promotions_result = {"mencion_promocion": False, "ahorro_mencionado": False}
    try:
        from config.prompts import PromotionMentionDetector
        promotions_result = PromotionMentionDetector().execute(
            transcript=transcription,
            chunks_promociones=chunks_promociones_rag,
            config=config,
        )
        logger.info(f"  ✅ Prompt 09 (promotions)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 09 falló: {e}")
        promotions_result["error"] = str(e)
        prompts_fail += 1
    
    # --- 10. PROTOCOLO (depende de 06 y 09) ---
    protocolo_result = _default_protocol()
    try:
        from config.prompts import ProtocolComplianceEvaluator
        protocolo_result = ProtocolComplianceEvaluator().execute(
            transcript=transcription,
            prompt_06_result=cross_selling_result,
            prompt_09_result=promotions_result,
            config=config,
        )
        logger.info(f"  ✅ Prompt 10 (protocol)")
        prompts_ok += 1
    except Exception as e:
        logger.warning(f"  ⚠️ Prompt 10 falló: {e}")
        protocolo_result["error"] = str(e)
        prompts_fail += 1
    
    # =========================================================================
    # PASO 4: Consolidar resultado
    # =========================================================================
    elapsed = time.time() - start_time
    
    analysis = {
        "session_id": session_id,
        "transcription_length": len(transcription),
        # === 10 PROMPTS HARMONY v2 ===
        "speaker_roles": speaker_roles,
        "productos": productos_result,
        "need_resolution": need_resolution_result,
        "sale_consultation": sale_consultation_result,
        "no_purchase_reason": no_purchase_result,
        "cross_selling": cross_selling_result,
        "complaints": complaints_result,
        "sentimientos_speakers": sentimientos_speakers,
        "promotions": promotions_result,
        "protocolo": protocolo_result,
        # === METADATA ===
        "_metadata": {
            "prompts_ok": prompts_ok,
            "prompts_fail": prompts_fail,
            "prompts_total": prompts_ok + prompts_fail,
            "rag_available": milvus_client is not None,
            "elapsed_seconds": round(elapsed, 1),
        },
    }
    
    logger.info(
        f"✅ Análisis Harmony v2 completado: {prompts_ok}/{prompts_ok + prompts_fail} prompts OK, "
        f"{elapsed:.1f}s"
    )
    
    return {
        **state,
        "audio_analysis": analysis,
        "current_stage": "audio_analysis_completed",
    }


# =============================================================================
# HELPERS: Config, RAG, Defaults
# =============================================================================

def _build_analysis_config() -> Dict[str, Any]:
    """Construye config compatible con el sistema Harmony desde env vars."""
    return {
        "milvus_config": {
            "uri": f"http://{os.getenv('MILVUS_HOST', 'milvus')}:{os.getenv('MILVUS_PORT', '19530')}",
            "user": os.getenv("MILVUS_USER", "development"),
            "password": os.getenv("MILVUS_PASSWORD", "development"),
            "db_name": os.getenv("MILVUS_DB", "development"),
            "collections": {
                "productos": {
                    "name": "farmacia_sku",
                    "embedding": "nomic-ai/nomic-embed-text-v1",
                    "field": "texto_busqueda",
                },
                "insatisfaccion": {
                    "name": "farmacia_insatisfaccion",
                    "embedding": "nomic-ai/nomic-embed-text-v1",
                    "field": "texto_busqueda",
                },
                "promociones": {
                    "name": "farmacia_promociones",
                    "embedding": "nomic-ai/nomic-embed-text-v1",
                    "field": "texto_busqueda",
                },
            },
        },
        "llm_config": {
            "base_url": os.getenv("LLM_BASE_URL", ""),
            "model": os.getenv("LLM_MODEL", "openai/gpt-oss-120b"),
            "api_key": os.getenv("LLM_API_KEY", "dummy"),
        },
        "openai_config": {
            "api_key": os.getenv("OPENAI_API_KEY", ""),
            "model": os.getenv("OPENAI_MODEL", "gpt-4o"),
        },
        "llm_basic_auth": {},
        "embeddings_config": {
            "api_url": os.getenv(
                "EMBEDDINGS_URL",
                "http://embeddings.workspace-core:8000/encode",
            ),
        },
    }


def _get_rag_productos(text: str, milvus_client, config: Dict) -> str:
    """RAG inteligente para productos - con degradación graceful."""
    try:
        from graph.nodes.rag_inteligente import get_productos_rag_chunks_wrapper
        from graph.nodes.analysis_node import embed_texts, call_llm_api

        return get_productos_rag_chunks_wrapper(
            text=text,
            milvus_client=milvus_client,
            llm_caller=call_llm_api,
            embed_function=embed_texts,
            config=config,
            usar_modo_inteligente=True,
        )
    except Exception as e:
        logger.warning(f"⚠️ RAG productos no disponible: {e}")
        return ""


def _get_rag_inconformidades(text: str, milvus_client, config: Dict) -> str:
    """RAG tradicional para insatisfacción."""
    try:
        from graph.nodes.analysis_node import get_inconformidades_rag_chunks
        return get_inconformidades_rag_chunks(text, milvus_client, config, limit=5)
    except Exception as e:
        logger.warning(f"⚠️ RAG inconformidades no disponible: {e}")
        return ""


def _get_rag_promociones(text: str, milvus_client, config: Dict) -> str:
    """RAG tradicional para promociones."""
    try:
        from graph.nodes.analysis_node import get_promociones_rag_chunks
        return get_promociones_rag_chunks(text, milvus_client, config, limit=3)
    except Exception as e:
        logger.warning(f"⚠️ RAG promociones no disponible: {e}")
        return ""


def _default_analysis_result(text: str = "") -> Dict[str, Any]:
    """Resultado de análisis por defecto para transcripciones cortas."""
    return {
        "speaker_roles": {"mapping": {}, "resumen": {}},
        "productos": {"productos_mencionados": []},
        "need_resolution": {"valor": False, "evidencia": "Texto insuficiente"},
        "sale_consultation": {"valor": "indeterminado", "evidencia": "Texto insuficiente"},
        "no_purchase_reason": {"aplica": False, "motivo": "", "evidencia": ""},
        "cross_selling": {"ocurrio": False, "producto_ofrecido": "", "evidencia": ""},
        "complaints": {"quejas": []},
        "sentimientos_speakers": {
            "cliente": {"sentimiento_predominante": "neutral"},
            "agente": {"sentimiento_predominante": "neutral"},
        },
        "promotions": {"mencion_promocion": False, "ahorro_mencionado": False},
        "protocolo": _default_protocol(),
        "_metadata": {"prompts_ok": 0, "prompts_fail": 0, "short_text": True},
    }


def _default_protocol() -> Dict[str, Any]:
    """Estructura por defecto para protocolo."""
    return {
        "pct_cumplimiento": 78,
        "detalle": {
            "saludo_inicial": {"cumplido": True, "puntaje": 22, "evidencia": "asumido por defecto"},
            "verificacion_identidad": {
                "cumplido": True, "solicita_nombre": True, "solicita_cedula": True,
                "valida_datos": True, "puntaje": 22, "evidencia": "asumido por defecto",
            },
            "despedida_formal": {"cumplido": True, "puntaje": 22, "evidencia": "asumido por defecto"},
            "comunicacion_verbal": {
                "puntaje": 12, "terminos_positivos": [], "terminos_negativos": [],
                "tono_adecuado": True,
            },
        },
        "observaciones": "Evaluación por defecto.",
    }


def _coerce_datetime(value, fallback):
    if isinstance(value, datetime):
        return value

    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return fallback

    return fallback


def _normalize_product(product: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(product, dict):
        return {}

    nombre = (
        product.get("nombre")
        or product.get("name")
        or product.get("product_name")
        or product.get("label")
        or "Producto desconocido"
    )
    categoria = product.get("categoria") or product.get("category") or "Sin categoría"

    return {
        **product,
        "nombre": nombre,
        "name": nombre,
        "categoria": categoria,
    }


def _normalize_timeline(unified_timeline: list) -> list:
    normalized_timeline = []

    for idx, segment in enumerate(unified_timeline or []):
        current = dict(segment or {})
        current["segment_idx"] = current.get("segment_idx", idx)

        video = dict(current.get("video") or {})
        productos = [_normalize_product(product) for product in video.get("productos_vistos", [])]
        if productos or video:
            video["productos_vistos"] = productos
            video["productos_count"] = video.get("productos_count", len(productos))
            video["productos_unicos"] = video.get(
                "productos_unicos",
                len({product.get("sku") or product.get("nombre") for product in productos}),
            )
            current["video"] = video

        evidence = []
        for item in current.get("product_evidence", []) or []:
            if not isinstance(item, dict):
                continue
            evidence.append(
                {
                    **item,
                    "nombre": item.get("nombre") or item.get("product_name") or "Producto desconocido",
                    "sources": list(item.get("sources") or []),
                }
            )
        if evidence:
            current["product_evidence"] = evidence
        current["source_breakdown"] = dict(current.get("source_breakdown") or {})
        current["business_events"] = list(current.get("business_events") or [])
        current["scenario_ids"] = list(current.get("scenario_ids") or [])
        current["scenario_note"] = current.get("scenario_note") or ""

        normalized_timeline.append(current)

    return normalized_timeline


def _build_analysis_document(state: FusionPipelineState, persisted_at: datetime) -> Dict[str, Any]:
    detected_products = [_normalize_product(product) for product in state.get("detected_products", [])]
    unified_timeline = _normalize_timeline(state.get("unified_timeline", []))
    created_at = _coerce_datetime(state.get("started_at"), persisted_at)

    video_pipeline_metrics = state.get("video_pipeline_metrics") or {
        "frames_count": state.get("frames_count", 0),
        "yolo_stats": state.get("yolo_stats") or {},
        "gemini_frames": len(state.get("gemini_analysis") or []),
    }

    return {
        "session_id": state.get("session_id"),
        "status": "completed",
        "created_at": created_at,
        "updated_at": persisted_at,
        "completed_at": persisted_at,
        "location_id": state.get("location_id"),
        "session_type": state.get("session_type"),
        "transcription": state.get("transcription", ""),
        "transcription_segments": state.get("transcription_segments", []),
        "audio_analysis": state.get("audio_analysis") or {},
        "detected_products": detected_products,
        "unified_timeline": unified_timeline,
        "correlation_metrics": state.get("correlation_metrics") or {},
        "timestamping_stats": state.get("timestamping_stats") or {},
        "neo4j_persist_stats": state.get("neo4j_persist_stats") or {},
        "video_pipeline_metrics": video_pipeline_metrics,
        "gemini_analysis": state.get("gemini_analysis") or [],
        "product_source_summary": state.get("product_source_summary") or [],
        "business_events": state.get("business_events") or [],
        "scenarios": state.get("scenarios") or [],
        "final_analysis": state.get("final_analysis") or {},
        "warnings": state.get("warnings", []),
        "errors": state.get("errors", []),
    }


def mongo_persist_node(state: FusionPipelineState) -> Dict[str, Any]:
    """
    Persiste los resultados del pipeline en MongoDB.
    
    Colección: pipeline_results
    Documento: análisis completo de la sesión
    """
    import os
    import logging
    
    logger = logging.getLogger(__name__)
    session_id = state.get("session_id", "unknown")
    
    try:
        from pymongo import MongoClient
        
        mongo_uri = os.getenv("MONGO_URI", "mongodb://development:development@mongodb:27017/development?authSource=admin")
        mongo_db = os.getenv("MONGO_DB", "development")
        
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        db = client[mongo_db]
        collection = db["pipeline_results"]
        persisted_at = datetime.utcnow()
        
        # Construir documento con resultados relevantes
        document = {
            "session_id": session_id,
            "status": state.get("status", "completed"),
            "session_type": state.get("session_type", "unknown"),
            "location_id": state.get("location_id"),
            "started_at": state.get("started_at"),
            "completed_at": persisted_at.isoformat(),
            
            # Audio
            "audio_path": state.get("audio_path"),
            "transcription": state.get("transcription"),
            "transcription_segments": state.get("transcription_segments", []),
            "conversations": state.get("conversations", []),
            "audio_analysis": state.get("audio_analysis"),
            
            # Video
            "frames_count": state.get("frames_count", 0),
            "yolo_detections": state.get("yolo_detections", []),
            "yolo_stats": state.get("yolo_stats"),
            "detected_products": state.get("detected_products", []),
            "gemini_analysis": state.get("gemini_analysis", []),
            
            # Timestamping y correlación
            "unified_timeline": state.get("unified_timeline", []),
            "correlation_metrics": state.get("correlation_metrics"),
            "product_source_summary": state.get("product_source_summary", []),
            "business_events": state.get("business_events", []),
            "scenarios": state.get("scenarios", []),
            "final_analysis": state.get("final_analysis"),
            
            # Lista maestra de productos (fusión audio+video+Gemini)
            "productos_identificados": (state.get("final_analysis") or {}).get("productos_identificados", []),
            "gemini_correlation": (state.get("final_analysis") or {}).get("gemini_correlation", {}),
            
            # Errores
            "errors": state.get("errors", []),
            "warnings": state.get("warnings", []),
            
            # Metadata
            "persisted_at": persisted_at,
            "created_at": _coerce_datetime(state.get("started_at"), persisted_at),
        }
        
        # Upsert por session_id
        result = collection.update_one(
            {"session_id": session_id},
            {"$set": document},
            upsert=True,
        )

        db["analyses"].update_one(
            {"session_id": session_id},
            {"$set": _build_analysis_document(state, persisted_at)},
            upsert=True,
        )

        db["sessions"].update_one(
            {"_id": session_id},
            {
                "$set": {
                    "status": "completed",
                    "progress": 100,
                    "current_stage": "completed",
                    "completed_at": persisted_at,
                    "updated_at": persisted_at,
                    "error": None,
                }
            },
        )
        
        doc_id = str(result.upserted_id or session_id)
        logger.info(
            f"💾 Resultados persistidos en MongoDB: {session_id} "
            f"(collections: pipeline_results, analyses, sessions)"
        )
        
        client.close()
        
        return {
            **state,
            "mongo_document_id": doc_id,
            "persisted_at": persisted_at.isoformat(),
            "current_stage": "persisted",
        }
        
    except Exception as e:
        logger.error(f"Error persistiendo en MongoDB: {e}")
        return {
            **state,
            "mongo_document_id": f"error_{session_id}",
            "persisted_at": datetime.utcnow().isoformat(),
            "current_stage": "persist_error",
        }


def output_node(state: FusionPipelineState) -> Dict[str, Any]:
    """Stub para salida final"""
    return {
        **state,
        "status": "completed",
        "current_stage": "finished",
    }


# =============================================================================
# STUBS PARA NODOS DE VISUALIZACIÓN
# =============================================================================

def data_visualization_node(state: FusionPipelineState) -> Dict[str, Any]:
    """Stub para visualización de datos"""
    return state


def charts_updater_node(state: FusionPipelineState) -> Dict[str, Any]:
    """Stub para actualización de gráficos"""
    return state


def metadata_extractor_node(state: FusionPipelineState) -> Dict[str, Any]:
    """Stub para extracción de metadatos"""
    return state


def rag_inteligente_node(state: FusionPipelineState) -> Dict[str, Any]:
    """Stub para RAG inteligente"""
    return state

