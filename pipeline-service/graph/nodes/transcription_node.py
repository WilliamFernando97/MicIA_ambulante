import os
import requests
import math
import tempfile
import logging
import json
import time
import re
import glob
from pydub import AudioSegment
from typing import Dict, Any, List, Tuple
from graph.state import FarmamiaProcessingState, PipelineMetrics, get_file_size_mb, estimate_tokens

logger = logging.getLogger(__name__)

# ===============================================================
# CONFIGURACIÓN DE LIMPIEZA DE TRANSCRIPCIONES
# ===============================================================
# NOTA: FRASES_A_ELIMINAR, MULETILLAS_COMUNES y REPETICION_CONFIG han sido movidas 
# al archivo config para hacer el sistema completamente config-driven

# ===============================================================
# FUNCIONES DE LIMPIEZA DE TRANSCRIPCIONES
# ===============================================================

def detectar_palabras_repetidas(texto: str, config: Dict) -> List[Tuple[str, int, List[int]]]:
    """
    Detecta secuencias de palabras repetidas en el texto
    
    Returns:
        Lista de tuplas (palabra, cantidad_repeticiones, posiciones)
    """
    repeticiones_encontradas = []
    palabras = texto.lower().split()
    
    if len(palabras) < config["min_repeticiones"]:
        return repeticiones_encontradas
    
    i = 0
    while i < len(palabras):
        palabra_actual = palabras[i]
        
        # Filtrar palabras muy cortas o comunes
        if len(palabra_actual) < config["longitud_minima"]:
            i += 1
            continue
        
        # Buscar repeticiones de la palabra actual
        repeticiones = [i]  # Incluir la posición actual
        j = i + 1
        
        # Buscar repeticiones considerando gaps pequeños
        while j < len(palabras) and j < i + 10:  # Limitar búsqueda a 10 palabras
            if palabras[j] == palabra_actual:
                repeticiones.append(j)
                j += 1
            elif j - repeticiones[-1] <= config["max_palabras_gap"]:
                j += 1  # Continuar buscando con gap pequeño
            else:
                break  # Gap muy grande, terminar búsqueda
        
        # Si encontramos suficientes repeticiones
        if len(repeticiones) >= config["min_repeticiones"]:
            repeticiones_encontradas.append((
                palabra_actual, 
                len(repeticiones), 
                repeticiones
            ))
            i = max(repeticiones) + 1  # Saltar las repeticiones encontradas
        else:
            i += 1
    
    return repeticiones_encontradas

def eliminar_frases_especificas(texto: str, frases_a_eliminar: List[str]) -> str:
    """
    Elimina frases específicas del texto (case-insensitive)
    """
    texto_limpio = texto
    
    for frase in frases_a_eliminar:
        # Crear patrón regex para la frase (case-insensitive)
        patron = re.compile(re.escape(frase), re.IGNORECASE)
        texto_limpio = patron.sub("", texto_limpio)
    
    return texto_limpio

def limpiar_repeticiones_muletillas(texto: str, muletillas: List[str], 
                                   config: Dict) -> Tuple[str, Dict]:
    """
    Limpia repeticiones de muletillas del texto
    
    Returns:
        Tupla (texto_limpio, estadisticas_limpieza)
    """
    estadisticas = {
        "palabras_repetidas_detectadas": [],
        "muletillas_eliminadas": [],
        "palabras_originales": len(texto.split()),
        "palabras_finales": 0
    }
    
    # Detectar palabras repetidas
    repeticiones = detectar_palabras_repetidas(texto, config)
    
    palabras = texto.split()
    indices_a_eliminar = set()
    
    for palabra, cantidad, posiciones in repeticiones:
        # Muletillas comunes: eliminar con pocas repeticiones
        if palabra.lower() in muletillas and cantidad >= config["min_repeticiones"]:
            indices_a_eliminar.update(posiciones[1:])
            
            estadisticas["palabras_repetidas_detectadas"].append({
                "palabra": palabra,
                "cantidad": cantidad,
                "eliminadas": len(posiciones) - 1,
                "tipo": "muletilla_comun"
            })
        
        # Palabras normales: solo si hay MUCHAS repeticiones
        elif cantidad >= config.get("min_repeticiones_normales", 5):
            indices_a_eliminar.update(posiciones[1:])
            
            estadisticas["palabras_repetidas_detectadas"].append({
                "palabra": palabra,
                "cantidad": cantidad,
                "eliminadas": len(posiciones) - 1,
                "tipo": "repeticion_excesiva"
            })
    
    # Eliminar palabras por índices (en orden inverso para no afectar índices)
    for idx in sorted(indices_a_eliminar, reverse=True):
        if 0 <= idx < len(palabras):
            palabra_eliminada = palabras.pop(idx)
            estadisticas["muletillas_eliminadas"].append(palabra_eliminada)
    
    texto_limpio = " ".join(palabras)
    estadisticas["palabras_finales"] = len(palabras)
    
    return texto_limpio, estadisticas

def limpiar_transcripcion_completa(transcripcion: str, config: Dict) -> Tuple[str, Dict]:
    """
    Aplica todas las limpiezas a una transcripción completa
    
    Returns:
        Tupla (transcripcion_limpia, estadisticas_completas)
    """
    estadisticas_totales = {
        "longitud_original": len(transcripcion),
        "lineas_originales": len(transcripcion.split('\n')),
        "frases_eliminadas": [],
        "muletillas_por_linea": [],
        "longitud_final": 0,
        "lineas_finales": 0,
        "porcentaje_reduccion": 0
    }
    
    # Obtener configuraciones de limpieza
    cleaning_config = config.get("transcription_cleaning", {})
    frases_a_eliminar = cleaning_config.get("frases_a_eliminar", [])
    muletillas_comunes = cleaning_config.get("muletillas_comunes", [])
    repeticion_config = cleaning_config.get("repeticion_config", {})
    
    # Paso 1: Eliminar frases específicas
    transcripcion_sin_frases = eliminar_frases_especificas(transcripcion, frases_a_eliminar)
    
    # Detectar qué frases fueron eliminadas
    for frase in frases_a_eliminar:
        if frase.lower() in transcripcion.lower() and frase.lower() not in transcripcion_sin_frases.lower():
            estadisticas_totales["frases_eliminadas"].append(frase)
    
    # Paso 2: Procesar línea por línea para mantener estructura de speakers
    lineas = transcripcion_sin_frases.split('\n')
    lineas_limpias = []
    
    for linea in lineas:
        if ':' in linea and len(linea.strip()) > 5:
            # Separar speaker del texto
            partes = linea.split(':', 1)
            if len(partes) == 2:
                speaker = partes[0].strip()
                texto = partes[1].strip()
                
                # Limpiar muletillas del texto
                texto_limpio, stats_linea = limpiar_repeticiones_muletillas(texto, muletillas_comunes, repeticion_config)
                
                if stats_linea["palabras_repetidas_detectadas"]:
                    estadisticas_totales["muletillas_por_linea"].append({
                        "speaker": speaker,
                        "muletillas": stats_linea["palabras_repetidas_detectadas"]
                    })
                
                # Reconstruir línea si queda contenido
                if texto_limpio.strip():
                    lineas_limpias.append(f"{speaker}: {texto_limpio}")
            else:
                # Línea sin formato speaker, procesar completa
                linea_limpia, _ = limpiar_repeticiones_muletillas(linea)
                if linea_limpia.strip():
                    lineas_limpias.append(linea_limpia)
        elif linea.strip():  # Línea no vacía sin formato speaker
            linea_limpia, _ = limpiar_repeticiones_muletillas(linea)
            if linea_limpia.strip():
                lineas_limpias.append(linea_limpia)
    
    transcripcion_final = '\n'.join(lineas_limpias)
    
    # Estadísticas finales
    estadisticas_totales["longitud_final"] = len(transcripcion_final)
    estadisticas_totales["lineas_finales"] = len(lineas_limpias)
    
    if estadisticas_totales["longitud_original"] > 0:
        reduccion = ((estadisticas_totales["longitud_original"] - estadisticas_totales["longitud_final"]) 
                    / estadisticas_totales["longitud_original"]) * 100
        estadisticas_totales["porcentaje_reduccion"] = round(reduccion, 2)
    
    return transcripcion_final, estadisticas_totales

def guardar_estadisticas_limpieza(estadisticas: Dict, archivo_path: str):
    """
    Guarda las estadísticas de limpieza en un archivo JSON
    """
    try:
        with open(archivo_path, "w", encoding="utf-8") as f:
            json.dump(estadisticas, f, ensure_ascii=False, indent=2)
        logger.info(f"Estadísticas de limpieza guardadas en: {archivo_path}")
    except Exception as e:
        logger.error(f"Error guardando estadísticas: {str(e)}")

# ===============================================================
# FUNCIONES ORIGINALES MODIFICADAS
# ===============================================================

def chunk_audio(file_path: str, chunk_length_ms: int) -> List[Dict[str, Any]]:
    """
    Divide el audio en chunks para WhisperX (sin cambios)
    """
    try:
        audio = AudioSegment.from_file(file_path, format="wav")
        total_length_ms = len(audio)
        logger.info(f"Audio {file_path}: duración {total_length_ms} ms ({total_length_ms/1000/60:.2f} minutos)")
        
        if total_length_ms == 0:
            raise ValueError("Archivo de audio vacío o inválido")
        
        num_chunks = math.ceil(total_length_ms / chunk_length_ms)
        chunk_files = []
        
        for i in range(num_chunks):
            start_ms = i * chunk_length_ms
            end_ms = min((i+1) * chunk_length_ms, total_length_ms)
            chunk_audio = audio[start_ms:end_ms]
            
            chunk_file_path = os.path.join(
                tempfile.gettempdir(), 
                f"{os.path.splitext(os.path.basename(file_path))[0]}_chunk{i}.wav"
            )
            chunk_audio.export(chunk_file_path, format="wav")
            
            chunk_info = {
                "path": chunk_file_path,
                "start_ms": start_ms,
                "end_ms": end_ms,
                "index": i,
                "duration": (end_ms - start_ms) / 1000
            }
            chunk_files.append(chunk_info)
            
            logger.info(f"Chunk {i} creado: {chunk_file_path} ({chunk_info['duration']:.1f}s)")
        
        logger.info(f"Audio dividido en {len(chunk_files)} chunks")
        return chunk_files
        
    except Exception as e:
        logger.error(f"Error en chunk_audio para {file_path}: {str(e)}")
        raise

def transcribe_with_whisperx(whisper_config: Dict, chunk_info: Dict[str, Any], max_retries: int = 3, metrics: PipelineMetrics = None) -> Dict[str, Any]:
    """
    Envía un chunk a WhisperX y procesa la respuesta con métricas detalladas
    """
    chunk_file = chunk_info["path"]
    chunk_size_mb = get_file_size_mb(chunk_file)
    
    for attempt in range(max_retries):
        try:
            whisper_start_time = time.time()
            
            with open(chunk_file, 'rb') as file:
                files = {'file': (os.path.basename(chunk_file), file, 'audio/wav')}
                
                logger.info(f"🎤 Enviando chunk {chunk_info['index']} a WhisperX ({chunk_size_mb:.2f} MB, intento {attempt+1})")
                
                response = requests.post(
                    whisper_config["api_url"],
                    files=files,
                    data={
                        "language": whisper_config.get("language", "es"), 
                        "diarization": whisper_config.get("diarization", "true")
                    },
                    verify=False,
                    timeout=whisper_config.get("timeout", 300)
                )
                
                whisper_time = time.time() - whisper_start_time
                
                logger.info(f"Respuesta WhisperX para chunk {chunk_info['index']}: status {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    
                    segments = result.get("transcription_segments", result.get("segments", []))
                    
                    if not segments:
                        logger.warning(f"No se encontraron segmentos en la respuesta para chunk {chunk_info['index']}")
                        segments = []
                    
                    # Ajustar timestamps de segmentos según posición del chunk
                    adjusted_segments = []
                    for seg in segments:
                        adjusted_seg = seg.copy()
                        
                        if "start" in adjusted_seg and isinstance(adjusted_seg["start"], (int, float)):
                            adjusted_seg["start"] = adjusted_seg["start"] + (chunk_info["start_ms"] / 1000)
                        if "end" in adjusted_seg and isinstance(adjusted_seg["end"], (int, float)):
                            adjusted_seg["end"] = adjusted_seg["end"] + (chunk_info["start_ms"] / 1000)
                        
                        adjusted_segments.append(adjusted_seg)
                    
                    # Calcular métricas de tokens para WhisperX
                    transcription_text = " ".join([seg.get("text", "") for seg in adjusted_segments])
                    estimated_input_tokens = estimate_tokens(f"Audio duration: {chunk_info['duration']}s", "whisper")
                    estimated_output_tokens = estimate_tokens(transcription_text, "whisper")
                    
                    # Registrar métricas si están disponibles
                    if metrics:
                        metrics.add_token_metric("whisper", estimated_input_tokens, estimated_output_tokens, "transcription_node")
                    
                    logger.info(f"✅ Chunk {chunk_info['index']}: {len(adjusted_segments)} segmentos, {whisper_time:.2f}s, ~{estimated_output_tokens} tokens")
                    
                    return {
                        "segments": adjusted_segments,
                        "chunk_index": chunk_info["index"],
                        "chunk_start_ms": chunk_info["start_ms"],
                        "chunk_end_ms": chunk_info["end_ms"],
                        "raw_response": result,
                        "whisper_processing_time": whisper_time,
                        "chunk_size_mb": chunk_size_mb,
                        "estimated_tokens": {"input": estimated_input_tokens, "output": estimated_output_tokens}
                    }
                    
                else:
                    error_msg = f"Error en WhisperX para chunk {chunk_info['index']}: status {response.status_code}, respuesta: {response.text[:500]}"
                    logger.error(error_msg)
                    
                    if attempt == max_retries - 1:
                        raise Exception(error_msg)
                    
        except Exception as e:
            logger.error(f"Error procesando chunk {chunk_info['index']} (intento {attempt+1}): {str(e)}")
            
            if attempt == max_retries - 1:
                raise
            
            wait_time = (2 ** attempt) + 0.1 * (attempt + 1)
            logger.info(f"Reintentando en {wait_time:.1f}s...")
            time.sleep(wait_time)

def combine_whisperx_results(chunk_results: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Combina los resultados de WhisperX de todos los chunks CON LIMPIEZA
    
    Args:
        chunk_results: Lista de resultados de chunks procesados
        config: Configuración del pipeline (contiene transcription_cleaning)
    """
    if not chunk_results:
        return {"text": "", "segments": [], "duration": 0, "cleaning_stats": {}}
    
    # Ordenar por índice de chunk
    chunk_results.sort(key=lambda x: x["chunk_index"])
    
    all_segments = []
    total_duration = 0
    
    for chunk_result in chunk_results:
        segments = chunk_result.get("segments", [])
        all_segments.extend(segments)
        
        chunk_duration = (chunk_result["chunk_end_ms"] - chunk_result["chunk_start_ms"]) / 1000
        total_duration += chunk_duration
    
    # Generar texto combinado a partir de segmentos
    transcription_lines = []
    for seg in all_segments:
        speaker = seg.get("speaker", "UNKNOWN")
        text = seg.get("text", "").strip()
        if text:
            transcription_lines.append(f'{speaker}: {text}')
    
    combined_text = "\n".join(transcription_lines)
    
    # ===============================================================
    # APLICAR LIMPIEZA DE TRANSCRIPCIÓN
    # ===============================================================
    texto_limpio, estadisticas_limpieza = limpiar_transcripcion_completa(combined_text, config)
    
    logger.info(f"Limpieza aplicada: {estadisticas_limpieza['porcentaje_reduccion']:.1f}% reducción")
    logger.info(f"Frases eliminadas: {len(estadisticas_limpieza['frases_eliminadas'])}")
    logger.info(f"Líneas con muletillas: {len(estadisticas_limpieza['muletillas_por_linea'])}")
    
    return {
        "text": texto_limpio,
        "text_original": combined_text,  # Mantener original para referencia
        "segments": all_segments,
        "duration": total_duration,
        "cleaning_stats": estadisticas_limpieza
    }

def _get_whisper_config_with_env_fallback(state_config: Dict) -> Dict[str, Any]:
    """
    Obtiene la configuración de WhisperX con fallback a variables de entorno.
    
    Prioridad:
    1. Configuración del state (farmamia_config.py)
    2. Variables de entorno (docker-compose)
    3. Valores por defecto
    """
    whisper_config = state_config.get("whisper_config", {})
    
    # Usar variables de entorno como fallback/override
    env_url = os.getenv("WHISPERX_URL", "")
    env_enabled = os.getenv("WHISPERX_ENABLED", "false").lower() == "true"
    env_language = os.getenv("WHISPERX_LANGUAGE", "es")
    env_diarization = os.getenv("WHISPERX_DIARIZATION", "true").lower() == "true"
    
    # Construir config final con prioridad a env vars si están definidas
    final_config = {
        "api_url": env_url if env_url else whisper_config.get("api_url", ""),
        "language": env_language,
        "diarization": env_diarization,
        "chunk_duration_ms": whisper_config.get("chunk_duration_ms", 5 * 60 * 1000),
        "timeout": int(os.getenv("WHISPERX_TIMEOUT", str(whisper_config.get("timeout", 300)))),
        "enabled": env_enabled,
    }
    
    logger.info(f"📢 WhisperX config: enabled={final_config['enabled']}, "
                f"url={final_config['api_url'][:50] if final_config['api_url'] else 'NOT SET'}..., "
                f"language={final_config['language']}, diarization={final_config['diarization']}")
    
    return final_config


def transcribe_audios(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Función principal de transcripción usando WhisperX CON LIMPIEZA y métricas detalladas
    """
    # Inicializar métricas
    metrics = state.get("performance_metrics", PipelineMetrics())
    if not isinstance(metrics, PipelineMetrics):
        metrics = PipelineMetrics()
    
    node_name = "transcription_node"
    metrics.start_node(node_name)
    node_start_time = time.time()
    
    config = state["config"]
    # NUEVO: Usar función que combina config del state con variables de entorno
    whisper_config = _get_whisper_config_with_env_fallback(config)
    audio_files = state["audio_files_downloaded"]
    
    # Validar que WhisperX esté habilitado
    if not whisper_config.get("enabled", False):
        logger.warning("⚠️ WhisperX está deshabilitado (WHISPERX_ENABLED=false)")
        return {
            "transcriptions": [],
            "errors": [],
            "processing_logs": state.get("processing_logs", []) + ["WhisperX deshabilitado - transcripción omitida"],
        }
    
    # Validar configuración de WhisperX
    if not whisper_config.get("api_url"):
        err = "URL de API de WhisperX no configurada (WHISPERX_URL vacío)"
        logger.error(err)
        return {
            "transcriptions": [],
            "errors": state.get("errors", []) + [err],
            "processing_logs": state.get("processing_logs", []) + ["Transcripción fallida (sin URL de WhisperX)"],
        }
    
    transcription_dir = f"{config['output_settings']['base_path']}/Transcriptions/{state['mes_num']}/{state['dia']}"
    
    # Crear directorio para transcripciones si no existe
    try:
        os.makedirs(transcription_dir, exist_ok=True)
        logger.info(f"Directorio de transcripciones creado: {transcription_dir}")
    except Exception as e:
        error_msg = f"Error creando directorio de transcripciones {transcription_dir}: {str(e)}"
        logger.error(error_msg)
        return {
            "transcriptions": [],
            "errors": [error_msg],
            "processing_logs": ["Error creando directorio de transcripciones"]
        }
    
    # Verificar si ya existen transcripciones para esta fecha
    existing_transcription_files = glob.glob(os.path.join(transcription_dir, "*_complete.json"))
    
    if existing_transcription_files:
        logger.info(f"🚀 Encontradas {len(existing_transcription_files)} transcripciones ya procesadas - ¡Saltando transcripción!")
        
        # Cargar transcripciones existentes
        existing_transcriptions = []
        total_existing_size = 0
        
        for transcript_file in existing_transcription_files:
            try:
                with open(transcript_file, 'r', encoding='utf-8') as f:
                    transcript_data = json.load(f)
                    
                    # Extraer el nombre del archivo de audio desde el nombre del archivo complete.json
                    audio_filename = os.path.basename(transcript_file).replace('_complete.json', '.wav')
                    
                    # Adaptar la estructura para que sea compatible con el pipeline
                    adapted_transcript = {
                        "audio_file": audio_filename,
                        "transcription": transcript_data.get("text_original", transcript_data.get("text", "")),
                        "cleaned_transcription": transcript_data.get("text", ""),
                        "segments": transcript_data.get("segments", []),
                        "processing_info": {
                            "loaded_from_cache": True,
                            "original_file": transcript_file
                        }
                    }
                    
                    existing_transcriptions.append(adapted_transcript)
                    
                    # Calcular métricas para archivos existentes
                    file_size_mb = get_file_size_mb(transcript_file)
                    total_existing_size += file_size_mb
                    metrics.add_file_metric(transcript_file, "transcription_output", file_size_mb)
                    
                    # Estimar tokens para métricas
                    text_for_tokens = transcript_data.get("text", "")
                    if text_for_tokens:
                        estimated_tokens = estimate_tokens(text_for_tokens, "whisper")
                        metrics.add_token_metric("WhisperX", estimated_tokens, estimated_tokens, node_name)
                        
            except Exception as e:
                logger.warning(f"Error cargando transcripción {transcript_file}: {str(e)}")
                continue
        
        if existing_transcriptions:
            # Actualizar estado con transcripciones existentes
            state.update({
                "transcriptions": existing_transcriptions,
                "processing_logs": state.get("processing_logs", []) + [
                    f"✅ Transcription: {len(existing_transcriptions)} transcripciones encontradas ({total_existing_size:.2f} MB) - Transcripción omitida"
                ]
            })
            
            metrics.end_node(node_name, True)
            logger.info(f"✅ Nodo {node_name} completado usando transcripciones existentes en {time.time() - node_start_time:.2f}s")
            return state
    
    transcriptions = []
    errors = []
    total_duration = 0
    total_chunks = 0
    total_cleaning_stats = {
        "archivos_procesados": 0,
        "total_reduccion_porcentaje": 0,
        "frases_eliminadas_total": 0,
        "muletillas_eliminadas_total": 0
    }
    
    for audio_file in audio_files:
        try:
            base_name = os.path.splitext(os.path.basename(audio_file))[0]
            logger.info(f"Procesando audio: {audio_file}")
            
            # Dividir en chunks
            chunk_duration_ms = whisper_config.get("chunk_duration_ms", 2 * 60 * 1000)
            chunk_infos = chunk_audio(audio_file, chunk_duration_ms)
            
            chunk_results = []
            
            # Procesar cada chunk
            for chunk_info in chunk_infos:
                try:
                    result = transcribe_with_whisperx(whisper_config, chunk_info, metrics=metrics)
                    chunk_results.append(result)
                    
                    # Guardar respuesta cruda por chunk
                    raw_response_file = os.path.join(
                        transcription_dir, 
                        f"{base_name}_chunk{chunk_info['index']}_raw_response.json"
                    )
                    try:
                        with open(raw_response_file, "w", encoding="utf-8") as f:
                            json.dump(result.get("raw_response", {}), f, ensure_ascii=False, indent=2)
                        logger.info(f"Respuesta cruda guardada en: {raw_response_file}")
                    except Exception as e:
                        logger.error(f"Error guardando respuesta cruda para chunk {chunk_info['index']}: {str(e)}")
                    
                except Exception as e:
                    error_msg = f"Error procesando chunk {chunk_info['index']} de {audio_file}: {str(e)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
                
                finally:
                    # Limpiar archivo temporal
                    try:
                        os.remove(chunk_info["path"])
                        logger.info(f"Chunk temporal eliminado: {chunk_info['path']}")
                    except OSError:
                        pass
            
            # Combinar resultados de chunks (CON LIMPIEZA)
            if chunk_results:
                combined_result = combine_whisperx_results(chunk_results, config)
                
                # Guardar transcripción limpia
                transcription_file = os.path.join(transcription_dir, f"{base_name}_clean.txt")
                try:
                    with open(transcription_file, "w", encoding="utf-8") as f:
                        f.write(combined_result["text"])
                    
                    # Métricas del archivo de transcripción
                    file_size_mb = get_file_size_mb(transcription_file)
                    metrics.add_file_metric(transcription_file, "output_files", file_size_mb)
                    
                    logger.info(f"Transcripción limpia guardada en: {transcription_file} ({file_size_mb:.2f} MB)")
                except Exception as e:
                    error_msg = f"Error guardando transcripción limpia para {audio_file}: {str(e)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
                
                # Guardar transcripción original
                original_file = os.path.join(transcription_dir, f"{base_name}_original.txt")
                try:
                    with open(original_file, "w", encoding="utf-8") as f:
                        f.write(combined_result["text_original"])
                    logger.info(f"Transcripción original guardada en: {original_file}")
                except Exception as e:
                    logger.error(f"Error guardando transcripción original: {str(e)}")
                
                # Guardar estadísticas de limpieza
                stats_file = os.path.join(transcription_dir, f"{base_name}_cleaning_stats.json")
                guardar_estadisticas_limpieza(combined_result["cleaning_stats"], stats_file)
                
                # Guardar JSON completo
                json_file = os.path.join(transcription_dir, f"{base_name}_complete.json")
                try:
                    with open(json_file, "w", encoding="utf-8") as f:
                        json.dump(combined_result, f, ensure_ascii=False, indent=2)
                    logger.info(f"JSON completo guardado en: {json_file}")
                except Exception as e:
                    logger.error(f"Error guardando JSON para {audio_file}: {str(e)}")
                
                # Agregar a resultados (usando texto LIMPIO)
                transcriptions.append({
                    "audio_file": audio_file,
                    "transcription": combined_result["text"],  # Texto limpio
                    "transcription_original": combined_result["text_original"],  # Original
                    "segments": combined_result["segments"],
                    "duration": combined_result["duration"],
                    "chunks_processed": len(chunk_results),
                    "cleaning_stats": combined_result["cleaning_stats"]
                })
                
                # Actualizar estadísticas globales
                stats = combined_result["cleaning_stats"]
                total_cleaning_stats["archivos_procesados"] += 1
                total_cleaning_stats["total_reduccion_porcentaje"] += stats.get("porcentaje_reduccion", 0)
                total_cleaning_stats["frases_eliminadas_total"] += len(stats.get("frases_eliminadas", []))
                total_cleaning_stats["muletillas_eliminadas_total"] += len(stats.get("muletillas_por_linea", []))
                
                logger.info(f"✓ {audio_file}: {len(chunk_results)} chunks → limpieza {stats.get('porcentaje_reduccion', 0):.1f}%")
                total_duration += combined_result["duration"]
                total_chunks += len(chunk_results)
                
            else:
                error_msg = f"No se procesaron chunks para {audio_file}"
                errors.append(error_msg)
                logger.error(error_msg)
                
        except Exception as e:
            error_msg = f"Error transcribiendo {audio_file}: {str(e)}"
            errors.append(error_msg)
            logger.error(error_msg)
    
    # Calcular estadísticas promedio
    if total_cleaning_stats["archivos_procesados"] > 0:
        total_cleaning_stats["promedio_reduccion"] = round(
            total_cleaning_stats["total_reduccion_porcentaje"] / total_cleaning_stats["archivos_procesados"], 2
        )
    
    # Finalizar métricas del nodo
    execution_time = time.time() - node_start_time
    success = len(errors) == 0
    
    # Actualizar métricas del nodo
    metrics.metrics["node_metrics"][node_name]["files_processed"] = len(audio_files)
    metrics.metrics["node_metrics"][node_name]["files_created"] = len(transcriptions) * 4  # clean, original, stats, json
    total_whisper_time = sum([chunk.get("whisper_processing_time", 0) for transcription in transcriptions for chunk in transcription.get("chunk_results", [])])
    metrics.end_node(node_name, success)
    
    # Actualizar estadísticas de procesamiento
    metrics.metrics["processing_summary"]["total_transcriptions"] = len(transcriptions)
    
    logger.info(f"📊 RESUMEN DE TRANSCRIPCIÓN:")
    logger.info(f"   Archivos procesados: {total_cleaning_stats['archivos_procesados']}")
    logger.info(f"   Chunks totales: {total_chunks}")
    logger.info(f"   Tiempo total WhisperX: {total_whisper_time:.2f}s ({total_whisper_time/60:.2f} min)")
    logger.info(f"   Tiempo total nodo: {execution_time:.2f}s ({execution_time/60:.2f} min)")
    logger.info(f"   Duración de audio: {total_duration/60:.1f} min")
    logger.info(f"   Reducción promedio por limpieza: {total_cleaning_stats.get('promedio_reduccion', 0):.1f}%")
    logger.info(f"   Frases eliminadas: {total_cleaning_stats['frases_eliminadas_total']}")
    logger.info(f"   Líneas con muletillas: {total_cleaning_stats['muletillas_eliminadas_total']}")
    
    return {
        "transcriptions": transcriptions,
        "cleaning_stats": total_cleaning_stats,
        "whisper_metrics": {
            "total_whisper_time": total_whisper_time,
            "total_chunks": total_chunks,
            "audio_duration_minutes": total_duration/60,
            "processing_ratio": total_whisper_time / (total_duration/60) if total_duration > 0 else 0
        },
        "errors": state.get("errors", []) + errors,
        "processing_logs": state.get("processing_logs", []) + [
            f"Transcritas {len(transcriptions)} grabaciones con WhisperX + Limpieza",
            f"Chunks: {total_chunks}, WhisperX: {total_whisper_time:.1f}s, Total: {execution_time:.1f}s",
            f"Audio: {total_duration/60:.1f} min, Reducción: {total_cleaning_stats.get('promedio_reduccion', 0):.1f}%"
        ],
        "performance_metrics": metrics
    }