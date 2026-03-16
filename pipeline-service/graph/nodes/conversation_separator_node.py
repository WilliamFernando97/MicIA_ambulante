from typing import Dict, Any, List
import json
import logging
import os
import re
import time
import glob
from openai import OpenAI
from graph.state import FarmamiaProcessingState, PipelineMetrics, estimate_tokens

logger = logging.getLogger(__name__)

# ----------------------------------------------------------------------
# CONFIGURACIÓN  -------------------------------------------------------
# ----------------------------------------------------------------------
# NOTA: MODEL_GPT41, MODEL_JSON_REPAIR y FN_SCHEMA han sido movidos 
# al archivo config para hacer el sistema completamente config-driven

# ----------------------------------------------------------------------
# UTILIDADES  ----------------------------------------------------------
# ----------------------------------------------------------------------




def fix_json_quotes_simple(json_str: str) -> str:
    """Arregla comillas mal escapadas en JSON - VERSIÓN SIMPLE Y RÁPIDA"""
    
    # LÍMITE DE SEGURIDAD
    if len(json_str) > 40000:
        logger.warning("JSON muy largo para reparar comillas, usando versión básica")
        # Solo escapar comillas obvias sin regex complejo
        return json_str.replace('""', '\\"').replace('":', '":').replace(',"', ',"')
    
    # Método simple: reemplazar patrones problemáticos comunes
    replacements = [
        ('""', '\\"'),           # Comillas dobles
        ('" "', '\\" \\"'),      # Espacios con comillas
        ('",  "', '",  "'),      # Mantener separadores válidos
        (': "", ', ': \\"", '),  # Valores vacíos
    ]
    
    result = json_str
    for old, new in replacements:
        result = result.replace(old, new)
    
    return result



# ----------------------------------------------------------------------
# FUNCIÓN PRINCIPAL  ---------------------------------------------------
# ----------------------------------------------------------------------
def separate_conversations(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Separación con fallback automático si GPT-4.1 falla, con métricas detalladas
    """
    # Inicializar métricas
    metrics = state.get("performance_metrics", PipelineMetrics())
    if not isinstance(metrics, PipelineMetrics):
        metrics = PipelineMetrics()
    
    node_name = "conversation_separator_node"
    metrics.start_node(node_name)
    node_start_time = time.time()
    
    cfg = state["config"]
    openai_cfg = cfg.get("openai_config", {})
    
    # Verificar si ya existen conversaciones separadas para esta fecha
    conversations_dir = f"{cfg['output_settings']['base_path']}/Conversations/{state['mes_num']}/{state['dia']}"
    os.makedirs(conversations_dir, exist_ok=True)
    
    existing_conversation_files = glob.glob(os.path.join(conversations_dir, "*_conversations.json"))
    
    if existing_conversation_files:
        logger.info(f"🚀 Encontradas {len(existing_conversation_files)} archivos de conversaciones ya separadas - ¡Saltando separación!")
        
        # Cargar conversaciones existentes
        existing_conversations = []
        total_existing_size = 0
        
        for conv_file in existing_conversation_files:
            try:
                with open(conv_file, 'r', encoding='utf-8') as f:
                    conversations_data = json.load(f)
                    if isinstance(conversations_data, list):
                        existing_conversations.extend(conversations_data)
                    else:
                        existing_conversations.append(conversations_data)
                    
                    # Calcular métricas para archivos existentes
                    file_size_mb = os.path.getsize(conv_file) / (1024 * 1024)
                    total_existing_size += file_size_mb
                    metrics.add_file_metric(conv_file, "conversation_output", file_size_mb)
                    
            except Exception as e:
                logger.warning(f"Error cargando conversaciones {conv_file}: {str(e)}")
                continue
        
        if existing_conversations:
            # Actualizar estado con conversaciones existentes
            state.update({
                "conversations": existing_conversations,
                "processing_logs": state.get("processing_logs", []) + [
                    f"✅ Conversation Separator: {len(existing_conversations)} conversaciones encontradas ({total_existing_size:.2f} MB) - Separación omitida"
                ]
            })
            
            metrics.end_node(node_name, True)
            logger.info(f"✅ Nodo {node_name} completado usando conversaciones existentes en {time.time() - node_start_time:.2f}s")
            return state
    
    if not openai_cfg.get("api_key"):
        logger.warning("Sin API key, usando división simple")
        return separate_conversations_fallback_simple(state)

    client = OpenAI(api_key=openai_cfg["api_key"])
    conversation_model = openai_cfg.get("conversation_model", "gpt-4.1-2025-04-14")
    logger.info(f"🚀 Conversation Separator iniciado con {conversation_model} (OpenAI directo, SIN function calling)")

    all_convs, errs = [], []
    gpt_failures = 0
    global_conversation_id = 1  # ← CORRECCIÓN: Contador global único para evitar IDs duplicados

    for tx in state["transcriptions"]:
        try:
            txt = prepare_transcription_text(tx["transcription"])
            if not txt:
                errs.append(f"Transcripción vacía para {tx['audio_file']}")
                continue

            # CORRECCIÓN CRÍTICA #1: DIVIDIR TRANSCRIPCIONES LARGAS EN CHUNKS CON OVERLAP
            # Optimizado para audios de ~1 hora (~20,000 chars típicamente)
            MAX_CHUNK_SIZE = 7000  # Tamaño óptimo para GPT-4o
            OVERLAP_SIZE = 1000    # 1000 chars de overlap (~5-10 intervenciones)
            
            if len(txt) > MAX_CHUNK_SIZE:
                logger.info(f"📊 Transcripción de {len(txt)} chars para {tx['audio_file']} - dividiendo con overlap")
                
                # Dividir en chunks con OVERLAP para no perder contexto entre cortes
                chunks = []
                lines = txt.split('\n')
                current_chunk = []
                current_length = 0
                start_idx = 0
                
                for i, line in enumerate(lines):
                    line_length = len(line) + 1  # +1 por el \n
                    
                    if current_length + line_length > MAX_CHUNK_SIZE and current_chunk:
                        # Guardar chunk actual
                        chunks.append({
                            'text': '\n'.join(current_chunk),
                            'start_line': start_idx,
                            'end_line': i,
                            'overlap': False
                        })
                        
                        # OVERLAP: Retroceder para incluir últimas líneas en el siguiente chunk
                        overlap_lines = []
                        overlap_length = 0
                        j = len(current_chunk) - 1
                        
                        while j >= 0 and overlap_length < OVERLAP_SIZE:
                            overlap_line = current_chunk[j]
                            overlap_lines.insert(0, overlap_line)
                            overlap_length += len(overlap_line) + 1
                            j -= 1
                        
                        # Empezar nuevo chunk con overlap
                        current_chunk = overlap_lines.copy()
                        current_length = overlap_length
                        start_idx = i - len(overlap_lines)
                    
                    current_chunk.append(line)
                    current_length += line_length
                
                # Agregar último chunk
                if current_chunk:
                    chunks.append({
                        'text': '\n'.join(current_chunk),
                        'start_line': start_idx,
                        'end_line': len(lines),
                        'overlap': False
                    })
                
                logger.info(f"📦 Dividido en {len(chunks)} chunks con overlap de {OVERLAP_SIZE} chars")
                logger.info(f"   → Chunk sizes: {[len(c['text']) for c in chunks]} chars")
                
                # NOTA: Por ahora solo procesamos el primer chunk
                # TODO futuro: Procesar todos los chunks y consolidar resultados
                txt = chunks[0]['text']
                logger.info(f"✅ Procesando chunk 1/{len(chunks)} ({len(txt)} chars) con {conversation_model}")
                
                if len(chunks) > 1:
                    logger.info(f"ℹ️  Chunks restantes ({len(chunks)-1}) contienen overlap y serán procesables en futuras versiones")
            else:
                # Transcripción de tamaño normal (< 7000 chars), procesar completa
                logger.info(f"✅ Transcripción normal ({len(txt)} chars), procesando completa sin división")

            # SI YA HUBO MUCHOS FALLOS DE GPT, USAR FALLBACK PARA ESTE AUDIO ESPECÍFICO
            if gpt_failures >= 5:  # Aumentado de 2 a 5 para dar más oportunidades
                logger.warning(f"Múltiples fallos de GPT ({gpt_failures}), usando fallback para {tx['audio_file']}")
                fallback_conv = create_single_conversation_fallback(tx, txt)
                fallback_conv["conversation_id"] = global_conversation_id
                global_conversation_id += 1
                all_convs.append(fallback_conv)
                continue  # CONTINUAR con el siguiente audio en lugar de abandonar todo

            # ========================================================================
            # USAR GPT-4.1 CON OPENAI API DIRECTO (SIN FUNCTION CALLING)
            # ========================================================================
            # ESTRATEGIA: Prompt directo que devuelve JSON sin usar function calling
            # GPT-4.1 es capaz de generar JSON válido directamente en el contenido
            # ========================================================================
            try:
                gpt_start_time = time.time()
                
                # Obtener configuración del modelo
                conversation_temp = openai_cfg.get("conversation_temperature", 0.1)
                
                # Construir prompt directo para JSON (SIN FUNCTION CALLING)
                prompt = f"""Eres un asistente experto en separar conversaciones de transcripciones de audio de farmacias.

**TAREA**: Analiza la transcripción y separa las diferentes conversaciones entre clientes y farmacéuticos.

**REGLAS**:
1. Una conversación nueva empieza cuando:
   - Un nuevo SPEAKER se presenta o saluda por primera vez
   - Hay un cambio claro de tema o cliente
   - Se cierra una venta/consulta y empieza otra

2. Cada conversación debe incluir:
   - Líneas consecutivas del mismo grupo de speakers
   - Todo el diálogo completo desde el inicio hasta el cierre

3. NO separes conversaciones que son parte del mismo cliente/tema

**FORMATO DE SALIDA**: Devuelve ÚNICAMENTE un objeto JSON con este formato (sin texto adicional):

```json
{{
  "conversations": [
    {{
      "id": 1,
      "start_line": 0,
      "end_line": 25,
      "speakers": ["SPEAKER_00", "SPEAKER_01"],
      "transcript": "SPEAKER_00: Buenos días\\nSPEAKER_01: Hola...",
      "num_turns": 15
    }},
    {{
      "id": 2,
      "start_line": 26,
      "end_line": 50,
      "speakers": ["SPEAKER_00", "SPEAKER_02"],
      "transcript": "SPEAKER_02: Buenas tardes\\nSPEAKER_00: Hola...",
      "num_turns": 12
    }}
  ]
}}
```

**TRANSCRIPCIÓN**:
{txt}

Responde ÚNICAMENTE con el JSON (sin ```json ni explicaciones):"""
                
                # Llamar a GPT-4.1 SIN function calling
                response = client.chat.completions.create(
                    model=conversation_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=conversation_temp,
                    timeout=120,
                    response_format={"type": "json_object"}  # Forzar respuesta JSON
                )
                
                elapsed = time.time() - gpt_start_time
                
                # Extraer el JSON de la respuesta
                content = response.choices[0].message.content
                result = json.loads(content)
                
                # Agregar métricas
                input_tokens = response.usage.prompt_tokens
                output_tokens = response.usage.completion_tokens
                
                metrics.add_token_metric(
                    "openai",
                    input_tokens,
                    output_tokens,
                    node_name="conversation_separator_node"
                )
                
                logger.info(f"✅ {conversation_model} procesó conversación en {elapsed:.2f}s ({input_tokens} in, {output_tokens} out tokens)")
                
                # Validar resultado
                logger.info(f"📊 Respuesta recibida: {len(result.get('conversations', []))} conversaciones")
                
                # Procesar resultado
                convs = process_harmony_response(result, tx)
                
                if not convs:
                    logger.warning("No conversaciones válidas procesadas")
                    gpt_failures += 1
                    convs = [create_single_conversation_fallback(tx, txt)]
                
            except json.JSONDecodeError as json_error:
                logger.error(f"Error parseando JSON de {conversation_model}: {json_error}")
                gpt_failures += 1
                convs = [create_single_conversation_fallback(tx, txt)]
            except Exception as gpt_error:
                logger.error(f"Error en {conversation_model} call: {gpt_error}")
                gpt_failures += 1
                convs = [create_single_conversation_fallback(tx, txt)]
            
            # Asegurar que cada conversación tenga referencia al archivo de audio
            # Y reasignar IDs únicos globalmente (CORRECCIÓN DE TRAZABILIDAD)
            for conv in convs:
                if "audio_file" not in conv or not conv["audio_file"]:
                    conv["audio_file"] = tx.get("audio_file", "")
                
                # Reasignar conversation_id único globalmente
                conv["conversation_id"] = global_conversation_id
                global_conversation_id += 1
            
            all_convs.extend(convs)
            logger.info(f"✓ {len(convs)} conversaciones de {tx['audio_file']} (IDs globales: {global_conversation_id - len(convs)} a {global_conversation_id - 1})")

        except Exception as e:
            logger.error(f"Error general: {e}")
            errs.append(f"Error procesando {tx['audio_file']}: {e}")
            fallback_conv = create_single_conversation_fallback(tx)
            fallback_conv["conversation_id"] = global_conversation_id  # ← Asignar ID único
            global_conversation_id += 1
            all_convs.append(fallback_conv)

    # SI NO HAY CONVERSACIONES, USAR FALLBACK
    if len(all_convs) == 0:
        logger.warning("No se generaron conversaciones, usando fallback")
        return separate_conversations_fallback_simple(state)

    # Finalizar métricas del nodo
    execution_time = time.time() - node_start_time
    success = len(errs) == 0
    
    # Actualizar métricas del nodo
    metrics.metrics["node_metrics"][node_name]["files_processed"] = len(state["transcriptions"])
    metrics.end_node(node_name, success)
    
    # Actualizar estadísticas de procesamiento
    metrics.metrics["processing_summary"]["total_conversations"] = len(all_convs)
    
    logger.info(f"📊 Separación completada: {len(all_convs)} conversaciones en {execution_time:.2f}s (fallos GPT: {gpt_failures})")
    
    return {
        "conversations": all_convs,
        "errors": state.get("errors", []) + errs,
        "processing_logs": state.get("processing_logs", []) + [
            f"Conversaciones: {len(all_convs)} en {execution_time:.2f}s (fallos GPT: {gpt_failures})"
        ],
        "performance_metrics": metrics
    }

def separate_conversations_fallback_simple(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Método alternativo: Dividir por longitud sin GPT-4.1
    """
    conversations = []
    all_convs = []
    
    for tx in state["transcriptions"]:
        try:
            txt = prepare_transcription_text(tx["transcription"])
            if not txt:
                continue
            
            # Dividir por longitud simple
            chunk_size = 2000
            conv_id = 1
            
            for i in range(0, len(txt), chunk_size):
                chunk = txt[i:i + chunk_size]
                
                if len(chunk.strip()) < 50:  # Muy corto
                    continue
                    
                conversation = {
                    "audio_file": tx.get("audio_file", ""),
                    "conversation_id": conv_id,
                    "text": chunk.strip(),
                    "segments": tx.get("segments", []),
                    "detection_method": "length_based_fallback",
                    "topic": f"Conversación {conv_id}",
                    "subtopics": [],
                    "protocol_phase": "completo",
                    "interaction_type": "no_determinado",
                    "resolution_status": "no_determinado",
                    "estimated_duration": len(chunk) / 20,
                    "audio_quality": "no_determinado",
                    "participants": {"agente": "no_identificado", "cliente": "no_identificado"},
                    "start_indicators": [],
                    "end_indicators": []
                }
                all_convs.append(conversation)
                conv_id += 1
                
        except Exception as e:
            logger.error(f"Error en fallback simple: {e}")
            
    logger.info(f"Conversaciones creadas por división simple: {len(all_convs)}")
    return {
        "conversations": all_convs,
        "errors": [],
        "processing_logs": [f"Conversaciones por división: {len(all_convs)}"]
    }
# ----------------------------------------------------------------------
# PROMPTS Y HELPERS ---------------------
# ----------------------------------------------------------------------
# NOTA: Las funciones create_system_prompt_for_gpt4 y create_user_prompt_for_conversation_separation
# fueron eliminadas porque ahora usamos solo el prompt "conversation_separator" directamente

def process_gpt4_response(response_data: dict, trans_data: dict) -> List[Dict[str, Any]]:
    """Convierte la respuesta GPT-4.1 en el formato interno del pipeline (sin cambios)"""
    conversations = []
    if "conversaciones" not in response_data:
        return []
    for i, conv in enumerate(response_data["conversaciones"]):
        if not isinstance(conv, dict) or "texto" not in conv:
            continue
        conversations.append({
            "audio_file":         trans_data.get("audio_file", ""),
            "conversation_id":    conv.get("id", i + 1),
            "text":               conv["texto"].strip(),
            "segments":           trans_data.get("segments", []),
            "detection_method":   "gpt-4.1-function-call",
            "topic":              conv.get("tema_principal", "No especificado"),
            "subtopics":          conv.get("subtemas", []),
            "protocol_phase":     conv.get("fase_protocolo", "No especificado"),
            "interaction_type":   conv.get("tipo_interaccion", "No especificado"),
            "resolution_status":  conv.get("resolucion", "No especificado"),
            "estimated_duration": conv.get("duracion_estimada", "No especificado"),
            "audio_quality":      conv.get("calidad_audio", "No especificado"),
            "participants":       conv.get("participantes", {}),
            "start_indicators":   conv.get("indicadores_inicio", []),
            "end_indicators":     conv.get("indicadores_cierre", [])
        })
    return conversations

def process_harmony_response(response_data: dict, trans_data: dict) -> List[Dict[str, Any]]:
    """
    Convierte la respuesta de Harmony (gpt-oss-120b) en el formato interno del pipeline
    
    Harmony retorna (schema simplificado):
    {
      "conversations": [
        {
          "id": 1,
          "start_line": 0,
          "end_line": 5,
          "transcript": "...",
          "num_turns": 6,
          "speakers": ["SPEAKER_00", "SPEAKER_01"]
        }
      ]
    }
    """
    conversations = []
    if "conversations" not in response_data:
        return []
    
    for conv in response_data["conversations"]:
        if not isinstance(conv, dict) or "transcript" not in conv:
            continue
        
        # Generar un resumen automático simple desde el transcript
        transcript_preview = conv["transcript"].strip()[:100] + "..." if len(conv["transcript"]) > 100 else conv["transcript"].strip()
        
        conversations.append({
            "audio_file":         trans_data.get("audio_file", ""),
            "conversation_id":    conv.get("id", 0),
            "text":               conv["transcript"].strip(),
            "segments":           trans_data.get("segments", []),
            "detection_method":   "openai-gpt41-simplified-schema",
            "topic":              f"Conv {conv.get('id', 0)}: {transcript_preview}",
            "subtopics":          [],
            "protocol_phase":     "No especificado",
            "interaction_type":   "No especificado",
            "resolution_status":  "No especificado",
            "estimated_duration": "No especificado",
            "audio_quality":      "No especificado",
            "participants":       {speaker: "unknown" for speaker in conv.get("speakers", [])},
            "start_indicators":   [],
            "end_indicators":     [],
            # Campos adicionales de Harmony
            "start_line":         conv.get("start_line", 0),
            "end_line":           conv.get("end_line", 0),
            "num_turns":          conv.get("num_turns", 0),
            "speakers":           conv.get("speakers", [])
        })
    
    return conversations

def prepare_transcription_text(transcription) -> str:
    """Convierte la transcripción a texto limpio manteniendo estructura de speakers"""
    try:
        if isinstance(transcription, list):
            # ← FILTRADO MEJORADO
            lines = []
            for line in transcription:
                if isinstance(line, str) and ':' in line and len(line.strip()) > 5:
                    lines.append(line.strip().strip('"'))
            return '\n'.join(lines) if lines else ""
        
        elif isinstance(transcription, str):
            return transcription.strip() if transcription else ""
        
        else:
            return str(transcription).strip() if transcription else ""
            
    except Exception as e:
        logger.error(f"Error preparando texto de transcripción: {e}")
        return ""

def create_single_conversation_fallback(trans_data: dict, transcription_text: str = "") -> Dict[str, Any]:
    """Genera una conversación única si todo falla"""
    
    # ← USAR TEXTO REAL SI EXISTE
    if not transcription_text:
        transcription_text = trans_data.get("transcription", "")
    
    if not transcription_text or len(transcription_text.strip()) < 20:
        transcription_text = "SPEAKER_01: Conversación de servicio al cliente registrada sin transcripción válida"
    
    # ← LIMITAR TAMAÑO
    if len(transcription_text) > 10000:
        transcription_text = transcription_text[:10000] + "..."
    
    return {
        "audio_file": trans_data.get("audio_file", ""),
        "conversation_id": 1,
        "text": transcription_text,
        "segments": trans_data.get("segments", []),
        "detection_method": "fallback_single",
        "topic": "Conversación completa",
        "subtopics": [],
        "protocol_phase": "completo",
        "interaction_type": "no_determinado",
        "resolution_status": "no_determinado",
        "estimated_duration": trans_data.get("duration", 0) / 60 if trans_data.get("duration") else "no_determinado",
        "audio_quality": "no_determinado",
        "participants": {"agente": "no_identificado", "cliente": "no_identificado"},
        "start_indicators": [],
        "end_indicators": []}
