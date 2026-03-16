"""
Cliente MongoDB simplificado para MicIA Multimodal

Proporciona una conexión directa a MongoDB sin autenticación compleja para desarrollo local.
"""

import os
from typing import Optional
from pymongo import MongoClient
from pymongo.database import Database


# Configuración por defecto (sobreescribible con variables de entorno)
MONGO_URI = os.getenv("MONGO_URI", "mongodb://development:development@localhost:27017/development?authSource=admin")
MONGO_DB = os.getenv("MONGO_DB", "development")

# Cliente global
_mongo_client: Optional[MongoClient] = None
_mongo_db: Optional[Database] = None


def get_mongo_client() -> MongoClient:
    """
    Obtiene o crea una instancia del cliente de MongoDB.
    
    Returns:
        MongoClient: Instancia del cliente de MongoDB
    """
    global _mongo_client
    
    if _mongo_client is None:
        _mongo_client = MongoClient(MONGO_URI)
    
    return _mongo_client


def get_mongo_db() -> Database:
    """
    Obtiene o crea una instancia de la base de datos de MongoDB.
    
    Returns:
        Database: Instancia de la base de datos de MongoDB
    """
    global _mongo_db
    
    if _mongo_db is None:
        client = get_mongo_client()
        _mongo_db = client[MONGO_DB]
    
    return _mongo_db


def get_database() -> Database:
    """
    Alias compatible con routers async/sync que esperan `get_database`.
    """
    return get_mongo_db()


def close_mongo_connection():
    """
    Cierra la conexión con MongoDB.
    """
    global _mongo_client, _mongo_db
    
    if _mongo_client is not None:
        _mongo_client.close()
        _mongo_client = None
        _mongo_db = None


