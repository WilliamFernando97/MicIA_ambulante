"""
Sessions Router (ACTUALIZADO segun reunion)

Endpoints para manejar sesiones de grabacion.
CAMBIOS IMPORTANTES:
- Ahora recibe FRAMES + AUDIO separados (no video MP4)
- Nuevos endpoints: /upload/frames, /upload/audio, /finalize
"""

import os
import logging
from datetime import datetime
from uuid import uuid4
from typing import Optional, List, Any

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


# ============================================================================
# MODELS
# ============================================================================

class SessionResponse(BaseModel):
    session_id: str
    status: str
    message: Optional[str] = None
    frames_received: Optional[int] = None
    audio_received: Optional[bool] = None


class FrameUploadResponse(BaseModel):
    session_id: str
    chunk_index: int
    frames_received: int
    total_received: int
    status: str


class AudioUploadResponse(BaseModel):
    session_id: str
    audio_path: str
    duration: int
    status: str


class FinalizeResponse(BaseModel):
    session_id: str
    status: str
    total_frames: int
    audio_received: bool
    processing_started: bool
    message: str


class GPSData(BaseModel):
    latitude: float
    longitude: float


class FinalizeRequest(BaseModel):
    session_id: str
    session_type: str
    location_id: Optional[str] = None
    location_name: Optional[str] = None
    sync_timestamp: int
    duration: int
    total_frames: int
    total_size_bytes: int
    gps: Optional[GPSData] = None


class SessionStatusResponse(BaseModel):
    session_id: str
    status: str
    progress: int
    current_stage: str
    created_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


class SessionResultsResponse(BaseModel):
    """FASE 5: Response model actualizado con todos los campos de analisis"""
    session_id: str
    status: str
    unified_timeline: Optional[list] = None
    correlation_metrics: Optional[dict] = None
    audio_analysis: Optional[dict] = None
    detected_products: Optional[list] = None
    # FASE 5: Nuevos campos
    timestamping_stats: Optional[dict] = None
    neo4j_persist_stats: Optional[dict] = None
    video_pipeline_metrics: Optional[dict] = None
    gemini_analysis: Optional[Any] = None
    product_source_summary: Optional[list] = None
    business_events: Optional[list] = None
    scenarios: Optional[list] = None
    scenario_summary: Optional[dict] = None


class SessionListItem(BaseModel):
    session_id: str
    status: str
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    current_stage: Optional[str] = None
    duration: Optional[int] = None
    total_frames: Optional[int] = None
    location_id: Optional[str] = None
    location_name: Optional[str] = None


class SessionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    sessions: List[SessionListItem]


# ============================================================================
# DEPENDENCIES
# ============================================================================

async def get_storage_service():
    """Obtiene servicio de almacenamiento (MinIO)"""
    from app.services.storage.minio_service import MinIOService
    return MinIOService()


async def get_queue_service():
    """Obtiene servicio de cola (Redis)"""
    from app.services.queue.redis_queue import RedisQueueService
    return RedisQueueService()


def get_mongo_db():
    """Obtiene conexion a MongoDB"""
    from app.shared.db.nosql.mongo.mongo_client import get_mongo_db as mongo_db
    return mongo_db()


# ============================================================================
# LISTADO DE SESIONES
# ============================================================================

@router.get("", response_model=SessionListResponse)
@router.get("/", response_model=SessionListResponse)
async def list_sessions(
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    location_id: Optional[str] = None,
):
    """Lista sesiones disponibles para dashboard y demo."""
    try:
        db = get_mongo_db()
        sessions_collection = db["sessions"]

        query = {}
        if status:
            query["status"] = status
        if location_id:
            query["location.id"] = location_id

        cursor = sessions_collection.find(query).sort("created_at", -1).skip(offset).limit(limit)
        sessions = list(cursor)

        return SessionListResponse(
            total=sessions_collection.count_documents(query),
            limit=limit,
            offset=offset,
            sessions=[
                SessionListItem(
                    session_id=s.get("_id"),
                    status=s.get("status", "unknown"),
                    created_at=s.get("created_at"),
                    completed_at=s.get("completed_at"),
                    current_stage=s.get("current_stage"),
                    duration=s.get("duration"),
                    total_frames=s.get("total_frames", s.get("frames_received", 0)),
                    location_id=(s.get("location") or {}).get("id"),
                    location_name=(s.get("location") or {}).get("name"),
                )
                for s in sessions
            ],
        )

    except Exception as e:
        logger.error(f"Error listing sessions: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# NUEVO: Upload de Frames (chunked)
# ============================================================================

@router.post("/upload/frames", response_model=FrameUploadResponse)
async def upload_frames(
    session_id: str = Form(..., description="ID de sesion"),
    chunk_index: int = Form(..., description="Indice del chunk"),
    total_frames: int = Form(..., description="Total de frames en la sesion"),
    frames: List[UploadFile] = File(..., description="Lista de frames JPG"),
    timestamps: List[str] = Form(..., description="Timestamps de cada frame"),
):
    """
    Recibe un chunk de frames de una sesion.
    
    El APK envia frames en chunks de ~5 frames cada uno.
    Cada frame viene con su timestamp para sincronizacion.
    """
    try:
        logger.info(f"Receiving frames chunk {chunk_index} for session {session_id}")
        logger.info(f"Frames in chunk: {len(frames)}, Timestamps: {len(timestamps)}")

        # Validar que tengan la misma cantidad
        if len(frames) != len(timestamps):
            raise HTTPException(
                status_code=400,
                detail=f"Frames count ({len(frames)}) != Timestamps count ({len(timestamps)})"
            )

        storage = await get_storage_service()
        db = get_mongo_db()

        # Crear/actualizar documento de sesion
        sessions_collection = db["sessions"]
        session = sessions_collection.find_one({"_id": session_id})
        
        if not session:
            # Crear nuevo documento
            session = {
                "_id": session_id,
                "status": "uploading",
                "frames_received": 0,
                "frames_data": [],
                "audio_path": None,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
            }
            sessions_collection.insert_one(session)

        frames_saved = []
        
        # Guardar cada frame
        for i, (frame_file, timestamp_str) in enumerate(zip(frames, timestamps)):
            timestamp = int(timestamp_str)
            frame_index = session.get("frames_received", 0) + i
            
            # Path en MinIO
            frame_path = f"frames/{session_id}/frame_{frame_index:05d}_{timestamp}.jpg"
            
            # Leer y guardar
            frame_content = await frame_file.read()
            await storage.upload_file(
                frame_content,
                frame_path,
                content_type="image/jpeg",
            )
            
            frames_saved.append({
                "path": frame_path,
                "timestamp": timestamp,
                "index": frame_index,
            })

        # Actualizar contador en MongoDB
        new_total = session.get("frames_received", 0) + len(frames_saved)
        
        sessions_collection.update_one(
            {"_id": session_id},
            {
                "$set": {
                    "frames_received": new_total,
                    "updated_at": datetime.utcnow(),
                },
                "$push": {
                    "frames_data": {"$each": frames_saved}
                }
            }
        )

        logger.info(f"Chunk {chunk_index} saved. Total frames: {new_total}")

        return FrameUploadResponse(
            session_id=session_id,
            chunk_index=chunk_index,
            frames_received=len(frames_saved),
            total_received=new_total,
            status="chunk_received",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading frames: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# NUEVO: Upload de Audio
# ============================================================================

@router.post("/upload/audio", response_model=AudioUploadResponse)
async def upload_audio(
    session_id: str = Form(..., description="ID de sesion"),
    audio_file: UploadFile = File(..., description="Archivo de audio WAV"),
    sync_timestamp: int = Form(..., description="Timestamp de sincronizacion"),
    duration: int = Form(..., description="Duracion en segundos"),
):
    """
    Recibe el archivo de audio de una sesion.
    Se sube despues de todos los frames.
    """
    try:
        logger.info(f"Receiving audio for session {session_id}")

        storage = await get_storage_service()
        db = get_mongo_db()

        # Verificar que la sesion existe
        sessions_collection = db["sessions"]
        session = sessions_collection.find_one({"_id": session_id})
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Guardar audio en MinIO
        audio_path = f"audio/{session_id}/audio.wav"
        audio_content = await audio_file.read()
        
        await storage.upload_file(
            audio_content,
            audio_path,
            content_type="audio/wav",
        )

        # Actualizar sesion
        sessions_collection.update_one(
            {"_id": session_id},
            {
                "$set": {
                    "audio_path": audio_path,
                    "sync_timestamp": sync_timestamp,
                    "duration": duration,
                    "updated_at": datetime.utcnow(),
                }
            }
        )

        logger.info(f"Audio saved for session {session_id}")

        return AudioUploadResponse(
            session_id=session_id,
            audio_path=audio_path,
            duration=duration,
            status="audio_received",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading audio: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# NUEVO: Finalizar sesion (trigger pipeline)
# ============================================================================

@router.post("/finalize", response_model=FinalizeResponse)
async def finalize_session(request: FinalizeRequest):
    """
    Finaliza la sesion y dispara el pipeline de procesamiento.
    
    Se llama despues de que todos los frames y audio han sido subidos.
    Acepta JSON body.
    """
    try:
        logger.info(f"Finalizing session {request.session_id}")

        db = get_mongo_db()
        queue = await get_queue_service()

        sessions_collection = db["sessions"]
        session = sessions_collection.find_one({"_id": request.session_id})
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # GPS data ya viene parseado como objeto
        gps_data = None
        if request.gps:
            gps_data = {
                "latitude": request.gps.latitude,
                "longitude": request.gps.longitude,
            }

        # Actualizar sesion con metadata final
        sessions_collection.update_one(
            {"_id": request.session_id},
            {
                "$set": {
                    "session_type": request.session_type,
                    "location": {
                        "id": request.location_id,
                        "name": request.location_name,
                    } if request.location_id else None,
                    "gps": gps_data,
                    "sync_timestamp": request.sync_timestamp,
                    "duration": request.duration,
                    "total_frames": request.total_frames,
                    "total_size_bytes": request.total_size_bytes,
                    "status": "pending",
                    "progress": 0,
                    "current_stage": "queued",
                    "finalized_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow(),
                }
            }
        )

        # Publicar job en cola para procesamiento
        job_data = {
            "session_id": request.session_id,
            "type": "frames_audio_analysis",
            "frames_data": session.get("frames_data", []),
            "audio_path": session.get("audio_path"),
            "location_id": request.location_id,
            "sync_timestamp": request.sync_timestamp,
            "session_type": request.session_type,
        }
        
        await queue.publish("pipeline_jobs", job_data)
        logger.info(f"Pipeline job published for session: {request.session_id}")

        return FinalizeResponse(
            session_id=request.session_id,
            status="processing",
            total_frames=session.get("frames_received", 0),
            audio_received=bool(session.get("audio_path")),
            processing_started=True,
            message="Sesion finalizada. Pipeline de procesamiento iniciado.",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error finalizing session: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# LEGACY: Upload de video (mantener por compatibilidad)
# ============================================================================

@router.post("/upload", response_model=SessionResponse)
async def upload_session_legacy(
    background_tasks: BackgroundTasks,
    video_file: UploadFile = File(..., description="Archivo de video MP4"),
    audio_file: Optional[UploadFile] = File(None, description="Archivo de audio WAV"),
    session_type: str = Form(...),
    location_id: Optional[str] = Form(None),
    location_name: Optional[str] = Form(None),
    sync_timestamp: Optional[int] = Form(None),
    duration: Optional[int] = Form(None),
    gps_latitude: Optional[float] = Form(None),
    gps_longitude: Optional[float] = Form(None),
    gps_accuracy: Optional[float] = Form(None),
):
    """
    LEGACY: Recibe video completo (deprecated).
    Usar /upload/frames + /upload/audio + /finalize en su lugar.
    """
    logger.warning("Using legacy upload endpoint. Consider migrating to frames API.")
    
    try:
        # Generar session_id
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        session_id = f"sess_{timestamp}_{uuid4().hex[:8]}"
        
        storage = await get_storage_service()
        db = get_mongo_db()
        
        # Guardar video
        video_path = f"videos/{session_id}.mp4"
        video_content = await video_file.read()
        await storage.upload_file(video_content, video_path, content_type="video/mp4")

        # Guardar audio si existe
        audio_path = None
        if audio_file:
            audio_path = f"audios/{session_id}.wav"
            audio_content = await audio_file.read()
            await storage.upload_file(audio_content, audio_path, content_type="audio/wav")

        # Crear documento
        session_doc = {
            "_id": session_id,
            "session_type": session_type,
            "video_path": video_path,
            "audio_path": audio_path,
            "location": {"id": location_id, "name": location_name} if location_id else None,
            "gps": {"latitude": gps_latitude, "longitude": gps_longitude} if gps_latitude else None,
            "sync_timestamp": sync_timestamp,
            "duration": duration,
            "status": "pending",
            "progress": 0,
            "current_stage": "uploaded",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "is_legacy": True,  # Marcar como legacy
        }
        
        sessions_collection = db["sessions"]
        sessions_collection.insert_one(session_doc)

        # Publicar job
        queue = await get_queue_service()
        await queue.publish("pipeline_jobs", {
            "session_id": session_id,
            "type": "legacy_video_audio",
            "video_path": video_path,
            "audio_path": audio_path,
            "location_id": location_id,
            "sync_timestamp": sync_timestamp,
        })

        return SessionResponse(
            session_id=session_id,
            status="processing",
            message="Sesion recibida (modo legacy)",
        )

    except Exception as e:
        logger.error(f"Error in legacy upload: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# STATUS & RESULTS
# ============================================================================

@router.get("/{session_id}/status", response_model=SessionStatusResponse)
async def get_session_status(session_id: str):
    """Consulta el estado de procesamiento de una sesion."""
    try:
        db = get_mongo_db()
        sessions_collection = db["sessions"]
        
        session = sessions_collection.find_one({"_id": session_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        return SessionStatusResponse(
            session_id=session_id,
            status=session.get("status", "unknown"),
            progress=session.get("progress", 0),
            current_stage=session.get("current_stage", "unknown"),
            created_at=session.get("created_at"),
            completed_at=session.get("completed_at"),
            error=session.get("error"),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting session status: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/{session_id}/results", response_model=SessionResultsResponse)
async def get_session_results(session_id: str):
    """
    Obtiene los resultados del analisis de una sesion completada.
    
    FASE 5: Actualizado para incluir todos los campos de analisis multimodal.
    """
    try:
        db = get_mongo_db()
        sessions_collection = db["sessions"]
        
        session = sessions_collection.find_one({"_id": session_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        if session.get("status") != "completed":
            raise HTTPException(
                status_code=400,
                detail=f"Session not completed. Current status: {session.get('status')}"
            )

        analyses_collection = db["analyses"]
        analysis = analyses_collection.find_one({"session_id": session_id})

        return SessionResultsResponse(
            session_id=session_id,
            status="completed",
            unified_timeline=analysis.get("unified_timeline") if analysis else None,
            correlation_metrics=analysis.get("correlation_metrics") if analysis else None,
            audio_analysis=analysis.get("audio_analysis") if analysis else None,
            detected_products=analysis.get("detected_products") if analysis else None,
            # FASE 5: Nuevos campos
            timestamping_stats=analysis.get("timestamping_stats") if analysis else None,
            neo4j_persist_stats=analysis.get("neo4j_persist_stats") if analysis else None,
            video_pipeline_metrics=analysis.get("video_pipeline_metrics") if analysis else None,
            gemini_analysis=analysis.get("gemini_analysis") if analysis else None,
            product_source_summary=(analysis.get("product_source_summary") or analysis.get("final_analysis", {}).get("product_source_summary")) if analysis else None,
            business_events=(analysis.get("business_events") or analysis.get("final_analysis", {}).get("business_events")) if analysis else None,
            scenarios=(analysis.get("scenarios") or analysis.get("final_analysis", {}).get("scenarios")) if analysis else None,
            scenario_summary=analysis.get("final_analysis", {}).get("scenario_summary") if analysis else None,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting session results: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/location/{location_id}")
async def get_sessions_by_location(
    location_id: str,
    limit: int = 50,
    offset: int = 0,
):
    """Obtiene todas las sesiones de una ubicacion especifica."""
    try:
        db = get_mongo_db()
        sessions_collection = db["sessions"]
        
        cursor = sessions_collection.find(
            {"location.id": location_id}
        ).sort("created_at", -1).skip(offset).limit(limit)
        
        sessions = await cursor.to_list(length=limit)
        
        return {
            "location_id": location_id,
            "total": sessions_collection.count_documents({"location.id": location_id}),
            "sessions": [
                {
                    "session_id": s["_id"],
                    "status": s.get("status"),
                    "created_at": s.get("created_at"),
                    "duration": s.get("duration"),
                    "total_frames": s.get("total_frames", s.get("frames_received", 0)),
                }
                for s in sessions
            ]
        }

    except Exception as e:
        logger.error(f"Error getting sessions by location: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """Elimina una sesion y sus archivos asociados."""
    try:
        db = get_mongo_db()
        storage = await get_storage_service()
        sessions_collection = db["sessions"]
        
        session = sessions_collection.find_one({"_id": session_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Eliminar archivos de MinIO
        if session.get("video_path"):
            await storage.delete_file(session["video_path"])
        if session.get("audio_path"):
            await storage.delete_file(session["audio_path"])
        
        # Eliminar frames
        frames_data = session.get("frames_data", [])
        for frame in frames_data:
            if frame.get("path"):
                await storage.delete_file(frame.get("path"))

        # Eliminar documentos
        sessions_collection.delete_one({"_id": session_id})
        
        analyses_collection = db["analyses"]
        analyses_collection.delete_one({"session_id": session_id})

        logger.info(f"Session deleted: {session_id}")
        
        return {"message": f"Session {session_id} deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting session: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
