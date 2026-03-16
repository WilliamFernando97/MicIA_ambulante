"""
Validation functions for video file uploads.
Validates file format, size, and MIME type.
"""

import os
import magic
import logging
from typing import BinaryIO, Optional

from ..config import settings

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Base exception for validation errors."""
    pass


class FileFormatError(ValidationError):
    """Exception raised when file format is invalid."""
    pass


class FileSizeError(ValidationError):
    """Exception raised when file size exceeds limit."""
    pass


class MimeTypeError(ValidationError):
    """Exception raised when MIME type is invalid."""
    pass


def validate_file_format(filename: str) -> bool:
    """
    Validate file format based on file extension.
    
    Args:
        filename: Name of the file to validate
    
    Returns:
        True if file format is valid
    
    Raises:
        FileFormatError: If file format is not allowed
    """
    try:
        # Extract file extension
        _, ext = os.path.splitext(filename)
        ext = ext.lower().lstrip('.')
        
        # Check if extension is in allowed formats
        if ext not in settings.VIDEO_ALLOWED_FORMATS:
            logger.warning(
                f"Invalid file format: {ext}. "
                f"Allowed formats: {settings.VIDEO_ALLOWED_FORMATS}"
            )
            raise FileFormatError(
                f"Invalid file format '.{ext}'. "
                f"Allowed formats: {', '.join(settings.VIDEO_ALLOWED_FORMATS)}"
            )
        
        logger.debug(f"File format validated: {ext}")
        return True
    
    except FileFormatError:
        raise
    except Exception as e:
        logger.error(f"Error validating file format: {e}")
        raise ValidationError(f"Failed to validate file format: {e}")


def validate_file_size(file_size: int, max_size: Optional[int] = None) -> bool:
    """
    Validate file size against maximum allowed size.
    
    Args:
        file_size: Size of the file in bytes
        max_size: Optional custom maximum size in bytes (defaults to settings)
    
    Returns:
        True if file size is valid
    
    Raises:
        FileSizeError: If file size exceeds maximum
    """
    try:
        max_size_bytes = max_size or settings.video_max_size_bytes
        
        if file_size > max_size_bytes:
            max_size_mb = max_size_bytes / (1024 * 1024)
            file_size_mb = file_size / (1024 * 1024)
            
            logger.warning(
                f"File size exceeds limit: {file_size_mb:.2f}MB > {max_size_mb:.2f}MB"
            )
            raise FileSizeError(
                f"File size ({file_size_mb:.2f}MB) exceeds maximum allowed size ({max_size_mb:.2f}MB)"
            )
        
        if file_size == 0:
            logger.warning("File size is zero")
            raise FileSizeError("File is empty (0 bytes)")
        
        logger.debug(f"File size validated: {file_size} bytes")
        return True
    
    except FileSizeError:
        raise
    except Exception as e:
        logger.error(f"Error validating file size: {e}")
        raise ValidationError(f"Failed to validate file size: {e}")


def validate_mime_type(file_content: bytes, filename: str) -> bool:
    """
    Validate MIME type of the file content.
    
    Args:
        file_content: First few bytes of the file for MIME type detection
        filename: Name of the file (for logging)
    
    Returns:
        True if MIME type is valid
    
    Raises:
        MimeTypeError: If MIME type is not allowed
    """
    try:
        # Detect MIME type from file content
        mime = magic.Magic(mime=True)
        detected_mime = mime.from_buffer(file_content)
        
        # Check if MIME type is in allowed list
        if detected_mime not in settings.VIDEO_ALLOWED_MIME_TYPES:
            logger.warning(
                f"Invalid MIME type for {filename}: {detected_mime}. "
                f"Allowed types: {settings.VIDEO_ALLOWED_MIME_TYPES}"
            )
            raise MimeTypeError(
                f"Invalid file type '{detected_mime}'. "
                f"Allowed types: {', '.join(settings.VIDEO_ALLOWED_MIME_TYPES)}"
            )
        
        logger.debug(f"MIME type validated for {filename}: {detected_mime}")
        return True
    
    except MimeTypeError:
        raise
    except Exception as e:
        logger.error(f"Error validating MIME type: {e}")
        raise ValidationError(f"Failed to validate MIME type: {e}")


def validate_video_file(
    filename: str,
    file_size: int,
    file_content: bytes
) -> bool:
    """
    Perform complete validation of video file.
    
    Args:
        filename: Name of the file
        file_size: Size of the file in bytes
        file_content: First few bytes of the file for MIME type detection
    
    Returns:
        True if all validations pass
    
    Raises:
        ValidationError: If any validation fails
    """
    try:
        logger.info(f"Validating video file: {filename} ({file_size} bytes)")
        
        # Validate file format
        validate_file_format(filename)
        
        # Validate file size
        validate_file_size(file_size)
        
        # Validate MIME type
        validate_mime_type(file_content, filename)
        
        logger.info(f"Video file validation successful: {filename}")
        return True
    
    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Unexpected error during video validation: {e}")
        raise ValidationError(f"Video validation failed: {e}")


def get_file_extension(filename: str) -> str:
    """
    Extract file extension from filename.
    
    Args:
        filename: Name of the file
    
    Returns:
        File extension without the dot (lowercase)
    """
    _, ext = os.path.splitext(filename)
    return ext.lower().lstrip('.')


def format_file_size(size_bytes: int) -> str:
    """
    Format file size in human-readable format.
    
    Args:
        size_bytes: File size in bytes
    
    Returns:
        Formatted file size string (e.g., "50.5 MB")
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"

