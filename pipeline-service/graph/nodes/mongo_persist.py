"""
Módulo para persistir resultados del pipeline en MongoDB
Basado en populate_farmamia_data.py
"""
import os
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

logger = logging.getLogger(__name__)

# =====================================================================
# CONFIGURACIÓN DEFAULT (puede sobrescribirse desde config)
# =====================================================================
DEFAULT_MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://development:development@ear-farmamia-mongodb-headless.ear-farmamia:27017/development?authSource=development"
)
DEFAULT_DB_NAME = os.getenv("MONGO_DB", "development")

# Filtros por defecto
DEFAULT_EMPRESA = "farmamia"
DEFAULT_LOGIN = "Gdfranq-cdlaalcidez"


class MongoDBPersister:
    """
    Clase para persistir resultados del pipeline en MongoDB.
    Crea recordings, conversations y analyses automáticamente.
    """
    
    def __init__(self, mongo_uri: str = None, db_name: str = None):
        self.mongo_uri = mongo_uri or DEFAULT_MONGO_URI
        self.db_name = db_name or DEFAULT_DB_NAME
        self.client: Optional[MongoClient] = None
        self.db = None
        self.refs: Dict[str, Any] = {}
        self._connected = False
    
    def connect(self) -> bool:
        """Conecta a MongoDB"""
        try:
            logger.info(f"🔌 Conectando a MongoDB...")
            self.client = MongoClient(self.mongo_uri, serverSelectionTimeoutMS=5000)
            # Verificar conexión
            self.client.admin.command('ping')
            self.db = self.client[self.db_name]
            self._connected = True
            logger.info(f"✅ Conectado a MongoDB: {self.db_name}")
            return True
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            logger.error(f"❌ Error conectando a MongoDB: {e}")
            self._connected = False
            return False
        except Exception as e:
            logger.error(f"❌ Error inesperado conectando a MongoDB: {e}")
            self._connected = False
            return False
    
    def disconnect(self):
        """Desconecta de MongoDB"""
        if self.client:
            self.client.close()
            self._connected = False
            logger.info("👋 Desconectado de MongoDB")
    
    def get_references(self, empresa: str = None, login: str = None) -> bool:
        """
        Obtiene las referencias necesarias (clientId, agencyId, pointId, microphoneId)
        """
        if not self._connected:
            logger.error("No hay conexión a MongoDB")
            return False
        
        empresa = empresa or DEFAULT_EMPRESA
        login = login or DEFAULT_LOGIN
        
        try:
            # ClientId
            client = self.db.clients.find_one({"username": empresa})
            if not client:
                logger.error(f"❌ Cliente '{empresa}' no encontrado en MongoDB")
                return False
            client_id = client["_id"]
            
            # AgencyId
            agency = self.db.agencies.find_one({"clientId": client_id, "login": login})
            if not agency:
                logger.error(f"❌ Agencia '{login}' no encontrada para cliente '{empresa}'")
                return False
            agency_id = agency["_id"]
            
            # PointId
            point = self.db.points.find_one({"clientId": client_id, "agencyId": agency_id})
            if not point:
                logger.error(f"❌ Punto no encontrado para agencia '{login}'")
                return False
            point_id = point["_id"]
            
            # MicrophoneId
            microphone = self.db.microphones.find_one({"clientId": client_id, "pointId": point_id})
            if not microphone:
                logger.error(f"❌ Micrófono no encontrado para punto")
                return False
            microphone_id = microphone["_id"]
            
            self.refs = {
                "client_id": client_id,
                "agency_id": agency_id,
                "point_id": point_id,
                "microphone_id": microphone_id
            }
            
            logger.info(f"✅ Referencias obtenidas para cliente '{empresa}'")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo referencias: {e}")
            return False
    
    def _parse_datetime(self, año: int, mes: int, dia: int, hora: str) -> datetime:
        """Parsea fecha y hora a datetime"""
        try:
            time_parts = str(hora).split(":")
            hour = int(time_parts[0]) if len(time_parts) > 0 else 0
            minute = int(time_parts[1]) if len(time_parts) > 1 else 0
            second = int(time_parts[2]) if len(time_parts) > 2 else 0
            return datetime(int(año), int(mes), int(dia), hour, minute, second)
        except Exception:
            return datetime(int(año), int(mes), int(dia))
    
    def _normalize_protocolo(self, data: Dict) -> Dict:
        """Normaliza el campo protocolo"""
        if not data or not isinstance(data, dict):
            return {
                "score_final": 0.0,
                "score_global": 0.0,
                "factor_penalizacion": 1.0,
                "evaluacion": [],
                "observaciones": "Sin datos de protocolo"
            }
        
        if "score_final" in data:
            return {
                "score_final": float(data.get("score_final", 0.0)),
                "score_global": float(data.get("score_global", 0.0)),
                "factor_penalizacion": float(data.get("factor_penalizacion", 1.0)),
                "evaluacion": data.get("evaluacion", []),
                "observaciones": data.get("observaciones", "")
            }
        
        if "protocolo" in data and isinstance(data["protocolo"], dict):
            protocolo_data = data["protocolo"]
            if "score_final" in protocolo_data:
                return {
                    "score_final": float(protocolo_data.get("score_final", 0.0)),
                    "score_global": float(protocolo_data.get("score_global", 0.0)),
                    "factor_penalizacion": float(protocolo_data.get("factor_penalizacion", 1.0)),
                    "evaluacion": protocolo_data.get("evaluacion", []),
                    "observaciones": protocolo_data.get("observaciones", "")
                }
        
        return {
            "score_final": float(data.get("score_global", 0.0)),
            "score_global": float(data.get("score_global", 0.0)),
            "factor_penalizacion": float(data.get("factor_penalizacion", 1.0)),
            "evaluacion": data.get("evaluacion", []),
            "observaciones": "score_final generado desde score_global"
        }
    
    def _normalize_promotions(self, data: Dict) -> Dict:
        """Normaliza el campo promotions"""
        if not data or not isinstance(data, dict):
            return {
                "hay_mencion": False,
                "mencion_promocion": False,
                "iniciativa": "sin_mencion",
                "ahorro_mencionado": False,
                "evidencia": ""
            }
        
        if "mencion_promocion" in data and isinstance(data["mencion_promocion"], dict):
            mencion_data = data["mencion_promocion"]
            iniciativa = mencion_data.get("iniciativa")
            hay_mencion = mencion_data.get("hay_mencion", False)
            tipo_promocion = mencion_data.get("tipo_promocion")
            
            return {
                "hay_mencion": hay_mencion,
                "mencion_promocion": hay_mencion,
                "iniciativa": str(iniciativa) if iniciativa is not None else "sin_mencion",
                "tipo_promocion": str(tipo_promocion) if tipo_promocion else None,
                "ahorro_mencionado": data.get("ahorro_mencionado", False),
                "evidencia": mencion_data.get("evidencia", "")
            }
        
        iniciativa = data.get("iniciativa")
        tipo_promocion = data.get("tipo_promocion")
        return {
            "hay_mencion": data.get("hay_mencion", False),
            "mencion_promocion": data.get("mencion_promocion", data.get("hay_mencion", False)),
            "iniciativa": str(iniciativa) if iniciativa is not None else "sin_mencion",
            "tipo_promocion": str(tipo_promocion) if tipo_promocion else None,
            "ahorro_mencionado": data.get("ahorro_mencionado", False),
            "evidencia": data.get("evidencia", "")
        }
    
    def create_or_get_recording(self, archivo: str, año: int, mes: int, dia: int, hora: str) -> Any:
        """Crea o obtiene un recording existente"""
        if not self._connected or not self.refs:
            return None
        
        # Verificar si ya existe
        existing = self.db.recordings.find_one({
            "clientId": self.refs["client_id"],
            "archivo": archivo
        })
        
        if existing:
            return existing["_id"]
        
        # Crear recording
        recorded_at = self._parse_datetime(año, mes, dia, hora)
        
        recording_doc = {
            "clientId": self.refs["client_id"],
            "agencyId": self.refs["agency_id"],
            "pointId": self.refs["point_id"],
            "microphoneId": self.refs["microphone_id"],
            "archivo": archivo,
            "recordedAt": recorded_at,
            "duracion": 0,
            "tamano": 0,
            "formato": "wav" if archivo.endswith(".wav") else "mp3",
            "transcrito": True,
            "analizado": True,
            "createdAt": datetime.now()
        }
        
        result = self.db.recordings.insert_one(recording_doc)
        return result.inserted_id
    
    def create_or_get_conversation(self, recording_id: Any, conv_id: int, transcripcion: str) -> Any:
        """Crea o obtiene una conversation existente"""
        if not self._connected or not self.refs:
            return None
        
        # Verificar si ya existe
        existing = self.db.conversations.find_one({
            "clientId": self.refs["client_id"],
            "recordingId": recording_id,
            "_original_conv_id": int(conv_id)
        })
        
        if existing:
            return existing["_id"]
        
        conversation_doc = {
            "clientId": self.refs["client_id"],
            "recordingId": recording_id,
            "transcripcion": str(transcripcion) if transcripcion else "",
            "diarization": [],
            "duracion": 0,
            "num_speakers": 2,
            "idioma": "es",
            "calidad": 0.0,
            "createdAt": datetime.now(),
            "_original_conv_id": int(conv_id)
        }
        
        result = self.db.conversations.insert_one(conversation_doc)
        return result.inserted_id
    
    def create_or_update_analysis(
        self, 
        conversation_id: Any, 
        recording_id: Any, 
        result: Dict[str, Any],
        metadata: Dict[str, Any]
    ) -> Any:
        """Crea o actualiza un analysis"""
        if not self._connected or not self.refs:
            return None
        
        # Verificar si ya existe
        existing = self.db.analyses.find_one({
            "clientId": self.refs["client_id"],
            "conversationId": conversation_id
        })
        
        if existing:
            # Actualizar análisis existente
            update_doc = self._build_analysis_doc(conversation_id, recording_id, result, metadata)
            self.db.analyses.update_one(
                {"_id": existing["_id"]},
                {"$set": update_doc}
            )
            return existing["_id"]
        
        # Crear nuevo análisis
        analysis_doc = self._build_analysis_doc(conversation_id, recording_id, result, metadata)
        analysis_doc["clientId"] = self.refs["client_id"]
        analysis_doc["agencyId"] = self.refs["agency_id"]
        analysis_doc["pointId"] = self.refs["point_id"]
        analysis_doc["microphoneId"] = self.refs["microphone_id"]
        analysis_doc["recordingId"] = recording_id
        analysis_doc["conversationId"] = conversation_id
        
        insert_result = self.db.analyses.insert_one(analysis_doc)
        return insert_result.inserted_id
    
    def _build_analysis_doc(
        self, 
        conversation_id: Any, 
        recording_id: Any, 
        result: Dict[str, Any],
        metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Construye el documento de análisis"""
        
        # Extraer datos de metadata
        año = int(metadata.get("Año", 2025) or 2025)
        mes = int(metadata.get("Mes", 1) or 1)
        dia = int(metadata.get("Dia", 1) or 1)
        hora = str(metadata.get("Hora", "00:00:00") or "00:00:00")
        
        analyzed_at = self._parse_datetime(año, mes, dia, hora)
        
        # Normalizar campos complejos
        protocolo = self._normalize_protocolo(result.get("protocolo", {}))
        promotions = self._normalize_promotions(result.get("promotions", {}))
        
        return {
            # Metadata
            "empresa": str(metadata.get("Empresa", DEFAULT_EMPRESA)),
            "login": str(metadata.get("Login", DEFAULT_LOGIN)),
            "caja": str(metadata.get("Caja", "caja1")),
            "numeroSerie": str(metadata.get("NumeroSerie", "MIC-001")),
            "archivo": str(metadata.get("Archivo", "")),
            "cedula": None,
            "analyzedAt": analyzed_at,
            "año": año,
            "mes": mes,
            "dia": dia,
            "hora": hora,
            
            # Personal
            "operador": "Operador Demo",
            "coordinador": "Coordinador Demo",
            
            # 10 CAMPOS DE ANÁLISIS
            "speaker_roles": result.get("speaker_roles", {}),
            "productos": result.get("productos", {}),
            "need_resolution": result.get("need_resolution", {}),
            "sale_consultation": result.get("sale_consultation", {}),
            "no_purchase_reason": result.get("no_purchase_reason", {}),
            "cross_selling": result.get("cross_selling", {}),
            "complaints": result.get("complaints", {}),
            "sentimientos_speakers": result.get("sentimientos_speakers", {}),
            "promotions": promotions,
            "protocolo": protocolo,
            
            # Timestamps
            "updatedAt": datetime.now()
        }
    
    def persist_pipeline_results(
        self,
        analysis_results: List[Dict[str, Any]],
        xlsx_data: List[Dict[str, Any]],
        conversations: List[Dict[str, Any]],
        empresa: str = None,
        login: str = None
    ) -> Dict[str, Any]:
        """
        Persiste todos los resultados del pipeline en MongoDB.
        
        Returns:
            Dict con estadísticas de inserción
        """
        stats = {
            "recordings_created": 0,
            "conversations_created": 0,
            "analyses_created": 0,
            "errors": []
        }
        
        # Conectar si no está conectado
        if not self._connected:
            if not self.connect():
                stats["errors"].append("No se pudo conectar a MongoDB")
                return stats
        
        # Obtener referencias
        if not self.refs:
            if not self.get_references(empresa, login):
                stats["errors"].append("No se pudieron obtener referencias de MongoDB")
                return stats
        
        logger.info(f"📥 Persistiendo {len(analysis_results)} resultados en MongoDB...")
        
        # Crear mapa de conversación -> archivo de audio
        conv_audio_map = {}
        for conv in conversations:
            conv_id = conv.get("conversation_id", 0)
            audio_file = conv.get("audio_file", "")
            if audio_file:
                conv_audio_map[conv_id] = os.path.basename(audio_file)
        
        # Crear mapa de archivo -> recording_id
        recording_map = {}
        
        # Procesar cada resultado
        for i, (result, row_data) in enumerate(zip(analysis_results, xlsx_data)):
            try:
                conv_id = result.get("conversation_id", 0)
                archivo = row_data.get("Archivo", "") or conv_audio_map.get(conv_id, "")
                
                if not archivo:
                    logger.warning(f"⚠️ Sin archivo para conversación {conv_id}, omitiendo")
                    continue
                
                # Crear/obtener recording
                if archivo not in recording_map:
                    recording_id = self.create_or_get_recording(
                        archivo=archivo,
                        año=row_data.get("Año", 2025),
                        mes=row_data.get("Mes", 1),
                        dia=row_data.get("Dia", 1),
                        hora=row_data.get("Hora", "00:00:00")
                    )
                    if recording_id:
                        recording_map[archivo] = recording_id
                        stats["recordings_created"] += 1
                else:
                    recording_id = recording_map[archivo]
                
                if not recording_id:
                    logger.error(f"❌ No se pudo crear recording para {archivo}")
                    stats["errors"].append(f"Error creando recording: {archivo}")
                    continue
                
                # Crear/obtener conversation
                conversation_id = self.create_or_get_conversation(
                    recording_id=recording_id,
                    conv_id=conv_id,
                    transcripcion=result.get("conversation", "")
                )
                
                if conversation_id:
                    stats["conversations_created"] += 1
                else:
                    logger.error(f"❌ No se pudo crear conversation para conv_id={conv_id}")
                    stats["errors"].append(f"Error creando conversation: {conv_id}")
                    continue
                
                # Crear/actualizar analysis
                analysis_id = self.create_or_update_analysis(
                    conversation_id=conversation_id,
                    recording_id=recording_id,
                    result=result,
                    metadata=row_data
                )
                
                if analysis_id:
                    stats["analyses_created"] += 1
                else:
                    stats["errors"].append(f"Error creando analysis para conv_id={conv_id}")
                
                # Progreso cada 10 registros
                if (i + 1) % 10 == 0:
                    logger.info(f"   📊 Procesados {i + 1}/{len(analysis_results)}...")
                    
            except Exception as e:
                error_msg = f"Error procesando conversación {conv_id}: {str(e)}"
                logger.error(f"❌ {error_msg}")
                stats["errors"].append(error_msg)
        
        logger.info(f"✅ MongoDB: {stats['recordings_created']} recordings, "
                   f"{stats['conversations_created']} conversations, "
                   f"{stats['analyses_created']} analyses")
        
        if stats["errors"]:
            logger.warning(f"⚠️ {len(stats['errors'])} errores durante la persistencia")
        
        # ===============================================================
        # ACTUALIZAR CHARTS SI HAY DATOS NUEVOS
        # ===============================================================
        if stats["analyses_created"] > 0:
            try:
                logger.info("📊 Actualizando charts con nuevos datos...")
                charts_stats = self._refresh_charts()
                stats["charts_updated"] = charts_stats
                logger.info(f"✅ Charts actualizados: {charts_stats.get('created', 0)} charts")
            except Exception as charts_error:
                error_msg = f"Error actualizando charts: {str(charts_error)}"
                logger.error(f"❌ {error_msg}")
                stats["charts_updated"] = {"error": error_msg}
        else:
            logger.info("📊 No hay análisis nuevos, omitiendo actualización de charts")
            stats["charts_updated"] = {"skipped": True, "reason": "No new analyses"}
        
        return stats
    
    def _refresh_charts(self) -> Dict[str, Any]:
        """
        Actualiza todos los charts de la colección charts usando el catálogo oficial.
        Basado en populate_charts_farmamia.py
        """
        from graph.nodes.charts_updater import FarmamiaChartsPopulator
        
        # Crear instancia del populator y usar la conexión existente
        populator = FarmamiaChartsPopulator()
        populator.db = self.db
        populator.client = self.client
        populator.client_oid = self.refs.get("client_id")
        
        # Cargar catálogo y poblar charts
        if not populator.load_official_catalog():
            return {"error": "No se pudo cargar el catálogo de charts"}
        
        # Ejecutar población
        success = populator.populate_all_charts()
        
        return {
            "created": populator.stats.get("created", 0),
            "processed": populator.stats.get("processed", 0),
            "errors": populator.stats.get("errors", 0),
            "success": success
        }


def persist_to_mongodb(
    analysis_results: List[Dict[str, Any]],
    xlsx_data: List[Dict[str, Any]],
    conversations: List[Dict[str, Any]],
    config: Dict[str, Any] = None,
    mongo_uri: str = None,
    db_name: str = None
) -> Dict[str, Any]:
    """
    Función helper para persistir resultados en MongoDB.
    
    Args:
        analysis_results: Lista de resultados del análisis
        xlsx_data: Lista de filas para el XLSX (con metadatos)
        conversations: Lista de conversaciones del state
        config: Configuración del pipeline (opcional)
        mongo_uri: URI de MongoDB (opcional, usa default si no se proporciona)
        db_name: Nombre de la base de datos (opcional)
    
    Returns:
        Dict con estadísticas de inserción
    """
    # Obtener configuración de MongoDB desde config si está disponible
    if config:
        mongo_config = config.get("mongo_config", {})
        mongo_uri = mongo_uri or mongo_config.get("uri", DEFAULT_MONGO_URI)
        db_name = db_name or mongo_config.get("db_name", DEFAULT_DB_NAME)
    
    persister = MongoDBPersister(mongo_uri=mongo_uri, db_name=db_name)
    
    try:
        stats = persister.persist_pipeline_results(
            analysis_results=analysis_results,
            xlsx_data=xlsx_data,
            conversations=conversations
        )
        return stats
    finally:
        persister.disconnect()

