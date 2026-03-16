from typing import Any, Dict, List, Optional
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from fastapi import HTTPException
from app.services.auth_service.models import AuthorizedUser


class MongoDBManager:
    """
    Clase utilitaria para conectar a una base de datos MongoDB y realizar operaciones CRUD y de administración.
    """

    def __init__(self, authorized_user: AuthorizedUser):
        """
        Inicializa el gestor de MongoDB utilizando la información de conexión contenida en el objeto AuthorizedUser.

        Se espera que `authorized_user.client_info` contenga una lista en la clave "appResources" y que
        uno de los recursos tenga `"name": "MongoDB"`. Si no se encuentra, se lanza un HTTPException.

        :param authorized_user: Objeto AuthorizedUser con la información del cliente.
        """
        
		#Verifying Mongo service
        app_resources = authorized_user.client_info.get("appResources", [])
        mongo_resources = next((service for service in app_resources if service["name"] == "Mongo DB"), None)
        if not mongo_resources:
            raise HTTPException(status_code=404, detail="Mongo DB service not found")

        self.host: str = mongo_resources["ip"]
        self.port: int = mongo_resources["port"]
        self.username: Optional[str] = mongo_resources["user"]
        self.password: Optional[str] = mongo_resources["password"]
        self.db_name: str = mongo_resources["dbName"]
        self.auth_source: str = mongo_resources["dbName"]

        # Construir la URI de conexión si se proporcionan credenciales; de lo contrario, conexión sin autenticación.
        if self.username and self.password:
            uri = f"mongodb://{self.username}:{self.password}@{self.host}:{self.port}/?authSource={self.auth_source}"
            self.client = MongoClient(uri)
        else:
            self.client = MongoClient(host=self.host, port=self.port)

        # Seleccionar la base de datos
        self.db: Database = self.client[self.db_name]

    def create_collection(self, collection_name: str) -> Collection:
        """
        Crea una nueva colección en la base de datos actual si no existe.
        
        :param collection_name: Nombre de la colección a crear.
        :return: Objeto Collection de pymongo.
        """
        if collection_name in self.db.list_collection_names():
            return self.db[collection_name]
        else:
            return self.db.create_collection(collection_name)

    def get_collection(self, collection_name: str) -> Collection:
        """
        Obtiene una colección existente por su nombre.
        
        :param collection_name: Nombre de la colección a recuperar.
        :return: Objeto Collection de pymongo.
        """
        return self.db[collection_name]

    def insert_document(self, collection_name: str, document: Dict[str, Any]) -> Any:
        """
        Inserta un documento en una colección.
        
        :param collection_name: Nombre de la colección destino.
        :param document: Diccionario que representa el documento a insertar.
        :return: ID del documento insertado.
        """
        collection = self.get_collection(collection_name)
        result = collection.insert_one(document)
        return result.inserted_id

    def insert_documents(self, collection_name: str, documents: List[Dict[str, Any]]) -> List[Any]:
        """
        Inserta múltiples documentos en una colección.
        
        :param collection_name: Nombre de la colección destino.
        :param documents: Lista de diccionarios representando los documentos a insertar.
        :return: Lista de IDs de los documentos insertados.
        """
        collection = self.get_collection(collection_name)
        result = collection.insert_many(documents)
        return result.inserted_ids

    def find_documents(
        self,
        collection_name: str,
        query: Optional[Dict[str, Any]] = None,
        projection: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Busca documentos en una colección basándose en un filtro.
        
        :param collection_name: Nombre de la colección destino.
        :param query: Diccionario que especifica el filtro para los documentos (por defecto {}).
        :param projection: Diccionario que especifica qué campos incluir o excluir.
        :return: Lista de documentos encontrados.
        """
        if query is None:
            query = {}
        collection = self.get_collection(collection_name)
        cursor = collection.find(query, projection)
        return list(cursor)

    def find_one(
        self,
        collection_name: str,
        query: Optional[Dict[str, Any]] = None,
        projection: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Busca un único documento en una colección basándose en un filtro.
        
        :param collection_name: Nombre de la colección destino.
        :param query: Diccionario que especifica el filtro para el documento (por defecto {}).
        :param projection: Diccionario que especifica qué campos incluir o excluir.
        :return: El primer documento encontrado o None si no hay coincidencias.
        """
        if query is None:
            query = {}
        collection = self.get_collection(collection_name)
        return collection.find_one(query, projection)

    def count_documents(
        self,
        collection_name: str,
        query: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Cuenta la cantidad de documentos en una colección que cumplen con un filtro.
        
        :param collection_name: Nombre de la colección destino.
        :param query: Diccionario que especifica el filtro (por defecto {}).
        :return: Número de documentos que coinciden con el filtro.
        """
        if query is None:
            query = {}
        collection = self.get_collection(collection_name)
        return collection.count_documents(query)

    def aggregate_documents(
        self,
        collection_name: str,
        pipeline: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Ejecuta una pipeline de agregación en una colección.
        
        :param collection_name: Nombre de la colección destino.
        :param pipeline: Lista de etapas de agregación.
        :return: Lista de documentos resultantes de la agregación.
        """
        collection = self.get_collection(collection_name)
        cursor = collection.aggregate(pipeline)
        return list(cursor)

    def update_documents(
        self,
        collection_name: str,
        filter_query: Dict[str, Any],
        update_data: Dict[str, Any],
        many: bool = False
    ) -> Dict[str, Any]:
        """
        Actualiza uno o varios documentos que cumplan con el filtro especificado.
        
        :param collection_name: Nombre de la colección destino.
        :param filter_query: Diccionario que especifica el filtro para los documentos a actualizar.
        :param update_data: Diccionario que especifica la operación de actualización (ej. {"$set": {...}}).
        :param many: Si es True, actualiza todos los documentos que coincidan; si es False, solo el primero.
        :return: Resultado bruto de la operación de actualización.
        """
        collection = self.get_collection(collection_name)
        if many:
            result = collection.update_many(filter_query, update_data)
        else:
            result = collection.update_one(filter_query, update_data)
        return {
            "matched_count": result.matched_count,
            "modified_count": result.modified_count,
            "acknowledged": result.acknowledged
        }

    def upsert_document(
        self,
        collection_name: str,
        filter_query: Dict[str, Any],
        update_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Actualiza un documento que cumpla con 'filter_query' o inserta uno nuevo si no se encuentra (upsert).
        
        :param collection_name: Nombre de la colección destino.
        :param filter_query: Diccionario que especifica el filtro para los documentos a actualizar.
        :param update_data: Diccionario que especifica la operación de actualización (ej. {"$set": {...}}).
        :return: Resultado bruto de la operación de upsert (matched_count, modified_count, upserted_id, etc.).
        """
        collection = self.get_collection(collection_name)
        result = collection.update_one(filter_query, update_data, upsert=True)
        return {
            "matched_count": result.matched_count,
            "modified_count": result.modified_count,
            "upserted_id": result.upserted_id,
            "acknowledged": result.acknowledged
        }

    def delete_documents(
        self,
        collection_name: str,
        filter_query: Dict[str, Any],
        many: bool = False
    ) -> Dict[str, Any]:
        """
        Elimina uno o varios documentos que cumplan con el filtro especificado.
        
        :param collection_name: Nombre de la colección destino.
        :param filter_query: Diccionario que especifica el filtro para los documentos a eliminar.
        :param many: Si es True, elimina todos los documentos que coincidan; si es False, solo el primero.
        :return: Resultado bruto de la operación de eliminación.
        """
        collection = self.get_collection(collection_name)
        if many:
            result = collection.delete_many(filter_query)
        else:
            result = collection.delete_one(filter_query)
        return {
            "deleted_count": result.deleted_count,
            "acknowledged": result.acknowledged
        }

    def rename_collection(self, old_name: str, new_name: str) -> Collection:
        """
        Renombra una colección existente.
        
        :param old_name: Nombre actual de la colección.
        :param new_name: Nuevo nombre para la colección.
        :return: Objeto Collection de la colección renombrada.
        """
        if old_name not in self.db.list_collection_names():
            raise HTTPException(status_code=404, detail=f"La colección {old_name} no existe")
        self.db[old_name].rename(new_name)
        return self.db[new_name]

    def list_collections(self) -> List[str]:
        """
        Lista los nombres de todas las colecciones en la base de datos.
        
        :return: Lista de nombres de colecciones.
        """
        return self.db.list_collection_names()

    def drop_collection(self, collection_name: str):
        """
        Elimina permanentemente una colección y todos sus documentos.
        
        :param collection_name: Nombre de la colección a eliminar.
        """
        if collection_name not in self.db.list_collection_names():
            raise HTTPException(status_code=404, detail=f"La colección {collection_name} no existe")
        self.db.drop_collection(collection_name)

    def drop_database(self):
        """
        Elimina permanentemente la base de datos completa.
        """
        self.client.drop_database(self.db_name)

    def close_connection(self):
        """
        Cierra la conexión con MongoDB.
        """
        self.client.close()
