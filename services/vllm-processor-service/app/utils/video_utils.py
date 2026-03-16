"""
Video utility functions for VLLM Processor Service.
Provides functions for video metadata extraction and validation.
"""

import cv2
import logging
from typing import Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)


class VideoUtilsError(Exception):
    """Base exception for video utils errors."""
    pass


def get_video_duration(video_path: str) -> float:
    """
    Get video duration in seconds.
    
    Args:
        video_path: Path to the video file
    
    Returns:
        Video duration in seconds
    
    Raises:
        VideoUtilsError: If video cannot be opened or duration cannot be determined
    """
    
    try:
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise VideoUtilsError(f"Cannot open video file: {video_path}")
        
        # Get FPS and frame count
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        cap.release()
        
        if fps == 0:
            raise VideoUtilsError("Video FPS is 0, cannot calculate duration")
        
        duration = frame_count / fps
        
        logger.debug(f"Video duration: {duration:.2f}s (fps={fps}, frames={frame_count})")
        
        return duration
    
    except VideoUtilsError:
        raise
    
    except Exception as e:
        logger.error(f"Error getting video duration: {e}")
        raise VideoUtilsError(f"Failed to get video duration: {e}")


def get_video_resolution(video_path: str) -> Tuple[int, int]:
    """
    Get video resolution (width, height).
    
    Args:
        video_path: Path to the video file
    
    Returns:
        Tuple of (width, height)
    
    Raises:
        VideoUtilsError: If video cannot be opened or resolution cannot be determined
    """
    
    try:
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise VideoUtilsError(f"Cannot open video file: {video_path}")
        
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        cap.release()
        
        if width == 0 or height == 0:
            raise VideoUtilsError("Video resolution is 0x0")
        
        logger.debug(f"Video resolution: {width}x{height}")
        
        return (width, height)
    
    except VideoUtilsError:
        raise
    
    except Exception as e:
        logger.error(f"Error getting video resolution: {e}")
        raise VideoUtilsError(f"Failed to get video resolution: {e}")


def validate_video_codec(video_path: str) -> Dict[str, Any]:
    """
    Validate video codec and get codec information.
    
    Args:
        video_path: Path to the video file
    
    Returns:
        Dictionary with codec information:
        {
            "codec": "H264",
            "fourcc": "avc1",
            "is_valid": True,
            "fps": 30.0,
            "frame_count": 900,
            "width": 1920,
            "height": 1080
        }
    
    Raises:
        VideoUtilsError: If video cannot be opened
    """
    
    try:
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise VideoUtilsError(f"Cannot open video file: {video_path}")
        
        # Get codec information
        fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC))
        fourcc = "".join([chr((fourcc_int >> 8 * i) & 0xFF) for i in range(4)])
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        cap.release()
        
        # Determine codec name
        codec_name = _get_codec_name(fourcc)
        
        # Validate codec (most common video codecs are valid)
        is_valid = fourcc_int != 0 and fps > 0 and frame_count > 0
        
        codec_info = {
            "codec": codec_name,
            "fourcc": fourcc,
            "is_valid": is_valid,
            "fps": fps,
            "frame_count": frame_count,
            "width": width,
            "height": height
        }
        
        logger.debug(f"Video codec info: {codec_info}")
        
        return codec_info
    
    except VideoUtilsError:
        raise
    
    except Exception as e:
        logger.error(f"Error validating video codec: {e}")
        raise VideoUtilsError(f"Failed to validate video codec: {e}")


def _get_codec_name(fourcc: str) -> str:
    """
    Get codec name from FourCC code.
    
    Args:
        fourcc: FourCC code string
    
    Returns:
        Codec name
    """
    
    # Common codec mappings
    codec_map = {
        "avc1": "H264",
        "h264": "H264",
        "x264": "H264",
        "hvc1": "H265",
        "hevc": "H265",
        "vp80": "VP8",
        "vp90": "VP9",
        "mp4v": "MPEG-4",
        "xvid": "Xvid",
        "divx": "DivX",
        "mjpg": "MJPEG",
        "mjpe": "MJPEG",
    }
    
    fourcc_lower = fourcc.lower().strip()
    
    return codec_map.get(fourcc_lower, fourcc.upper())


def get_video_info(video_path: str) -> Dict[str, Any]:
    """
    Get comprehensive video information.
    
    Args:
        video_path: Path to the video file
    
    Returns:
        Dictionary with video information:
        {
            "duration": 30.0,
            "resolution": (1920, 1080),
            "fps": 30.0,
            "frame_count": 900,
            "codec": "H264",
            "fourcc": "avc1",
            "is_valid": True
        }
    
    Raises:
        VideoUtilsError: If video cannot be opened
    """
    
    try:
        # Get all video information
        duration = get_video_duration(video_path)
        resolution = get_video_resolution(video_path)
        codec_info = validate_video_codec(video_path)
        
        video_info = {
            "duration": duration,
            "resolution": resolution,
            "width": resolution[0],
            "height": resolution[1],
            "fps": codec_info["fps"],
            "frame_count": codec_info["frame_count"],
            "codec": codec_info["codec"],
            "fourcc": codec_info["fourcc"],
            "is_valid": codec_info["is_valid"]
        }
        
        logger.info(
            f"Video info: duration={duration:.2f}s, resolution={resolution[0]}x{resolution[1]}, "
            f"fps={codec_info['fps']}, codec={codec_info['codec']}"
        )
        
        return video_info
    
    except VideoUtilsError:
        raise
    
    except Exception as e:
        logger.error(f"Error getting video info: {e}")
        raise VideoUtilsError(f"Failed to get video info: {e}")


def validate_video_file(video_path: str) -> bool:
    """
    Validate that video file can be opened and processed.
    
    Args:
        video_path: Path to the video file
    
    Returns:
        True if video is valid, False otherwise
    """
    
    try:
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            logger.warning(f"Cannot open video file: {video_path}")
            return False
        
        # Try to read first frame
        ret, frame = cap.read()
        
        cap.release()
        
        if not ret or frame is None:
            logger.warning(f"Cannot read frames from video: {video_path}")
            return False
        
        logger.debug(f"Video file validated: {video_path}")
        return True
    
    except Exception as e:
        logger.error(f"Error validating video file: {e}")
        return False

