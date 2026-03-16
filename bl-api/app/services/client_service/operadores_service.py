"""
Servicio para gestión de operadores.
"""
from typing import List, Dict, Any, Optional
from pymongo.database import Database
from bson import ObjectId


class OperadoresService:
    """Servicio para operaciones con operadores."""
    
    def __init__(self, db: Database):
        self.db = db
        self.collection = db.operadores
    
    def get_all_operadores(
        self,
        client_id: str,
        coordinador: Optional[str] = None,
        estado: str = "activo",
        search: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Obtiene lista de operadores con filtros opcionales.
        
        Args:
            client_id: UUID del cliente
            coordinador: Filtrar por coordinador específico
            estado: Filtrar por estado (activo/inactivo/todos)
            search: Búsqueda por nombre (text search)
            
        Returns:
            Lista de operadores
        """
        # Obtener ObjectId del cliente
        from bson import ObjectId
        from .database import ClientRepository
        
        repo = ClientRepository(self.db)
        client_doc = repo.get_client_by_uuid(client_id, {"_id": 1})
        if not client_doc:
            return []
        
        client_oid = client_doc["_id"]
        
        # Construir query
        query = {"clientId": client_oid}
        
        # Filtro por coordinador
        if coordinador:
            query["coordinador"] = coordinador
        
        # Filtro por estado
        if estado and estado != "todos":
            # El campo es 'activo' (boolean), no 'estado'
            query["activo"] = (estado == "activo")
        
        # Búsqueda por texto
        if search:
            query["nombre"] = {"$regex": search, "$options": "i"}
        
        # Ejecutar query
        operadores = list(self.collection.find(query).sort("nombre", 1))
        
        # Formatear respuesta
        return [
            {
                "id": str(op["_id"]),
                "nombre": op.get("nombre", "Sin nombre"),
                "nombre_original": op.get("nombre_original"),
                "coordinador": op.get("coordinador", "Sin coordinador"),
                "estado": "activo" if op.get("activo", True) else "inactivo"
            }
            for op in operadores
        ]
    
    def get_coordinadores_list(self) -> List[Dict[str, Any]]:
        """
        Obtiene lista de coordinadores con sus operadores.
        
        Returns:
            Lista de coordinadores con estadísticas
        """
        pipeline = [
            {
                "$match": {"estado": "activo"}
            },
            {
                "$group": {
                    "_id": "$coordinador",
                    "total_operadores": {"$sum": 1},
                    "operadores": {"$push": "$nombre"}
                }
            },
            {
                "$sort": {"total_operadores": -1}
            }
        ]
        
        result = list(self.collection.aggregate(pipeline))
        
        return [
            {
                "coordinador": item["_id"],
                "total_operadores": item["total_operadores"],
                "operadores": sorted(item["operadores"])
            }
            for item in result
        ]
    
    def get_operadores_stats(self) -> Dict[str, Any]:
        """
        Obtiene estadísticas generales de operadores.
        
        Returns:
            Diccionario con estadísticas
        """
        # Total de operadores
        total = self.collection.count_documents({})
        
        # Operadores activos/inactivos
        activos = self.collection.count_documents({"estado": "activo"})
        inactivos = self.collection.count_documents({"estado": "inactivo"})
        
        # Total de coordinadores
        coordinadores = self.collection.distinct("coordinador")
        
        # Distribución por coordinador
        pipeline = [
            {
                "$group": {
                    "_id": "$coordinador",
                    "count": {"$sum": 1}
                }
            },
            {
                "$sort": {"count": -1}
            }
        ]
        
        distribucion = {
            item["_id"]: item["count"]
            for item in self.collection.aggregate(pipeline)
        }
        
        return {
            "total_operadores": total,
            "total_coordinadores": len(coordinadores),
            "operadores_activos": activos,
            "operadores_inactivos": inactivos,
            "distribucion_por_coordinador": distribucion
        }
    
    def get_operador_by_id(self, operador_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un operador específico por ID.
        
        Args:
            operador_id: ID del operador (ObjectId)
            
        Returns:
            Datos del operador o None
        """
        try:
            operador = self.collection.find_one({"_id": ObjectId(operador_id)})
            
            if operador:
                return {
                    "id": str(operador["_id"]),
                    "nombre": operador.get("nombre", "Sin nombre"),
                    "coordinador": operador.get("coordinador", "Sin coordinador"),
                    "estado": "activo" if operador.get("activo", True) else "inactivo"
                }
            
            return None
            
        except Exception:
            return None
    
    def get_operador_by_nombre(self, nombre: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un operador por su nombre (original o normalizado).
        
        Args:
            nombre: Nombre del operador
            
        Returns:
            Datos del operador o None
        """
        # Buscar por nombre exacto (normalizado o original)
        operador = self.collection.find_one({"nombre": nombre})
        
        if operador:
            return {
                "id": str(operador["_id"]),
                "nombre": operador.get("nombre", "Sin nombre"),
                "coordinador": operador.get("coordinador", "Sin coordinador"),
                "estado": "activo" if operador.get("activo", True) else "inactivo"
            }
        
        return None
    
    def validate_operador_nombre(self, nombre: str) -> bool:
        """
        Valida si un nombre de operador existe en la base de datos.
        
        Args:
            nombre: Nombre del operador a validar
            
        Returns:
            True si existe, False en caso contrario
        """
        return self.collection.count_documents({"nombre": nombre}) > 0
    
    def validate_coordinador_nombre(self, coordinador: str) -> bool:
        """
        Valida si un coordinador existe en la base de datos.
        
        Args:
            coordinador: Nombre del coordinador a validar
            
        Returns:
            True si existe, False en caso contrario
        """
        return self.collection.count_documents({"coordinador": coordinador}) > 0
    
    # ========================================================================
    # MÉTODOS NUEVOS: FILTROS DINÁMICOS DESDE ANALYSES
    # ========================================================================
    
    def get_coordinadores_from_analyses(
        self,
        client_id: str,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Obtiene coordinadores que tienen datos REALES en analyses.
        
        A diferencia de get_coordinadores_list() que consulta la colección
        maestra 'operadores', este método consulta 'analyses' para mostrar
        SOLO coordinadores con datos en el período especificado.
        
        Args:
            client_id: UUID del cliente
            fecha_inicio: Fecha inicio YYYY-MM-DD (opcional)
            fecha_fin: Fecha fin YYYY-MM-DD (opcional)
        
        Returns:
            Lista de coordinadores con sus operadores (formato compatible con CoordinadorResponse)
        """
        from datetime import datetime
        from .database import ClientRepository
        
        # Obtener ObjectId del cliente
        repo = ClientRepository(self.db)
        client_doc = repo.get_client_by_uuid(client_id, {"_id": 1})
        if not client_doc:
            return []
        
        client_oid = client_doc["_id"]
        
        # Construir query base
        match_query = {"clientId": client_oid}
        
        # Agregar filtro de fecha si se proporciona
        if fecha_inicio and fecha_fin:
            try:
                start_date = datetime.strptime(fecha_inicio, "%Y-%m-%d")
                end_date = datetime.strptime(fecha_fin, "%Y-%m-%d")
                match_query["analyzedAt"] = {"$gte": start_date, "$lte": end_date}
            except ValueError:
                pass  # Si hay error en el formato, ignorar filtro de fecha
        
        # Agregación para obtener coordinadores con sus operadores
        pipeline = [
            {"$match": match_query},
            {
                "$group": {
                    "_id": "$coordinador",
                    "operadores": {"$addToSet": "$operador"}
                }
            },
            {
                "$project": {
                    "coordinador": "$_id",
                    "operadores": {"$filter": {"input": "$operadores", "as": "op", "cond": {"$ne": ["$$op", None]}}},
                    "total_operadores": {"$size": {"$filter": {"input": "$operadores", "as": "op", "cond": {"$ne": ["$$op", None]}}}}
                }
            },
            {"$sort": {"total_operadores": -1}}
        ]
        
        result = list(self.db.analyses.aggregate(pipeline))
        
        return [
            {
                "coordinador": item["coordinador"] if item["coordinador"] else "Sin coordinador",
                "total_operadores": item["total_operadores"],
                "operadores": sorted([op for op in item["operadores"] if op])
            }
            for item in result
            if item["coordinador"]  # Filtrar coordinadores None/vacíos
        ]
    
    def get_operadores_from_analyses(
        self,
        client_id: str,
        coordinador: Optional[str] = None,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Obtiene operadores que tienen datos REALES en analyses.
        
        A diferencia de get_all_operadores() que consulta la colección
        maestra 'operadores', este método consulta 'analyses' para mostrar
        SOLO operadores con datos en el período especificado.
        
        Enriquece los datos con información de la colección 'operadores' si existe.
        
        Args:
            client_id: UUID del cliente
            coordinador: Filtrar por coordinador específico (opcional)
            fecha_inicio: Fecha inicio YYYY-MM-DD (opcional)
            fecha_fin: Fecha fin YYYY-MM-DD (opcional)
        
        Returns:
            Lista de operadores (formato compatible con OperadorResponse)
        """
        from datetime import datetime
        from .database import ClientRepository
        
        # Obtener ObjectId del cliente
        repo = ClientRepository(self.db)
        client_doc = repo.get_client_by_uuid(client_id, {"_id": 1})
        if not client_doc:
            return []
        
        client_oid = client_doc["_id"]
        
        # Construir query base
        match_query = {"clientId": client_oid}
        
        # Agregar filtro de coordinador
        if coordinador:
            match_query["coordinador"] = coordinador
        
        # Agregar filtro de fecha
        if fecha_inicio and fecha_fin:
            try:
                start_date = datetime.strptime(fecha_inicio, "%Y-%m-%d")
                end_date = datetime.strptime(fecha_fin, "%Y-%m-%d")
                match_query["analyzedAt"] = {"$gte": start_date, "$lte": end_date}
            except ValueError:
                pass
        
        # Agregación para obtener operadores únicos con su coordinador
        pipeline = [
            {"$match": match_query},
            {
                "$group": {
                    "_id": "$operador",
                    "coordinador": {"$first": "$coordinador"}
                }
            },
            {"$match": {"_id": {"$ne": None}}},  # Filtrar operadores None
            {"$sort": {"_id": 1}}
        ]
        
        result = list(self.db.analyses.aggregate(pipeline))
        
        # Enriquecer con datos de la colección 'operadores' si existen
        operadores_formatted = []
        for item in result:
            operador_nombre = item["_id"]
            coordinador_nombre = item["coordinador"]
            
            # Intentar obtener datos completos de la colección maestra
            operador_doc = self.collection.find_one({"nombre": operador_nombre})
            
            if operador_doc:
                # Si existe en la colección maestra, usar esos datos
                operadores_formatted.append({
                    "id": str(operador_doc["_id"]),
                    "nombre": operador_doc.get("nombre", operador_nombre),
                    "nombre_original": operador_doc.get("nombre_original"),
                    "coordinador": operador_doc.get("coordinador", coordinador_nombre or "Sin coordinador"),
                    "estado": "activo" if operador_doc.get("activo", True) else "inactivo"
                })
            else:
                # Si NO existe, usar datos de analyses con ID sintético
                operadores_formatted.append({
                    "id": f"analyses_{abs(hash(operador_nombre)) % 1000000}",
                    "nombre": operador_nombre,
                    "nombre_original": operador_nombre,
                    "coordinador": coordinador_nombre or "Sin coordinador",
                    "estado": "activo"
                })
        
        return operadores_formatted

