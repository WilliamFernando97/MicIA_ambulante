"""
Audio Cleaning Node - Reducción de ruido con DeepFilterNet

Este nodo limpia audios usando DeepFilterNet para mejorar la calidad antes de transcripción.
Optimizado para archivos grandes (>500MB, >30 min de duración).

LIMITACIONES DE DEEPFILTERNET:
- Requiere sampling rate de 48kHz (se hace resampling automático)
- Procesamiento lento para archivos grandes (RTF ~0.3-0.5)
- Alto consumo de memoria con archivos completos
- Solo soporta formato WAV adecuadamente

SOLUCIÓN: Procesamiento por chunks de 5 minutos para evitar problemas de memoria
"""

import os
import logging
import time
import torch
import torchaudio
import numpy as np
from typing import Dict, Any, List
from pathlib import Path

from graph.state import FarmamiaProcessingState, PipelineMetrics, get_file_size_mb

logger = logging.getLogger(__name__)

# Configuración de chunks para archivos grandes
CHUNK_DURATION_MINUTES = 5  # Procesar en chunks de 5 minutos
DEEPFILTERNET_REQUIRED_SR = 48000  # Sample rate requerido por DeepFilterNet
OVERLAP_SECONDS = 1  # Overlap entre chunks para evitar artefactos


def get_audio_info(audio_path: str) -> Dict[str, Any]:
    """
    Obtiene información del archivo de audio sin cargarlo completamente
    
    Returns:
        Dict con: duration_sec, sample_rate, num_channels, file_size_mb
    """
    try:
        info = torchaudio.info(audio_path)
        duration_sec = info.num_frames / info.sample_rate
        file_size_mb = get_file_size_mb(audio_path)
        
        return {
            "duration_sec": duration_sec,
            "duration_min": duration_sec / 60,
            "sample_rate": info.sample_rate,
            "num_channels": info.num_channels,
            "num_frames": info.num_frames,
            "file_size_mb": file_size_mb
        }
    except Exception as e:
        logger.error(f"Error obteniendo info de audio {audio_path}: {str(e)}")
        return None


def resample_audio_if_needed(audio: torch.Tensor, orig_sr: int, target_sr: int) -> torch.Tensor:
    """
    Resamplea audio si el sample rate no coincide con el requerido
    """
    if orig_sr == target_sr:
        return audio
    
    logger.info(f"🔄 Resampling audio de {orig_sr} Hz a {target_sr} Hz...")
    resampler = torchaudio.transforms.Resample(orig_freq=orig_sr, new_freq=target_sr)
    return resampler(audio)


def process_audio_in_chunks(
    audio_path: str,
    output_path: str,
    model,
    df_state,
    chunk_duration_sec: int = 300,  # 5 minutos
    overlap_sec: int = 1,
    device: str = "cuda"
) -> Dict[str, Any]:
    """
    Procesa audio grande por chunks para evitar problemas de memoria
    
    Args:
        audio_path: Ruta al audio original
        output_path: Ruta para guardar audio limpio
        model: Modelo DeepFilterNet cargado
        df_state: Estado DF para procesamiento
        chunk_duration_sec: Duración de cada chunk en segundos
        overlap_sec: Overlap entre chunks para evitar artefactos
        device: Dispositivo (cuda/cpu)
    
    Returns:
        Dict con estadísticas del procesamiento
    """
    from df.enhance import enhance
    from df.io import load_audio, save_audio
    
    start_time = time.time()
    
    # Obtener info del audio
    audio_info = get_audio_info(audio_path)
    if not audio_info:
        raise ValueError(f"No se pudo obtener información del audio: {audio_path}")
    
    orig_sr = audio_info["sample_rate"]
    duration_sec = audio_info["duration_sec"]
    
    logger.info(f"📊 Audio info: {duration_sec/60:.1f} min, {orig_sr} Hz, {audio_info['file_size_mb']:.1f} MB")
    
    # Decidir estrategia de procesamiento
    if duration_sec <= chunk_duration_sec * 1.5:
        # Audio corto: procesar de una vez
        logger.info("📦 Audio corto - Procesando de una sola vez")
        audio, _ = load_audio(audio_path, sr=DEEPFILTERNET_REQUIRED_SR)
        
        # Mover a dispositivo correcto
        if device == "cuda" and torch.cuda.is_available():
            audio = audio.to(device)
        
        enhanced_audio = enhance(model, df_state, audio, pad=True)
        
        # Resamplear de vuelta al SR original si es diferente
        if orig_sr != DEEPFILTERNET_REQUIRED_SR:
            enhanced_audio = resample_audio_if_needed(
                enhanced_audio, 
                DEEPFILTERNET_REQUIRED_SR, 
                orig_sr
            )
        
        save_audio(output_path, enhanced_audio, orig_sr)
        
        stats = {
            "chunks_processed": 1,
            "total_duration_sec": duration_sec,
            "processing_time_sec": time.time() - start_time,
            "original_sr": orig_sr,
            "resampled": orig_sr != DEEPFILTERNET_REQUIRED_SR
        }
        
    else:
        # Audio largo: procesar por chunks
        logger.info(f"📦 Audio largo ({duration_sec/60:.1f} min) - Procesando por chunks de {chunk_duration_sec/60:.1f} min")
        
        # Cargar audio completo (necesario para torchaudio)
        waveform, sample_rate = torchaudio.load(audio_path)
        
        # Resamplear si es necesario
        if sample_rate != DEEPFILTERNET_REQUIRED_SR:
            logger.info(f"🔄 Resampling completo de {sample_rate} Hz a {DEEPFILTERNET_REQUIRED_SR} Hz...")
            waveform = resample_audio_if_needed(waveform, sample_rate, DEEPFILTERNET_REQUIRED_SR)
            sample_rate = DEEPFILTERNET_REQUIRED_SR
        
        # Calcular chunks
        chunk_samples = chunk_duration_sec * sample_rate
        overlap_samples = overlap_sec * sample_rate
        total_samples = waveform.shape[1]
        
        enhanced_chunks = []
        num_chunks = int(np.ceil(total_samples / (chunk_samples - overlap_samples)))
        
        logger.info(f"🔢 Dividiendo en {num_chunks} chunks...")
        
        for i in range(num_chunks):
            chunk_start = max(0, i * (chunk_samples - overlap_samples))
            chunk_end = min(chunk_start + chunk_samples, total_samples)
            
            # Extraer chunk
            chunk = waveform[:, chunk_start:chunk_end]
            
            # Mover a dispositivo
            if device == "cuda" and torch.cuda.is_available():
                chunk = chunk.to(device)
            
            # Procesar chunk
            chunk_start_time = time.time()
            enhanced_chunk = enhance(model, df_state, chunk, pad=True)
            chunk_time = time.time() - chunk_start_time
            
            logger.info(f"  ✅ Chunk {i+1}/{num_chunks} procesado en {chunk_time:.1f}s")
            
            # Mover a CPU para ensamblado
            enhanced_chunk = enhanced_chunk.cpu()
            
            # Manejar overlap: eliminar la primera mitad del overlap excepto en el primer chunk
            if i > 0:
                enhanced_chunk = enhanced_chunk[:, overlap_samples//2:]
            
            # Eliminar la segunda mitad del overlap excepto en el último chunk
            if i < num_chunks - 1:
                enhanced_chunk = enhanced_chunk[:, :-overlap_samples//2]
            
            enhanced_chunks.append(enhanced_chunk)
            
            # Limpiar memoria
            if device == "cuda":
                torch.cuda.empty_cache()
        
        # Ensamblar chunks
        logger.info("🔧 Ensamblando chunks...")
        enhanced_audio = torch.cat(enhanced_chunks, dim=1)
        
        # Ajustar longitud al original (por si hay diferencias de redondeo)
        if enhanced_audio.shape[1] > total_samples:
            enhanced_audio = enhanced_audio[:, :total_samples]
        elif enhanced_audio.shape[1] < total_samples:
            # Pad con ceros si es necesario
            padding = total_samples - enhanced_audio.shape[1]
            enhanced_audio = torch.nn.functional.pad(enhanced_audio, (0, padding))
        
        # Resamplear de vuelta al SR original si es diferente
        if orig_sr != DEEPFILTERNET_REQUIRED_SR:
            logger.info(f"🔄 Resampling final a {orig_sr} Hz...")
            enhanced_audio = resample_audio_if_needed(
                enhanced_audio, 
                DEEPFILTERNET_REQUIRED_SR, 
                orig_sr
            )
        
        # Guardar audio ensamblado
        logger.info(f"💾 Guardando audio limpio en {output_path}...")
        torchaudio.save(output_path, enhanced_audio.cpu(), orig_sr)
        
        stats = {
            "chunks_processed": num_chunks,
            "total_duration_sec": duration_sec,
            "processing_time_sec": time.time() - start_time,
            "original_sr": orig_sr,
            "resampled": orig_sr != DEEPFILTERNET_REQUIRED_SR,
            "chunk_duration_sec": chunk_duration_sec
        }
    
    # Calcular RTF (Real-Time Factor)
    stats["rtf"] = stats["processing_time_sec"] / duration_sec
    stats["output_file_size_mb"] = get_file_size_mb(output_path)
    
    return stats


def clean_audio_files(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Nodo para limpiar audios con DeepFilterNet
    
    Procesa los audios descargados para eliminar ruido de fondo antes de transcripción.
    Optimizado para archivos grandes mediante procesamiento por chunks.
    """
    
    # Inicializar métricas
    metrics = state.get("performance_metrics", PipelineMetrics())
    if not isinstance(metrics, PipelineMetrics):
        metrics = PipelineMetrics()
    
    node_name = "audio_cleaning"
    metrics.start_node(node_name)
    node_start_time = time.time()
    
    config = state["config"]
    audio_files = state.get("audio_files_downloaded", [])
    
    # Verificar si el nodo está habilitado
    deepfilter_config = config.get("deepfilter_config", {})
    enabled = deepfilter_config.get("enabled", False)
    
    if not enabled:
        logger.info("⏭️ DeepFilterNet deshabilitado en configuración - Saltando limpieza de audio")
        metrics.end_node(node_name, True)
        state["processing_logs"] = state.get("processing_logs", []) + [
            "Audio cleaning: Deshabilitado (skip)"
        ]
        return state
    
    if not audio_files:
        logger.warning("⚠️ No hay archivos de audio para limpiar")
        metrics.end_node(node_name, True)
        return state
    
    logger.info(f"🎵 Iniciando limpieza de audio con DeepFilterNet - {len(audio_files)} archivos")
    
    # Verificar disponibilidad de GPU
    device = "cuda" if torch.cuda.is_available() and deepfilter_config.get("use_gpu", True) else "cpu"
    logger.info(f"🖥️ Usando dispositivo: {device.upper()}")
    
    if device == "cuda":
        gpu_name = torch.cuda.get_device_name(0)
        gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
        logger.info(f"   GPU: {gpu_name} ({gpu_memory:.1f} GB)")
    
    errors = []
    cleaned_files = []
    total_processing_time = 0
    total_audio_duration = 0
    
    try:
        # Cargar modelo DeepFilterNet
        logger.info("📥 Cargando modelo DeepFilterNet...")
        model_load_start = time.time()
        
        from df.enhance import init_df
        
        model_version = deepfilter_config.get("model_version", "DeepFilterNet3")
        post_filter = deepfilter_config.get("post_filter", False)
        
        model, df_state, _ = init_df(
            model_base_dir=model_version,
            post_filter=post_filter,
            log_level="WARNING"  # Reducir verbosidad de logs
        )
        
        model_load_time = time.time() - model_load_start
        logger.info(f"✅ Modelo {model_version} cargado en {model_load_time:.1f}s")
        
        # Configurar directorio de salida
        output_base_dir = deepfilter_config.get("output_dir", "cleaned_audio")
        os.makedirs(output_base_dir, exist_ok=True)
        
        # Procesar cada archivo
        for i, audio_file in enumerate(audio_files, 1):
            try:
                logger.info(f"\n{'='*80}")
                logger.info(f"🎧 Procesando archivo {i}/{len(audio_files)}: {Path(audio_file).name}")
                logger.info(f"{'='*80}")
                
                # Generar nombre de archivo de salida
                audio_filename = Path(audio_file).stem
                output_file = os.path.join(
                    output_base_dir, 
                    f"{audio_filename}_clean.wav"
                )
                
                # Verificar si ya existe el archivo limpio
                if os.path.exists(output_file) and deepfilter_config.get("skip_existing", True):
                    logger.info(f"⏭️ Archivo limpio ya existe, saltando: {output_file}")
                    cleaned_files.append(output_file)
                    continue
                
                # Procesar audio (por chunks si es grande)
                stats = process_audio_in_chunks(
                    audio_path=audio_file,
                    output_path=output_file,
                    model=model,
                    df_state=df_state,
                    chunk_duration_sec=deepfilter_config.get("chunk_duration_sec", 300),
                    overlap_sec=deepfilter_config.get("overlap_sec", 1),
                    device=device
                )
                
                cleaned_files.append(output_file)
                
                # Actualizar estadísticas
                total_processing_time += stats["processing_time_sec"]
                total_audio_duration += stats["total_duration_sec"]
                
                # Actualizar métricas
                metrics.metrics["node_metrics"][node_name]["files_processed"] += 1
                metrics.add_file_metric(output_file, "output_files", stats["output_file_size_mb"])
                
                # Log de resultados
                logger.info(f"\n✅ Archivo limpiado exitosamente:")
                logger.info(f"   📁 Output: {output_file}")
                logger.info(f"   ⏱️  Tiempo: {stats['processing_time_sec']:.1f}s")
                logger.info(f"   🚀 RTF: {stats['rtf']:.3f}x (menor es mejor)")
                logger.info(f"   📦 Chunks: {stats['chunks_processed']}")
                logger.info(f"   🎚️  SR original: {stats['original_sr']} Hz")
                logger.info(f"   💾 Tamaño: {stats['output_file_size_mb']:.1f} MB")
                
            except Exception as e:
                error_msg = f"Error procesando {audio_file}: {str(e)}"
                errors.append(error_msg)
                logger.error(f"❌ {error_msg}")
                metrics.metrics["node_metrics"][node_name]["errors"] += 1
                
                # Si falla la limpieza, usar el archivo original
                if deepfilter_config.get("fallback_to_original", True):
                    logger.warning(f"⚠️ Usando archivo original como fallback")
                    cleaned_files.append(audio_file)
        
    except Exception as e:
        error_msg = f"Error fatal en audio cleaning: {str(e)}"
        errors.append(error_msg)
        logger.error(f"❌ {error_msg}")
        
        # Fallback: usar archivos originales si falla completamente
        if deepfilter_config.get("fallback_to_original", True):
            logger.warning("⚠️ Error fatal - Usando archivos originales")
            cleaned_files = audio_files
    
    # Finalizar métricas del nodo
    execution_time = time.time() - node_start_time
    success = len(errors) == 0
    
    # Calcular RTF promedio
    avg_rtf = total_processing_time / total_audio_duration if total_audio_duration > 0 else 0
    
    metrics.end_node(node_name, success)
    
    # Log resumen
    logger.info(f"\n{'='*80}")
    logger.info(f"📊 RESUMEN DE LIMPIEZA DE AUDIO")
    logger.info(f"{'='*80}")
    logger.info(f"✅ Archivos limpiados: {len(cleaned_files)}/{len(audio_files)}")
    logger.info(f"❌ Errores: {len(errors)}")
    logger.info(f"⏱️  Tiempo total: {execution_time:.1f}s ({execution_time/60:.1f} min)")
    logger.info(f"🎵 Audio total procesado: {total_audio_duration/60:.1f} min")
    logger.info(f"🚀 RTF promedio: {avg_rtf:.3f}x")
    logger.info(f"🖥️ Dispositivo usado: {device.upper()}")
    logger.info(f"{'='*80}\n")
    
    # Actualizar estado con archivos limpios
    # IMPORTANTE: Reemplazar los archivos originales con los limpios para el siguiente nodo
    state.update({
        "audio_files_downloaded": cleaned_files,
        "audio_files_original": audio_files,  # Guardar referencia a originales
        "errors": state.get("errors", []) + errors,
        "processing_logs": state.get("processing_logs", []) + [
            f"Audio cleaning: {len(cleaned_files)} archivos limpiados en {execution_time:.1f}s (RTF: {avg_rtf:.3f}x)"
        ],
        "performance_metrics": metrics
    })
    
    return state





