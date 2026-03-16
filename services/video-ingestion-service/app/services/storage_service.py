"""
Storage service for MinIO/S3 operations.
Handles video upload, download, and deletion from S3-compatible storage.
"""

import boto3
from botocore.exceptions import ClientError, BotoCoreError
from typing import BinaryIO, Optional
import logging
from datetime import datetime
import os

from ..config import settings

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Base exception for storage-related errors."""
    pass


class UploadError(StorageError):
    """Exception raised when upload fails."""
    pass


class DownloadError(StorageError):
    """Exception raised when download fails."""
    pass


class DeleteError(StorageError):
    """Exception raised when deletion fails."""
    pass


def get_s3_client():
    """
    Create and return S3 client configured for MinIO.
    
    Returns:
        boto3 S3 client instance
    
    Raises:
        StorageError: If client creation fails
    """
    try:
        s3_client = boto3.client(
            's3',
            endpoint_url=settings.S3_ENDPOINT,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
            use_ssl=settings.S3_USE_SSL
        )
        
        logger.debug(f"S3 client created: endpoint={settings.S3_ENDPOINT}")
        return s3_client
    
    except Exception as e:
        logger.error(f"Failed to create S3 client: {e}")
        raise StorageError(f"Failed to create S3 client: {e}")


def ensure_bucket_exists(s3_client, bucket_name: str) -> bool:
    """
    Ensure S3 bucket exists, create if it doesn't.
    
    Args:
        s3_client: boto3 S3 client
        bucket_name: Name of the bucket
    
    Returns:
        True if bucket exists or was created
    
    Raises:
        StorageError: If bucket creation fails
    """
    try:
        # Check if bucket exists
        s3_client.head_bucket(Bucket=bucket_name)
        logger.debug(f"Bucket exists: {bucket_name}")
        return True
    
    except ClientError as e:
        error_code = e.response['Error']['Code']
        
        if error_code == '404':
            # Bucket doesn't exist, create it
            try:
                s3_client.create_bucket(Bucket=bucket_name)
                logger.info(f"Bucket created: {bucket_name}")
                return True
            except ClientError as create_error:
                logger.error(f"Failed to create bucket {bucket_name}: {create_error}")
                raise StorageError(f"Failed to create bucket: {create_error}")
        else:
            logger.error(f"Error checking bucket {bucket_name}: {e}")
            raise StorageError(f"Error checking bucket: {e}")


def upload_video_to_s3(
    file_content: BinaryIO,
    storage_path: str,
    content_type: str = "video/mp4",
    metadata: Optional[dict] = None
) -> str:
    """
    Upload video file to S3/MinIO storage.
    
    Args:
        file_content: File-like object containing video data
        storage_path: S3 object key (path) for the video
        content_type: MIME type of the video
        metadata: Optional metadata dictionary
    
    Returns:
        S3 storage path (object key)
    
    Raises:
        UploadError: If upload fails
    """
    try:
        s3_client = get_s3_client()
        bucket_name = settings.S3_BUCKET_NAME
        
        # Ensure bucket exists
        ensure_bucket_exists(s3_client, bucket_name)
        
        # Prepare extra arguments
        extra_args = {
            'ContentType': content_type
        }
        
        if metadata:
            extra_args['Metadata'] = metadata
        
        # Upload file
        logger.info(f"Uploading video to S3: bucket={bucket_name}, key={storage_path}")
        
        s3_client.upload_fileobj(
            file_content,
            bucket_name,
            storage_path,
            ExtraArgs=extra_args
        )
        
        logger.info(f"Video uploaded successfully: {storage_path}")
        return storage_path
    
    except ClientError as e:
        logger.error(f"S3 upload failed: {e}")
        raise UploadError(f"Failed to upload video to S3: {e}")
    
    except BotoCoreError as e:
        logger.error(f"BotoCore error during upload: {e}")
        raise UploadError(f"BotoCore error during upload: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error during upload: {e}")
        raise UploadError(f"Unexpected error during upload: {e}")


def download_video_from_s3(storage_path: str, local_path: str) -> str:
    """
    Download video file from S3/MinIO storage.
    
    Args:
        storage_path: S3 object key (path) of the video
        local_path: Local file path to save the video
    
    Returns:
        Local file path where video was saved
    
    Raises:
        DownloadError: If download fails
    """
    try:
        s3_client = get_s3_client()
        bucket_name = settings.S3_BUCKET_NAME
        
        logger.info(f"Downloading video from S3: bucket={bucket_name}, key={storage_path}")
        
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        
        # Download file
        s3_client.download_file(bucket_name, storage_path, local_path)
        
        logger.info(f"Video downloaded successfully: {local_path}")
        return local_path
    
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == '404':
            logger.error(f"Video not found in S3: {storage_path}")
            raise DownloadError(f"Video not found in S3: {storage_path}")
        else:
            logger.error(f"S3 download failed: {e}")
            raise DownloadError(f"Failed to download video from S3: {e}")
    
    except BotoCoreError as e:
        logger.error(f"BotoCore error during download: {e}")
        raise DownloadError(f"BotoCore error during download: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error during download: {e}")
        raise DownloadError(f"Unexpected error during download: {e}")


def delete_video_from_s3(storage_path: str) -> bool:
    """
    Delete video file from S3/MinIO storage.
    
    Args:
        storage_path: S3 object key (path) of the video
    
    Returns:
        True if deletion was successful
    
    Raises:
        DeleteError: If deletion fails
    """
    try:
        s3_client = get_s3_client()
        bucket_name = settings.S3_BUCKET_NAME
        
        logger.info(f"Deleting video from S3: bucket={bucket_name}, key={storage_path}")
        
        # Delete object
        s3_client.delete_object(Bucket=bucket_name, Key=storage_path)
        
        logger.info(f"Video deleted successfully: {storage_path}")
        return True
    
    except ClientError as e:
        logger.error(f"S3 deletion failed: {e}")
        raise DeleteError(f"Failed to delete video from S3: {e}")
    
    except BotoCoreError as e:
        logger.error(f"BotoCore error during deletion: {e}")
        raise DeleteError(f"BotoCore error during deletion: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error during deletion: {e}")
        raise DeleteError(f"Unexpected error during deletion: {e}")


def get_video_url(storage_path: str, expiration: int = 3600) -> str:
    """
    Generate a presigned URL for video access.
    
    Args:
        storage_path: S3 object key (path) of the video
        expiration: URL expiration time in seconds (default: 1 hour)
    
    Returns:
        Presigned URL for video access
    
    Raises:
        StorageError: If URL generation fails
    """
    try:
        s3_client = get_s3_client()
        bucket_name = settings.S3_BUCKET_NAME
        
        logger.debug(f"Generating presigned URL: bucket={bucket_name}, key={storage_path}")
        
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket_name, 'Key': storage_path},
            ExpiresIn=expiration
        )
        
        logger.debug(f"Presigned URL generated: {storage_path}")
        return url
    
    except ClientError as e:
        logger.error(f"Failed to generate presigned URL: {e}")
        raise StorageError(f"Failed to generate presigned URL: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error generating presigned URL: {e}")
        raise StorageError(f"Unexpected error generating presigned URL: {e}")


def check_s3_health() -> dict:
    """
    Check S3/MinIO connection health.
    
    Returns:
        Dictionary with health status
    """
    try:
        s3_client = get_s3_client()
        bucket_name = settings.S3_BUCKET_NAME
        
        # Try to list objects (limit to 1)
        s3_client.list_objects_v2(Bucket=bucket_name, MaxKeys=1)
        
        return {
            "status": "healthy",
            "bucket": bucket_name,
            "endpoint": settings.S3_ENDPOINT
        }
    
    except Exception as e:
        logger.error(f"S3 health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }

