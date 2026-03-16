"""
Video Processing Nodes (Actualizado según reunión)

Nodos de LangGraph para procesamiento de video.

CAMBIOS según reunión:
- ELIMINADO: video_download_node (ya recibimos frames del APK)
- ELIMINADO: frame_extraction_node (APK hace el chunking)
- ELIMINADO: action_detection_node (no requerido en esta fase)
- NUEVO: Flujo simplificado Receive Frames → YOLO → CLIP → Milvus

FASE 2 UPDATE:
- Integración con CLIPService (singleton)
- Integración con MilvusClient (singleton)
- Mejor manejo de errores y logging
"""

import os
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# Importar servicios (lazy loading para evitar errores de importación circular)
_clip_service = None
_milvus_client = None
_minio_service = None
_gemini_client = None


def _get_clip_service():
    """Obtener instancia singleton de CLIPService."""
    global _clip_service
    if _clip_service is None:
        try:
            from app.services.clip_service import get_clip_service
            _clip_service = get_clip_service()
        except ImportError:
            logger.warning("CLIPService no disponible")
    return _clip_service


def _get_milvus_client():
    """Obtener instancia singleton de MilvusClient."""
    global _milvus_client
    if _milvus_client is None:
        try:
            from app.services.milvus_client import get_milvus_client
            _milvus_client = get_milvus_client()
        except ImportError:
            logger.warning("MilvusClient no disponible")
    return _milvus_client


def _get_minio_service():
    """Obtener instancia singleton de MinIOService."""
    global _minio_service
    if _minio_service is None:
        try:
            from app.services.minio_service import get_minio_service
            _minio_service = get_minio_service()
        except ImportError:
            logger.warning("MinIOService no disponible")
    return _minio_service


def _get_gemini_client():
    """Obtener instancia singleton de GeminiClient."""
    global _gemini_client
    if _gemini_client is None:
        try:
            from app.services.gemini_client import get_gemini_client
            _gemini_client = get_gemini_client()
        except ImportError:
            logger.warning("GeminiClient no disponible")
    return _gemini_client


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

MAX_FRAMES_TO_ANALYZE = int(os.getenv("MAX_FRAMES_TO_ANALYZE", "30"))
YOLO_CONFIDENCE_THRESHOLD = float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", "0.5"))

# Clases de YOLO COCO que son relevantes para farmacia
# Esto ayuda a filtrar detecciones irrelevantes
PHARMACY_RELEVANT_CLASSES = {
    # Objetos que podrían ser productos
    "bottle": True,      # Medicamentos líquidos, jarabes
    "cup": True,         # Vasos para medicamentos
    "bowl": True,        # Contenedores
    "banana": False,     # No relevante
    "apple": False,      # No relevante
    "orange": False,     # No relevante
    "cell phone": True,  # Cliente mostrando receta
    "book": True,        # Documentos, recetas
    "laptop": True,      # Equipo del farmacéutico
    "keyboard": True,    # Equipo del mostrador
    "mouse": True,       # Equipo del mostrador
    "remote": True,      # Podría ser un producto pequeño
    "scissors": True,    # Implementos
    "toothbrush": True,  # Producto de higiene
    "hair drier": True,  # Producto
    "vase": True,        # Podría ser un frasco
    
    # Personas (siempre relevantes)
    "person": True,
    
    # Objetos del mostrador
    "tv": True,          # Pantalla de precios
    "backpack": True,    # Bolsa del cliente
    "handbag": True,     # Cartera del cliente
    "suitcase": True,    # Equipaje
    
    # No relevantes para farmacia
    "car": False,
    "bicycle": False,
    "motorcycle": False,
    "airplane": False,
    "bus": False,
    "train": False,
    "truck": False,
    "boat": False,
    "traffic light": False,
    "fire hydrant": False,
    "stop sign": False,
    "parking meter": False,
    "bench": False,
    "bird": False,
    "cat": False,
    "dog": False,
    "horse": False,
    "sheep": False,
    "cow": False,
    "elephant": False,
    "bear": False,
    "zebra": False,
    "giraffe": False,
}

# Si es True, filtra clases no relevantes; si es False, incluye todas
FILTER_IRRELEVANT_CLASSES = os.getenv("FILTER_IRRELEVANT_YOLO_CLASSES", "true").lower() == "true"


# ============================================================================
# NODO: RECIBIR FRAMES (ACTUALIZADO FASE 3 - Soporta MinIO)
# ============================================================================

def receive_frames_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Recibe frames directamente del APK o los descarga de MinIO.
    
    FASE 3: Ahora soporta descarga desde MinIO.
    
    El APK hace el chunking y envía:
    - Lista de frames (JPG) con timestamps
    - Audio separado
    
    Input (state):
        - frames_data: Lista de frames con metadata
          [{"path": "...", "timestamp": 1234567890, "minio_path": "..."}, ...]
        - session_id: ID de la sesión
        
    Output (state actualizado):
        - frames: Lista de frames listos para procesar
        - frames_count: Cantidad de frames recibidos
    """
    logger.info("Recibiendo frames del APK/MinIO...")
    start_time = datetime.now()
    
    frames_data = state.get("frames_data", [])
    session_id = state.get("session_id")
    
    valid_frames = []
    minio_downloaded = 0
    local_found = 0
    
    # Si no hay frames_data, intentar descargar de MinIO
    if not frames_data and session_id:
        logger.info(f"No hay frames_data, descargando de MinIO para sesión {session_id}...")
        minio_service = _get_minio_service()
        
        if minio_service and minio_service.is_connected():
            try:
                valid_frames = minio_service.download_session_frames(session_id)
                minio_downloaded = len(valid_frames)
                logger.info(f"Descargados {minio_downloaded} frames de MinIO")
            except Exception as e:
                logger.error(f"Error descargando frames de MinIO: {e}")
        else:
            logger.warning("MinIO no disponible, no hay frames para procesar")
            return {
                **state,
                "frames": [],
                "frames_count": 0,
                "video_receive_error": "No frames data and MinIO not available",
            }
    else:
        # Procesar frames_data del APK / job de la cola
        minio_service = _get_minio_service()
        
        for frame in frames_data:
            frame_path = frame.get("path", frame.get("image_path"))
            minio_path = frame.get("minio_path")
            timestamp = frame.get("timestamp", 0)
            
            # Si el archivo local existe, usar directamente
            if frame_path and Path(frame_path).exists():
                valid_frames.append({
                    "path": frame_path,
                    "minio_path": minio_path or frame_path,
                    "timestamp": timestamp,
                    "session_id": session_id,
                    "source": "local",
                })
                local_found += 1
            # Si hay path (de MinIO) o minio_path, intentar descargar
            elif minio_service and minio_service.is_connected():
                # Usar minio_path si existe, sino usar path (el bl-api envía path como ruta MinIO)
                object_path = minio_path or frame_path
                if not object_path:
                    logger.warning(f"Frame sin path ni minio_path, saltando")
                    continue
                    
                try:
                    from app.services.minio_service import FRAMES_TEMP_DIR, MINIO_SESSIONS_BUCKET
                    
                    output_dir = os.path.join(FRAMES_TEMP_DIR, session_id or "unknown")
                    Path(output_dir).mkdir(parents=True, exist_ok=True)
                    local_path = os.path.join(output_dir, os.path.basename(object_path))
                    
                    # El bl-api sube frames al bucket micia-sessions
                    minio_service._client.fget_object(
                        MINIO_SESSIONS_BUCKET,
                        object_path,
                        local_path,
                    )
                    
                    valid_frames.append({
                        "path": local_path,
                        "minio_path": object_path,
                        "timestamp": timestamp,
                        "session_id": session_id,
                        "source": "minio",
                    })
                    minio_downloaded += 1
                except Exception as e:
                    logger.warning(f"Error descargando frame {object_path}: {e}")
            else:
                logger.warning(f"Frame inválido o no accesible: path={frame_path}, minio={minio_path}")
    
    # Ordenar por timestamp
    valid_frames.sort(key=lambda x: x.get("timestamp", 0))
    
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    
    logger.info(
        f"Recibidos {len(valid_frames)} frames "
        f"(local={local_found}, minio={minio_downloaded}) "
        f"({processing_time_ms:.0f}ms)"
    )
    
    return {
        **state,
        "frames": valid_frames,
        "frames_count": len(valid_frames),
        "frames_from_minio": minio_downloaded,
        "frames_from_local": local_found,
        "video_receive_time_ms": processing_time_ms,
    }


# ============================================================================
# NODO: DETECCIÓN DE OBJETOS CON YOLO (ACTUALIZADO FASE 3)
# ============================================================================

def yolo_detection_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detecta objetos en los frames usando YOLO v8.
    
    FASE 3: Incluye filtrado de clases relevantes para farmacia.
    
    YOLO detecta objetos genéricos (producto, persona, mano).
    Luego CLIP identifica QUÉ producto específico es.
    
    Input (state):
        - frames: Lista de frames con paths y timestamps
        
    Output (state actualizado):
        - yolo_detections: Detecciones de YOLO con bounding boxes
    """
    logger.info("YOLO: Detectando objetos en frames...")
    start_time = datetime.now()
    
    frames = state.get("frames", [])
    retry_count = state.get("yolo_retry_count", 0)
    
    if not frames:
        logger.warning("No hay frames para detectar objetos")
        return {
            **state,
            "yolo_detections": [],
        }
    
    # Muestrear frames si hay muchos
    sample_rate = max(1, len(frames) // MAX_FRAMES_TO_ANALYZE)
    sampled_frames = frames[::sample_rate][:MAX_FRAMES_TO_ANALYZE]
    
    logger.info(f"Analizando {len(sampled_frames)} de {len(frames)} frames")
    
    all_detections = []
    filtered_detections = []
    persons_detected = 0
    products_detected = 0
    
    try:
        # Intentar importar YOLO
        from ultralytics import YOLO
        
        # Cargar modelo YOLO (se descarga automáticamente la primera vez)
        model_path = os.getenv("YOLO_MODEL", "yolov8n.pt")
        model = YOLO(model_path)
        
        logger.info(f"Modelo YOLO cargado: {model_path}")
        
        for frame in sampled_frames:
            frame_path = frame.get("path")
            timestamp = frame.get("timestamp", 0)
            
            if not frame_path or not Path(frame_path).exists():
                logger.warning(f"Frame no existe: {frame_path}")
                continue
            
            try:
                # Ejecutar YOLO con threshold de confianza
                results = model(
                    frame_path,
                    verbose=False,
                    conf=YOLO_CONFIDENCE_THRESHOLD,
                )
                
                # Extraer detecciones
                for result in results:
                    for box in result.boxes:
                        class_id = int(box.cls[0])
                        class_name = result.names[class_id]
                        confidence = float(box.conf[0])
                        
                        detection = {
                            "frame_path": frame_path,
                            "timestamp": timestamp,
                            "class_id": class_id,
                            "class_name": class_name,
                            "confidence": confidence,
                            "bbox": box.xyxy[0].tolist(),  # [x1, y1, x2, y2]
                        }
                        
                        all_detections.append(detection)
                        
                        # Filtrar si está habilitado
                        if FILTER_IRRELEVANT_CLASSES:
                            is_relevant = PHARMACY_RELEVANT_CLASSES.get(class_name, True)
                            if is_relevant:
                                filtered_detections.append(detection)
                                if class_name == "person":
                                    persons_detected += 1
                                else:
                                    products_detected += 1
                        else:
                            filtered_detections.append(detection)
                            if class_name == "person":
                                persons_detected += 1
                            else:
                                products_detected += 1
                        
            except Exception as e:
                logger.warning(f"Error procesando frame {frame_path}: {e}")
                continue
                
    except ImportError:
        logger.warning("YOLO (ultralytics) no instalado. Saltando detección.")
        return {
            **state,
            "yolo_detections": [],
            "yolo_error": "ultralytics not installed",
            "yolo_retry_count": retry_count,
        }
    except Exception as e:
        logger.error(f"Error en YOLO detection: {e}")
        return {
            **state,
            "yolo_detections": [],
            "yolo_error": str(e),
            "yolo_retry_count": retry_count + 1,
        }
    
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    filtered_out = len(all_detections) - len(filtered_detections)
    
    logger.info(
        f"YOLO: {len(filtered_detections)} objetos relevantes detectados "
        f"(total={len(all_detections)}, filtrados={filtered_out}, "
        f"personas={persons_detected}, productos={products_detected}) "
        f"({processing_time_ms:.0f}ms)"
    )
    
    return {
        **state,
        "yolo_detections": filtered_detections,
        "yolo_stats": {
            "frames_analyzed": len(sampled_frames),
            "total_detections": len(all_detections),
            "relevant_detections": len(filtered_detections),
            "filtered_out": filtered_out,
            "persons_detected": persons_detected,
            "products_detected": products_detected,
            "processing_time_ms": processing_time_ms,
        },
        "yolo_retry_count": 0,  # Reset retry count on success
    }


# ============================================================================
# NODO: EMBEDDING CON CLIP (ACTUALIZADO FASE 2)
# ============================================================================

def clip_embedding_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Genera embeddings de las detecciones usando CLIP.
    
    Recorta los bounding boxes de YOLO y genera vectores
    que serán usados para búsqueda en Milvus.
    
    FASE 2: Ahora usa CLIPService centralizado.
    
    Input (state):
        - yolo_detections: Detecciones de YOLO con bounding boxes
        
    Output (state actualizado):
        - clip_embeddings: Embeddings de cada detección
    """
    logger.info("CLIP: Generando embeddings de detecciones...")
    start_time = datetime.now()
    
    detections = state.get("yolo_detections", [])
    
    if not detections:
        logger.warning("No hay detecciones para generar embeddings")
        return {
            **state,
            "clip_embeddings": [],
        }
    
    embeddings = []
    
    # Obtener servicio CLIP (singleton)
    clip_service = _get_clip_service()
    
    if clip_service is None:
        # Fallback: intentar importación directa
        try:
            from transformers import CLIPProcessor, CLIPModel
            from PIL import Image
            import torch
            
            logger.info("Usando CLIP directo (fallback)...")
            model_name = os.getenv("CLIP_MODEL", "openai/clip-vit-base-patch32")
            model = CLIPModel.from_pretrained(model_name)
            processor = CLIPProcessor.from_pretrained(model_name)
            
            for detection in detections:
                try:
                    img = Image.open(detection["frame_path"])
                    bbox = detection["bbox"]
                    crop = img.crop((
                        int(bbox[0]), int(bbox[1]),
                        int(bbox[2]), int(bbox[3])
                    ))
                    
                    inputs = processor(images=crop, return_tensors="pt")
                    with torch.no_grad():
                        image_features = model.get_image_features(**inputs)
                    
                    # Normalizar
                    image_features = image_features / image_features.norm(dim=-1, keepdim=True)
                    
                    embeddings.append({
                        "frame_path": detection["frame_path"],
                        "timestamp": detection["timestamp"],
                        "class_name": detection["class_name"],
                        "confidence": detection["confidence"],
                        "bbox": detection["bbox"],
                        "embedding": image_features[0].cpu().numpy().tolist(),
                    })
                except Exception as e:
                    logger.warning(f"Error en embedding (fallback): {e}")
                    
        except ImportError:
            logger.warning("CLIP no disponible. Saltando embeddings.")
            return {
                **state,
                "clip_embeddings": [],
                "clip_error": "CLIP not available",
            }
    else:
        # Usar CLIPService centralizado
        logger.info("Usando CLIPService centralizado...")
        
        for detection in detections:
            try:
                # Usar método de crop del servicio
                embedding = clip_service.get_image_embedding_from_crop(
                    image_path=detection["frame_path"],
                    bbox=detection["bbox"],
                )
                
                if embedding:
                    embeddings.append({
                        "frame_path": detection["frame_path"],
                        "timestamp": detection["timestamp"],
                        "class_name": detection["class_name"],
                        "confidence": detection["confidence"],
                        "bbox": detection["bbox"],
                        "embedding": embedding,
                    })
                else:
                    logger.warning(f"No se pudo generar embedding para {detection['frame_path']}")
                    
            except Exception as e:
                logger.warning(f"Error generando embedding: {e}")
                continue
    
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    
    logger.info(
        f"CLIP: {len(embeddings)} embeddings generados "
        f"({processing_time_ms:.0f}ms)"
    )
    
    return {
        **state,
        "clip_embeddings": embeddings,
        "clip_stats": {
            "embeddings_generated": len(embeddings),
            "detections_processed": len(detections),
            "processing_time_ms": processing_time_ms,
        },
    }


# ============================================================================
# NODO: BÚSQUEDA EN MILVUS (ACTUALIZADO FASE 2)
# ============================================================================

def product_match_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Busca productos en base de datos vectorial (Milvus).
    
    Compara embeddings de CLIP con la base de datos de SKUs
    para identificar qué producto específico se detectó.
    
    FASE 2: Ahora usa MilvusClient centralizado.
    
    Input (state):
        - clip_embeddings: Embeddings de cada detección
        
    Output (state actualizado):
        - detected_products: Productos identificados con SKU y metadata
    """
    logger.info("Buscando productos en Milvus...")
    start_time = datetime.now()
    
    embeddings = state.get("clip_embeddings", [])
    
    if not embeddings:
        logger.warning("No hay embeddings para buscar en Milvus")
        return {
            **state,
            "detected_products": [],
        }
    
    detected_products = []
    similarity_threshold = float(os.getenv("MILVUS_SIMILARITY_THRESHOLD", "0.7"))
    
    # Obtener cliente Milvus (singleton)
    milvus_client = _get_milvus_client()
    
    if milvus_client is not None and milvus_client.is_connected():
        # Usar MilvusClient centralizado
        logger.info("Usando MilvusClient centralizado...")
        
        for emb in embeddings:
            try:
                # Buscar productos similares
                results = milvus_client.search_products(
                    embedding=emb["embedding"],
                    top_k=3,  # Top 3 candidatos
                    threshold=similarity_threshold,
                )
                
                if results:
                    # Tomar el mejor match
                    best_match = results[0]
                    detected_products.append({
                        "sku": best_match.get("sku"),
                        "nombre": best_match.get("nombre"),
                        "categoria": best_match.get("categoria"),
                        "subcategoria": best_match.get("subcategoria", ""),
                        "marca": best_match.get("marca", ""),
                        "precio": best_match.get("precio"),
                        "confidence": best_match.get("similarity_score", 0.0),
                        "timestamp": emb["timestamp"],
                        "frame_path": emb["frame_path"],
                        "bbox": emb["bbox"],
                        "yolo_class": emb.get("class_name", ""),
                        "match_type": "milvus_vector_search",
                        "alternatives": results[1:] if len(results) > 1 else [],
                    })
                else:
                    # No hay match por encima del threshold
                    detected_products.append({
                        "sku": "UNKNOWN",
                        "nombre": f"Producto desconocido ({emb.get('class_name', 'objeto')})",
                        "categoria": "desconocido",
                        "subcategoria": "",
                        "marca": "",
                        "precio": 0.0,
                        "confidence": 0.0,
                        "timestamp": emb["timestamp"],
                        "frame_path": emb["frame_path"],
                        "bbox": emb["bbox"],
                        "yolo_class": emb.get("class_name", ""),
                        "match_type": "no_match",
                        "alternatives": [],
                    })
                    
            except Exception as e:
                logger.warning(f"Error buscando en Milvus: {e}")
                detected_products.append({
                    "sku": "ERROR",
                    "nombre": emb.get("class_name", "error"),
                    "categoria": "error",
                    "confidence": 0.0,
                    "timestamp": emb["timestamp"],
                    "frame_path": emb["frame_path"],
                    "bbox": emb["bbox"],
                    "match_type": "milvus_error",
                    "error": str(e),
                })
    else:
        # Fallback: conexión directa a Milvus
        logger.warning("MilvusClient no disponible. Intentando conexión directa...")
        
        try:
            from pymilvus import connections, Collection
            
            milvus_host = os.getenv("MILVUS_HOST", "localhost")
            milvus_port = os.getenv("MILVUS_PORT", "19530")
            collection_name = os.getenv("MILVUS_COLLECTION", "productos_farmacia")
            
            connections.connect(host=milvus_host, port=milvus_port)
            collection = Collection(collection_name)
            collection.load()
            
            for emb in embeddings:
                try:
                    search_params = {"metric_type": "IP", "params": {"nprobe": 10}}
                    results = collection.search(
                        data=[emb["embedding"]],
                        anns_field="embedding",
                        param=search_params,
                        limit=1,
                        output_fields=["sku", "nombre", "categoria", "precio"],
                    )
                    
                    if results and results[0]:
                        match = results[0][0]
                        if match.score >= similarity_threshold:
                            detected_products.append({
                                "sku": match.entity.get("sku"),
                                "nombre": match.entity.get("nombre"),
                                "categoria": match.entity.get("categoria"),
                                "precio": match.entity.get("precio"),
                                "confidence": float(match.score),
                                "timestamp": emb["timestamp"],
                                "frame_path": emb["frame_path"],
                                "bbox": emb["bbox"],
                                "match_type": "milvus_direct",
                            })
                        else:
                            detected_products.append({
                                "sku": "UNKNOWN",
                                "nombre": f"Producto desconocido ({emb.get('class_name', 'objeto')})",
                                "categoria": "desconocido",
                                "confidence": float(match.score),
                                "timestamp": emb["timestamp"],
                                "frame_path": emb["frame_path"],
                                "bbox": emb["bbox"],
                                "match_type": "no_match",
                            })
                except Exception as e:
                    logger.warning(f"Error en búsqueda directa: {e}")
                    
        except ImportError:
            logger.warning("pymilvus no instalado. Usando fallback YOLO.")
            for emb in embeddings:
                detected_products.append({
                    "sku": "FALLBACK",
                    "nombre": emb.get("class_name", "objeto detectado"),
                    "categoria": "detectado_yolo",
                    "confidence": emb.get("confidence", 0.0),
                    "timestamp": emb["timestamp"],
                    "frame_path": emb["frame_path"],
                    "bbox": emb["bbox"],
                    "match_type": "yolo_fallback",
                })
        except Exception as e:
            logger.error(f"Error conectando a Milvus: {e}")
            for emb in embeddings:
                detected_products.append({
                    "sku": "FALLBACK",
                    "nombre": emb.get("class_name", "objeto detectado"),
                    "categoria": "detectado_yolo",
                    "confidence": emb.get("confidence", 0.0),
                    "timestamp": emb["timestamp"],
                    "frame_path": emb["frame_path"],
                    "bbox": emb["bbox"],
                    "match_type": "milvus_error_fallback",
                })
    
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    
    # Estadísticas
    matched_count = sum(1 for p in detected_products if p["match_type"] == "milvus_vector_search")
    unknown_count = sum(1 for p in detected_products if p["match_type"] == "no_match")
    fallback_count = sum(1 for p in detected_products if "fallback" in p["match_type"])
    
    logger.info(
        f"Milvus: {len(detected_products)} productos identificados "
        f"(matched={matched_count}, unknown={unknown_count}, fallback={fallback_count}) "
        f"({processing_time_ms:.0f}ms)"
    )
    
    return {
        **state,
        "detected_products": detected_products,
        "product_match_stats": {
            "total_products": len(detected_products),
            "products_matched": matched_count,
            "products_unknown": unknown_count,
            "products_fallback": fallback_count,
            "processing_time_ms": processing_time_ms,
        },
    }


# ============================================================================
# NODO: ANÁLISIS CONTEXTUAL CON GEMINI (NUEVO FASE 3)
# ============================================================================

def gemini_context_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analiza frames clave con Gemini para obtener contexto visual.
    
    FASE 3: Usa Gemini para descripción contextual de la escena.
    
    Input (state):
        - frames: Lista de frames
        - detected_products: Productos detectados por YOLO+Milvus
        
    Output (state actualizado):
        - gemini_analysis: Análisis contextual de Gemini
    """
    logger.info("Gemini: Analizando contexto visual...")
    start_time = datetime.now()
    
    frames = state.get("frames", [])
    detected_products = state.get("detected_products", [])
    
    if not frames:
        logger.warning("No hay frames para analizar con Gemini")
        return {
            **state,
            "gemini_analysis": [],
        }
    
    # Obtener cliente Gemini
    gemini = _get_gemini_client()
    
    if gemini is None or not gemini._initialized:
        logger.warning("Gemini no disponible, saltando análisis contextual")
        return {
            **state,
            "gemini_analysis": [],
            "gemini_error": "Gemini not available",
        }
    
    analyses = []
    
    # Seleccionar frames clave para análisis (no todos, por costo)
    max_frames_gemini = int(os.getenv("MAX_FRAMES_FOR_GEMINI", "5"))
    
    if len(frames) > max_frames_gemini:
        # Distribuir uniformemente
        step = len(frames) // max_frames_gemini
        key_frames = frames[::step][:max_frames_gemini]
    else:
        key_frames = frames
    
    logger.info(f"Analizando {len(key_frames)} frames clave con Gemini")
    
    for frame in key_frames:
        frame_path = frame.get("path")
        timestamp = frame.get("timestamp", 0)
        
        if not frame_path or not Path(frame_path).exists():
            continue
        
        try:
            # Obtener productos detectados en este frame
            frame_products = [
                p for p in detected_products
                if p.get("frame_path") == frame_path or p.get("timestamp") == timestamp
            ]
            
            # Analizar frame
            result = gemini.analyze_pharmacy_frame(
                image_path=frame_path,
                detected_products=frame_products if frame_products else None,
            )
            
            if result.success:
                analysis = {
                    "frame_path": frame_path,
                    "timestamp": timestamp,
                    "description": result.content,
                    "parsed": result.parsed_json,
                    "tokens_used": result.tokens_used,
                }
                analyses.append(analysis)
            else:
                logger.warning(f"Error analizando frame con Gemini: {result.error}")
                
        except Exception as e:
            logger.warning(f"Error en análisis Gemini de frame: {e}")
            continue
    
    processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
    total_tokens = sum(a.get("tokens_used", 0) for a in analyses)
    
    logger.info(
        f"Gemini: {len(analyses)} frames analizados "
        f"(tokens={total_tokens}) "
        f"({processing_time_ms:.0f}ms)"
    )
    
    return {
        **state,
        "gemini_analysis": analyses,
        "gemini_stats": {
            "frames_analyzed": len(analyses),
            "total_tokens": total_tokens,
            "processing_time_ms": processing_time_ms,
        },
    }


# ============================================================================
# NODO: LIMPIEZA DE ARCHIVOS TEMPORALES
# ============================================================================

def video_cleanup_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Limpia archivos temporales después del procesamiento.
    
    FASE 3: También limpia usando MinIOService.
    """
    logger.info("Limpiando archivos temporales de video...")
    
    cleanup_frames = os.getenv("CLEANUP_FRAMES_AFTER_PROCESSING", "false").lower() == "true"
    session_id = state.get("session_id")
    
    cleaned_count = 0
    
    if cleanup_frames:
        frames = state.get("frames", [])
        for frame in frames:
            try:
                path = Path(frame.get("path", ""))
                # Solo limpiar frames descargados de MinIO (no locales originales)
                if frame.get("source") == "minio" and path.exists():
                    path.unlink()
                    cleaned_count += 1
            except Exception as e:
                logger.warning(f"Error eliminando frame: {e}")
        
        # También limpiar directorio de sesión si está vacío
        if session_id:
            minio_service = _get_minio_service()
            if minio_service:
                try:
                    minio_service.cleanup_temp_files(session_id)
                except Exception as e:
                    logger.warning(f"Error limpiando directorio de sesión: {e}")
    
    logger.info(f"Limpiados {cleaned_count} archivos temporales")
    
    return {
        **state,
        "video_cleanup_completed": True,
        "files_cleaned": cleaned_count,
    }


# ============================================================================
# FUNCIONES CONDICIONALES PARA EL GRAFO
# ============================================================================

def should_process_video(state: Dict[str, Any]) -> bool:
    """Determina si hay video/frames para procesar"""
    frames_data = state.get("frames_data", [])
    return len(frames_data) > 0


def has_frames(state: Dict[str, Any]) -> bool:
    """Verifica si hay frames válidos"""
    frames = state.get("frames", [])
    return len(frames) > 0


def has_yolo_detections(state: Dict[str, Any]) -> bool:
    """Verifica si hay detecciones de YOLO"""
    detections = state.get("yolo_detections", [])
    return len(detections) > 0


def has_clip_embeddings(state: Dict[str, Any]) -> bool:
    """Verifica si hay embeddings de CLIP"""
    embeddings = state.get("clip_embeddings", [])
    return len(embeddings) > 0


# ============================================================================
# DEPRECATED - Mantener por compatibilidad pero NO USAR
# ============================================================================

def video_download_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: El APK ahora envía frames directamente.
    Redirige a receive_frames_node.
    """
    logger.warning("⚠️ video_download_node está DEPRECATED. Usar receive_frames_node.")
    return receive_frames_node(state)


def frame_extraction_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: El APK hace el chunking.
    Retorna estado sin cambios.
    """
    logger.warning("⚠️ frame_extraction_node está DEPRECATED. APK hace chunking.")
    return state


def product_detection_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: Reemplazado por yolo_detection_node + clip_embedding_node + product_match_node.
    """
    logger.warning("⚠️ product_detection_node está DEPRECATED. Usar pipeline YOLO→CLIP→Milvus.")
    return yolo_detection_node(state)


def action_detection_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: No requerido según decisión de reunión.
    Retorna estado sin cambios.
    """
    logger.warning("⚠️ action_detection_node está DEPRECATED y fue eliminado.")
    return state
