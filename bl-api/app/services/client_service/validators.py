"""
Validation utilities for client service.
"""
from datetime import datetime
from typing import Optional, Tuple
from bson import ObjectId
from fastapi import HTTPException


class ValidationError(HTTPException):
    """Custom exception for validation errors."""
    
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(status_code=status_code, detail=detail)


class ObjectIdValidator:
    """Validator for MongoDB ObjectIds."""
    
    @staticmethod
    def validate(object_id: str, field_name: str) -> ObjectId:
        """
        Validates and converts string to ObjectId.
        
        Args:
            object_id: String representation of ObjectId
            field_name: Name of the field for error messages
            
        Returns:
            Valid ObjectId
            
        Raises:
            ValidationError: If ObjectId is invalid
        """
        try:
            return ObjectId(object_id)
        except Exception:
            raise ValidationError(f"{field_name} inválido")


class DateValidator:
    """Validator for date strings."""
    
    @staticmethod
    def validate_date_string(date_string: str, field_name: str) -> datetime:
        """
        Validates and converts date string to datetime.
        
        Args:
            date_string: Date string in YYYY-MM-DD format
            field_name: Name of the field for error messages
            
        Returns:
            Valid datetime object
            
        Raises:
            ValidationError: If date format is invalid
        """
        try:
            return datetime.strptime(date_string, "%Y-%m-%d")
        except ValueError:
            raise ValidationError(f"{field_name} debe ser YYYY-MM-DD")
    
    @staticmethod
    def validate_date_range(start_date: str, end_date: str) -> Tuple[datetime, datetime]:
        """
        Validates a date range.
        
        Args:
            start_date: Start date string in YYYY-MM-DD format
            end_date: End date string in YYYY-MM-DD format
            
        Returns:
            Tuple of (start_datetime, end_datetime)
            
        Raises:
            ValidationError: If date format is invalid
        """
        start_dt = DateValidator.validate_date_string(start_date, "fecha_inicio")
        end_dt = DateValidator.validate_date_string(end_date, "fecha_fin")
        
        # Set end date to end of day
        end_dt = end_dt.replace(hour=23, minute=59, second=59)
        
        return start_dt, end_dt


class ClientValidator:
    """Validator for client-related operations."""
    
    @staticmethod
    def validate_client_exists(client_doc: Optional[dict], client_id: str) -> dict:
        """
        Validates that client exists.
        
        Args:
            client_doc: Client document from database
            client_id: Client ID for error messages
            
        Returns:
            Valid client document
            
        Raises:
            ValidationError: If client doesn't exist
        """
        if not client_doc:
            raise ValidationError("Cliente no encontrado", status_code=404)
        return client_doc
    
    @staticmethod
    def validate_agency_exists(agency_doc: Optional[dict], agency_id: str) -> dict:
        """
        Validates that agency exists for client.
        
        Args:
            agency_doc: Agency document from database
            agency_id: Agency ID for error messages
            
        Returns:
            Valid agency document
            
        Raises:
            ValidationError: If agency doesn't exist
        """
        if not agency_doc:
            raise ValidationError("Agencia no encontrada para el cliente especificado", status_code=404)
        return agency_doc
    
    @staticmethod
    def validate_point_exists(point_doc: Optional[dict], point_id: str) -> dict:
        """
        Validates that point exists for agency.
        
        Args:
            point_doc: Point document from database
            point_id: Point ID for error messages
            
        Returns:
            Valid point document
            
        Raises:
            ValidationError: If point doesn't exist
        """
        if not point_doc:
            raise ValidationError("Punto no encontrado para la agencia especificada", status_code=404)
        return point_doc
    
    @staticmethod
    def validate_recording_exists(recording_doc: Optional[dict], recording_id: str) -> dict:
        """
        Validates that recording exists for client.
        
        Args:
            recording_doc: Recording document from database
            recording_id: Recording ID for error messages
            
        Returns:
            Valid recording document
            
        Raises:
            ValidationError: If recording doesn't exist
        """
        if not recording_doc:
            raise ValidationError("Grabación no encontrada para el cliente", status_code=404)
        return recording_doc
    
    @staticmethod
    def validate_conversation_exists(conversation_doc: Optional[dict], conversation_id: str) -> dict:
        """
        Validates that conversation exists for client.
        
        Args:
            conversation_doc: Conversation document from database
            conversation_id: Conversation ID for error messages
            
        Returns:
            Valid conversation document
            
        Raises:
            ValidationError: If conversation doesn't exist
        """
        if not conversation_doc:
            raise ValidationError("Conversación no encontrada para el cliente", status_code=404)
        return conversation_doc
    
    @staticmethod
    def validate_analysis_exists(analysis_doc: Optional[dict], analysis_id: str) -> dict:
        """
        Validates that analysis exists for conversation.
        
        Args:
            analysis_doc: Analysis document from database
            analysis_id: Analysis ID for error messages
            
        Returns:
            Valid analysis document
            
        Raises:
            ValidationError: If analysis doesn't exist
        """
        if not analysis_doc:
            raise ValidationError("Análisis no encontrado para la conversación", status_code=404)
        return analysis_doc
