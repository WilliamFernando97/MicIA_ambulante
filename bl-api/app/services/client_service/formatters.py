"""
Response formatters for client service.
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
from bson import ObjectId


class ResponseFormatter:
    """Formats database responses for API consumption."""
    
    @staticmethod
    def format_client(client_doc: Dict[str, Any]) -> Dict[str, str]:
        """
        Formats client document for API response.
        
        Args:
            client_doc: Client document from database
            
        Returns:
            Formatted client response
        """
        return {
            "cliente_id": client_doc.get("username", client_doc.get("_id", "unknown")),
            "nombre": client_doc.get("name", "Unknown")
        }
    
    @staticmethod
    def format_agency(agency_doc: Dict[str, Any]) -> Dict[str, str]:
        """
        Formats agency document for API response.
        
        Args:
            agency_doc: Agency document from database
            
        Returns:
            Formatted agency response
        """
        return {
            "agencia_id": str(agency_doc["_id"]),
            "nombre": agency_doc.get("nombre", "Unknown")
        }
    
    @staticmethod
    def format_point(point_doc: Dict[str, Any]) -> Dict[str, str]:
        """
        Formats point document for API response.
        
        Args:
            point_doc: Point document from database
            
        Returns:
            Formatted point response
        """
        return {
            "punto_id": str(point_doc["_id"]),
            "nombre": point_doc.get("nombre", "Unknown")
        }
    
    @staticmethod
    def format_microphone(microphone_doc: Dict[str, Any]) -> Dict[str, Any]:
        """
        Formats microphone document for API response.
        
        Args:
            microphone_doc: Microphone document from database
            
        Returns:
            Formatted microphone response
        """
        return {
            "microphone_id": str(microphone_doc["_id"]),
            "serialNumber": microphone_doc.get("serialNumber"),
            "model": microphone_doc.get("model"),
            "status": microphone_doc.get("status")
        }
    
    @staticmethod
    def format_recording(recording_doc: Dict[str, Any], num_transcriptions: int) -> Dict[str, Any]:
        """
        Formats recording document for API response.
        
        Args:
            recording_doc: Recording document from database
            num_transcriptions: Number of transcriptions for this recording
            
        Returns:
            Formatted recording response
        """
        return {
            "grabacion_id": str(recording_doc["_id"]),
            "fecha": recording_doc["recordedAt"].strftime("%Y-%m-%d"),
            "duracion_min": int(round(recording_doc.get("duration_seconds", 0) / 60)),
            "numero_transcripciones": num_transcriptions
        }
    
    @staticmethod
    def format_conversation(conversation_doc: Dict[str, Any]) -> Dict[str, Any]:
        """
        Formats conversation document for API response.
        
        Args:
            conversation_doc: Conversation document from database
            
        Returns:
            Formatted conversation response
        """
        return {
            "transcripcion_id": str(conversation_doc["_id"]),
            "numero_conversacion": conversation_doc.get("conversationNumber"),
            "inicio_segundos": conversation_doc.get("startTime"),
            "fin_segundos": conversation_doc.get("endTime"),
            "cedula": conversation_doc.get("cedula"),
            "fecha_creacion": (
                conversation_doc.get("createdAt").strftime("%Y-%m-%d %H:%M:%S")
                if conversation_doc.get("createdAt") else None
            )
        }
    
    @staticmethod
    def format_transcription(conversation_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Formats aggregated conversation data for transcription response - Farmamia.
        
        Args:
            conversation_data: Aggregated conversation document with joins
            
        Returns:
            Formatted transcription response with Farmamia-specific fields
        """
        analysis = conversation_data.get("analysis", [{}])[0] if conversation_data.get("analysis") else {}
        
        # Extract sentiment and scores for Farmamia
        sentimiento_cliente = "neutral"
        score_protocolo = 0.0
        productos_clave = []
        
        if analysis:
            # Client sentiment (Farmamia structure)
            sentimientos = analysis.get("sentimientos", {})
            sentimiento_cliente_data = sentimientos.get("sentimiento_cliente", {})
            sentimiento_cliente = sentimiento_cliente_data.get("sentimiento", "neutral")
            
            # Protocol score (replaces cordiality for Farmamia)
            protocolo = analysis.get("protocolo", {})
            score_protocolo = float(protocolo.get("score_final", 0))
            
            # Product keywords (SKUs/productos farmacéuticos)
            disponibilidad_productos = analysis.get("disponibilidad_productos", {})
            productos_solicitados = disponibilidad_productos.get("productos_solicitados", [])
            for producto in productos_solicitados:
                if isinstance(producto, dict):
                    nombre = producto.get("nombre_producto", producto.get("sku", ""))
                elif isinstance(producto, str):
                    nombre = producto
                else:
                    continue
                if nombre:
                    productos_clave.append(nombre)
        
        # Calculate duration
        duracion_segundos = int((
            conversation_data.get("endTime", 0) - conversation_data.get("startTime", 0)
        ))
        
        return {
            "transcripcion_id": str(conversation_data["_id"]),
            "grabacion_id": str(conversation_data["recordingId"]),
            "microphone_id": str(conversation_data["microphoneId"]),
            "agencia": conversation_data["agency"].get("nombre", "Unknown"),
            "punto": conversation_data["point"].get("nombre", "Unknown"),
            "fecha": conversation_data["createdAt"].strftime("%Y-%m-%d"),
            "hora": conversation_data["createdAt"].strftime("%H:%M"),
            "palabras_clave": productos_clave,  # NETLIFE compatible name
            "texto": conversation_data.get("transcripcion", f"Conversación #{conversation_data.get('conversationNumber', 1)}"),
            "duracion_segundos": duracion_segundos,
            "sentimiento_cliente": sentimiento_cliente,
            "score_cordialidad_asesor": score_protocolo,  # NETLIFE compatible name
            "operador": analysis.get("farmaceutico", analysis.get("speaker_farmaceutico", "NO IDENTIFICADO")) if analysis else "NO IDENTIFICADO",  # NETLIFE compatible name
            "coordinador": analysis.get("coordinador", analysis.get("supervisor", "NO IDENTIFICADO")) if analysis else "NO IDENTIFICADO"
        }
    
    @staticmethod
    def convert_objectids_to_strings(obj: Any) -> Any:
        """
        Recursively converts ObjectIds to strings for JSON serialization.
        
        Args:
            obj: Object that may contain ObjectIds
            
        Returns:
            Object with ObjectIds converted to strings
        """
        if isinstance(obj, ObjectId):
            return str(obj)
        elif isinstance(obj, dict):
            return {k: ResponseFormatter.convert_objectids_to_strings(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [ResponseFormatter.convert_objectids_to_strings(item) for item in obj]
        else:
            return obj


class DashboardFormatter:
    """Formats dashboard responses."""
    
    @staticmethod
    def format_day_stats(fecha_dia: str, nombre_dia: str, horas: float, transcripciones: int) -> Dict[str, Any]:
        """
        Formats daily statistics.
        
        Args:
            fecha_dia: Date in YYYY-MM-DD format
            nombre_dia: Day name
            horas: Hours of recording
            transcripciones: Number of transcriptions
            
        Returns:
            Formatted day statistics
        """
        return {
            "fecha": fecha_dia,
            "nombre_dia": nombre_dia,
            "horas_grabacion": round(horas, 1),
            "transcripciones": transcripciones
        }
    
    @staticmethod
    def format_month_stats(mes_key: str, mes_nombre: str, horas: float, transcripciones: int) -> Dict[str, Any]:
        """
        Formats monthly statistics.
        
        Args:
            mes_key: Month key in YYYY-MM format
            mes_nombre: Month name
            horas: Hours of recording
            transcripciones: Number of transcriptions
            
        Returns:
            Formatted month statistics
        """
        return {
            "mes": mes_key,
            "nombre_mes": mes_nombre,
            "resumen": {
                "total_horas_grabacion": round(horas, 1),
                "total_transcripciones": transcripciones
            },
            "dias": {}
        }
    
    @staticmethod
    def get_month_name(year: int, month: int) -> str:
        """
        Gets month name in Spanish.
        
        Args:
            year: Year
            month: Month number
            
        Returns:
            Month name in lowercase Spanish
        """
        return datetime(year, month, 1).strftime("%B").lower()
    
    @staticmethod
    def get_day_name(year: int, month: int, day: int) -> str:
        """
        Gets day name in Spanish.
        
        Args:
            year: Year
            month: Month number
            day: Day number
            
        Returns:
            Day name in lowercase Spanish
        """
        return datetime(year, month, day).strftime("%A").lower()
    
    @staticmethod
    def convert_dict_to_sorted_list(data_dict: Dict[str, Any], sort_key: str = "fecha") -> List[Dict[str, Any]]:
        """
        Converts dictionary to sorted list.
        
        Args:
            data_dict: Dictionary to convert
            sort_key: Key to sort by
            
        Returns:
            Sorted list of values
        """
        return sorted(data_dict.values(), key=lambda x: x.get(sort_key, ""))


class SemanticFormatter:
    """Formats semantic dashboard responses."""
    
    @staticmethod
    def format_conversation_detail(doc: Dict[str, Any]) -> Dict[str, Any]:
        """
        Formats conversation detail for semantic dashboard - Farmamia.
        
        Args:
            doc: Analysis document with joins
            
        Returns:
            Formatted conversation detail with Farmamia-specific fields
        """
        # Extract protocol compliance score (0-100)
        protocolo = doc.get("protocolo", {})
        protocolo_score = protocolo.get("score_final", 0)
        
        # Extract sentiment from Farmamia structure
        sentimientos = doc.get("sentimientos", {})
        sentimiento_cliente_data = sentimientos.get("sentimiento_cliente", {})
        sentimiento_farmaceutico_data = sentimientos.get("sentimiento_farmaceutico", {})
        
        # Extract products (SKUs/productos farmacéuticos)
        disponibilidad_productos = doc.get("disponibilidad_productos", {})
        productos_solicitados = disponibilidad_productos.get("productos_solicitados", [])
        productos_nombres = []
        for producto in productos_solicitados:
            if isinstance(producto, dict):
                nombre = producto.get("nombre_producto", producto.get("sku", ""))
                if nombre:
                    productos_nombres.append(nombre)
            elif isinstance(producto, str):
                productos_nombres.append(producto)
        
        # Extract interaction type
        tipo_interaccion = doc.get("tipo_interaccion", {})
        tipo = tipo_interaccion.get("tipo", "indeterminado")
        
        # Extract need resolution
        resolucion_necesidades = doc.get("resolucion_necesidades", {})
        necesidad_resuelta = resolucion_necesidades.get("necesidad_resuelta", False)
        
        return {
            "analysis_id": str(doc["_id"]),
            "conversation_id": str(doc["conversationId"]),
            "empresa": doc.get("empresa", "N/A"),
            "agencia": doc["agency"].get("nombre", "Unknown"),
            "punto": doc["point"].get("nombre", "Unknown"),
            "fecha": f"{doc['año']}-{doc['mes']:02d}-{doc['dia']:02d}",
            "hora": doc.get("hora", "N/A"),
            "archivo": doc.get("archivo", "N/A"),
            "cedula": doc.get("cedula"),
            "farmaceutico": doc.get("farmaceutico", doc.get("speaker_farmaceutico", "NO IDENTIFICADO")),
            "scores": {
                "protocolo": protocolo_score,
                "score_global": protocolo.get("score_global", 0),
                "score_penalizaciones": protocolo.get("score_penalizaciones", 0)
            },
            "sentimientos": {
                "cliente": sentimiento_cliente_data.get("sentimiento", "neutral"),
                "farmaceutico": sentimiento_farmaceutico_data.get("sentimiento", "neutral")
            },
            "productos_solicitados": productos_nombres,
            "tipo_interaccion": tipo,
            "necesidad_resuelta": necesidad_resuelta,
            "venta_perdida": doc.get("venta_perdida", {}).get("es_venta_perdida", False),
            "cross_selling_efectivo": doc.get("cross_selling", {}).get("efectividad", False)
        }
    
    @staticmethod
    def calculate_average_score(docs: List[Dict[str, Any]], field_path: str) -> float:
        """
        Calculates average score from documents.
        
        Args:
            docs: List of documents
            field_path: Dot-separated path to score field
            
        Returns:
            Average score rounded to 2 decimals
        """
        if not docs:
            return 0.0
        
        total = 0.0
        for doc in docs:
            value = doc
            for key in field_path.split('.'):
                value = value.get(key, {}) if isinstance(value, dict) else 0
            total += float(value) if isinstance(value, (int, float)) else 0
        
        return round(total / len(docs), 2)
    
    @staticmethod
    def count_field_values(docs: List[Dict[str, Any]], field_path: str) -> Dict[str, int]:
        """
        Counts occurrences of field values.
        
        Args:
            docs: List of documents
            field_path: Dot-separated path to field
            
        Returns:
            Dictionary with value counts
        """
        counts = {}
        for doc in docs:
            value = doc
            for key in field_path.split('.'):
                value = value.get(key, {}) if isinstance(value, dict) else ""
            
            if value and isinstance(value, str):
                counts[value] = counts.get(value, 0) + 1
        
        return counts
