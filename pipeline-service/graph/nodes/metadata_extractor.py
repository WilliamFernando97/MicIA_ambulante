import re
import os
import json
import pandas as pd
from typing import Dict, Any, Optional, List
import logging

logger = logging.getLogger(__name__)

# ===============================================================
# EXTRACTOR DE METADATOS DE ARCHIVOS DE AUDIO
# ===============================================================

def extract_audio_metadata(audio_filename: str) -> Dict[str, Any]:
    """
    Extrae metadatos del nombre del archivo de audio
    
    Formatos soportados:
    - ACTUAL: EMPRESA_LOGIN_CAJA_FECHA_HORA_MINUTOS_SEGUNDOS.wav
    - FUTURO: EMPRESA_LOGIN_CAJA_NUMEROSERIE_FECHA_HORA_MINUTOS_SEGUNDOS.wav
    
    Ejemplo: megadatos_megadatos-coloncorp2_caja1_20250707_11_01_15.wav
    """
    
    metadata = {
        "archivo_original": os.path.basename(audio_filename),
        "empresa": None,
        "login": None,
        "caja": None,
        "numero_serie": "DUMMY001",  # Variable dummy por ahora
        "fecha": None,
        "fecha_original": None,
        "fecha_formateada": None,
        "anio": None,
        "mes": None,
        "dia": None,
        "hora": None,
        "hora_archivo": None,
        "minutos_archivo": None,
        "segundos_archivo": None,
        "hora_archivo_formateada": None,
        "hora_conversacion_estimada": None,
        "parsing_exitoso": False,
        "formato_detectado": "desconocido"
    }
    
    try:
        # Remover extensión y obtener nombre base
        base_name = os.path.splitext(os.path.basename(audio_filename))[0]
        logger.debug(f"Procesando archivo: {base_name}")
        
        # Dividir por guiones bajos
        parts = base_name.split('_')
        
        # Detectar formato (con o sin número de serie)
        if len(parts) >= 7 and not parts[3].isdigit():
            # Formato futuro con número de serie
            metadata["formato_detectado"] = "con_numero_serie"
            metadata["empresa"] = parts[0]
            metadata["login"] = parts[1]
            metadata["caja"] = parts[2]
            metadata["numero_serie"] = parts[3]  # Número de serie real
            fecha = parts[4]  # YYYYMMDD
            hora = parts[5]   # HH
            minutos = parts[6] # MM
            segundos = parts[7] if len(parts) > 7 else "00"  # SS
            
        elif len(parts) >= 6:
            # Formato actual sin número de serie
            metadata["formato_detectado"] = "sin_numero_serie"
            metadata["empresa"] = parts[0]
            metadata["login"] = parts[1]
            metadata["caja"] = parts[2]
            metadata["numero_serie"] = "DUMMY001"  # Variable dummy
            fecha = parts[3]  # YYYYMMDD
            hora = parts[4]   # HH
            minutos = parts[5] # MM
            segundos = parts[6] if len(parts) > 6 else "00"  # SS
            
        else:
            logger.warning(f"Formato de archivo no reconocido: {base_name} (partes: {len(parts)})")
            return metadata
        
        # Formatear fecha
        metadata["fecha_original"] = fecha
        if len(fecha) == 8 and fecha.isdigit():
            anio = fecha[:4]
            mes = fecha[4:6]
            dia = fecha[6:8]
            metadata["fecha_formateada"] = f"{anio}-{mes}-{dia}"
            metadata["anio"] = anio
            metadata["mes"] = mes
            metadata["dia"] = dia
        else:
            metadata["fecha_formateada"] = fecha
            metadata["anio"] = metadata["mes"] = metadata["dia"] = ""
        
        # Formatear hora
        metadata["hora_archivo"] = hora
        metadata["minutos_archivo"] = minutos
        metadata["segundos_archivo"] = segundos
        metadata["hora_archivo_formateada"] = f"{hora}:{minutos}:{segundos}"
        metadata["hora_conversacion_estimada"] = f"{hora}:{minutos}:{segundos}"
        
        # Mantener compatibilidad con versión anterior
        metadata["fecha"] = metadata["fecha_formateada"]
        metadata["hora"] = f"{hora}_{minutos}_{segundos}"
        metadata["hora_formateada"] = metadata["hora_archivo_formateada"]
        
        # Validar formato de hora
        if (hora.isdigit() and minutos.isdigit() and segundos.isdigit() and
            0 <= int(hora) <= 23 and 0 <= int(minutos) <= 59 and 0 <= int(segundos) <= 59):
            metadata["parsing_exitoso"] = True
        else:
            logger.warning(f"Formato de hora inválido: {hora}:{minutos}:{segundos}")
        
        logger.info(f"✅ Metadatos extraídos de {os.path.basename(audio_filename)} ({metadata['formato_detectado']}): {metadata['empresa']}_{metadata['login']}_{metadata['caja']}_{metadata['numero_serie']} {metadata['fecha_formateada']} {metadata['hora_archivo_formateada']}")
        
    except Exception as e:
        logger.error(f"❌ Error extrayendo metadatos de {audio_filename}: {str(e)}")
        metadata["error"] = str(e)
    
    return metadata

def calculate_conversation_time_offset(conversation_id: int, total_conversations: int, audio_duration_minutes: float = 60) -> str:
    """
    Calcula un offset de tiempo estimado para una conversación dentro del archivo de audio
    """
    try:
        if total_conversations <= 1:
            return "00:00:00"
        
        # Distribuir conversaciones uniformemente a lo largo del archivo
        minutes_per_conversation = audio_duration_minutes / total_conversations
        offset_minutes = (conversation_id - 1) * minutes_per_conversation
        
        # Convertir a horas, minutos, segundos
        hours = int(offset_minutes // 60)
        minutes = int(offset_minutes % 60)
        seconds = int((offset_minutes % 1) * 60)
        
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
    except Exception as e:
        logger.error(f"❌ Error calculando offset de tiempo: {str(e)}")
        return "00:00:00"

def generate_conversation_metadata(audio_metadata: Dict[str, Any], conversation_id: int, 
                                  conversation_data: Dict[str, Any], conversations_same_audio: int = 1) -> Dict[str, Any]:
    """
    Genera metadatos completos para una conversación específica
    """
    
    # Calcular hora estimada de la conversación con offset
    base_time = audio_metadata.get("hora_archivo_formateada", "00:00:00")
    time_offset = "00:00:00"  # Inicializar offset
    
    if conversations_same_audio > 1:
        # Calcular offset basado en la posición de la conversación
        time_offset = calculate_conversation_time_offset(conversation_id, conversations_same_audio)
        
        # Sumar offset a la hora base
        try:
            from datetime import datetime, timedelta
            base_dt = datetime.strptime(base_time, "%H:%M:%S")
            offset_dt = datetime.strptime(time_offset, "%H:%M:%S")
            
            # Crear timedelta del offset
            offset_td = timedelta(
                hours=offset_dt.hour,
                minutes=offset_dt.minute,
                seconds=offset_dt.second
            )
            
            # Sumar offset
            final_time = base_dt + offset_td
            conversation_time = final_time.strftime("%H:%M:%S")
            
        except Exception as e:
            logger.warning(f"⚠️ Error calculando tiempo de conversación: {str(e)}")
            conversation_time = base_time
    else:
        conversation_time = base_time
    
    conversation_metadata = {
        # Metadatos del archivo original
        "archivo_original": audio_metadata.get("archivo_original", ""),
        "empresa": audio_metadata.get("empresa", ""),
        "login": audio_metadata.get("login", ""),
        "caja": audio_metadata.get("caja", ""),
        "numero_serie": audio_metadata.get("numero_serie", "DUMMY001"),
        "fecha_original": audio_metadata.get("fecha_original", ""),
        "fecha_formateada": audio_metadata.get("fecha_formateada", ""),
        "anio": audio_metadata.get("anio", ""),
        "mes": audio_metadata.get("mes", ""),
        "dia": audio_metadata.get("dia", ""),
        
        # Hora del archivo base
        "hora_archivo": audio_metadata.get("hora_archivo", ""),
        "minutos_archivo": audio_metadata.get("minutos_archivo", ""),
        "segundos_archivo": audio_metadata.get("segundos_archivo", ""),
        "hora_archivo_formateada": audio_metadata.get("hora_archivo_formateada", ""),
        
        # Hora estimada de la conversación específica
        "hora_conversacion_estimada": conversation_time,
        "hora_offset": time_offset,
        "conversaciones_mismo_audio": conversations_same_audio,
        
        # Información de la conversación
        "conversation_id": conversation_id,
        "audio_file_source": audio_metadata.get("archivo_original", ""),
        
        # Metadatos adicionales
        "formato_detectado": audio_metadata.get("formato_detectado", "desconocido"),
        "metadata_source": "filename_extraction_with_offset",
        "conversation_index": conversation_id,
        "parsing_exitoso": audio_metadata.get("parsing_exitoso", False),
        
        # Mantener compatibilidad con versión anterior
        "fecha": audio_metadata.get("fecha_formateada", ""),
        "hora": conversation_time,
        "formato_archivo": audio_metadata.get("formato_detectado", "desconocido"),
        "duracion_estimada_min": conversation_data.get("estimated_duration", 0)
    }
    
    logger.debug(f"📋 Metadatos generados para conversación {conversation_id}: {conversation_metadata.get('archivo_original', 'unknown')} @ {conversation_time}")
    return conversation_metadata

def enhance_conversations_with_metadata(conversations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Mejora las conversaciones agregando metadatos extraídos del archivo de audio
    """
    
    enhanced_conversations = []
    
    # Agrupar conversaciones por archivo de audio
    conversations_by_file = {}
    for conv in conversations:
        audio_file = conv.get("audio_file", "")
        if audio_file not in conversations_by_file:
            conversations_by_file[audio_file] = []
        conversations_by_file[audio_file].append(conv)
    
    # Procesar cada archivo
    for audio_file, file_conversations in conversations_by_file.items():
        try:
            # Extraer metadatos del archivo
            audio_metadata = extract_audio_metadata(audio_file)
            
            # Enriquecer cada conversación de este archivo
            for conv in file_conversations:
                conversation_metadata = generate_conversation_metadata(
                    audio_metadata, 
                    conv.get("conversation_id", 1),
                    conv
                )
                
                # Agregar metadatos a la conversación
                enhanced_conv = conv.copy()
                enhanced_conv["metadata"] = conversation_metadata
                
                # Campos adicionales para compatibilidad con output
                enhanced_conv["archivo_original"] = conversation_metadata["archivo_original"]
                enhanced_conv["empresa"] = conversation_metadata["empresa"]
                enhanced_conv["login"] = conversation_metadata["login"]
                enhanced_conv["caja"] = conversation_metadata["caja"]
                enhanced_conv["numero_serie"] = conversation_metadata["numero_serie"]
                enhanced_conv["fecha"] = conversation_metadata["fecha_formateada"]
                enhanced_conv["hora"] = conversation_metadata["hora_conversacion_estimada"]
                
                enhanced_conversations.append(enhanced_conv)
                
        except Exception as e:
            logger.error(f"Error procesando metadatos para {audio_file}: {str(e)}")
            # Agregar conversaciones sin metadatos como fallback
            for conv in file_conversations:
                enhanced_conv = conv.copy()
                enhanced_conv["metadata"] = {
                    "archivo_original": audio_file,
                    "empresa": "UNKNOWN",
                    "login": "UNKNOWN", 
                    "caja": "UNKNOWN",
                    "numero_serie": "DUMMY001",
                    "fecha": "UNKNOWN",
                    "hora": "UNKNOWN",
                    "error": str(e)
                }
                enhanced_conversations.append(enhanced_conv)
    
    logger.info(f"✓ Metadatos agregados a {len(enhanced_conversations)} conversaciones")
    return enhanced_conversations