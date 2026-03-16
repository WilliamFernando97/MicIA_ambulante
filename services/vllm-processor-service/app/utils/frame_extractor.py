"""
Frame Extractor for VLLM Processor Service.
Extracts frames from video files at configurable intervals.
"""

import cv2
import os
import tempfile
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from ..config import settings

logger = logging.getLogger(__name__)


class FrameExtractionError(Exception):
    """Base exception for frame extraction errors."""
    pass


class VideoOpenError(FrameExtractionError):
    """Exception raised when video cannot be opened."""
    pass


class FrameExtractor:
    """
    Frame extractor for video files using OpenCV.
    Extracts frames at configurable intervals (default: 1 frame per second).
    """
    
    def __init__(self, fps: Optional[float] = None, output_format: str = "jpg", quality: int = 95):
        """
        Initialize FrameExtractor.
        
        Args:
            fps: Frames per second to extract (default: from settings)
            output_format: Output image format (jpg, png)
            quality: JPEG quality (1-100, default: 95)
        """
        self.fps = fps or settings.FRAME_EXTRACTION_FPS
        self.output_format = output_format or settings.FRAME_EXTRACTION_FORMAT
        self.quality = quality or settings.FRAME_EXTRACTION_QUALITY
        
        logger.debug(f"FrameExtractor initialized: fps={self.fps}, format={self.output_format}, quality={self.quality}")
    
    def extract_frames_from_video(
        self,
        video_path: str,
        output_dir: Optional[str] = None,
        video_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Extract frames from video file at configured FPS.
        
        Args:
            video_path: Path to the video file
            output_dir: Directory to save extracted frames (default: temp directory)
            video_id: Optional video ID for frame naming
        
        Returns:
            List of dictionaries containing frame metadata:
            [
                {
                    "frame_number": 0,
                    "timestamp": 0.0,
                    "frame_path": "/path/to/frame_0000.jpg",
                    "width": 1920,
                    "height": 1080
                },
                ...
            ]
        
        Raises:
            VideoOpenError: If video cannot be opened
            FrameExtractionError: If frame extraction fails
        """
        
        logger.info(f"Starting frame extraction: video={video_path}, fps={self.fps}")
        
        # Create output directory
        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="vllm_frames_")
        else:
            os.makedirs(output_dir, exist_ok=True)
        
        logger.debug(f"Output directory: {output_dir}")
        
        try:
            # Open video file
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                raise VideoOpenError(f"Cannot open video file: {video_path}")
            
            # Get video properties
            video_fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            logger.info(
                f"Video properties: fps={video_fps}, total_frames={total_frames}, "
                f"resolution={width}x{height}"
            )
            
            # Calculate frame interval
            if video_fps == 0:
                raise FrameExtractionError("Video FPS is 0, cannot extract frames")
            
            frame_interval = int(video_fps / self.fps)
            if frame_interval < 1:
                frame_interval = 1
            
            logger.debug(f"Frame interval: {frame_interval} (extracting every {frame_interval}th frame)")
            
            # Extract frames
            frame_metadata = []
            frame_count = 0
            extracted_count = 0
            
            while True:
                ret, frame = cap.read()
                
                if not ret:
                    break
                
                # Extract frame at interval
                if frame_count % frame_interval == 0:
                    # Calculate timestamp
                    timestamp = frame_count / video_fps
                    
                    # Generate frame filename
                    frame_filename = self._generate_frame_filename(
                        extracted_count,
                        video_id
                    )
                    frame_path = os.path.join(output_dir, frame_filename)
                    
                    # Save frame
                    success = self._save_frame(frame, frame_path)
                    
                    if success:
                        # Add metadata
                        frame_metadata.append({
                            "frame_number": extracted_count,
                            "original_frame_number": frame_count,
                            "timestamp": round(timestamp, 2),
                            "frame_path": frame_path,
                            "width": width,
                            "height": height
                        })
                        
                        extracted_count += 1
                        
                        if extracted_count % 10 == 0:
                            logger.debug(f"Extracted {extracted_count} frames...")
                
                frame_count += 1
            
            # Release video capture
            cap.release()
            
            logger.info(
                f"Frame extraction completed: extracted {extracted_count} frames "
                f"from {frame_count} total frames"
            )
            
            return frame_metadata
        
        except VideoOpenError:
            raise
        
        except Exception as e:
            logger.error(f"Error during frame extraction: {e}")
            raise FrameExtractionError(f"Frame extraction failed: {e}")
    
    def _generate_frame_filename(self, frame_number: int, video_id: Optional[str] = None) -> str:
        """
        Generate filename for extracted frame.
        
        Args:
            frame_number: Frame number
            video_id: Optional video ID
        
        Returns:
            Frame filename
        """
        
        if video_id:
            return f"{video_id}_frame_{frame_number:06d}.{self.output_format}"
        else:
            return f"frame_{frame_number:06d}.{self.output_format}"
    
    def _save_frame(self, frame, frame_path: str) -> bool:
        """
        Save frame to file.
        
        Args:
            frame: OpenCV frame (numpy array)
            frame_path: Path to save frame
        
        Returns:
            True if successful, False otherwise
        """
        
        try:
            if self.output_format.lower() in ["jpg", "jpeg"]:
                # Save as JPEG with quality
                cv2.imwrite(
                    frame_path,
                    frame,
                    [cv2.IMWRITE_JPEG_QUALITY, self.quality]
                )
            elif self.output_format.lower() == "png":
                # Save as PNG
                cv2.imwrite(frame_path, frame)
            else:
                # Default save
                cv2.imwrite(frame_path, frame)
            
            return True
        
        except Exception as e:
            logger.error(f"Error saving frame to {frame_path}: {e}")
            return False
    
    def cleanup_frames(self, frame_metadata: List[Dict[str, Any]]) -> None:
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


def extract_frames_from_video(
    video_path: str,
    output_dir: Optional[str] = None,
    fps: Optional[float] = None,
    video_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Convenience function to extract frames from video.
    
    Args:
        video_path: Path to the video file
        output_dir: Directory to save extracted frames
        fps: Frames per second to extract
        video_id: Optional video ID for frame naming
    
    Returns:
        List of frame metadata dictionaries
    
    Raises:
        FrameExtractionError: If extraction fails
    """
    
    extractor = FrameExtractor(fps=fps)
    return extractor.extract_frames_from_video(
        video_path=video_path,
        output_dir=output_dir,
        video_id=video_id
    )

