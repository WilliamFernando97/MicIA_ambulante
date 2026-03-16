"""
Upload service for video processing.
Handles video upload processing, metadata extraction, and filename generation.
"""

import uuid
import cv2
import ffmpeg
from typing import BinaryIO, Dict, Any, Optional, Tuple
import tempfile
import os
import logging
from datetime import datetime

from ..config import settings
from ..models.video import VideoMetadata
from ..utils.validators import validate_video_file, ValidationError
from .storage_service import upload_video_to_s3, StorageError
from .queue_service import publish_video_to_queue, QueueError

logger = logging.getLogger(__name__)


class UploadError(Exception):
    """Base exception for upload-related errors."""
    pass


class MetadataExtractionError(UploadError):
    """Exception raised when metadata extraction fails."""
    pass


def generate_unique_filename(original_filename: str) -> Tuple[str, str]:
    """
    Generate unique filename and storage path for video.
    
    Args:
        original_filename: Original filename from upload
    
    Returns:
        Tuple of (video_id, storage_path)
    
    Example:
        video_id: "550e8400-e29b-41d4-a716-446655440000"
        storage_path: "videos/2025/01/12/550e8400-e29b-41d4-a716-446655440000.mp4"
    """
    try:
        # Generate UUID for video
        video_id = str(uuid.uuid4())
        
        # Extract file extension
        _, ext = os.path.splitext(original_filename)
        ext = ext.lower()
        
        # Generate storage path with date hierarchy
        now = datetime.utcnow()
        storage_path = f"videos/{now.year:04d}/{now.month:02d}/{now.day:02d}/{video_id}{ext}"
        
        logger.debug(f"Generated unique filename: id={video_id}, path={storage_path}")
        return video_id, storage_path
    
    except Exception as e:
        logger.error(f"Error generating unique filename: {e}")
        raise UploadError(f"Failed to generate unique filename: {e}")


def extract_video_metadata(file_path: str) -> VideoMetadata:
    """
    Extract metadata from video file using ffmpeg and opencv.
    
    Args:
        file_path: Path to the video file
    
    Returns:
        VideoMetadata model with extracted information
    
    Raises:
        MetadataExtractionError: If metadata extraction fails
    """
    try:
        logger.info(f"Extracting video metadata: {file_path}")
        
        # Use ffmpeg to probe video file
        probe = ffmpeg.probe(file_path)
        
        # Get video stream
        video_stream = next(
            (stream for stream in probe['streams'] if stream['codec_type'] == 'video'),
            None
        )
        
        if not video_stream:
            raise MetadataExtractionError("No video stream found in file")
        
        # Extract metadata
        duration_seconds = float(probe['format'].get('duration', 0))
        resolution_width = int(video_stream.get('width', 0))
        resolution_height = int(video_stream.get('height', 0))
        codec = video_stream.get('codec_name', 'unknown')
        file_size_bytes = int(probe['format'].get('size', 0))
        
        # Calculate FPS
        fps_str = video_stream.get('r_frame_rate', '0/1')
        if '/' in fps_str:
            num, den = map(int, fps_str.split('/'))
            fps = num / den if den != 0 else 0
        else:
            fps = float(fps_str)
        
        metadata = VideoMetadata(
            duration_seconds=duration_seconds,
            resolution_width=resolution_width,
            resolution_height=resolution_height,
            fps=fps,
            codec=codec,
            file_size_bytes=file_size_bytes
        )
        
        logger.info(
            f"Video metadata extracted: duration={duration_seconds}s, "
            f"resolution={resolution_width}x{resolution_height}, "
            f"fps={fps}, codec={codec}"
        )
        
        return metadata
    
    except ffmpeg.Error as e:
        logger.error(f"FFmpeg error extracting metadata: {e.stderr}")
        raise MetadataExtractionError(f"FFmpeg error: {e.stderr}")
    
    except Exception as e:
        logger.error(f"Error extracting video metadata: {e}")
        raise MetadataExtractionError(f"Failed to extract video metadata: {e}")


def validate_video_with_opencv(file_path: str) -> bool:
    """
    Validate video file can be opened with OpenCV.
    
    Args:
        file_path: Path to the video file
    
    Returns:
        True if video is valid
    
    Raises:
        ValidationError: If video cannot be opened
    """
    try:
        cap = cv2.VideoCapture(file_path)
        
        if not cap.isOpened():
            raise ValidationError("Video file cannot be opened with OpenCV")
        
        # Try to read first frame
        ret, frame = cap.read()
        cap.release()
        
        if not ret or frame is None:
            raise ValidationError("Cannot read frames from video")
        
        logger.debug(f"Video validated with OpenCV: {file_path}")
        return True
    
    except cv2.error as e:
        logger.error(f"OpenCV error validating video: {e}")
        raise ValidationError(f"OpenCV validation failed: {e}")
    
    except Exception as e:
        logger.error(f"Error validating video with OpenCV: {e}")
        raise ValidationError(f"Video validation failed: {e}")


def process_upload(
    file_content: BinaryIO,
    filename: str,
    file_size: int,
    user_id: int,
    notes: Optional[str] = None,
    gps_latitude: Optional[float] = None,
    gps_longitude: Optional[float] = None
) -> Dict[str, Any]:
    """
    Process video upload: validate, extract metadata, upload to S3, publish to queue.
    
    Args:
        file_content: File-like object containing video data
        filename: Original filename
        file_size: File size in bytes
        user_id: ID of user uploading the video
        notes: Optional notes about the video
        gps_latitude: Optional GPS latitude
        gps_longitude: Optional GPS longitude
    
    Returns:
        Dictionary with upload result:
        {
            "video_id": str,
            "storage_path": str,
            "metadata": VideoMetadata,
            "queue_published": bool
        }
    
    Raises:
        ValidationError: If validation fails
        UploadError: If upload processing fails
    """
    temp_file_path = None
    
    try:
        logger.info(f"Processing video upload: filename={filename}, size={file_size}, user={user_id}")
        
        # Read first chunk for MIME type validation
        file_content.seek(0)
        first_chunk = file_content.read(8192)
        file_content.seek(0)
        
        # Validate file format, size, and MIME type
        validate_video_file(filename, file_size, first_chunk)
        
        # Generate unique filename and storage path
        video_id, storage_path = generate_unique_filename(filename)
        
        # Save to temporary file for metadata extraction
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filename)[1]) as temp_file:
            temp_file_path = temp_file.name
            
            # Write file content to temp file
            file_content.seek(0)
            temp_file.write(file_content.read())
            temp_file.flush()
        
        logger.debug(f"Video saved to temporary file: {temp_file_path}")
        
        # Validate video with OpenCV
        validate_video_with_opencv(temp_file_path)
        
        # Extract video metadata
        metadata = extract_video_metadata(temp_file_path)
        
        # Upload to S3
        with open(temp_file_path, 'rb') as f:
            upload_metadata = {
                "original_filename": filename,
                "uploaded_by": str(user_id),
                "upload_date": datetime.utcnow().isoformat()
            }
            
            if notes:
                upload_metadata["notes"] = notes
            
            if gps_latitude is not None and gps_longitude is not None:
                upload_metadata["gps_latitude"] = str(gps_latitude)
                upload_metadata["gps_longitude"] = str(gps_longitude)
            
            upload_video_to_s3(
                f,
                storage_path,
                content_type=f"video/{os.path.splitext(filename)[1].lstrip('.')}",
                metadata=upload_metadata
            )
        
        logger.info(f"Video uploaded to S3: {storage_path}")
        
        # Publish to Redis queue for VLLM processing
        queue_metadata = {
            "filename": filename,
            "duration_seconds": metadata.duration_seconds,
            "resolution": f"{metadata.resolution_width}x{metadata.resolution_height}",
            "uploaded_by": user_id
        }
        
        publish_video_to_queue(video_id, storage_path, queue_metadata)
        
        logger.info(f"Video published to processing queue: {video_id}")
        
        return {
            "video_id": video_id,
            "storage_path": storage_path,
            "metadata": metadata,
            "queue_published": True
        }
    
    except ValidationError:
        raise
    
    except StorageError as e:
        logger.error(f"Storage error during upload: {e}")
        raise UploadError(f"Failed to upload video to storage: {e}")
    
    except QueueError as e:
        logger.error(f"Queue error during upload: {e}")
        raise UploadError(f"Failed to publish video to queue: {e}")
    
    except MetadataExtractionError as e:
        logger.error(f"Metadata extraction error: {e}")
        raise UploadError(f"Failed to extract video metadata: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error during upload processing: {e}")
        raise UploadError(f"Upload processing failed: {e}")
    
    finally:
        # Clean up temporary file
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
                logger.debug(f"Temporary file deleted: {temp_file_path}")
            except Exception as e:
                logger.warning(f"Failed to delete temporary file: {e}")

