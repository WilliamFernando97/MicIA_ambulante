"""
Frame Extraction Celery Task for VLLM Processor Service.
Extracts frames from video files for VLLM inference.
"""

import logging
import os
import tempfile
from typing import Dict, Any, List

from ..celery_app import celery_app
from ..utils.frame_extractor import FrameExtractor
from ..utils.video_utils import get_video_info, validate_video_file
from ..config import settings

logger = logging.getLogger(__name__)


class FrameExtractionError(Exception):
    """Exception raised when frame extraction fails."""
    pass


@celery_app.task(
    name="extract_frames.extract_frames",
    bind=True,
    max_retries=3,
    default_retry_delay=60
)
def extract_frames(
    self,
    video_path: str,
    video_id: str,
    output_dir: str = None
) -> Dict[str, Any]:
    """
    Extract frames from video file for VLLM processing.
    
    This task:
    1. Validates video file
    2. Gets video information (duration, resolution, codec)
    3. Extracts frames at configured FPS (default: 1 frame/second)
    4. Returns frame metadata for inference
    
    Args:
        video_path: Path to the video file
        video_id: Video ID for tracking and naming
        output_dir: Optional output directory for frames (defaults to temp)
    
    Returns:
        Dictionary with extraction results:
        {
            "video_id": str,
            "video_info": {...},
            "frame_metadata": [...],
            "frame_count": int,
            "output_dir": str
        }
    
    Raises:
        FrameExtractionError: If extraction fails
    """
    
    logger.info(f"Starting frame extraction for video {video_id}: {video_path}")
    
    try:
        # Validate video file exists
        if not os.path.exists(video_path):
            raise FrameExtractionError(f"Video file not found: {video_path}")
        
        # Validate video file can be opened
        if not validate_video_file(video_path):
            raise FrameExtractionError(f"Video file cannot be opened or is corrupted: {video_path}")
        
        # Get video information
        logger.debug(f"Getting video information for {video_id}")
        video_info = get_video_info(video_path)
        
        logger.info(
            f"Video info for {video_id}: duration={video_info['duration']:.2f}s, "
            f"resolution={video_info['width']}x{video_info['height']}, "
            f"fps={video_info['fps']}, codec={video_info['codec']}"
        )
        
        # Create output directory if not provided
        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix=f"vllm_frames_{video_id}_")
            logger.debug(f"Created temporary output directory: {output_dir}")
        else:
            os.makedirs(output_dir, exist_ok=True)
        
        # Initialize frame extractor
        extractor = FrameExtractor(
            fps=settings.FRAME_EXTRACTION_FPS,
            output_format=settings.FRAME_EXTRACTION_FORMAT,
            quality=settings.FRAME_EXTRACTION_QUALITY
        )
        
        # Extract frames
        logger.info(f"Extracting frames from video {video_id} at {settings.FRAME_EXTRACTION_FPS} FPS")
        
        frame_metadata = extractor.extract_frames_from_video(
            video_path=video_path,
            output_dir=output_dir,
            video_id=video_id
        )
        
        frame_count = len(frame_metadata)
        
        logger.info(
            f"Frame extraction completed for video {video_id}: "
            f"extracted {frame_count} frames to {output_dir}"
        )
        
        # Return extraction results
        return {
            "video_id": video_id,
            "video_info": video_info,
            "frame_metadata": frame_metadata,
            "frame_count": frame_count,
            "output_dir": output_dir,
            "extraction_fps": settings.FRAME_EXTRACTION_FPS
        }
    
    except FrameExtractionError:
        raise
    
    except Exception as e:
        logger.error(f"Frame extraction failed for video {video_id}: {e}")
        
        # Retry task
        try:
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for frame extraction: {video_id}")
            raise FrameExtractionError(f"Frame extraction failed after max retries: {e}")


def cleanup_frames(frame_metadata: List[Dict[str, Any]]) -> None:
    """
    Clean up extracted frame files.
    
    Args:
        frame_metadata: List of frame metadata dictionaries
    """
    
    logger.debug(f"Cleaning up {len(frame_metadata)} frame files")
    
    for frame_info in frame_metadata:
        frame_path = frame_info.get("frame_path")
        
        if frame_path and os.path.exists(frame_path):
            try:
                os.remove(frame_path)
            except Exception as e:
                logger.warning(f"Failed to remove frame file {frame_path}: {e}")
    
    logger.debug("Frame cleanup completed")


def cleanup_output_directory(output_dir: str) -> None:
    """
    Clean up output directory and all its contents.
    
    Args:
        output_dir: Directory to clean up
    """
    
    if not output_dir or not os.path.exists(output_dir):
        return
    
    try:
        import shutil
        shutil.rmtree(output_dir)
        logger.debug(f"Removed output directory: {output_dir}")
    except Exception as e:
        logger.warning(f"Failed to remove output directory {output_dir}: {e}")

