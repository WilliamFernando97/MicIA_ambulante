"""
Video models for video ingestion and metadata management.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from enum import Enum
import uuid


class ProcessingStatus(str, Enum):
    """
    Video processing status enumeration.
    """
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class VideoUpload(BaseModel):
    """
    Model for video upload metadata.
    """
    notes: Optional[str] = Field(None, max_length=1000, description="Optional notes about the video")
    gps_latitude: Optional[float] = Field(None, ge=-90, le=90, description="GPS latitude")
    gps_longitude: Optional[float] = Field(None, ge=-180, le=180, description="GPS longitude")
    
    class Config:
        json_schema_extra = {
            "example": {
                "notes": "Traffic stop on Main Street",
                "gps_latitude": 40.7128,
                "gps_longitude": -74.0060
            }
        }


class VideoMetadata(BaseModel):
    """
    Model for video file metadata extracted from the video.
    """
    duration_seconds: float = Field(..., description="Video duration in seconds")
    resolution_width: int = Field(..., description="Video width in pixels")
    resolution_height: int = Field(..., description="Video height in pixels")
    fps: float = Field(..., description="Frames per second")
    codec: str = Field(..., description="Video codec")
    file_size_bytes: int = Field(..., description="File size in bytes")
    
    class Config:
        json_schema_extra = {
            "example": {
                "duration_seconds": 120.5,
                "resolution_width": 1920,
                "resolution_height": 1080,
                "fps": 30.0,
                "codec": "h264",
                "file_size_bytes": 52428800
            }
        }


class VideoResponse(BaseModel):
    """
    Model for video response with complete information.
    """
    id: str = Field(..., description="Video UUID")
    filename: str = Field(..., description="Original filename")
    file_size_bytes: int = Field(..., description="File size in bytes")
    duration_seconds: Optional[float] = Field(None, description="Video duration in seconds")
    storage_path: str = Field(..., description="S3 storage path")
    upload_date: datetime = Field(..., description="Upload timestamp")
    uploaded_by: int = Field(..., description="User ID who uploaded the video")
    processing_status: ProcessingStatus = Field(..., description="Current processing status")
    gps_latitude: Optional[float] = Field(None, description="GPS latitude")
    gps_longitude: Optional[float] = Field(None, description="GPS longitude")
    notes: Optional[str] = Field(None, description="Optional notes")
    error_message: Optional[str] = Field(None, description="Error message if processing failed")
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "filename": "bodycam_20250112_103000.mp4",
                "file_size_bytes": 52428800,
                "duration_seconds": 120.5,
                "storage_path": "videos/2025/01/12/550e8400-e29b-41d4-a716-446655440000.mp4",
                "upload_date": "2025-01-12T10:30:00",
                "uploaded_by": 1,
                "processing_status": "pending",
                "gps_latitude": 40.7128,
                "gps_longitude": -74.0060,
                "notes": "Traffic stop on Main Street",
                "error_message": None
            }
        }


class VideoStatus(BaseModel):
    """
    Model for video processing status response.
    """
    id: str = Field(..., description="Video UUID")
    filename: str = Field(..., description="Original filename")
    processing_status: ProcessingStatus = Field(..., description="Current processing status")
    upload_date: datetime = Field(..., description="Upload timestamp")
    error_message: Optional[str] = Field(None, description="Error message if processing failed")
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "filename": "bodycam_20250112_103000.mp4",
                "processing_status": "processing",
                "upload_date": "2025-01-12T10:30:00",
                "error_message": None
            }
        }


class VideoListResponse(BaseModel):
    """
    Model for paginated video list response.
    """
    videos: List[VideoResponse] = Field(..., description="List of videos")
    total: int = Field(..., description="Total number of videos")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")
    
    class Config:
        json_schema_extra = {
            "example": {
                "videos": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "filename": "bodycam_20250112_103000.mp4",
                        "file_size_bytes": 52428800,
                        "duration_seconds": 120.5,
                        "storage_path": "videos/2025/01/12/550e8400-e29b-41d4-a716-446655440000.mp4",
                        "upload_date": "2025-01-12T10:30:00",
                        "uploaded_by": 1,
                        "processing_status": "completed",
                        "gps_latitude": 40.7128,
                        "gps_longitude": -74.0060,
                        "notes": "Traffic stop on Main Street",
                        "error_message": None
                    }
                ],
                "total": 100,
                "page": 1,
                "page_size": 20,
                "total_pages": 5
            }
        }


class VideoUploadResponse(BaseModel):
    """
    Model for successful video upload response.
    """
    id: str = Field(..., description="Video UUID")
    filename: str = Field(..., description="Original filename")
    file_size_bytes: int = Field(..., description="File size in bytes")
    storage_path: str = Field(..., description="S3 storage path")
    processing_status: ProcessingStatus = Field(..., description="Current processing status")
    message: str = Field(..., description="Success message")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "filename": "bodycam_20250112_103000.mp4",
                "file_size_bytes": 52428800,
                "storage_path": "videos/2025/01/12/550e8400-e29b-41d4-a716-446655440000.mp4",
                "processing_status": "pending",
                "message": "Video uploaded successfully and queued for processing"
            }
        }

