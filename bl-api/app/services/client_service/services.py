"""
Business logic services for client service.
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from bson import ObjectId
from pymongo.database import Database

from .database import ClientRepository
from .validators import ObjectIdValidator, DateValidator, ClientValidator
from .aggregations import AggregationBuilder, FilterBuilder
from .formatters import ResponseFormatter, DashboardFormatter, SemanticFormatter

logger = logging.getLogger(__name__)


class ClientService:
    """Service for client-related operations."""
    
    def __init__(self, db: Database):
        self.repository = ClientRepository(db)
    
    def get_client_data(self, client_id: str) -> Dict[str, str]:
        """
        Retrieves client data by ID.
        
        Args:
            client_id: Client UUID
            
        Returns:
            Formatted client data
            
        Raises:
            ValidationError: If client not found
        """
        client_doc = self.repository.get_client_by_uuid(
            client_id, 
            {"_id": 0, "password": 0}
        )
        ClientValidator.validate_client_exists(client_doc, client_id)
        return ResponseFormatter.format_client(client_doc)
    
    def get_agencies(self, client_id: str) -> List[Dict[str, str]]:
        """
        Retrieves agencies for a client.
        
        Args:
            client_id: Client UUID
            
        Returns:
            List of formatted agency data
            
        Raises:
            ValidationError: If client not found
        """
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        agencies_cursor = self.repository.get_agencies_by_client_id(
            client_doc["_id"],
            {"_id": 1, "nombre": 1}
        )
        
        return [ResponseFormatter.format_agency(agency) for agency in agencies_cursor]
    
    def get_points_by_agency(self, agencia_id: str, client_id: str) -> List[Dict[str, str]]:
        """
        Retrieves points for an agency.
        
        Args:
            agencia_id: Agency ID
            client_id: Client UUID
            
        Returns:
            List of formatted point data
            
        Raises:
            ValidationError: If client or agency not found
        """
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        agency_oid = ObjectIdValidator.validate(agencia_id, "agencia_id")
        
        # Verify agency belongs to client
        agency_doc = self.repository.db.agencies.find_one(
            {"_id": agency_oid, "clientId": client_doc["_id"]},
            {"_id": 1}
        )
        ClientValidator.validate_agency_exists(agency_doc, agencia_id)
        
        points_cursor = self.repository.get_points_by_agency_id(
            agency_oid,
            {"_id": 1, "nombre": 1}
        )
        
        return [ResponseFormatter.format_point(point) for point in points_cursor]
    
    def get_microphones_by_point(
        self, 
        agencia_id: str, 
        punto_id: str, 
        client_id: str
    ) -> List[Dict[str, Any]]:
        """
        Retrieves microphones for a point.
        
        Args:
            agencia_id: Agency ID
            punto_id: Point ID
            client_id: Client UUID
            
        Returns:
            List of formatted microphone data
            
        Raises:
            ValidationError: If client, agency, or point not found
        """
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        agency_oid = ObjectIdValidator.validate(agencia_id, "agencia_id")
        point_oid = ObjectIdValidator.validate(punto_id, "punto_id")
        
        # Verify agency belongs to client
        agency_doc = self.repository.db.agencies.find_one(
            {"_id": agency_oid, "clientId": client_doc["_id"]},
            {"_id": 1}
        )
        ClientValidator.validate_agency_exists(agency_doc, agencia_id)
        
        # Verify point belongs to agency
        point_doc = self.repository.db.points.find_one(
            {"_id": point_oid, "agencyId": agency_oid},
            {"_id": 1}
        )
        ClientValidator.validate_point_exists(point_doc, punto_id)
        
        mics_cursor = self.repository.get_microphones_by_point_id(
            point_oid,
            {"_id": 1, "serialNumber": 1, "model": 1, "status": 1}
        )
        
        return [ResponseFormatter.format_microphone(mic) for mic in mics_cursor]
    
    def get_recordings_by_point(self, punto_id: str, client_id: str) -> List[Dict[str, Any]]:
        """
        Retrieves recordings for a point.
        
        Args:
            punto_id: Point ID
            client_id: Client UUID
            
        Returns:
            List of formatted recording data
            
        Raises:
            ValidationError: If client or point not found
        """
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        point_oid = ObjectIdValidator.validate(punto_id, "punto_id")
        
        # Verify point belongs to client
        point_doc = self.repository.db.points.find_one(
            {"_id": point_oid, "clientId": client_doc["_id"]},
            {"_id": 1}
        )
        ClientValidator.validate_point_exists(point_doc, punto_id)
        
        recordings_cursor = self.repository.get_recordings_by_point_id(
            point_oid,
            {"_id": 1, "recordedAt": 1, "duration_seconds": 1}
        )
        
        recordings = []
        for recording in recordings_cursor:
            num_transcriptions = self.repository.count_conversations_by_recording_id(recording["_id"])
            recordings.append(ResponseFormatter.format_recording(recording, num_transcriptions))
        
        return recordings
    
    def get_conversations_by_recording(
        self, 
        grabacion_id: str, 
        client_id: str
    ) -> List[Dict[str, Any]]:
        """
        Retrieves conversations for a recording.
        
        Args:
            grabacion_id: Recording ID
            client_id: Client UUID
            
        Returns:
            List of formatted conversation data
            
        Raises:
            ValidationError: If client or recording not found
        """
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        recording_oid = ObjectIdValidator.validate(grabacion_id, "grabacion_id")
        
        # Verify recording belongs to client
        recording_doc = self.repository.db.recordings.find_one(
            {"_id": recording_oid, "clientId": client_doc["_id"]},
            {"_id": 1}
        )
        ClientValidator.validate_recording_exists(recording_doc, grabacion_id)
        
        conversations_cursor = self.repository.get_conversations_by_recording_id(
            recording_oid,
            {
                "_id": 1,
                "conversationNumber": 1,
                "startTime": 1,
                "endTime": 1,
                "cedula": 1,
                "createdAt": 1,
            }
        )
        
        return [ResponseFormatter.format_conversation(conv) for conv in conversations_cursor]
    
    def get_analysis_by_conversation(
        self, 
        conversacion_id: str, 
        client_id: str
    ) -> Dict[str, Any]:
        """
        Retrieves analysis for a conversation.
        
        Args:
            conversacion_id: Conversation ID
            client_id: Client UUID
            
        Returns:
            Formatted analysis data
            
        Raises:
            ValidationError: If client, conversation, or analysis not found
        """
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        conversation_oid = ObjectIdValidator.validate(conversacion_id, "conversacion_id")
        
        # Verify conversation belongs to client
        conversation_doc = self.repository.db.conversations.find_one(
            {"_id": conversation_oid, "clientId": client_doc["_id"]},
            {"_id": 1}
        )
        ClientValidator.validate_conversation_exists(conversation_doc, conversacion_id)
        
        # Get analysis
        analysis = self.repository.get_analysis_by_conversation_id(
            conversation_oid,
            {"_id": 0}  # Exclude analysis _id for cleaner response
        )
        ClientValidator.validate_analysis_exists(analysis, conversacion_id)
        
        return ResponseFormatter.convert_objectids_to_strings(analysis)


class TranscriptionService:
    """Service for transcription-related operations."""
    
    def __init__(self, db: Database):
        self.repository = ClientRepository(db)
    
    def get_transcriptions(
        self,
        client_id: str,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Retrieves transcriptions with filtering and pagination.
        
        Args:
            client_id: Client UUID
            agencia_id: Optional agency ID filter
            punto_id: Optional point ID filter
            microphone_id: Optional microphone ID filter
            fecha_inicio: Optional start date filter
            fecha_fin: Optional end date filter
            limit: Number of results to return
            offset: Number of results to skip
            
        Returns:
            Paginated transcriptions response
            
        Raises:
            ValidationError: If validation fails
        """
        # Validate client
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        # Validate optional ObjectIds
        agency_oid = ObjectIdValidator.validate(agencia_id, "agencia_id") if agencia_id else None
        point_oid = ObjectIdValidator.validate(punto_id, "punto_id") if punto_id else None
        microphone_oid = ObjectIdValidator.validate(microphone_id, "microphone_id") if microphone_id else None
        
        # Validate dates
        start_date = DateValidator.validate_date_string(fecha_inicio, "fecha_inicio") if fecha_inicio else None
        end_date = None
        if fecha_fin:
            end_date = DateValidator.validate_date_string(fecha_fin, "fecha_fin")
            end_date = end_date.replace(hour=23, minute=59, second=59)
        
        # Build filter
        match_filter = FilterBuilder.build_transcriptions_filter(
            client_doc["_id"],
            str(agency_oid) if agency_oid else None,
            str(point_oid) if point_oid else None,
            str(microphone_oid) if microphone_oid else None,
            start_date,
            end_date,
            operador,
            coordinador
        )
        
        # Build and execute pipeline
        pipeline = AggregationBuilder.build_transcriptions_pipeline(match_filter, limit, offset)
        result = list(self.repository.aggregate_conversations(pipeline))
        
        conversations_data = result[0]["data"] if result else []
        total_count = result[0]["total"][0]["count"] if result and result[0]["total"] else 0
        
        # Format transcriptions
        transcripciones = [
            ResponseFormatter.format_transcription(conv) 
            for conv in conversations_data
        ]
        
        return {
            "cliente_id": client_id,
            "total": total_count,
            "limit": limit,
            "offset": offset,
            "transcripciones": transcripciones
        }
