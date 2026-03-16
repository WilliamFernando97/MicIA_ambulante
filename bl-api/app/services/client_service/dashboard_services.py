"""
Dashboard services for client service.
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from pymongo.database import Database
from bson import ObjectId

from .database import ClientRepository
from .validators import DateValidator, ClientValidator, ObjectIdValidator
from .aggregations import AggregationBuilder, FilterBuilder
from .formatters import DashboardFormatter, SemanticFormatter

logger = logging.getLogger(__name__)


class DashboardService:
    """Service for dashboard operations."""
    
    def __init__(self, db: Database):
        self.repository = ClientRepository(db)
    
    def get_general_dashboard(
        self,
        client_id: str,
        fecha_inicio: str,
        fecha_fin: str,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gets general dashboard with hierarchical breakdown.
        
        Args:
            client_id: Client UUID
            fecha_inicio: Start date in YYYY-MM-DD format
            fecha_fin: End date in YYYY-MM-DD format
            agencia_id: Optional agency ID filter
            punto_id: Optional point ID filter
            microphone_id: Optional microphone ID filter
            
        Returns:
            Hierarchical dashboard data
        """
        # Validate client
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        # Validate dates
        start_date, end_date = DateValidator.validate_date_range(fecha_inicio, fecha_fin)
        
        # Validate optional ObjectIds
        agency_oid = ObjectIdValidator.validate(agencia_id, "agencia_id") if agencia_id else None
        point_oid = ObjectIdValidator.validate(punto_id, "punto_id") if punto_id else None
        microphone_oid = ObjectIdValidator.validate(microphone_id, "microphone_id") if microphone_id else None
        
        # Build filter
        match_filter = FilterBuilder.build_dashboard_filter(
            client_doc["_id"],
            start_date,
            end_date,
            str(agency_oid) if agency_oid else None,
            str(point_oid) if point_oid else None,
            str(microphone_oid) if microphone_oid else None,
            operador,
            coordinador
        )
        
        # Execute aggregation
        pipeline = AggregationBuilder.build_dashboard_general_pipeline(match_filter)
        stats = list(self.repository.aggregate_conversations(pipeline))
        
        # Build hierarchical response
        response = self._build_hierarchical_response(client_doc, stats, client_id)

        # Note: Removed attaching of encrypted conversations at day level

        return response
    
    def get_flexible_dashboard(
        self,
        client_id: str,
        fecha_inicio: str,
        fecha_fin: str,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None,
        include_agencies: bool = True,
        include_points: bool = True,
        include_microphones: bool = True,
        include_months: bool = True,
        include_days: bool = True
    ) -> Dict[str, Any]:
        """
        Gets flexible dashboard with configurable detail levels.
        
        Args:
            client_id: Client UUID
            fecha_inicio: Start date in YYYY-MM-DD format
            fecha_fin: End date in YYYY-MM-DD format
            agencia_id: Optional agency ID filter
            punto_id: Optional point ID filter
            microphone_id: Optional microphone ID filter
            include_agencies: Whether to include agencies level
            include_points: Whether to include points level
            include_microphones: Whether to include microphones level
            include_months: Whether to include monthly breakdown
            include_days: Whether to include daily breakdown
            
        Returns:
            Flexible dashboard data
        """
        # Validate client
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        # Validate dates
        start_date, end_date = DateValidator.validate_date_range(fecha_inicio, fecha_fin)
        
        # Validate optional ObjectIds
        agency_oid = ObjectIdValidator.validate(agencia_id, "agencia_id") if agencia_id else None
        point_oid = ObjectIdValidator.validate(punto_id, "punto_id") if punto_id else None
        microphone_oid = ObjectIdValidator.validate(microphone_id, "microphone_id") if microphone_id else None
        
        # Build filter (use createdAt for conversations collection)
        match_filter = FilterBuilder.build_dashboard_filter(
            client_doc["_id"],
            start_date,
            end_date,
            str(agency_oid) if agency_oid else None,
            str(point_oid) if point_oid else None,
            str(microphone_oid) if microphone_oid else None,
            operador,
            coordinador,
            use_created_at=True  # ✅ Use createdAt for conversations
        )
        
        # Build group fields based on inclusion flags
        group_fields = {"clientId": "$clientId"}
        if include_agencies:
            group_fields["agencyId"] = "$agencyId"
        if include_points:
            group_fields["pointId"] = "$pointId"
        if include_microphones:
            group_fields["microphoneId"] = "$microphoneId"
        if include_months or include_days:
            group_fields["año"] = {"$year": "$createdAt"}
            group_fields["mes"] = {"$month": "$createdAt"}
        if include_days:
            group_fields["dia"] = {"$dayOfMonth": "$createdAt"}
        
        # Execute aggregation
        pipeline = AggregationBuilder.build_dashboard_flexible_pipeline(
            match_filter,
            group_fields,
            include_agencies,
            include_points,
            include_microphones
        )
        stats = list(self.repository.aggregate_conversations(pipeline))
        
        # Build flexible response using original implementation logic
        response_data = {
            "cliente_id": client_id,
            "nombre": client_doc.get("name", "Unknown"),
            "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
        }
        
        # Initialize structures based on inclusion flags
        if include_agencies:
            response_data["agencias"] = {}
        if include_months:
            response_data["meses"] = {}
        
        # Process stats and build response based on flags
        for stat in stats:
            # Accumulate client totals
            response_data["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
            response_data["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
            
            # Process according to detail level
            if include_agencies and "agencyId" in stat["_id"]:
                agency_id = str(stat["_id"]["agencyId"])
                if agency_id not in response_data["agencias"]:
                    response_data["agencias"][agency_id] = {
                        "agencia_id": agency_id,
                        "nombre": stat["agency"].get("name", "Unknown"),
                        "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                    }
                    if include_points:
                        response_data["agencias"][agency_id]["puntos"] = {}
                    if include_months:
                        response_data["agencias"][agency_id]["meses"] = {}

                # Accumulate agency stats
                response_data["agencias"][agency_id]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                response_data["agencias"][agency_id]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

                # Process points if included
                if include_points and "pointId" in stat["_id"]:
                    point_id = str(stat["_id"]["pointId"])
                    if point_id not in response_data["agencias"][agency_id]["puntos"]:
                        response_data["agencias"][agency_id]["puntos"][point_id] = {
                            "punto_id": point_id,
                            "nombre": stat["point"].get("name", "Unknown"),
                            "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                        }
                        if include_microphones:
                            response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"] = {}
                        if include_months:
                            response_data["agencias"][agency_id]["puntos"][point_id]["meses"] = {}

                    # Accumulate point stats
                    response_data["agencias"][agency_id]["puntos"][point_id]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                    response_data["agencias"][agency_id]["puntos"][point_id]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

                    # Process microphones if included
                    if include_microphones and "microphoneId" in stat["_id"]:
                        microphone_id = str(stat["_id"]["microphoneId"])
                        if microphone_id not in response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"]:
                            response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id] = {
                                "microphone_id": microphone_id,
                                "serialNumber": stat["microphone"].get("serialNumber", "Unknown"),
                                "model": stat["microphone"].get("model", "Unknown"),
                                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                            }
                            if include_months:
                                response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"] = {}

                        # Accumulate microphone stats
                        response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                        response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

            # Process temporal breakdown if included
            if include_months and "año" in stat["_id"] and "mes" in stat["_id"]:
                año = stat["_id"]["año"]
                mes = stat["_id"]["mes"]
                mes_key = f"{año}-{mes:02d}"
                mes_nombre = datetime(año, mes, 1).strftime("%B").lower()
                
                fecha_dia = None
                nombre_dia = None
                if include_days and "dia" in stat["_id"]:
                    dia = stat["_id"]["dia"]
                    fecha_dia = f"{año}-{mes:02d}-{dia:02d}"
                    nombre_dia = datetime(año, mes, dia).strftime("%A").lower()

                # Add to client level
                if mes_key not in response_data["meses"]:
                    response_data["meses"][mes_key] = {
                        "mes": mes_key,
                        "nombre_mes": mes_nombre,
                        "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                    }
                    if include_days:
                        response_data["meses"][mes_key]["dias"] = {}

                response_data["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                response_data["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

                # Process client days if included
                if include_days and fecha_dia:
                    if fecha_dia not in response_data["meses"][mes_key]["dias"]:
                        response_data["meses"][mes_key]["dias"][fecha_dia] = {
                            "fecha": fecha_dia,
                            "nombre_dia": nombre_dia,
                            "horas_grabacion": 0.0,
                            "transcripciones": 0
                        }

                    response_data["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
                    response_data["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]

                # Add temporal to agencies if included AND if include_months is true
                if include_agencies and include_months and "agencyId" in stat["_id"]:
                    agency_id = str(stat["_id"]["agencyId"])
                    if agency_id in response_data["agencias"] and "meses" in response_data["agencias"][agency_id]:
                        # Add month to agency
                        if mes_key not in response_data["agencias"][agency_id]["meses"]:
                            response_data["agencias"][agency_id]["meses"][mes_key] = {
                                "mes": mes_key,
                                "nombre_mes": mes_nombre,
                                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                            }
                            if include_days:
                                response_data["agencias"][agency_id]["meses"][mes_key]["dias"] = {}

                        response_data["agencias"][agency_id]["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                        response_data["agencias"][agency_id]["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

                        # Add day to agency
                        if include_days and fecha_dia and "dias" in response_data["agencias"][agency_id]["meses"][mes_key]:
                            if fecha_dia not in response_data["agencias"][agency_id]["meses"][mes_key]["dias"]:
                                response_data["agencias"][agency_id]["meses"][mes_key]["dias"][fecha_dia] = {
                                    "fecha": fecha_dia,
                                    "nombre_dia": nombre_dia,
                                    "horas_grabacion": 0.0,
                                    "transcripciones": 0
                                }

                            response_data["agencias"][agency_id]["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
                            response_data["agencias"][agency_id]["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]

                        # Add temporal to points if included AND if include_months is true
                        if include_points and include_months and "pointId" in stat["_id"]:
                            point_id = str(stat["_id"]["pointId"])
                            if point_id in response_data["agencias"][agency_id]["puntos"] and "meses" in response_data["agencias"][agency_id]["puntos"][point_id]:
                                # Add month to point
                                if mes_key not in response_data["agencias"][agency_id]["puntos"][point_id]["meses"]:
                                    response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key] = {
                                        "mes": mes_key,
                                        "nombre_mes": mes_nombre,
                                        "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                                    }
                                    if include_days:
                                        response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["dias"] = {}

                                response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                                response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

                                # Add day to point
                                if include_days and fecha_dia and "dias" in response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]:
                                    if fecha_dia not in response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["dias"]:
                                        response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["dias"][fecha_dia] = {
                                            "fecha": fecha_dia,
                                            "nombre_dia": nombre_dia,
                                            "horas_grabacion": 0.0,
                                            "transcripciones": 0
                                        }

                                    response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
                                    response_data["agencias"][agency_id]["puntos"][point_id]["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]

                                # Add temporal to microphones if included AND if include_months is true
                                if include_microphones and include_months and "microphoneId" in stat["_id"]:
                                    microphone_id = str(stat["_id"]["microphoneId"])
                                    if microphone_id in response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"] and "meses" in response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]:
                                        # Add month to microphone
                                        if mes_key not in response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"]:
                                            response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key] = {
                                                "mes": mes_key,
                                                "nombre_mes": mes_nombre,
                                                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
                                            }
                                            if include_days:
                                                response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"] = {}

                                        response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
                                        response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]

                                        # Add day to microphone
                                        if include_days and fecha_dia and "dias" in response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]:
                                            if fecha_dia not in response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"]:
                                                response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"][fecha_dia] = {
                                                    "fecha": fecha_dia,
                                                    "nombre_dia": nombre_dia,
                                                    "horas_grabacion": 0.0,
                                                    "transcripciones": 0
                                                }

                                            response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
                                            response_data["agencias"][agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]

        # Convert dictionaries to lists and round values
        if include_agencies and "agencias" in response_data:
            agencies_list = []
            for agency_data in response_data["agencias"].values():
                # Process agency months
                if include_months and "meses" in agency_data:
                    agency_months_list = []
                    for month_data in agency_data["meses"].values():
                        if include_days and "dias" in month_data:
                            days_list = []
                            for day_data in month_data["dias"].values():
                                day_data["horas_grabacion"] = round(day_data["horas_grabacion"], 1)
                                days_list.append(day_data)
                            month_data["dias"] = sorted(days_list, key=lambda x: x["fecha"])
                        agency_months_list.append(month_data)
                    agency_data["meses"] = agency_months_list

                # Process points
                if include_points and "puntos" in agency_data:
                    points_list = []
                    for point_data in agency_data["puntos"].values():
                        # Process point months
                        if include_months and "meses" in point_data:
                            point_months_list = []
                            for month_data in point_data["meses"].values():
                                if include_days and "dias" in month_data:
                                    days_list = []
                                    for day_data in month_data["dias"].values():
                                        day_data["horas_grabacion"] = round(day_data["horas_grabacion"], 1)
                                        days_list.append(day_data)
                                    month_data["dias"] = sorted(days_list, key=lambda x: x["fecha"])
                                point_months_list.append(month_data)
                            point_data["meses"] = point_months_list

                        # Process microphones
                        if include_microphones and "microfonos" in point_data:
                            microphones_list = []
                            for microphone_data in point_data["microfonos"].values():
                                # Process microphone months
                                if include_months and "meses" in microphone_data:
                                    microphone_months_list = []
                                    for month_data in microphone_data["meses"].values():
                                        if include_days and "dias" in month_data:
                                            days_list = []
                                            for day_data in month_data["dias"].values():
                                                day_data["horas_grabacion"] = round(day_data["horas_grabacion"], 1)
                                                days_list.append(day_data)
                                            month_data["dias"] = sorted(days_list, key=lambda x: x["fecha"])
                                        microphone_months_list.append(month_data)
                                    microphone_data["meses"] = microphone_months_list
                                microphones_list.append(microphone_data)
                            point_data["microfonos"] = microphones_list
                        points_list.append(point_data)
                    agency_data["puntos"] = points_list
                agencies_list.append(agency_data)
            response_data["agencias"] = agencies_list

        # Process client months
        if include_months and "meses" in response_data:
            months_list = []
            for month_data in response_data["meses"].values():
                if include_days and "dias" in month_data:
                    days_list = []
                    for day_data in month_data["dias"].values():
                        day_data["horas_grabacion"] = round(day_data["horas_grabacion"], 1)
                        days_list.append(day_data)
                    month_data["dias"] = sorted(days_list, key=lambda x: x["fecha"])
                months_list.append(month_data)
            response_data["meses"] = months_list

        # Round totals
        response_data["resumen"]["total_horas_grabacion"] = round(response_data["resumen"]["total_horas_grabacion"], 1)
        
        # Note: Removed attaching of encrypted conversations at day level

        return {"cliente": response_data}
    
    def _build_hierarchical_response(
        self, 
        client_doc: Dict[str, Any], 
        stats: List[Dict[str, Any]],
        client_id: str
    ) -> Dict[str, Any]:
        """Builds hierarchical response structure for general dashboard."""
        client_stats = {"total_horas_grabacion": 0.0, "total_transcripciones": 0}
        client_months = {}
        agencies_data = {}
        
        for stat in stats:
            agency_id = str(stat["_id"]["agencyId"])
            point_id = str(stat["_id"]["pointId"])
            microphone_id = str(stat["_id"]["microphoneId"])
            año = stat["_id"]["año"]
            mes = stat["_id"]["mes"]
            dia = stat["_id"]["dia"]
            
            # Accumulate client stats
            client_stats["total_horas_grabacion"] += stat["total_horas_grabacion"]
            client_stats["total_transcripciones"] += stat["total_transcripciones"]
            
            # Process temporal data
            mes_key = f"{año}-{mes:02d}"
            mes_nombre = DashboardFormatter.get_month_name(año, mes)
            fecha_dia = f"{año}-{mes:02d}-{dia:02d}"
            nombre_dia = DashboardFormatter.get_day_name(año, mes, dia)
            
            # Build client temporal structure
            if mes_key not in client_months:
                client_months[mes_key] = DashboardFormatter.format_month_stats(
                    mes_key, mes_nombre, 0.0, 0
                )
            
            client_months[mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
            client_months[mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
            
            if fecha_dia not in client_months[mes_key]["dias"]:
                client_months[mes_key]["dias"][fecha_dia] = DashboardFormatter.format_day_stats(
                    fecha_dia, nombre_dia, 0.0, 0
                )
            
            client_months[mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
            client_months[mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]
            
            # Build agency structure (simplified for brevity - similar pattern)
            self._build_agency_structure(
                agencies_data, stat, agency_id, point_id, microphone_id,
                año, mes, dia, mes_key, mes_nombre, fecha_dia, nombre_dia
            )
        
        # Convert dictionaries to ordered lists
        for agency_id in agencies_data:
            # Convert agency months to list
            agencies_data[agency_id]["meses"] = list(agencies_data[agency_id]["meses"].values())
            for mes_agencia in agencies_data[agency_id]["meses"]:
                mes_agencia["dias"] = sorted(mes_agencia["dias"].values(), key=lambda x: x["fecha"])
                # Round hour values in agency days
                for dia in mes_agencia["dias"]:
                    dia["horas_grabacion"] = round(dia["horas_grabacion"], 1)
            
            # Convert points to list
            agencies_data[agency_id]["puntos"] = list(agencies_data[agency_id]["puntos"].values())
            
            for punto in agencies_data[agency_id]["puntos"]:
                # Convert point months to list
                punto["meses"] = list(punto["meses"].values())
                for mes_punto in punto["meses"]:
                    mes_punto["dias"] = sorted(mes_punto["dias"].values(), key=lambda x: x["fecha"])
                    # Round hour values in point days
                    for dia in mes_punto["dias"]:
                        dia["horas_grabacion"] = round(dia["horas_grabacion"], 1)
                
                # Convert microphones to list
                punto["microfonos"] = list(punto["microfonos"].values())
                
                for microphone in punto["microfonos"]:
                    # Convert months to list
                    microphone["meses"] = list(microphone["meses"].values())
                    
                    for mes in microphone["meses"]:
                        # Convert days to ordered list
                        mes["dias"] = sorted(mes["dias"].values(), key=lambda x: x["fecha"])
                        # Round hour values in microphone days
                        for dia in mes["dias"]:
                            dia["horas_grabacion"] = round(dia["horas_grabacion"], 1)
        
        # Convert client months to ordered list
        client_months_list = list(client_months.values())
        for mes_cliente in client_months_list:
            mes_cliente["dias"] = sorted(mes_cliente["dias"].values(), key=lambda x: x["fecha"])
            # Round hour values in client days
            for dia in mes_cliente["dias"]:
                dia["horas_grabacion"] = round(dia["horas_grabacion"], 1)
        
        return {
            "cliente": {
                "cliente_id": client_id,
                "nombre": client_doc.get("name", "Unknown"),
                "resumen": {
                    "total_horas_grabacion": round(client_stats["total_horas_grabacion"], 1),
                    "total_transcripciones": client_stats["total_transcripciones"]
                },
                "meses": client_months_list,
                "agencias": list(agencies_data.values())
            }
        }
    
    def _build_agency_structure(
        self,
        agencies_data: Dict[str, Any],
        stat: Dict[str, Any],
        agency_id: str,
        point_id: str,
        microphone_id: str,
        año: int,
        mes: int,
        dia: int,
        mes_key: str,
        mes_nombre: str,
        fecha_dia: str,
        nombre_dia: str
    ):
        """Builds agency structure in hierarchical response."""
        # Initialize agency if not exists
        if agency_id not in agencies_data:
            agencies_data[agency_id] = {
                "agencia_id": agency_id,
                "nombre": stat["agency"].get("nombre", "Unknown"),
                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0},
                "meses": {},
                "puntos": {}
            }
        
        # Accumulate agency stats
        agencies_data[agency_id]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
        
        # Add temporal statistics to agency
        if mes_key not in agencies_data[agency_id]["meses"]:
            agencies_data[agency_id]["meses"][mes_key] = {
                "mes": mes_key,
                "nombre_mes": mes_nombre,
                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0},
                "dias": {}
            }
        
        agencies_data[agency_id]["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
        
        # Create day structure for agency
        if fecha_dia not in agencies_data[agency_id]["meses"][mes_key]["dias"]:
            agencies_data[agency_id]["meses"][mes_key]["dias"][fecha_dia] = {
                "fecha": fecha_dia,
                "nombre_dia": nombre_dia,
                "horas_grabacion": 0.0,
                "transcripciones": 0
            }
        
        agencies_data[agency_id]["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]
        
        # Initialize point structure if not exists
        if point_id not in agencies_data[agency_id]["puntos"]:
            agencies_data[agency_id]["puntos"][point_id] = {
                "punto_id": point_id,
                "nombre": stat["point"].get("nombre", "Unknown"),
                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0},
                "meses": {},
                "microfonos": {}
            }
        
        # Accumulate point stats
        agencies_data[agency_id]["puntos"][point_id]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["puntos"][point_id]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
        
        # Add temporal statistics to point
        if mes_key not in agencies_data[agency_id]["puntos"][point_id]["meses"]:
            agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key] = {
                "mes": mes_key,
                "nombre_mes": mes_nombre,
                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0},
                "dias": {}
            }
        
        agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
        
        # Create day structure for point
        if fecha_dia not in agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key]["dias"]:
            agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key]["dias"][fecha_dia] = {
                "fecha": fecha_dia,
                "nombre_dia": nombre_dia,
                "horas_grabacion": 0.0,
                "transcripciones": 0
            }
        
        agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["puntos"][point_id]["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]
        
        # Initialize microphone structure if not exists
        if microphone_id not in agencies_data[agency_id]["puntos"][point_id]["microfonos"]:
            agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id] = {
                "microphone_id": microphone_id,
                "serialNumber": stat["microphone"].get("serialNumber", "Unknown"),
                "model": stat["microphone"].get("model", "Unknown"),
                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0},
                "meses": {}
            }
        
        # Accumulate microphone stats
        agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
        
        # Initialize month structure in microphone if not exists
        if mes_key not in agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"]:
            agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key] = {
                "mes": mes_key,
                "nombre_mes": mes_nombre,
                "resumen": {"total_horas_grabacion": 0.0, "total_transcripciones": 0},
                "dias": {}
            }
        
        # Accumulate month stats in microphone
        agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["resumen"]["total_horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["resumen"]["total_transcripciones"] += stat["total_transcripciones"]
        
        # Create day structure in microphone
        if fecha_dia not in agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"]:
            agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"][fecha_dia] = {
                "fecha": fecha_dia,
                "nombre_dia": nombre_dia,
                "horas_grabacion": 0.0,
                "transcripciones": 0
            }
        
        agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"][fecha_dia]["horas_grabacion"] += stat["total_horas_grabacion"]
        agencies_data[agency_id]["puntos"][point_id]["microfonos"][microphone_id]["meses"][mes_key]["dias"][fecha_dia]["transcripciones"] += stat["total_transcripciones"]

    def _fetch_encrypted_by_day(self, match_filter: Dict[str, Any]) -> Dict[str, List[Any]]:
        """Fetches encrypted_conversation values grouped by YYYY-MM-DD date string."""
        day_to_encrypted: Dict[str, List[Any]] = {}
        projection = {"_id": 0, "encrypted_conversation": 1, "createdAt": 1}
        cursor = self.repository.db.conversations.find(match_filter, projection)
        for doc in cursor:
            encrypted = doc.get("encrypted_conversation")
            if encrypted is None:
                continue
            created_at = doc.get("createdAt")
            date_key = None
            if isinstance(created_at, datetime):
                date_key = created_at.strftime("%Y-%m-%d")
            elif isinstance(created_at, str):
                # Attempt ISO parsing; fallback to first 10 chars (YYYY-MM-DD)
                try:
                    parsed = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                    date_key = parsed.strftime("%Y-%m-%d")
                except Exception:
                    date_key = created_at[:10]
            if not date_key:
                continue
            if date_key not in day_to_encrypted:
                day_to_encrypted[date_key] = []
            day_to_encrypted[date_key].append(encrypted)
        return day_to_encrypted

    def _attach_encrypted_to_days(self, response: Dict[str, Any], encrypted_by_day: Dict[str, List[Any]]) -> None:
        """Attaches encrypted_conversations array to each day item found in the response."""
        cliente = response.get("cliente")
        if not isinstance(cliente, dict):
            return

        def attach_in_months(months: Any):
            if not isinstance(months, list):
                return
            for month in months:
                dias = month.get("dias")
                if not isinstance(dias, list):
                    continue
                for day in dias:
                    fecha = day.get("fecha")
                    if isinstance(fecha, str):
                        day["encrypted_conversations"] = encrypted_by_day.get(fecha, [])

        # Client level months/days
        attach_in_months(cliente.get("meses"))

        # Agencies -> months/days, points -> months/days, microphones -> months/days
        agencies = cliente.get("agencias")
        if isinstance(agencies, list):
            for agency in agencies:
                attach_in_months(agency.get("meses"))
                puntos = agency.get("puntos")
                if isinstance(puntos, list):
                    for punto in puntos:
                        attach_in_months(punto.get("meses"))
                        microfonos = punto.get("microfonos")
                        if isinstance(microfonos, list):
                            for microfono in microfonos:
                                attach_in_months(microfono.get("meses"))


class SemanticDashboardService:
    """Service for semantic dashboard operations."""
    
    def __init__(self, db: Database):
        self.repository = ClientRepository(db)
    
    def get_semantic_dashboard(
        self,
        client_id: str,
        fecha_inicio: str,
        fecha_fin: str,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        microphone_id: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None,
        categoria: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gets semantic dashboard with analysis insights.
        
        Args:
            client_id: Client UUID
            fecha_inicio: Start date in YYYY-MM-DD format
            fecha_fin: End date in YYYY-MM-DD format
            agencia_id: Optional agency ID filter
            punto_id: Optional point ID filter
            microphone_id: Optional microphone ID filter
            categoria: Optional category search filter
            
        Returns:
            Semantic dashboard data
        """
        # Validate client
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        # Validate dates
        start_date, end_date = DateValidator.validate_date_range(fecha_inicio, fecha_fin)
        
        # Validate optional ObjectIds
        agency_oid = ObjectIdValidator.validate(agencia_id, "agencia_id") if agencia_id else None
        point_oid = ObjectIdValidator.validate(punto_id, "punto_id") if punto_id else None
        microphone_oid = ObjectIdValidator.validate(microphone_id, "microphone_id") if microphone_id else None
        
        # Build filter
        match_filter = FilterBuilder.build_semantic_filter(
            client_doc["_id"],
            start_date,
            end_date,
            str(agency_oid) if agency_oid else None,
            str(point_oid) if point_oid else None,
            str(microphone_oid) if microphone_oid else None,
            operador,
            coordinador,
            categoria
        )
        
        # Execute aggregation
        pipeline = AggregationBuilder.build_semantic_dashboard_pipeline(match_filter)
        analyses_docs = list(self.repository.aggregate_analyses(pipeline))
        
        if not analyses_docs:
            return {
                "mensaje": "No se encontraron análisis para los criterios especificados",
                "total_analisis": 0,
                "periodo": f"{fecha_inicio} a {fecha_fin}",
                "filtros_aplicados": {
                    "cliente": client_id,
                    "agencia": agencia_id,
                    "punto": punto_id,
                    "microphone": microphone_id,
                    "categoria": categoria
                }
            }
        
        # Process semantic analysis
        return self._process_semantic_analysis(
            client_doc, analyses_docs, fecha_inicio, fecha_fin,
            agencia_id, punto_id, microphone_id, categoria
        )
    
    def _process_semantic_analysis(
        self,
        client_doc: Dict[str, Any],
        analyses_docs: List[Dict[str, Any]],
        fecha_inicio: str,
        fecha_fin: str,
        agencia_id: Optional[str],
        punto_id: Optional[str],
        microphone_id: Optional[str],
        categoria: Optional[str]
    ) -> Dict[str, Any]:
        """Processes semantic analysis from documents."""
        total_analisis = len(analyses_docs)
        
        # Calculate metrics
        metricas_generales = {
            "total_conversaciones_analizadas": total_analisis,
            "periodo_analisis": f"{fecha_inicio} a {fecha_fin}",
            "empresas_analizadas": list(set([doc.get("empresa", "N/A") for doc in analyses_docs])),
            "agencias_involucradas": len(set([str(doc["agencyId"]) for doc in analyses_docs])),
            "puntos_involucrados": len(set([str(doc["pointId"]) for doc in analyses_docs]))
        }
        
        # Sentiment analysis
        analisis_sentimientos = {
            "predisposicion_promedio": SemanticFormatter.calculate_average_score(
                analyses_docs, "predisposicion.score"
            ),
            "empatia_promedio": SemanticFormatter.calculate_average_score(
                analyses_docs, "empatia.score"
            ),
            "distribucion_sentimientos_cliente": SemanticFormatter.count_field_values(
                analyses_docs, "sentimientos_speakers.cliente.sentimiento_predominante"
            ),
            "distribucion_sentimientos_agente": SemanticFormatter.count_field_values(
                analyses_docs, "sentimientos_speakers.agente.sentimiento_predominante"
            ),
            "evolucion_sentimiento": self._count_sentiment_evolution(analyses_docs)
        }
        
        # Protocol analysis
        analisis_protocolo = {
            "cumplimiento_promedio": SemanticFormatter.calculate_average_score(
                analyses_docs, "protocolo.pct_cumplimiento"
            ),
            "saludo_inicial": self._count_protocol_compliance(analyses_docs, "saludo_inicial"),
            "verificacion_identidad": self._count_protocol_compliance(analyses_docs, "verificacion_identidad"),
            "despedida_formal": self._count_protocol_compliance(analyses_docs, "despedida_formal")
        }
        
        # Products and services analysis
        productos_mencionados = []
        contextos_productos = {}
        intenciones_principales = {}
        
        for doc in analyses_docs:
            productos = doc.get("productos", {})
            if productos.get("productos_mencionados"):
                productos_mencionados.extend(productos["productos_mencionados"])
            
            contexto = productos.get("contexto_general", "")
            if contexto:
                contextos_productos[contexto] = contextos_productos.get(contexto, 0) + 1
            
            intencion = productos.get("intencion_principal", "")
            if intencion:
                intenciones_principales[intencion] = intenciones_principales.get(intencion, 0) + 1
        
        productos_conteo = {}
        for producto in productos_mencionados:
            prod_name = producto.get("producto_inferido", "")
            if prod_name:
                productos_conteo[prod_name] = productos_conteo.get(prod_name, 0) + 1
        
        productos_y_servicios = {
            "productos_mas_mencionados": dict(sorted(productos_conteo.items(), key=lambda x: x[1], reverse=True)[:10]),
            "contextos_principales": contextos_productos,
            "intenciones_principales": intenciones_principales,
            "total_menciones": len(productos_mencionados)
        }
        
        # Additional analysis sections would follow similar patterns...
        
        return {
            "resumen_ejecutivo": {
                "cliente": {
                    "id": str(client_doc["_id"]),
                    "nombre": client_doc.get("name", "Unknown")
                },
                "metricas_generales": metricas_generales,
                "periodo_analisis": f"{fecha_inicio} a {fecha_fin}",
                "filtros_aplicados": {
                    "agencia": agencia_id,
                    "punto": punto_id,
                    "microphone": microphone_id,
                    "categoria": categoria
                }
            },
            "analisis_sentimientos": analisis_sentimientos,
            "analisis_protocolo": analisis_protocolo,
            "productos_y_servicios": productos_y_servicios,
            "detalle_conversaciones": [
                SemanticFormatter.format_conversation_detail(doc)
                for doc in analyses_docs[:20]  # Limit to 20 for performance
            ]
        }
    
    def _count_sentiment_evolution(self, docs: List[Dict[str, Any]]) -> Dict[str, int]:
        """Counts sentiment evolution trends."""
        evolution = {"mejoro": 0, "empeoro": 0, "estable": 0}
        for doc in docs:
            tendencia = doc.get("evolucion_sentimiento", {}).get("tendencia_general", "")
            if tendencia == "MEJORO":
                evolution["mejoro"] += 1
            elif tendencia == "EMPEORO":
                evolution["empeoro"] += 1
            elif tendencia == "ESTABLE":
                evolution["estable"] += 1
        return evolution
    
    def _count_protocol_compliance(self, docs: List[Dict[str, Any]], protocol_type: str) -> Dict[str, int]:
        """Counts protocol compliance for a specific type."""
        compliance = {"cumplido": 0, "no_cumplido": 0}
        for doc in docs:
            protocolo = doc.get("protocolo", {}).get("detalle", {})
            if protocolo.get(protocol_type, {}).get("cumplido", False):
                compliance["cumplido"] += 1
            else:
                compliance["no_cumplido"] += 1
        return compliance


class KPIDashboardService:
    """Service for KPI dashboard operations."""
    
    def __init__(self, db: Database):
        self.repository = ClientRepository(db)
    
    def get_kpi_dashboard(
        self,
        client_id: str,
        fecha_inicio: str,
        fecha_fin: str,
        agencia_id: Optional[str] = None,
        punto_id: Optional[str] = None,
        operador: Optional[str] = None,
        coordinador: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gets KPI dashboard with 4 main KPIs and deltas.
        
        Args:
            client_id: Client UUID
            fecha_inicio: Start date in YYYY-MM-DD format
            fecha_fin: End date in YYYY-MM-DD format
            
        Returns:
            KPI dashboard data
        """
        from .validators import ClientValidator, DateValidator
        from datetime import timedelta
        
        # Validate client
        client_doc = self.repository.get_client_by_uuid(client_id, {"_id": 1, "name": 1})
        ClientValidator.validate_client_exists(client_doc, client_id)
        
        # Validate dates
        start_date, end_date = DateValidator.validate_date_range(fecha_inicio, fecha_fin)
        
        # Calculate previous period for deltas
        delta_days = (end_date - start_date).days + 1
        prev_end_date = start_date - timedelta(days=1)
        prev_start_date = prev_end_date - timedelta(days=delta_days - 1)
        
        # Build match filter with dynamic filters
        match_filter = {
            "clientId": client_doc["_id"],
            "analyzedAt": {"$gte": start_date, "$lte": end_date}
        }
        
        # Add optional filters
        if agencia_id:
            try:
                match_filter["agencyId"] = ObjectId(agencia_id)
            except:
                pass
        
        if punto_id:
            try:
                match_filter["pointId"] = ObjectId(punto_id)
            except:
                pass
        
        if operador:
            match_filter["operador"] = operador
        
        if coordinador:
            match_filter["coordinador"] = coordinador
        
        # Build match filter for previous period
        match_filter_prev = dict(match_filter)
        match_filter_prev["analyzedAt"] = {"$gte": prev_start_date, "$lte": prev_end_date}
        
        # Calculate current period KPIs
        kpi1_current = self._calculate_volumen_conversaciones(match_filter)
        kpi2_current = self._calculate_producto_venta_perdida(match_filter)
        kpi3_current = self._calculate_sentimiento_general(match_filter)
        kpi4_current = self._calculate_promedio_protocolo(match_filter)
        
        # Calculate previous period KPIs for deltas
        kpi1_previous = self._calculate_volumen_conversaciones(match_filter_prev)
        kpi2_previous = self._calculate_producto_venta_perdida(match_filter_prev)
        
        # Calculate deltas (only if there's data in the previous period)
        # IMPORTANTE: Validar periodo anterior para evitar delta=100% engañoso
        if kpi1_previous > 0:
            kpi1_delta = self._calculate_delta(kpi1_current, kpi1_previous)
        else:
            kpi1_delta = {"porcentaje": None, "absoluto": None}
        
        kpi2_current_value = kpi2_current["total_ventas_perdidas"] if isinstance(kpi2_current, dict) else 0
        kpi2_previous_value = kpi2_previous["total_ventas_perdidas"] if isinstance(kpi2_previous, dict) else 0
        
        if kpi2_previous_value > 0:
            kpi2_delta = self._calculate_delta(kpi2_current_value, kpi2_previous_value)
        else:
            kpi2_delta = {"porcentaje": None, "absoluto": None}
        
        # Build response
        filtered = bool(agencia_id or punto_id or operador or coordinador)
        
        response = {
            "success": True,
            "cliente_id": client_id,
            "cliente_nombre": client_doc.get("name", "N/A"),
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin,
            "filtered": filtered,
            "applied_filters": {
                "agencia_id": agencia_id,
                "punto_id": punto_id,
                "operador": operador,
                "coordinador": coordinador
            } if filtered else None,
            "kpis": {
                "volumen_conversaciones": {
                    "kpi_nombre": "Volumen de Conversaciones",
                    "valor": kpi1_current,
                    "delta": kpi1_delta["porcentaje"],
                    "delta_absoluto": kpi1_delta["absoluto"],
                    "periodo_actual": f"{fecha_inicio} a {fecha_fin}",
                    "periodo_anterior": f"{prev_start_date.strftime('%Y-%m-%d')} a {prev_end_date.strftime('%Y-%m-%d')}"
                },
                "producto_venta_perdida": {
                    "kpi_nombre": "Mayor Producto con Venta Perdida",
                    "valor": kpi2_current.get("producto", "N/A") if isinstance(kpi2_current, dict) else "N/A",
                    "cantidad": kpi2_current.get("total_ventas_perdidas", 0) if isinstance(kpi2_current, dict) else 0,
                    "top_3": kpi2_current.get("top_3", []) if isinstance(kpi2_current, dict) else [],
                    "delta": kpi2_delta["porcentaje"],
                    "delta_absoluto": kpi2_delta["absoluto"],
                    "periodo_actual": f"{fecha_inicio} a {fecha_fin}",
                    "periodo_anterior": f"{prev_start_date.strftime('%Y-%m-%d')} a {prev_end_date.strftime('%Y-%m-%d')}"
                },
                "sentimiento_general": kpi3_current,
                "promedio_protocolo": kpi4_current
            },
            "generado_en": datetime.now().isoformat(),
            "total_conversaciones_analizadas": kpi1_current
        }
        
        return response
    
    def _calculate_volumen_conversaciones(
        self,
        match_filter: Dict[str, Any]
    ) -> int:
        """Calculate KPI 1: Volumen de Conversaciones."""
        pipeline = [
            {"$match": match_filter},
            {"$count": "total"}
        ]
        result = list(self.repository.aggregate_analyses(pipeline))
        return result[0]["total"] if result else 0
    
    def _calculate_producto_venta_perdida(
        self,
        match_filter: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calculate KPI 2: Mayor Producto con Venta Perdida.
        
        📝 NOTA FARMAMIA:
        - MongoDB usa campo: productos.productos_solicitados[].nombre_detectado
        - Netlife/Bodega pueden usar: venta_perdida.productos_no_disponibles
        - PERO la respuesta API es IDÉNTICA: top_3 con [{"nombre": ..., "cantidad": ...}]
        """
        pipeline = [
            {"$match": match_filter},
            {"$match": {"productos.productos_solicitados": {"$exists": True, "$ne": []}}},
            {"$unwind": "$productos.productos_solicitados"},
            {"$group": {
                "_id": "$productos.productos_solicitados.nombre_detectado",
                "count": {"$sum": 1}
            }},
            {"$sort": {"count": -1}},
            {"$limit": 3}
        ]
        result = list(self.repository.aggregate_analyses(pipeline))
        
        if not result:
            return {
                "producto": "N/A",
                "total_ventas_perdidas": 0,
                "top_3": []
            }
        
        return {
            "producto": result[0].get("_id", "N/A"),
            "total_ventas_perdidas": result[0].get("count", 0),
            "top_3": [{"nombre": r.get("_id", "N/A"), "cantidad": r.get("count", 0)} for r in result[:3]]
        }
    
    def _calculate_promedio_protocolo(
        self,
        match_filter: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calculate KPI 4: Promedio de Cumplimiento de Protocolo.
        
        📝 METODOLOGÍA CORREGIDA (COHERENTE CON GRÁFICO):
        - Calcula el % de cumplimiento de cada parámetro sobre conversaciones APLICABLES (na=False)
        - Aplica factor de penalización (score_final / score_global)
        - Promedia los porcentajes de todos los parámetros
        - DEBE coincidir con el promedio mostrado en el gráfico de protocolo
        - FIX: Antes dividía por total conversaciones, ahora por conversaciones aplicables
        """
        # Obtener todas las conversaciones con protocolo
        pipeline = [
            {"$match": match_filter},
            {"$match": {"protocolo.evaluacion": {"$exists": True}}}
        ]
        analyses = list(self.repository.aggregate_analyses(pipeline))
        
        if not analyses:
            return {
                "kpi_nombre": "Promedio Protocolo",
                "valor": 0
            }
        
        # Calcular cumplimiento por parámetro (CORREGIDO: dividir por conversaciones aplicables)
        parametros_ponderado = {}
        parametros_count_aplicable = {}  # Contar cuántas veces aplica cada parámetro
        
        for record in analyses:
            protocolo_data = record.get('protocolo', {})
            if isinstance(protocolo_data, dict):
                evaluacion = protocolo_data.get('evaluacion', [])
                score_final = protocolo_data.get('score_final', 100)
                score_global = protocolo_data.get('score_global', 100)
                
                # Factor de penalización GLOBAL
                factor_penalizacion = score_final / score_global if score_global > 0 else 1.0
                
                if isinstance(evaluacion, list):
                    for item in evaluacion:
                        if isinstance(item, dict):
                            parametro = item.get('parametro', '')
                            na = item.get('na', False)
                            valor = item.get('valor', 0)
                            
                            # Solo contar parámetros aplicables (na=False)
                            if parametro and not na:
                                if parametro not in parametros_ponderado:
                                    parametros_ponderado[parametro] = 0
                                    parametros_count_aplicable[parametro] = 0
                                
                                # Aplicar factor de penalización
                                valor_ponderado = valor * factor_penalizacion
                                parametros_ponderado[parametro] += valor_ponderado
                                parametros_count_aplicable[parametro] += 1
        
        # Mapeo de parámetros individuales a categorías principales (igual que data_processor.py)
        PARAMETROS_AGRUPADOS = {
            "apertura_verbal_saludo": "Saludo y Apertura",
            "actitud_respetuosa": "Actitud Profesional",
            "cordialidad_y_empatia_sostenidas": "Actitud Profesional",
            "exploracion_y_confirmacion_necesidad": "Exploración de Necesidades",
            "confirmacion_de_comprension": "Exploración de Necesidades",
            "alternativas_o_transferencia_por_falta_stock": "Gestión de Productos",
            "validacion_productos_y_entrega_cambio": "Gestión de Productos",
            "beneficios_y_promociones_vigentes": "Promociones y Beneficios",
            "comunicacion_de_ahorro": "Promociones y Beneficios",
            "cross_selling_sugerencia_complementos": "Sugerencia de Complementos",
            "cross_selling_complementario": "Sugerencia de Complementos",
            "lenguaje_accesible_sin_tecnicismos": "Comunicación Clara",
            "solicitud_identificacion": "Comunicación Clara",
            "cierre_apropiado_y_despedida": "Cierre y Despedida",
            "despedida_cierre": "Cierre y Despedida",
        }
        
        # Calcular porcentajes por parámetro (dividir por conversaciones aplicables)
        parametros_porcentajes = {}
        total_conversaciones = len(analyses)
        umbral_minimo_aplicabilidad = total_conversaciones * 0.05  # 5% del total
        
        for parametro, ponderado in parametros_ponderado.items():
            count_aplicable = parametros_count_aplicable.get(parametro, 0)
            
            # FILTRO: Excluir parámetros que aplican en menos del 5% de conversaciones
            if count_aplicable >= umbral_minimo_aplicabilidad:
                porcentaje = (ponderado / count_aplicable) * 100
                parametros_porcentajes[parametro] = porcentaje
        
        # Agrupar parámetros (PROMEDIAR los porcentajes, no sumar)
        from collections import defaultdict
        parametros_agrupados_lista = defaultdict(list)
        
        for parametro, porcentaje in parametros_porcentajes.items():
            categoria = PARAMETROS_AGRUPADOS.get(parametro, parametro)
            parametros_agrupados_lista[categoria].append(porcentaje)
        
        # Calcular promedio de promedios (promedio de cada categoría)
        porcentajes_categorias = []
        for categoria, porcentajes_grupo in parametros_agrupados_lista.items():
            porcentaje_categoria = sum(porcentajes_grupo) / len(porcentajes_grupo) if porcentajes_grupo else 0
            porcentajes_categorias.append(porcentaje_categoria)
        
        # Promedio final
        promedio = sum(porcentajes_categorias) / len(porcentajes_categorias) if porcentajes_categorias else 0
        
        return {
            "kpi_nombre": "Promedio Protocolo",
            "valor": round(promedio, 2)
        }
    
    def _calculate_sentimiento_general(
        self,
        match_filter: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calculate KPI 3: Sentimiento General del Cliente.
        
        📝 NOTA FARMAMIA:
        - MongoDB usa campo: sentimientos_speakers.sentimiento_cliente.sentimiento
        - Valores: "positivo", "negativo", "neutral"
        - Netlife/Bodega pueden usar: satisfaccion.sentimiento_cliente
        - PERO la respuesta API es IDÉNTICA: distribucion con [{"nombre": ..., "cantidad": ...}]
        """
        pipeline = [
            {"$match": match_filter},
            {"$match": {"sentimientos_speakers.sentimiento_cliente.sentimiento": {"$exists": True}}},
            {"$group": {
                "_id": "$sentimientos_speakers.sentimiento_cliente.sentimiento",
                "count": {"$sum": 1}
            }},
            {"$sort": {"count": -1}}
        ]
        result = list(self.repository.aggregate_analyses(pipeline))
        
        if not result:
            return {
                "kpi_nombre": "Sentimiento General Cliente",
                "valor": "N/A",
                "cantidad": 0,
                "distribucion": [],
                "porcentaje": 0
            }
        
        # Build distribution array
        distribucion = [{"nombre": item["_id"], "cantidad": item["count"]} for item in result]
        total = sum(item["count"] for item in result)
        
        sentimiento_predominante = result[0]["_id"]
        cantidad_predominante = result[0]["count"]
        porcentaje = (cantidad_predominante / total * 100) if total > 0 else 0
        
        return {
            "kpi_nombre": "Sentimiento General Cliente",
            "valor": sentimiento_predominante,
            "cantidad": cantidad_predominante,
            "distribucion": distribucion,
            "porcentaje": round(porcentaje, 2)
        }
    
    def _calculate_delta(self, current: int, previous: int) -> Dict[str, Any]:
        """Calculate delta between current and previous period."""
        if previous == 0:
            if current == 0:
                return {"porcentaje": 0, "absoluto": 0}
            else:
                return {"porcentaje": 100, "absoluto": current}
        
        absoluto = current - previous
        porcentaje = (absoluto / previous) * 100
        
        return {
            "porcentaje": round(porcentaje, 2),
            "absoluto": absoluto
        }
