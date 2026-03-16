import os
import paramiko
import logging
import time
import glob
from typing import Dict, Any
from graph.state import FarmamiaProcessingState, PipelineMetrics, get_file_size_mb

logger = logging.getLogger(__name__)

def download_audio_files(state: FarmamiaProcessingState) -> Dict[str, Any]:
    # Inicializar métricas
    metrics = state.get("performance_metrics", PipelineMetrics())
    if not isinstance(metrics, PipelineMetrics):
        metrics = PipelineMetrics()
    
    node_name = "download_node"
    metrics.start_node(node_name)
    node_start_time = time.time()
    
    config = state["config"]
    sftp_config = config["sftp_settings"]
    dia = state["dia"]
    mes_num = state["mes_num"]
    anio = state["anio"]
    remote_directory = f'/home/sftpuser/files/megadatos/megadatos-coloncorp2/caja1/{anio}/{mes_num}/{dia}'
    local_directory = f'{config["output_settings"]["base_path"]}/{mes_num}/{dia}'
    downloaded_files = []
    errors = []
    total_download_size = 0
    
    # Verificar si ya existen archivos descargados para esta fecha
    os.makedirs(local_directory, exist_ok=True)
    existing_audio_files = glob.glob(os.path.join(local_directory, "*.wav"))
    
    if existing_audio_files:
        logger.info(f"🚀 Encontrados {len(existing_audio_files)} archivos de audio ya descargados - ¡Saltando descarga!")
        
        # Calcular tamaño total de archivos existentes
        total_existing_size = 0
        for file_path in existing_audio_files:
            if os.path.exists(file_path):
                file_size_mb = get_file_size_mb(file_path)
                total_existing_size += file_size_mb
                metrics.add_file_metric(file_path, "audio_input", file_size_mb)
        
        # Actualizar estado con archivos existentes
        state.update({
            "audio_files_downloaded": existing_audio_files,
            "processing_logs": state.get("processing_logs", []) + [
                f"✅ Download: {len(existing_audio_files)} archivos encontrados ({total_existing_size:.2f} MB) - Descarga omitida"
            ]
        })
        
        metrics.end_node(node_name, True)
        logger.info(f"✅ Nodo {node_name} completado usando archivos existentes en {time.time() - node_start_time:.2f}s")
        return state
    
    logger.info(f"🔽 Iniciando descarga de archivos - Nodo: {node_name}")
    logger.info(f"Conectando a SFTP: {sftp_config['host']}:{sftp_config['port']}, usuario: {sftp_config['username']}")
    logger.info(f"Directorio remoto: {remote_directory}")
    logger.info(f"Directorio local: {local_directory}")
    
    try:
        if not os.path.exists(local_directory):
            os.makedirs(local_directory)
            logger.info(f"Creado directorio local: {local_directory}")
        
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        logger.info("Iniciando conexión SFTP...")
        ssh.connect(
            sftp_config["host"],
            port=sftp_config["port"],
            username=sftp_config["username"],
            password=sftp_config.get("password"),
            key_filename=sftp_config.get("key_filename"),
            timeout=30
        )
        logger.info("Conexión SFTP establecida")
        
        sftp = ssh.open_sftp()
        try:
            files = sftp.listdir(remote_directory)
            logger.info(f"Archivos encontrados en {remote_directory}: {len(files)}")
            
            # Filtrar solo archivos .wav
            audio_files = sorted(f for f in files if f.endswith('.wav'))

            # --- SOLO DESCARGAR EL PRIMER ARCHIVO ---
            # Para volver a descargar todos, comenta o elimina la siguiente línea
            #audio_files = audio_files[:5]
            
            # --- DESCARGAR SOLO UN ARCHIVO ESPECÍFICO -------------------------------
            #TARGET_AUDIO = "megadatos_megadatos-coloncorp2_caja1_20250707_11_01_15.wav"   # ← cámbialo por el nombre exacto
            #audio_files = [f for f in audio_files if f == TARGET_AUDIO]
            # ------------------------------------------------------------------------
            
            logger.info(f"Archivos de audio (.wav) a descargar: {len(audio_files)}")
            
            for file in audio_files:
                try:
                    download_start = time.time()
                    remote_file_path = os.path.join(remote_directory, file)
                    local_file_path = os.path.join(local_directory, file)
                    sftp.get(remote_file_path, local_file_path)
                    download_time = time.time() - download_start
                    
                    # Métricas del archivo descargado
                    file_size_mb = get_file_size_mb(local_file_path)
                    total_download_size += file_size_mb
                    metrics.add_file_metric(local_file_path, "input_files", file_size_mb)
                    
                    downloaded_files.append(local_file_path)
                    logger.info(f"✅ Descargado: {file} ({file_size_mb:.2f} MB en {download_time:.2f}s)")
                except Exception as e:
                    error_msg = f"Error descargando {file}: {str(e)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
                    metrics.metrics["node_metrics"][node_name]["errors"] += 1
            
            if not audio_files:
                error_msg = f"No se encontraron archivos .wav en {remote_directory}"
                errors.append(error_msg)
                logger.warning(error_msg)
                
        except Exception as e:
            error_msg = f"Error accediendo al directorio remoto {remote_directory}: {str(e)}"
            errors.append(error_msg)
            logger.error(error_msg)
            
        sftp.close()
        ssh.close()
        
    except paramiko.AuthenticationException as e:
        error_msg = f"Falló la autenticación: {str(e)}"
        errors.append(error_msg)
        logger.error(error_msg)
    except paramiko.SSHException as e:
        error_msg = f"No se pudo establecer la conexión SSH: {str(e)}"
        errors.append(error_msg)
        logger.error(error_msg)
    except Exception as e:
        error_msg = f"Error en la operación SFTP: {str(e)}"
        errors.append(error_msg)
        logger.error(error_msg)
    
    # Finalizar métricas del nodo
    execution_time = time.time() - node_start_time
    success = len(errors) == 0
    
    # Actualizar métricas del nodo
    metrics.metrics["node_metrics"][node_name]["files_processed"] = len(downloaded_files)
    metrics.metrics["node_metrics"][node_name]["data_processed_mb"] = total_download_size
    metrics.end_node(node_name, success)
    
    # Actualizar estadísticas de procesamiento
    metrics.metrics["processing_summary"]["total_audio_files"] = len(downloaded_files)
    
    logger.info(f"📊 Descarga completada: {len(downloaded_files)} archivos, {total_download_size:.2f} MB en {execution_time:.2f}s")
    
    return {
        "audio_files_downloaded": downloaded_files,
        "errors": state.get("errors", []) + errors,
        "processing_logs": state.get("processing_logs", []) + [
            f"Descargados {len(downloaded_files)} archivos ({total_download_size:.2f} MB en {execution_time:.2f}s)"
        ],
        "performance_metrics": metrics
    }
