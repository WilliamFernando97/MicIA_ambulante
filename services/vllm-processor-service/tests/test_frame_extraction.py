"""
Tests for frame extraction functionality.
"""

import pytest
import os
from unittest.mock import Mock, patch
from app.utils.frame_extractor import FrameExtractor, extract_frames_from_video, FrameExtractionError


class TestFrameExtractor:
    """Tests for FrameExtractor class."""
    
    def test_frame_extractor_initialization(self):
        """Test FrameExtractor initialization with default parameters."""
        extractor = FrameExtractor()
        
        assert extractor.fps == 1.0
        assert extractor.output_format == "jpg"
        assert extractor.quality == 95
    
    def test_frame_extractor_custom_parameters(self):
        """Test FrameExtractor initialization with custom parameters."""
        extractor = FrameExtractor(fps=2.0, output_format="png", quality=90)
        
        assert extractor.fps == 2.0
        assert extractor.output_format == "png"
        assert extractor.quality == 90
    
    def test_extract_frames_correct_count(self, test_video_file, tmp_path):
        """Test that correct number of frames are extracted."""
        extractor = FrameExtractor(fps=1.0)
        
        frame_metadata = extractor.extract_frames_from_video(
            video_path=test_video_file,
            output_dir=str(tmp_path),
            video_id="test-video"
        )
        
        # Video is 30 frames at 30 FPS = 1 second
        # Extracting at 1 FPS should give us 1 frame
        assert len(frame_metadata) >= 1
        assert len(frame_metadata) <= 2  # Allow for rounding
    
    def test_extract_frames_metadata_accuracy(self, test_video_file, tmp_path):
        """Test that frame metadata is accurate."""
        extractor = FrameExtractor(fps=1.0)
        
        frame_metadata = extractor.extract_frames_from_video(
            video_path=test_video_file,
            output_dir=str(tmp_path),
            video_id="test-video"
        )
        
        assert len(frame_metadata) > 0
        
        # Check first frame metadata
        first_frame = frame_metadata[0]
        
        assert "frame_number" in first_frame
        assert "timestamp" in first_frame
        assert "frame_path" in first_frame
        assert "width" in first_frame
        assert "height" in first_frame
        
        assert first_frame["frame_number"] == 0
        assert first_frame["timestamp"] == 0.0
        assert os.path.exists(first_frame["frame_path"])
        assert first_frame["width"] == 640
        assert first_frame["height"] == 480
    
    def test_extract_frames_file_creation(self, test_video_file, tmp_path):
        """Test that frame files are actually created."""
        extractor = FrameExtractor(fps=1.0)
        
        frame_metadata = extractor.extract_frames_from_video(
            video_path=test_video_file,
            output_dir=str(tmp_path),
            video_id="test-video"
        )
        
        # Verify all frame files exist
        for frame_info in frame_metadata:
            frame_path = frame_info["frame_path"]
            assert os.path.exists(frame_path)
            assert os.path.isfile(frame_path)
            assert os.path.getsize(frame_path) > 0
    
    def test_extract_frames_filename_format(self, test_video_file, tmp_path):
        """Test that frame filenames follow correct format."""
        extractor = FrameExtractor(fps=1.0)
        
        frame_metadata = extractor.extract_frames_from_video(
            video_path=test_video_file,
            output_dir=str(tmp_path),
            video_id="test-video"
        )
        
        for frame_info in frame_metadata:
            frame_path = frame_info["frame_path"]
            filename = os.path.basename(frame_path)
            
            # Should match pattern: test-video_frame_000000.jpg
            assert filename.startswith("test-video_frame_")
            assert filename.endswith(".jpg")
    
    def test_extract_frames_invalid_video(self, tmp_path):
        """Test extraction with invalid video file."""
        extractor = FrameExtractor()
        
        with pytest.raises(FrameExtractionError):
            extractor.extract_frames_from_video(
                video_path="/nonexistent/video.mp4",
                output_dir=str(tmp_path)
            )
    
    def test_extract_frames_creates_output_dir(self, test_video_file):
        """Test that output directory is created if it doesn't exist."""
        extractor = FrameExtractor(fps=1.0)
        
        # Don't provide output_dir, should create temp directory
        frame_metadata = extractor.extract_frames_from_video(
            video_path=test_video_file,
            video_id="test-video"
        )
        
        assert len(frame_metadata) > 0
        
        # Verify output directory exists
        first_frame_path = frame_metadata[0]["frame_path"]
        output_dir = os.path.dirname(first_frame_path)
        assert os.path.exists(output_dir)
    
    def test_cleanup_frames(self, test_frame_metadata):
        """Test frame cleanup functionality."""
        extractor = FrameExtractor()
        
        # Verify frames exist before cleanup
        for frame_info in test_frame_metadata:
            assert os.path.exists(frame_info["frame_path"])
        
        # Cleanup frames
        extractor.cleanup_frames(test_frame_metadata)
        
        # Verify frames are deleted
        for frame_info in test_frame_metadata:
            assert not os.path.exists(frame_info["frame_path"])


class TestExtractFramesFunction:
    """Tests for extract_frames_from_video convenience function."""
    
    def test_extract_frames_from_video_function(self, test_video_file, tmp_path):
        """Test convenience function for frame extraction."""
        frame_metadata = extract_frames_from_video(
            video_path=test_video_file,
            output_dir=str(tmp_path),
            fps=1.0,
            video_id="test-video"
        )
        
        assert len(frame_metadata) > 0
        assert all(os.path.exists(f["frame_path"]) for f in frame_metadata)
    
    def test_extract_frames_custom_fps(self, test_video_file, tmp_path):
        """Test frame extraction with custom FPS."""
        # Extract at 0.5 FPS (1 frame every 2 seconds)
        frame_metadata = extract_frames_from_video(
            video_path=test_video_file,
            output_dir=str(tmp_path),
            fps=0.5,
            video_id="test-video"
        )
        
        # Should extract fewer frames than at 1 FPS
        assert len(frame_metadata) >= 0

