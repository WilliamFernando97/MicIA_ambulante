"""
Pytest fixtures for Video Ingestion Service tests.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, MagicMock, patch
import io
import tempfile
import os
from typing import Generator

from app.main import app
from app.database import Database
from app.config import settings


@pytest.fixture
def test_client() -> TestClient:
    """
    Create a test client for the FastAPI application.
    """
    return TestClient(app)


@pytest.fixture
def mock_database() -> Generator[Mock, None, None]:
    """
    Mock database for testing.
    """
    mock_db = Mock(spec=Database)
    
    # Mock health check
    mock_db.health_check.return_value = {
        "status": "healthy",
        "database": "test_db",
        "host": "localhost"
    }
    
    # Mock create_video
    mock_db.create_video.return_value = {
        "id": "test-video-id-123",
        "filename": "test_video.mp4",
        "file_size_bytes": 1024000,
        "duration_seconds": 10.5,
        "storage_path": "videos/2025/01/12/test-video-id-123.mp4",
        "uploaded_by": 1,
        "processing_status": "PENDING",
        "upload_date": "2025-01-12T10:30:00",
        "gps_latitude": None,
        "gps_longitude": None,
        "notes": None,
        "error_message": None
    }
    
    # Mock get_video_by_id
    mock_db.get_video_by_id.return_value = {
        "id": "test-video-id-123",
        "filename": "test_video.mp4",
        "file_size_bytes": 1024000,
        "duration_seconds": 10.5,
        "storage_path": "videos/2025/01/12/test-video-id-123.mp4",
        "uploaded_by": 1,
        "processing_status": "PENDING",
        "upload_date": "2025-01-12T10:30:00"
    }
    
    # Mock get_videos
    mock_db.get_videos.return_value = ([], 0)
    
    with patch("app.database.db", mock_db):
        with patch("app.routes.videos.get_db", return_value=mock_db):
            yield mock_db


@pytest.fixture
def mock_s3_client() -> Generator[Mock, None, None]:
    """
    Mock S3/MinIO client for testing.
    """
    mock_client = MagicMock()
    
    # Mock upload_fileobj
    mock_client.upload_fileobj.return_value = None
    
    # Mock download_file
    mock_client.download_file.return_value = None
    
    # Mock delete_object
    mock_client.delete_object.return_value = None
    
    # Mock head_bucket
    mock_client.head_bucket.return_value = None
    
    # Mock list_objects_v2
    mock_client.list_objects_v2.return_value = {"Contents": []}
    
    with patch("app.services.storage_service.get_s3_client", return_value=mock_client):
        yield mock_client


@pytest.fixture
def mock_redis_client() -> Generator[Mock, None, None]:
    """
    Mock Redis client for testing.
    """
    mock_client = MagicMock()
    
    # Mock ping
    mock_client.ping.return_value = True
    
    # Mock rpush
    mock_client.rpush.return_value = 1
    
    # Mock llen
    mock_client.llen.return_value = 0
    
    # Mock time
    mock_client.time.return_value = (1673520000, 0)
    
    with patch("app.services.queue_service.get_redis_client", return_value=mock_client):
        yield mock_client


@pytest.fixture
def test_video_file() -> Generator[io.BytesIO, None, None]:
    """
    Create a test video file (mock MP4).
    """
    # Create a minimal MP4 file header
    mp4_header = b'\x00\x00\x00\x20\x66\x74\x79\x70\x69\x73\x6f\x6d'
    video_data = mp4_header + b'\x00' * 1000  # 1KB test file
    
    file_obj = io.BytesIO(video_data)
    file_obj.name = "test_video.mp4"
    file_obj.seek(0)
    
    yield file_obj
    
    file_obj.close()


@pytest.fixture
def large_video_file() -> Generator[io.BytesIO, None, None]:
    """
    Create a large test video file (exceeds size limit).
    """
    # Create a file larger than 500MB
    mp4_header = b'\x00\x00\x00\x20\x66\x74\x79\x70\x69\x73\x6f\x6d'
    # Simulate 501MB file
    video_data = mp4_header + b'\x00' * (501 * 1024 * 1024)
    
    file_obj = io.BytesIO(video_data)
    file_obj.name = "large_video.mp4"
    file_obj.seek(0)
    
    yield file_obj
    
    file_obj.close()


@pytest.fixture
def invalid_format_file() -> Generator[io.BytesIO, None, None]:
    """
    Create a file with invalid format.
    """
    file_data = b'This is not a video file'
    
    file_obj = io.BytesIO(file_data)
    file_obj.name = "invalid_file.txt"
    file_obj.seek(0)
    
    yield file_obj
    
    file_obj.close()


@pytest.fixture
def temp_video_file() -> Generator[str, None, None]:
    """
    Create a temporary video file for testing.
    """
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temp_file:
        # Write minimal MP4 header
        mp4_header = b'\x00\x00\x00\x20\x66\x74\x79\x70\x69\x73\x6f\x6d'
        temp_file.write(mp4_header + b'\x00' * 1000)
        temp_file.flush()
        temp_path = temp_file.name
    
    yield temp_path
    
    # Cleanup
    if os.path.exists(temp_path):
        os.unlink(temp_path)


@pytest.fixture
def mock_ffmpeg_probe() -> Generator[Mock, None, None]:
    """
    Mock ffmpeg.probe for metadata extraction.
    """
    mock_probe_result = {
        "format": {
            "duration": "10.5",
            "size": "1024000"
        },
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "30/1"
            }
        ]
    }
    
    with patch("app.services.upload_service.ffmpeg.probe", return_value=mock_probe_result):
        yield mock_probe_result


@pytest.fixture
def mock_opencv() -> Generator[Mock, None, None]:
    """
    Mock OpenCV VideoCapture for video validation.
    """
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True
    mock_cap.read.return_value = (True, MagicMock())  # (ret, frame)
    mock_cap.release.return_value = None
    
    with patch("app.services.upload_service.cv2.VideoCapture", return_value=mock_cap):
        yield mock_cap


@pytest.fixture
def auth_token() -> str:
    """
    Create a test JWT token for authentication.
    """
    from jose import jwt
    from datetime import datetime, timedelta
    
    payload = {
        "sub": "1",
        "username": "test_operator",
        "role": "operator",
        "exp": datetime.utcnow() + timedelta(hours=1),
        "iat": datetime.utcnow(),
        "type": "access"
    }
    
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token


@pytest.fixture
def analyst_token() -> str:
    """
    Create a test JWT token for analyst role.
    """
    from jose import jwt
    from datetime import datetime, timedelta
    
    payload = {
        "sub": "2",
        "username": "test_analyst",
        "role": "analyst",
        "exp": datetime.utcnow() + timedelta(hours=1),
        "iat": datetime.utcnow(),
        "type": "access"
    }
    
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token


@pytest.fixture
def admin_token() -> str:
    """
    Create a test JWT token for admin role.
    """
    from jose import jwt
    from datetime import datetime, timedelta
    
    payload = {
        "sub": "3",
        "username": "test_admin",
        "role": "admin",
        "exp": datetime.utcnow() + timedelta(hours=1),
        "iat": datetime.utcnow(),
        "type": "access"
    }
    
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token


@pytest.fixture(autouse=True)
def reset_mocks():
    """
    Reset all mocks after each test.
    """
    yield
    # Cleanup happens automatically with pytest

