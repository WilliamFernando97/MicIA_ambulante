"""
Video routes for Video Ingestion Service.
Handles video upload, listing, and status retrieval.
"""

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from typing import Optional, List
import logging

from ..models.video import (
    VideoResponse,
    VideoStatus,
    VideoListResponse,
    VideoUploadResponse,
    ProcessingStatus
)
from ..services.upload_service import process_upload, UploadError
from ..services.storage_service import StorageError
from ..services.queue_service import QueueError
from ..utils.validators import ValidationError
from ..database import get_db
from ..dependencies import get_current_user, require_operator, require_analyst
from ..models.user import UserInDB

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/videos", tags=["videos"])


@router.post(
    "/upload",
    response_model=VideoUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video file",
    description="Upload a video file for processing. Requires operator role or higher."
)
async def upload_video(
    file: UploadFile = File(..., description="Video file to upload"),
    notes: Optional[str] = Form(None, description="Optional notes about the video"),
    gps_latitude: Optional[float] = Form(None, description="Optional GPS latitude"),
    gps_longitude: Optional[float] = Form(None, description="Optional GPS longitude"),
    current_user: UserInDB = Depends(require_operator)
):
    """
    Upload a video file for processing.
    
    - **file**: Video file (mp4, mov, avi, mkv, max 500MB)
    - **notes**: Optional notes about the video
    - **gps_latitude**: Optional GPS latitude coordinate
    - **gps_longitude**: Optional GPS longitude coordinate
    
    Returns:
    - **video_id**: Unique identifier for the video
    - **filename**: Original filename
    - **storage_path**: S3 storage path
    - **processing_status**: Current processing status (PENDING)
    - **message**: Success message
    """
    try:
        logger.info(
            f"Video upload request: filename={file.filename}, "
            f"size={file.size}, user={current_user.username}"
        )
        
        # Validate file is provided
        if not file:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No file provided"
            )
        
        # Validate filename
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid filename"
            )
        
        # Get file size
        file_size = file.size if file.size else 0
        
        # Process upload
        result = process_upload(
            file_content=file.file,
            filename=file.filename,
            file_size=file_size,
            user_id=current_user.id,
            notes=notes,
            gps_latitude=gps_latitude,
            gps_longitude=gps_longitude
        )
        
        # Create video record in database
        db = get_db()
        video_data = db.create_video(
            video_id=result["video_id"],
            filename=file.filename,
            file_size_bytes=result["metadata"].file_size_bytes,
            duration_seconds=result["metadata"].duration_seconds,
            storage_path=result["storage_path"],
            uploaded_by=current_user.id,
            processing_status=ProcessingStatus.PENDING,
            gps_latitude=gps_latitude,
            gps_longitude=gps_longitude,
            notes=notes
        )
        
        logger.info(
            f"Video uploaded successfully: video_id={result['video_id']}, "
            f"user={current_user.username}"
        )
        
        return VideoUploadResponse(
            video_id=result["video_id"],
            filename=file.filename,
            storage_path=result["storage_path"],
            processing_status=ProcessingStatus.PENDING,
            message="Video uploaded successfully and queued for processing"
        )
    
    except ValidationError as e:
        logger.warning(f"Video validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Video validation failed: {str(e)}"
        )
    
    except StorageError as e:
        logger.error(f"Storage error during upload: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to store video: {str(e)}"
        )
    
    except QueueError as e:
        logger.error(f"Queue error during upload: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to queue video for processing: {str(e)}"
        )
    
    except UploadError as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )
    
    except Exception as e:
        logger.error(f"Unexpected error during upload: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during upload"
        )


@router.get(
    "",
    response_model=VideoListResponse,
    summary="List videos",
    description="Get a paginated list of videos. Requires analyst role or higher."
)
async def list_videos(
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[ProcessingStatus] = None,
    current_user: UserInDB = Depends(require_analyst)
):
    """
    Get a paginated list of videos.
    
    - **page**: Page number (default: 1)
    - **page_size**: Number of items per page (default: 20, max: 100)
    - **status_filter**: Optional filter by processing status
    
    Returns:
    - **videos**: List of video objects
    - **total**: Total number of videos
    - **page**: Current page number
    - **page_size**: Number of items per page
    - **total_pages**: Total number of pages
    """
    try:
        # Validate pagination parameters
        if page < 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Page number must be >= 1"
            )
        
        if page_size < 1 or page_size > 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Page size must be between 1 and 100"
            )
        
        logger.info(
            f"List videos request: page={page}, page_size={page_size}, "
            f"status_filter={status_filter}, user={current_user.username}"
        )
        
        # Get videos from database
        db = get_db()
        videos, total = db.get_videos(
            page=page,
            page_size=page_size,
            status_filter=status_filter.value if status_filter else None,
            user_id=current_user.id if current_user.role == "operator" else None
        )
        
        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size
        
        logger.info(
            f"Videos retrieved: count={len(videos)}, total={total}, "
            f"user={current_user.username}"
        )
        
        return VideoListResponse(
            videos=videos,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error listing videos: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve videos"
        )


@router.get(
    "/{video_id}",
    response_model=VideoResponse,
    summary="Get video details",
    description="Get detailed information about a specific video."
)
async def get_video(
    video_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """
    Get detailed information about a specific video.
    
    - **video_id**: UUID of the video
    
    Returns:
    - Complete video information including metadata and processing status
    """
    try:
        logger.info(f"Get video request: video_id={video_id}, user={current_user.username}")
        
        # Get video from database
        db = get_db()
        video = db.get_video_by_id(video_id)
        
        if not video:
            logger.warning(f"Video not found: video_id={video_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video not found: {video_id}"
            )
        
        # Check if user has permission to view this video
        # Operators can only view their own videos
        if current_user.role == "operator" and video.uploaded_by != current_user.id:
            logger.warning(
                f"Permission denied: user={current_user.username}, "
                f"video_id={video_id}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to view this video"
            )
        
        logger.info(f"Video retrieved: video_id={video_id}, user={current_user.username}")
        
        return video
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error getting video: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve video"
        )


@router.get(
    "/{video_id}/status",
    response_model=VideoStatus,
    summary="Get video processing status",
    description="Get the current processing status of a video."
)
async def get_video_status(
    video_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """
    Get the current processing status of a video.
    
    - **video_id**: UUID of the video
    
    Returns:
    - **video_id**: Video UUID
    - **processing_status**: Current processing status
    - **upload_date**: When the video was uploaded
    - **error_message**: Error message if processing failed (optional)
    """
    try:
        logger.info(
            f"Get video status request: video_id={video_id}, "
            f"user={current_user.username}"
        )
        
        # Get video from database
        db = get_db()
        video = db.get_video_by_id(video_id)
        
        if not video:
            logger.warning(f"Video not found: video_id={video_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video not found: {video_id}"
            )
        
        # Check if user has permission to view this video
        if current_user.role == "operator" and video.uploaded_by != current_user.id:
            logger.warning(
                f"Permission denied: user={current_user.username}, "
                f"video_id={video_id}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to view this video"
            )
        
        logger.info(
            f"Video status retrieved: video_id={video_id}, "
            f"status={video.processing_status}, user={current_user.username}"
        )
        
        return VideoStatus(
            video_id=video.id,
            processing_status=video.processing_status,
            upload_date=video.upload_date,
            error_message=video.error_message
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error getting video status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve video status"
        )

