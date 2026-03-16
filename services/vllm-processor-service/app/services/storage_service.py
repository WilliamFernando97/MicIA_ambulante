"""
Storage service for MinIO/S3 operations in VLLM Processor Service.
Handles video download from S3 for processing.
"""

import boto3
from botocore.exceptions import ClientError, BotoCoreError
import logging
import os

from ..config import settings

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Base exception for storage-related errors."""
    pass


class DownloadError(StorageError):
    """Exception raised when download fails."""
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

