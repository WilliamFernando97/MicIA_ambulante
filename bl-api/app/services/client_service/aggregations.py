"""
MongoDB aggregation pipelines for client service.
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
from bson import ObjectId


class AggregationBuilder:
    """Builder for MongoDB aggregation pipelines."""
    
    @staticmethod
    def build_transcriptions_pipeline(
        match_filter: Dict[str, Any],
        limit: int,
        offset: int
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for transcriptions listing.
        
        Args:
            match_filter: MongoDB match filter
            limit: Number of results to return
            offset: Number of results to skip
            
        Returns:
            Aggregation pipeline
        """
        return [
            {"$match": match_filter},
            {"$lookup": {
                "from": "recordings",
                "localField": "recordingId",
                "foreignField": "_id",
                "as": "recording"
            }},
            {"$unwind": "$recording"},
            {"$lookup": {
                "from": "agencies",
                "localField": "agencyId",
                "foreignField": "_id",
                "as": "agency"
            }},
            {"$unwind": "$agency"},
            {"$lookup": {
                "from": "points",
                "localField": "pointId",
                "foreignField": "_id",
                "as": "point"
            }},
            {"$unwind": "$point"},
            {"$lookup": {
                "from": "analyses",
                "localField": "_id",
                "foreignField": "conversationId",
                "as": "analysis"
            }},
            {"$sort": {"analyzedAt": -1}},  # ✅ CORREGIDO
            {"$facet": {
                "data": [
                    {"$skip": offset},
                    {"$limit": limit}
                ],
                "total": [
                    {"$count": "count"}
                ]
            }}
        ]
    
    @staticmethod
    def build_dashboard_general_pipeline(
        match_filter: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for general dashboard.
        
        Args:
            match_filter: MongoDB match filter
            
        Returns:
            Aggregation pipeline
        """
        return [
            {"$match": match_filter},
            {"$lookup": {
                "from": "recordings",
                "localField": "recordingId",
                "foreignField": "_id",
                "as": "recording"
            }},
            {"$unwind": "$recording"},
            {"$addFields": {
                "duracion_horas": {"$divide": ["$recording.duracion", 3600]}
            }},
            {"$group": {
                "_id": {
                    "agencyId": "$agencyId",
                    "pointId": "$pointId",
                    "microphoneId": "$microphoneId",
                    "año": {"$year": "$analyzedAt"},  # ✅ CORREGIDO
                    "mes": {"$month": "$analyzedAt"},  # ✅ CORREGIDO
                    "dia": {"$dayOfMonth": "$analyzedAt"}  # ✅ CORREGIDO
                },
                "total_horas_grabacion": {"$sum": "$duracion_horas"},
                "total_transcripciones": {"$sum": 1}
            }},
            {"$lookup": {
                "from": "agencies",
                "localField": "_id.agencyId",
                "foreignField": "_id",
                "as": "agency"
            }},
            {"$unwind": "$agency"},
            {"$lookup": {
                "from": "points",
                "localField": "_id.pointId",
                "foreignField": "_id",
                "as": "point"
            }},
            {"$unwind": "$point"},
            {"$lookup": {
                "from": "microphones",
                "localField": "_id.microphoneId",
                "foreignField": "_id",
                "as": "microphone"
            }},
            {"$unwind": "$microphone"},
            {"$sort": {"_id.año": 1, "_id.mes": 1, "_id.dia": 1}}
        ]
    
    @staticmethod
    def build_dashboard_flexible_pipeline(
        match_filter: Dict[str, Any],
        group_fields: Dict[str, Any],
        include_agencies: bool,
        include_points: bool,
        include_microphones: bool
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for flexible dashboard.
        
        Args:
            match_filter: MongoDB match filter
            group_fields: Fields to group by
            include_agencies: Whether to include agency lookup
            include_points: Whether to include point lookup
            include_microphones: Whether to include microphone lookup
            
        Returns:
            Aggregation pipeline
        """
        pipeline = [
            {"$match": match_filter},
            {"$lookup": {
                "from": "recordings",
                "localField": "recordingId",
                "foreignField": "_id",
                "as": "recording"
            }},
            {"$unwind": "$recording"},
            {"$addFields": {
                "duracion_horas": {"$divide": ["$recording.duracion", 3600]}
            }},
            {"$group": {
                "_id": group_fields,
                "total_horas_grabacion": {"$sum": "$duracion_horas"},
                "total_transcripciones": {"$sum": 1}
            }}
        ]
        
        # Add lookups based on what's included
        if include_agencies and "agencyId" in group_fields:
            pipeline.extend([
                {"$lookup": {
                    "from": "agencies",
                    "localField": "_id.agencyId",
                    "foreignField": "_id",
                    "as": "agency"
                }},
                {"$unwind": "$agency"}
            ])
        
        if include_points and "pointId" in group_fields:
            pipeline.extend([
                {"$lookup": {
                    "from": "points",
                    "localField": "_id.pointId",
                    "foreignField": "_id",
                    "as": "point"
                }},
                {"$unwind": "$point"}
            ])
        
        if include_microphones and "microphoneId" in group_fields:
            pipeline.extend([
                {"$lookup": {
                    "from": "microphones",
                    "localField": "_id.microphoneId",
                    "foreignField": "_id",
                    "as": "microphone"
                }},
                {"$unwind": "$microphone"}
            ])
        
        # Add sorting if temporal fields are present
        sort_fields = {}
        if "año" in group_fields:
            sort_fields["_id.año"] = 1
            sort_fields["_id.mes"] = 1
        if "dia" in group_fields:
            sort_fields["_id.dia"] = 1
        
        if sort_fields:
            pipeline.append({"$sort": sort_fields})
        
        return pipeline
    
    @staticmethod
    def build_semantic_dashboard_pipeline(
        match_filter: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for semantic dashboard.
        
        Args:
            match_filter: MongoDB match filter
            
        Returns:
            Aggregation pipeline
        """
        return [
            {"$match": match_filter},
            {"$lookup": {
                "from": "agencies",
                "localField": "agencyId",
                "foreignField": "_id",
                "as": "agency"
            }},
            {"$unwind": "$agency"},
            {"$lookup": {
                "from": "points",
                "localField": "pointId",
                "foreignField": "_id",
                "as": "point"
            }},
            {"$unwind": "$point"},
            {"$sort": {"año": -1, "mes": -1, "dia": -1, "hora": -1}}
        ]
    
    @staticmethod
    def build_kpi_volumen_conversaciones_pipeline(
        client_oid: ObjectId,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for KPI 1: Volumen de Conversaciones.
        
        Args:
            client_oid: Client ObjectId
            start_date: Start datetime
            end_date: End datetime
            
        Returns:
            Aggregation pipeline
        """
        return [
            {
                "$match": {
                    "clientId": client_oid,
                    "analyzedAt": {"$gte": start_date, "$lte": end_date}
                }
            },
            {
                "$count": "total"
            }
        ]
    
    @staticmethod
    def build_kpi_mayor_producto_venta_perdida_pipeline(
        client_oid: ObjectId,
        start_date: datetime,
        end_date: datetime,
        limit: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for KPI 2: Mayor Producto Venta Perdida (Farmamia).
        
        Extrae los productos más frecuentes asociados a ventas perdidas.
        
        Args:
            client_oid: Client ObjectId
            start_date: Start datetime
            end_date: End datetime
            limit: Number of top products to return (default 3)
            
        Returns:
            Aggregation pipeline
        """
        return [
            {
                "$match": {
                    "clientId": client_oid,
                    "analyzedAt": {"$gte": start_date, "$lte": end_date},
                    "sale_consultation.tipo_interaccion.venta_perdida": True  # ✅ CORREGIDO path
                }
            },
            {
                "$unwind": {
                    "path": "$no_purchase_reason.no_compra.product_refs",  # ✅ CORREGIDO path
                    "preserveNullAndEmptyArrays": False
                }
            },
            {
                "$group": {
                    "_id": "$no_purchase_reason.no_compra.product_refs",  # ✅ CORREGIDO: agrupa por referencia del producto
                    "count": {"$sum": 1}
                }
            },
            {
                "$sort": {"count": -1}
            },
            {
                "$limit": limit
            }
        ]
    
    @staticmethod
    def build_kpi_sentimiento_general_cliente_pipeline(
        client_oid: ObjectId,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for KPI 3: Sentimiento General del Cliente (Farmamia).
        
        Agrupa conversaciones por sentimiento predominante del cliente.
        
        Args:
            client_oid: Client ObjectId
            start_date: Start datetime
            end_date: End datetime
            
        Returns:
            Aggregation pipeline
        """
        return [
            {
                "$match": {
                    "clientId": client_oid,
                    "analyzedAt": {"$gte": start_date, "$lte": end_date}
                }
            },
            {
                "$group": {
                    "_id": "$sentimientos_speakers.sentimiento_cliente.sentimiento",  # ✅ CORREGIDO: sentimientos_speakers
                    "count": {"$sum": 1}
                }
            },
            {
                "$sort": {"count": -1}
            }
        ]
    
    @staticmethod
    def build_kpi_promedio_media_protocolo_pipeline(
        client_oid: ObjectId,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Builds aggregation pipeline for KPI 4: Promedio Media Protocolo (Farmamia).
        
        Calcula el promedio del score final de protocolo (0-100).
        También obtiene los promedios de cada parámetro individual.
        
        Args:
            client_oid: Client ObjectId
            start_date: Start datetime
            end_date: End datetime
            
        Returns:
            Aggregation pipeline
        """
        return [
            {
                "$match": {
                    "clientId": client_oid,
                    "analyzedAt": {"$gte": start_date, "$lte": end_date},
                    "protocolo.score_final": {"$exists": True}
                }
            },
            {
                "$group": {
                    "_id": None,
                    "promedio_score_final": {"$avg": "$protocolo.score_final"},
                    "total_conversaciones": {"$sum": 1}
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "promedio_score_final": 1,
                    "total_conversaciones": 1
                }
            }
        ]


class FilterBuilder:
    """Builder for MongoDB filters."""
    
    @staticmethod
    def build_transcriptions_filter(
        client_id: ObjectId,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        fecha_inicio: Optional[datetime] = None,
        fecha_fin: Optional[datetime] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Builds filter for transcriptions query.
        
        Args:
            client_id: Client's ObjectId
            agencia_id: Optional agency ID
            punto_id: Optional point ID
            microphone_id: Optional microphone ID
            fecha_inicio: Optional start date
            fecha_fin: Optional end date
            
        Returns:
            MongoDB filter
        """
        match_filter = {"clientId": client_id}
        
        if agencia_id:
            match_filter["agencyId"] = ObjectId(agencia_id)
        
        if punto_id:
            match_filter["pointId"] = ObjectId(punto_id)
        
        if microphone_id:
            match_filter["microphoneId"] = ObjectId(microphone_id)
        
        if fecha_inicio or fecha_fin:
            date_filter = {}
            if fecha_inicio:
                date_filter["$gte"] = fecha_inicio
            if fecha_fin:
                date_filter["$lte"] = fecha_fin
            match_filter["createdAt"] = date_filter  # Campo correcto en conversations
        
        if operador:
            match_filter["operador"] = operador
        
        if coordinador:
            match_filter["coordinador"] = coordinador
        
        return match_filter
    
    @staticmethod
    def build_dashboard_filter(
        client_id: ObjectId,
        start_date: datetime,
        end_date: datetime,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None,
        use_created_at: bool = False
    ) -> Dict[str, Any]:
        """
        Builds filter for dashboard queries.
        
        Args:
            client_id: Client's ObjectId
            start_date: Start date
            end_date: End date
            agencia_id: Optional agency ID
            punto_id: Optional point ID
            microphone_id: Optional microphone ID
            use_created_at: If True, uses createdAt instead of analyzedAt (for conversations collection)
            
        Returns:
            MongoDB filter
        """
        date_field = "createdAt" if use_created_at else "analyzedAt"
        match_filter = {
            "clientId": client_id,
            date_field: {"$gte": start_date, "$lte": end_date}
        }
        
        if agencia_id:
            match_filter["agencyId"] = ObjectId(agencia_id)
        
        if punto_id:
            match_filter["pointId"] = ObjectId(punto_id)
        
        if microphone_id:
            match_filter["microphoneId"] = ObjectId(microphone_id)
        
        if operador:
            match_filter["operador"] = operador
        
        if coordinador:
            match_filter["coordinador"] = coordinador
        
        return match_filter
    
    @staticmethod
    def build_semantic_filter(
        client_id: ObjectId,
        start_date: datetime,
        end_date: datetime,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None,
        categoria: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Builds filter for semantic dashboard queries.
        
        Args:
            client_id: Client's ObjectId
            start_date: Start date
            end_date: End date
            agencia_id: Optional agency ID
            punto_id: Optional point ID
            microphone_id: Optional microphone ID
            categoria: Optional search category
            
        Returns:
            MongoDB filter
        """
        match_filter = {"clientId": client_id}
        
        # Date filter using year/month/day fields
        date_conditions = []
        
        if start_date.year == end_date.year:
            date_conditions.append({"año": start_date.year})
        else:
            date_conditions.append({"año": {"$gte": start_date.year, "$lte": end_date.year}})
        
        if start_date.year == end_date.year:
            if start_date.month == end_date.month:
                date_conditions.append({"mes": start_date.month})
                if start_date.day == end_date.day:
                    date_conditions.append({"dia": start_date.day})
                else:
                    date_conditions.append({"dia": {"$gte": start_date.day, "$lte": end_date.day}})
            else:
                date_conditions.append({"mes": {"$gte": start_date.month, "$lte": end_date.month}})
        
        match_filter["$and"] = date_conditions
        
        # Optional filters
        if agencia_id:
            match_filter["agencyId"] = ObjectId(agencia_id)
        
        if punto_id:
            match_filter["pointId"] = ObjectId(punto_id)
        
        if microphone_id:
            match_filter["microphoneId"] = ObjectId(microphone_id)
        
        if operador:
            match_filter["operador"] = operador
        
        if coordinador:
            match_filter["coordinador"] = coordinador
        
        # Category search filter
        if categoria:
            search_regex = {"$regex": categoria, "$options": "i"}
            match_filter["$or"] = [
                {"empresa": search_regex},
                {"login": search_regex},
                {"caja": search_regex},
                {"numeroSerie": search_regex},
                {"archivo": search_regex},
                {"productos.contexto_general": search_regex},
                {"productos.intencion_principal": search_regex},
                {"productos.productos_mencionados.frase_exacta": search_regex},
                {"productos.productos_mencionados.producto_inferido": search_regex},
                {"productos.productos_mencionados.contexto": search_regex},
                {"resolucion_problemas.problemas_identificados.descripcion": search_regex},
                {"resolucion_problemas.problemas_identificados.categoria": search_regex},
                {"resolucion_problemas.problemas_identificados.solucion_aplicada": search_regex},
                {"resolucion_problemas.resumen.satisfaccion_general": search_regex},
                {"protocolo.detalle.saludo_inicial.evidencia": search_regex},
                {"protocolo.detalle.verificacion_identidad.evidencia": search_regex},
                {"protocolo.detalle.despedida_formal.evidencia": search_regex},
                {"protocolo.observaciones": search_regex},
                {"predisposicion.justificacion": search_regex},
                {"predisposicion.aspectos_positivos": search_regex},
                {"predisposicion.aspectos_negativos": search_regex},
                {"predisposicion.frases_clave": search_regex},
                {"empatia.justificacion": search_regex},
                {"empatia.aspectos_positivos": search_regex},
                {"empatia.aspectos_negativos": search_regex},
                {"empatia.frases_clave": search_regex},
                {"keywords_satisfaccion.keywords_insatisfaccion": search_regex},
                {"keywords_satisfaccion.keywords_satisfaccion": search_regex},
                {"evolucion_sentimiento.tendencia_general": search_regex},
                {"evolucion_sentimiento.evolucion_sentimiento.inicio.descripcion": search_regex},
                {"evolucion_sentimiento.evolucion_sentimiento.medio.descripcion": search_regex},
                {"evolucion_sentimiento.evolucion_sentimiento.final.descripcion": search_regex},
                {"sentimientos_speakers.cliente.sentimiento_predominante": search_regex},
                {"sentimientos_speakers.cliente.emociones_detectadas": search_regex},
                {"sentimientos_speakers.cliente.frases_clave": search_regex},
                {"sentimientos_speakers.agente.sentimiento_predominante": search_regex},
                {"sentimientos_speakers.agente.emociones_detectadas": search_regex},
                {"sentimientos_speakers.agente.frases_clave": search_regex},
                {"cancelacion_retencion.intento_cancelacion.motivos_cancelacion": search_regex},
                {"cancelacion_retencion.esfuerzo_retencion.estrategias_utilizadas": search_regex},
                {"cancelacion_retencion.resultado.razon_decision": search_regex}
            ]
        
        return match_filter