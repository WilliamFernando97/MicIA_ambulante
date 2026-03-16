"""
Database connection and operations for client service.
"""
import logging
from typing import Optional, Dict, Any
from pymongo import MongoClient
from pymongo.database import Database
from fastapi import HTTPException
from app.services.auth_service.models import AuthorizedUser

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages MongoDB connections and operations for client service."""
    
    def __init__(self):
        self._client: Optional[MongoClient] = None
        self._db: Optional[Database] = None
    
    def connect(self, authorized_user: AuthorizedUser) -> Database:
        """
        Establishes connection to MongoDB using user's credentials.
        
        Args:
            authorized_user: Authenticated user with client info
            
        Returns:
            Database instance
            
        Raises:
            HTTPException: If MongoDB resource is not configured
        """
        try:
            logger.info(f"[connect] Obteniendo client_info de authorized_user...")
            client_info = authorized_user.client_info
            logger.info(f"[connect] client_info obtenido: {client_info.keys() if isinstance(client_info, dict) else type(client_info)}")
            
            app_resources = client_info.get("appResources", [])
            logger.info(f"[connect] appResources encontrados: {len(app_resources)} recursos")
            
            if app_resources:
                resource_names = [res.get("name") for res in app_resources]
                logger.info(f"[connect] Nombres de recursos: {resource_names}")
            
            mongo_resource = next(
                (res for res in app_resources if res["name"] == "Mongo DB"),
                None
            )
            
            if not mongo_resource:
                logger.error(f"[connect] MongoDB resource NO encontrado en appResources")
                raise HTTPException(status_code=500, detail="MongoDB resource not configured")
            
            logger.info(f"[connect] Mongo resource encontrado: host={mongo_resource.get('host')}, dbName={mongo_resource.get('dbName')}")
            
            mongo_uri = (
                f"mongodb://{mongo_resource['user']}:{mongo_resource['password']}@"
                f"{mongo_resource['host']}/{mongo_resource['dbName']}?authSource={mongo_resource['dbName']}"
            )
            
            logger.info(f"[connect] Connecting to MongoDB: {mongo_resource['host']}/{mongo_resource['dbName']}")
            
            self._client = MongoClient(mongo_uri)
            self._db = self._client[mongo_resource['dbName']]
            
            logger.info(f"[connect] Conexión exitosa a MongoDB")
            return self._db
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"[connect] Error inesperado al conectar: {str(e)}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Error al conectar a MongoDB: {str(e)}")
    
    def close(self):
        """Closes the MongoDB connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


class ClientRepository:
    """Repository for client-related database operations."""
    
    def __init__(self, db: Database):
        self.db = db
    
    def get_client_by_uuid(self, client_uuid: str, projection: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Retrieves a client by UUID.
        
        Args:
            client_uuid: Client's UUID
            projection: Fields to include/exclude
            
        Returns:
            Client document or None if not found
        """
        return self.db.clients.find_one({"userUUID": client_uuid}, projection)
    
    def get_agencies_by_client_id(self, client_id: Any, projection: Optional[Dict[str, Any]] = None):
        """
        Retrieves agencies for a given client ID.
        
        Args:
            client_id: Client's ObjectId
            projection: Fields to include/exclude
            
        Returns:
            Cursor with agency documents
        """
        return self.db.agencies.find({"clientId": client_id}, projection)
    
    def get_points_by_agency_id(self, agency_id: Any, projection: Optional[Dict[str, Any]] = None):
        """
        Retrieves points for a given agency ID.
        
        Args:
            agency_id: Agency's ObjectId
            projection: Fields to include/exclude
            
        Returns:
            Cursor with point documents
        """
        return self.db.points.find({"agencyId": agency_id}, projection)
    
    def get_microphones_by_point_id(self, point_id: Any, projection: Optional[Dict[str, Any]] = None):
        """
        Retrieves microphones for a given point ID.
        
        Args:
            point_id: Point's ObjectId
            projection: Fields to include/exclude
            
        Returns:
            Cursor with microphone documents
        """
        return self.db.microphones.find({"pointId": point_id}, projection)
    
    def get_recordings_by_point_id(self, point_id: Any, projection: Optional[Dict[str, Any]] = None):
        """
        Retrieves recordings for a given point ID.
        
        Args:
            point_id: Point's ObjectId
            projection: Fields to include/exclude
            
        Returns:
            Cursor with recording documents
        """
        return self.db.recordings.find({"pointId": point_id}, projection)
    
    def get_conversations_by_recording_id(self, recording_id: Any, projection: Optional[Dict[str, Any]] = None):
        """
        Retrieves conversations for a given recording ID.
        
        Args:
            recording_id: Recording's ObjectId
            projection: Fields to include/exclude
            
        Returns:
            Cursor with conversation documents
        """
        return self.db.conversations.find({"recordingId": recording_id}, projection)
    
    def get_analysis_by_conversation_id(self, conversation_id: Any, projection: Optional[Dict[str, Any]] = None):
        """
        Retrieves analysis for a given conversation ID.
        
        Args:
            conversation_id: Conversation's ObjectId
            projection: Fields to include/exclude
            
        Returns:
            Analysis document or None if not found
        """
        return self.db.analyses.find_one({"conversationId": conversation_id}, projection)
    
    def count_conversations_by_recording_id(self, recording_id: Any) -> int:
        """
        Counts conversations for a given recording ID.
        
        Args:
            recording_id: Recording's ObjectId
            
        Returns:
            Number of conversations
        """
        return self.db.conversations.count_documents({"recordingId": recording_id})
    
    def aggregate_conversations(self, pipeline: list):
        """
        Executes aggregation pipeline on conversations collection.
        
        Args:
            pipeline: MongoDB aggregation pipeline
            
        Returns:
            Aggregation cursor
        """
        return self.db.conversations.aggregate(pipeline)
    
    def aggregate_analyses(self, pipeline: list):
        """
        Executes aggregation pipeline on analyses collection.
        
        Args:
            pipeline: MongoDB aggregation pipeline
            
        Returns:
            Aggregation cursor
        """
        return self.db.analyses.aggregate(pipeline)
