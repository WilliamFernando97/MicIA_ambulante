"""
Tests for video upload functionality.
"""

import pytest
from fastapi import status
from unittest.mock import patch, MagicMock
import io

from app.utils.validators import ValidationError, FileFormatError, FileSizeError
from app.services.storage_service import StorageError
from app.services.queue_service import QueueError


class TestVideoUpload:
    """
    Test cases for video upload endpoint.
    """
    
    def test_valid_video_upload(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test successful video upload with valid file.
        """
        # Prepare multipart form data
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        data = {
            "notes": "Test video upload",
            "gps_latitude": 40.7128,
            "gps_longitude": -74.0060
        }
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        # Make request
        response = test_client.post("/api/videos/upload", files=files, data=data, headers=headers)
        
        # Assertions
        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()
        assert "video_id" in response_data
        assert response_data["filename"] == "test_video.mp4"
        assert response_data["processing_status"] == "PENDING"
        assert "storage_path" in response_data
        assert "message" in response_data
        
        # Verify S3 upload was called
        mock_s3_client.upload_fileobj.assert_called_once()
        
        # Verify Redis publish was called
        mock_redis_client.rpush.assert_called_once()
        
        # Verify database create was called
        mock_database.create_video.assert_called_once()
    
    def test_upload_without_authentication(self, test_client, test_video_file):
        """
        Test upload without authentication token.
        """
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        
        response = test_client.post("/api/videos/upload", files=files)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_upload_with_invalid_token(self, test_client, test_video_file):
        """
        Test upload with invalid authentication token.
        """
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        headers = {"Authorization": "Bearer invalid_token"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_invalid_format(
        self,
        test_client,
        invalid_format_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client
    ):
        """
        Test upload with invalid file format.
        """
        files = {"file": ("invalid_file.txt", invalid_format_file, "text/plain")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "validation failed" in response.json()["detail"].lower()
        
        # Verify S3 upload was NOT called
        mock_s3_client.upload_fileobj.assert_not_called()
        
        # Verify Redis publish was NOT called
        mock_redis_client.rpush.assert_not_called()
    
    def test_oversized_file(
        self,
        test_client,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client
    ):
        """
        Test upload with file exceeding size limit.
        """
        # Create a mock file that reports size > 500MB
        large_file = io.BytesIO(b'\x00' * 1000)
        large_file.name = "large_video.mp4"
        large_file.seek(0)
        
        # Mock the file size
        with patch.object(large_file, 'size', 501 * 1024 * 1024):
            files = {"file": ("large_video.mp4", large_file, "video/mp4")}
            headers = {"Authorization": f"Bearer {auth_token}"}
            
            response = test_client.post("/api/videos/upload", files=files, headers=headers)
            
            assert response.status_code == status.HTTP_400_BAD_REQUEST
            assert "validation failed" in response.json()["detail"].lower()
    
    def test_empty_file(
        self,
        test_client,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client
    ):
        """
        Test upload with empty file.
        """
        empty_file = io.BytesIO(b'')
        empty_file.name = "empty.mp4"
        empty_file.seek(0)
        
        files = {"file": ("empty.mp4", empty_file, "video/mp4")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    def test_missing_file(self, test_client, auth_token):
        """
        Test upload without file.
        """
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", headers=headers)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestS3Storage:
    """
    Test cases for S3 storage operations.
    """
    
    def test_s3_storage_success(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test successful S3 storage operation.
        """
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify S3 client was called with correct parameters
        mock_s3_client.upload_fileobj.assert_called_once()
        call_args = mock_s3_client.upload_fileobj.call_args
        
        # Check bucket name
        assert call_args[0][1] == "vllm-videos"  # Default bucket name
    
    def test_s3_storage_failure(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test S3 storage failure handling.
        """
        # Mock S3 upload failure
        from botocore.exceptions import ClientError
        mock_s3_client.upload_fileobj.side_effect = ClientError(
            {"Error": {"Code": "500", "Message": "Internal Server Error"}},
            "upload_fileobj"
        )
        
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "storage" in response.json()["detail"].lower()


class TestQueuePublishing:
    """
    Test cases for Redis queue publishing.
    """
    
    def test_queue_publishing_success(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test successful queue publishing.
        """
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify Redis rpush was called
        mock_redis_client.rpush.assert_called_once()
        
        # Check queue name
        call_args = mock_redis_client.rpush.call_args
        assert call_args[0][0] == "vllm_processing_queue"  # Default queue name
    
    def test_queue_publishing_failure(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test queue publishing failure handling.
        """
        # Mock Redis publish failure
        import redis
        mock_redis_client.rpush.side_effect = redis.RedisError("Connection failed")
        
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "queue" in response.json()["detail"].lower()


class TestVideoMetadata:
    """
    Test cases for video metadata extraction.
    """
    
    def test_metadata_extraction(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test video metadata extraction.
        """
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, headers=headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify database was called with metadata
        mock_database.create_video.assert_called_once()
        call_kwargs = mock_database.create_video.call_args[1]
        
        assert "duration_seconds" in call_kwargs
        assert "file_size_bytes" in call_kwargs
    
    def test_gps_metadata(
        self,
        test_client,
        test_video_file,
        auth_token,
        mock_database,
        mock_s3_client,
        mock_redis_client,
        mock_ffmpeg_probe,
        mock_opencv
    ):
        """
        Test GPS metadata inclusion.
        """
        files = {"file": ("test_video.mp4", test_video_file, "video/mp4")}
        data = {
            "gps_latitude": 40.7128,
            "gps_longitude": -74.0060
        }
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = test_client.post("/api/videos/upload", files=files, data=data, headers=headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        
        # Verify GPS coordinates were passed to database
        call_kwargs = mock_database.create_video.call_args[1]
        assert call_kwargs["gps_latitude"] == 40.7128
        assert call_kwargs["gps_longitude"] == -74.0060


class TestVideoList:
    """
    Test cases for video listing endpoint.
    """
    
    def test_list_videos_as_analyst(
        self,
        test_client,
        analyst_token,
        mock_database
    ):
        """
        Test listing videos as analyst.
        """
        headers = {"Authorization": f"Bearer {analyst_token}"}
        
        response = test_client.get("/api/videos", headers=headers)
        
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert "videos" in response_data
        assert "total" in response_data
        assert "page" in response_data
        assert "page_size" in response_data
    
    def test_list_videos_pagination(
        self,
        test_client,
        analyst_token,
        mock_database
    ):
        """
        Test video listing with pagination.
        """
        headers = {"Authorization": f"Bearer {analyst_token}"}
        
        response = test_client.get("/api/videos?page=2&page_size=10", headers=headers)
        
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["page"] == 2
        assert response_data["page_size"] == 10
    
    def test_list_videos_without_auth(self, test_client):
        """
        Test listing videos without authentication.
        """
        response = test_client.get("/api/videos")
        
        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestHealthCheck:
    """
    Test cases for health check endpoint.
    """
    
    def test_health_check(
        self,
        test_client,
        mock_database,
        mock_s3_client,
        mock_redis_client
    ):
        """
        Test health check endpoint.
        """
        response = test_client.get("/health")
        
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert "status" in response_data
        assert "service" in response_data
        assert "checks" in response_data
        assert "database" in response_data["checks"]
        assert "s3" in response_data["checks"]
        assert "redis" in response_data["checks"]

