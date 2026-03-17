
"""
Neo4j Service - Cliente para persistencia de timeline y consultas temporales

FASE 4: Timestamping - Unificación de Audio y Video

Este servicio maneja:
- Persistencia del timeline unificado en Neo4j
- Creación de nodos y relaciones para análisis temporal
- Consultas temporales (qué pasó en un momento dado)
- Correlaciones audio-video en el grafo

Modelo de datos Neo4j (Graph-Native):
    (Session) -[:HAS_SEGMENT]-> (TimelineSegment)
    (Session) -[:AT_LOCATION]-> (Location)
    (Session) -[:TOTAL_PRODUCTS]-> (Product)
    
    (TimelineSegment) -[:HAS_AUDIO]-> (AudioSegment)
    (TimelineSegment) -[:SEEN]-> (Product)
    (TimelineSegment) -[:HEARD]-> (Product)
    (TimelineSegment) -[:MATCH_CONFIRMED]-> (Product)
    
    (Product) -[:BELONGS_TO]-> (Category)
"""

import os
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# ============================================================================
# CONFIGURACIÓN
# ============================================================================

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4jpassword123")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

# Driver singleton
_driver = None
_neo4j_available = None


def check_neo4j_available() -> bool:
    """Verifica si neo4j está disponible (módulo instalado)"""
    global _neo4j_available
    if _neo4j_available is None:
        try:
            import neo4j
            _neo4j_available = True
        except ImportError:
            logger.warning("neo4j package not installed. Neo4j features disabled.")
            _neo4j_available = False
    return _neo4j_available


# ============================================================================
# CLIENTE NEO4J
# ============================================================================

class Neo4jService:
    """
    Servicio para interactuar con Neo4j.
    
    Maneja la persistencia del timeline unificado y permite
    consultas temporales sobre los análisis audio-video.
    """
    
    def __init__(self):
        self._driver = None
        self._connected = False
    
    def connect(self) -> bool:
        """
        Establece conexión con Neo4j.
        
        Returns:
            True si la conexión es exitosa
        """
        if not check_neo4j_available():
            logger.warning("Neo4j module not available, skipping connection")
            return False
        
        try:
            from neo4j import GraphDatabase
            
            self._driver = GraphDatabase.driver(
                NEO4J_URI,
                auth=(NEO4J_USER, NEO4J_PASSWORD),
                encrypted=False,  # Para desarrollo local
            )
            
            # Verificar conexión
            with self._driver.session() as session:
                result = session.run("RETURN 1 as test")
                result.single()
            
            self._connected = True
            logger.info(f"Connected to Neo4j at {NEO4J_URI}")
            self._ensure_indexes()
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self._connected = False
            return False
    
    def _ensure_indexes(self):
        """Creates constraints and indexes for the graph model on first connect."""
        constraints = [
            "CREATE CONSTRAINT session_id_unique IF NOT EXISTS FOR (s:Session) REQUIRE s.session_id IS UNIQUE",
            "CREATE CONSTRAINT segment_id_unique IF NOT EXISTS FOR (seg:TimelineSegment) REQUIRE seg.segment_id IS UNIQUE",
            "CREATE CONSTRAINT product_sku_unique IF NOT EXISTS FOR (p:Product) REQUIRE p.sku IS UNIQUE",
            "CREATE CONSTRAINT location_id_unique IF NOT EXISTS FOR (l:Location) REQUIRE l.id IS UNIQUE",
            "CREATE CONSTRAINT category_name_unique IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE",
            "CREATE CONSTRAINT scenario_id_unique IF NOT EXISTS FOR (sc:Scenario) REQUIRE sc.id IS UNIQUE",
            "CREATE CONSTRAINT business_event_id_unique IF NOT EXISTS FOR (e:BusinessEvent) REQUIRE e.id IS UNIQUE",
        ]
        for stmt in constraints:
            try:
                self.run_query(stmt)
            except Exception as e:
                logger.warning(f"Index/constraint creation skipped: {e}")

    def close(self):
        """Cierra la conexión"""
        if self._driver:
            self._driver.close()
            self._connected = False
            logger.info("Neo4j connection closed")
    
    def is_connected(self) -> bool:
        """Verifica si hay conexión activa"""
        return self._connected and self._driver is not None
    
    def run_query(self, query: str, params: Dict[str, Any] = None) -> List[Dict]:
        """
        Ejecuta una consulta Cypher.
        
        Args:
            query: Consulta Cypher
            params: Parámetros para la consulta
            
        Returns:
            Lista de resultados como diccionarios
        """
        if not self.is_connected():
            if not self.connect():
                logger.error("Cannot run query: not connected to Neo4j")
                return []
        
        try:
            with self._driver.session() as session:
                result = session.run(query, params or {})
                return [dict(record) for record in result]
        except Exception as e:
            logger.error(f"Neo4j query error: {e}")
            return []
    
    # ========================================================================
    # PERSISTENCIA DE SESIÓN Y TIMELINE
    # ========================================================================
    
    def create_session_node(
        self,
        session_id: str,
        location_id: str = None,
        session_type: str = "counter_station",
        started_at: str = None,
        metadata: Dict[str, Any] = None,
    ) -> Optional[str]:
        """
        Crea un nodo Session en Neo4j y su ubicación.
        
        Args:
            session_id: ID único de la sesión
            location_id: ID de ubicación
            session_type: Tipo de sesión
            started_at: Timestamp de inicio
            metadata: Metadata adicional
            
        Returns:
            ID del nodo creado o None si falla
        """
        # Ahora creamos el nodo Location por separado y lo relacionamos
        query = """
        MERGE (s:Session {session_id: $session_id})
        ON CREATE SET
            s.created_at = datetime(),
            s.session_type = $session_type,
            s.started_at = $started_at
        ON MATCH SET
            s.updated_at = datetime()
        
        WITH s
        CALL {
            WITH s
            // Si hay location_id, crear nodo Location y relacionar
            MATCH (s) WHERE $location_id IS NOT NULL AND $location_id <> ""
            MERGE (l:Location {id: $location_id})
            MERGE (s)-[:AT_LOCATION]->(l)
            RETURN count(l) as loc_count
        }
        
        RETURN elementId(s) as node_id
        """
        
        params = {
            "session_id": session_id,
            "location_id": location_id or "",
            "session_type": session_type,
            "started_at": started_at or datetime.utcnow().isoformat(),
        }
        
        # Agregar metadata como propiedades adicionales
        if metadata:
            for key, value in metadata.items():
                if isinstance(value, (str, int, float, bool)):
                    params[f"meta_{key}"] = value
        
        result = self.run_query(query, params)
        
        if result:
            node_id = result[0].get("node_id")
            logger.info(f"Created/updated Session node: {session_id}")
            return node_id
        
        return None
    
    def persist_unified_timeline(
        self,
        session_id: str,
        unified_timeline: List[Dict[str, Any]],
        correlation_metrics: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Persiste el timeline unificado en Neo4j con estructura nativa de grafos.
        
        Crea nodos TimelineSegment conectados a la sesión,
        con relaciones SEEN, HEARD, MATCH_CONFIRMED a productos.
        
        Args:
            session_id: ID de la sesión
            unified_timeline: Timeline unificado
            correlation_metrics: Métricas de correlación
            
        Returns:
            Diccionario con estadísticas de persistencia
        """
        if not unified_timeline:
            logger.warning("Empty timeline, nothing to persist")
            return {"segments_created": 0, "products_linked": 0}
        
        stats = {
            "segments_created": 0,
            "seen_relations": 0,
            "heard_relations": 0,
            "match_confirmed_relations": 0,
            "audio_segments_linked": 0,
            "product_evidence_relations": 0,
            "business_events_linked": 0,
            "scenario_relations": 0,
            "session_scenarios": 0,
        }
        
        # Primero, crear/obtener el nodo Session
        session_node_id = self.create_session_node(session_id)
        if not session_node_id:
            logger.error(f"Failed to create session node for {session_id}")
            return stats
        
        # Crear cada segmento del timeline
        for idx, segment in enumerate(unified_timeline):
            segment_id = f"{session_id}_seg_{idx}"
            
            # Crear nodo TimelineSegment
            segment_query = """
            MATCH (s:Session {session_id: $session_id})
            CREATE (seg:TimelineSegment {
                segment_id: $segment_id,
                timestamp_start_ms: $start_ms,
                timestamp_end_ms: $end_ms,
                duration_ms: $duration_ms,
                has_audio: $has_audio,
                has_video: $has_video,
                has_correlation: $has_correlation,
                sequence_idx: $sequence_idx,
                created_at: datetime()
            })
            CREATE (s)-[:HAS_SEGMENT]->(seg)
            RETURN elementId(seg) as seg_id
            """
            
            segment_params = {
                "session_id": session_id,
                "segment_id": segment_id,
                "start_ms": segment.get("timestamp_start_ms", 0),
                "end_ms": segment.get("timestamp_end_ms", 0),
                "duration_ms": segment.get("duration_ms", 0),
                "has_audio": segment.get("audio") is not None,
                "has_video": segment.get("video", {}).get("productos_count", 0) > 0,
                "has_correlation": segment.get("correlacion") is not None,
                "sequence_idx": idx,
            }
            
            result = self.run_query(segment_query, segment_params)
            if result:
                stats["segments_created"] += 1
                
                # 1. Crear nodo AudioSegment si hay audio (transcripción)
                audio_data = segment.get("audio")
                if audio_data and audio_data.get("text"):
                    self._create_audio_segment(
                        segment_id=segment_id,
                        text=audio_data.get("text", ""),
                        speaker=audio_data.get("speaker", "unknown"),
                    )
                    stats["audio_segments_linked"] += 1
                
                # 2. Relación SEEN (Video -> Producto)
                video_data = segment.get("video", {})
                productos = video_data.get("productos_vistos", [])
                for producto in productos:
                    self._link_seen_product(
                        segment_id=segment_id,
                        product_data=producto,
                    )
                    stats["seen_relations"] += 1

                for evidence in segment.get("product_evidence", []) or []:
                    if self._link_product_evidence(segment_id=segment_id, evidence=evidence):
                        stats["product_evidence_relations"] += 1
                
                # 3. Relación HEARD y MATCH_CONFIRMED (desde correlación)
                correlacion = segment.get("correlacion")
                if correlacion:
                    # Si hay correlación, significa que hubo match
                    self._link_match_confirmed(
                        session_id=session_id,
                        segment_id=segment_id,
                        correlacion=correlacion,
                    )
                    stats["match_confirmed_relations"] += 1
                    
                    # También podemos inferir HEARD si hay producto_audio en la correlación
                    prod_audio = correlacion.get("producto_audio")
                    if prod_audio:
                        # Asumimos que el nombre es el SKU o nombre
                        self._link_heard_product(
                            session_id=session_id,
                            segment_id=segment_id,
                            product_name=prod_audio
                        )
                        stats["heard_relations"] += 1

                for event in segment.get("business_events", []) or []:
                    if self._link_business_event(
                        session_id=session_id,
                        segment_id=segment_id,
                        event_data=event,
                    ):
                        stats["business_events_linked"] += 1

                for scenario_id in segment.get("scenario_ids", []) or []:
                    if self._link_scenario(
                        session_id=session_id,
                        segment_id=segment_id,
                        scenario_id=scenario_id,
                        scenario_note=segment.get("scenario_note", ""),
                    ):
                        stats["scenario_relations"] += 1
        
        # Crear enlaces de resumen de sesión (TOTAL_PRODUCTS)
        self._create_session_summary_links(session_id)
        stats["session_scenarios"] = self._create_session_scenario_links(session_id)
        
        # Actualizar métricas en la sesión
        if correlation_metrics:
            self._update_session_metrics(session_id, correlation_metrics)
        
        logger.info(
            f"Timeline persisted for {session_id}: "
            f"{stats['segments_created']} segments, "
            f"{stats['seen_relations']} seen relations, "
            f"{stats['match_confirmed_relations']} matches"
        )
        
        return stats
    
    def _create_audio_segment(
        self,
        segment_id: str,
        text: str,
        speaker: str,
    ) -> bool:
        """Crea un nodo AudioSegment y lo enlaza al segmento"""
        query = """
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        CREATE (audio:AudioSegment {
            text: $text,
            speaker: $speaker,
            word_count: $word_count,
            created_at: datetime()
        })
        CREATE (seg)-[:HAS_AUDIO]->(audio)
        RETURN elementId(audio) as audio_id
        """
        
        params = {
            "segment_id": segment_id,
            "text": text[:1000] if text else "",  # Limitar tamaño
            "speaker": speaker,
            "word_count": len(text.split()) if text else 0,
        }
        
        result = self.run_query(query, params)
        return len(result) > 0

    def _link_product_evidence(
        self,
        segment_id: str,
        evidence: Dict[str, Any],
    ) -> bool:
        nombre = evidence.get("nombre") or evidence.get("product_name") or ""
        if not nombre:
            return False

        sku = evidence.get("sku") or ""
        if not sku:
            return False
        common_params = {
            "segment_id": segment_id,
            "sku": sku,
            "nombre": nombre,
            "categoria": evidence.get("categoria", ""),
            "marca": evidence.get("marca", ""),
            "sources": list(evidence.get("sources") or []),
            "mentioned_audio": bool(evidence.get("mentioned_audio")),
            "seen_video": bool(evidence.get("seen_video")),
            "matched_correlation": bool(evidence.get("matched_correlation")),
            "source_count": int(evidence.get("source_count", 0) or 0),
            "phrase_audio": evidence.get("phrase_audio"),
            "visual_evidence": evidence.get("visual_evidence"),
        }
        query = """
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        MERGE (p:Product {sku: $sku})
        ON CREATE SET
            p.nombre = $nombre,
            p.categoria = $categoria,
            p.marca = $marca,
            p.created_at = datetime()
        ON MATCH SET
            p.nombre = CASE WHEN $nombre <> '' THEN $nombre ELSE p.nombre END,
            p.categoria = CASE WHEN $categoria <> '' THEN $categoria ELSE p.categoria END,
            p.marca = CASE WHEN $marca <> '' THEN $marca ELSE p.marca END
        MERGE (seg)-[r:PRODUCT_EVIDENCE]->(p)
        SET r.sources = $sources,
            r.mentioned_audio = $mentioned_audio,
            r.seen_video = $seen_video,
            r.matched_correlation = $matched_correlation,
            r.source_count = $source_count,
            r.phrase_audio = $phrase_audio,
            r.visual_evidence = $visual_evidence,
            r.updated_at = datetime()
        RETURN elementId(p) as product_id
        """
        result = self.run_query(query, common_params)
        return len(result) > 0
    
    def _link_seen_product(
        self,
        segment_id: str,
        product_data: Dict[str, Any],
    ) -> bool:
        """
        Crea relación SEEN entre Segmento y Producto.
        También crea/conecta Categoría.
        """
        sku = product_data.get("sku") or ""
        nombre = product_data.get("nombre", product_data.get("name", ""))
        categoria = product_data.get("categoria", "Uncategorized")
        if not sku:
            return False
        
        query = """
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        
        // Gestionar Categoría
        MERGE (c:Category {name: $categoria})
        
        // Gestionar Producto
        MERGE (p:Product {sku: $sku})
        ON CREATE SET
            p.nombre = $nombre,
            p.created_at = datetime()
        
        // Relacionar Producto con Categoría
        MERGE (p)-[:BELONGS_TO]->(c)
        
        // Relacionar Segmento con Producto (SEEN)
        CREATE (seg)-[:SEEN {
            confidence: $confidence,
            timestamp: $timestamp,
            detected_at: datetime()
        }]->(p)
        
        RETURN elementId(p) as product_id
        """
        
        params = {
            "segment_id": segment_id,
            "sku": sku,
            "nombre": nombre,
            "categoria": categoria,
            "confidence": product_data.get("confidence", product_data.get("similarity", 0.0)),
            "timestamp": product_data.get("timestamp", 0),
        }
        
        result = self.run_query(query, params)
        return len(result) > 0

    def _link_heard_product(
        self,
        session_id: str,
        segment_id: str,
        product_name: str,
    ) -> bool:
        """
        Crea relación HEARD entre Segmento y Producto.
        """
        query = """
        MATCH (s:Session {session_id: $session_id})
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        MATCH (s)-[:IDENTIFIED_PRODUCT]->(p:Product)
        WHERE coalesce(p.sku, '') <> ''
          AND (
              p.sku = $product_name
              OR toLower(coalesce(p.nombre, '')) = toLower($product_name)
          )
        CREATE (seg)-[:HEARD {
            source: 'audio_transcription',
            detected_at: datetime()
        }]->(p)
        RETURN elementId(p) as product_id
        """
        
        params = {
            "session_id": session_id,
            "segment_id": segment_id,
            "product_name": product_name,
        }
        
        result = self.run_query(query, params)
        return len(result) > 0

    def _link_match_confirmed(
        self,
        session_id: str,
        segment_id: str,
        correlacion: Dict[str, Any],
    ) -> bool:
        """
        Crea relación MATCH_CONFIRMED entre Segmento y Producto.
        Reemplaza al nodo Correlation anterior.
        """
        # Usamos el producto de video como referencia principal del match
        producto_ref = correlacion.get("producto_video") or correlacion.get("producto_audio")
        
        if not producto_ref:
            return False
            
        query = """
        MATCH (s:Session {session_id: $session_id})
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        MATCH (s)-[:IDENTIFIED_PRODUCT]->(p:Product)
        WHERE coalesce(p.sku, '') <> ''
          AND (
              p.sku = $producto_ref
              OR toLower(coalesce(p.nombre, '')) = toLower($producto_ref)
          )
        
        CREATE (seg)-[:MATCH_CONFIRMED {
            confidence: $confianza,
            match_type: $tipo,
            audio_term: $audio_term,
            video_term: $video_term,
            created_at: datetime()
        }]->(p)
        
        RETURN elementId(p) as product_id
        """
        
        params = {
            "session_id": session_id,
            "segment_id": segment_id,
            "producto_ref": producto_ref,
            "confianza": correlacion.get("confianza", "low"),
            "tipo": correlacion.get("tipo", "unknown"),
            "audio_term": correlacion.get("producto_audio", ""),
            "video_term": correlacion.get("producto_video", ""),
        }
        
        result = self.run_query(query, params)
        return len(result) > 0

    def _link_business_event(
        self,
        session_id: str,
        segment_id: str,
        event_data: Dict[str, Any],
    ) -> bool:
        event_type = event_data.get("id")
        if not event_type:
            return False
        params = {
            "session_id": session_id,
            "segment_id": segment_id,
            "event_id": f"{session_id}:{segment_id}:{event_type}",
            "event_type": event_type,
            "title": event_data.get("title", event_type),
            "description": event_data.get("description", ""),
            "kind": event_data.get("kind", "business"),
            "confidence": event_data.get("confidence", "media"),
            "note": event_data.get("note", ""),
            "related_products": list(event_data.get("related_products") or []),
        }
        query = """
        MATCH (s:Session {session_id: $session_id})
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        MERGE (e:BusinessEvent {id: $event_id})
        SET e.event_type = $event_type,
            e.title = $title,
            e.description = $description,
            e.kind = $kind,
            e.confidence = $confidence,
            e.note = $note,
            e.related_products = $related_products,
            e.updated_at = datetime()
        MERGE (s)-[:HAS_BUSINESS_EVENT]->(e)
        MERGE (seg)-[:TRIGGERED_EVENT]->(e)
        RETURN elementId(e) as event_id
        """
        result = self.run_query(query, params)
        return len(result) > 0

    def _link_scenario(
        self,
        session_id: str,
        segment_id: str,
        scenario_id: str,
        scenario_note: str = "",
    ) -> bool:
        if not scenario_id:
            return False
        query = """
        MATCH (s:Session {session_id: $session_id})
        MATCH (seg:TimelineSegment {segment_id: $segment_id})
        MERGE (sc:Scenario {id: $scenario_id})
        ON CREATE SET
            sc.title = $title,
            sc.description = $description,
            sc.tone = $tone,
            sc.impact = $impact,
            sc.created_at = datetime()
        ON MATCH SET
            sc.title = $title,
            sc.description = $description,
            sc.tone = $tone,
            sc.impact = $impact
        MERGE (seg)-[r:IN_SCENARIO]->(sc)
        SET r.note = $scenario_note,
            r.updated_at = datetime()
        MERGE (s)-[:HAS_SCENARIO]->(sc)
        RETURN elementId(sc) as scenario_id
        """
        params = {
            "session_id": session_id,
            "segment_id": segment_id,
            "scenario_id": scenario_id,
            "title": scenario_id.replace("-", " ").title(),
            "description": scenario_note or "Clasificación analítica derivada del timeline.",
            "tone": "",
            "impact": "",
            "scenario_note": scenario_note,
        }
        result = self.run_query(query, params)
        return len(result) > 0
    
    def _create_session_summary_links(self, session_id: str):
        """
        Crea relaciones directas (:Session)-[:TOTAL_PRODUCTS]->(:Product)
        para resumen rápido.
        """
        query = """
        MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg)
        MATCH (seg)-[:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
        WITH DISTINCT s, p
        MERGE (s)-[:TOTAL_PRODUCTS]->(p)
        """
        self.run_query(query, {"session_id": session_id})

    def _create_session_scenario_links(self, session_id: str) -> int:
        query = """
        MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)-[:IN_SCENARIO]->(sc:Scenario)
        WITH s, collect(DISTINCT sc) as scenarios
        UNWIND scenarios as scenario
        MERGE (s)-[:HAS_SCENARIO]->(scenario)
        RETURN count(DISTINCT scenario) as total
        """
        result = self.run_query(query, {"session_id": session_id})
        return result[0].get("total", 0) if result else 0

    def _update_session_metrics(
        self,
        session_id: str,
        metrics: Dict[str, Any],
    ) -> bool:
        """Actualiza las métricas de la sesión"""
        query = """
        MATCH (s:Session {session_id: $session_id})
        SET s.total_segments = $total_segments,
            s.segments_with_audio = $segments_with_audio,
            s.segments_with_video = $segments_with_video,
            s.segments_with_correlation = $segments_with_correlation,
            s.cobertura_audio_video = $cobertura,
            s.completed_at = datetime()
        RETURN s.session_id as session_id
        """
        
        params = {
            "session_id": session_id,
            "total_segments": metrics.get("total_segmentos", 0),
            "segments_with_audio": metrics.get("segmentos_con_audio", 0),
            "segments_with_video": metrics.get("segmentos_con_video", 0),
            "segments_with_correlation": metrics.get("segmentos_con_correlacion", 0),
            "cobertura": metrics.get("cobertura_audio_video", 0.0),
        }
        
        result = self.run_query(query, params)
        return len(result) > 0
    
    # ========================================================================
    # CONSULTAS TEMPORALES (ACTUALIZADAS)
    # ========================================================================
    
    def query_timeline_at_timestamp(
        self,
        session_id: str,
        timestamp_ms: int,
    ) -> Dict[str, Any]:
        """
        Consulta qué estaba pasando en un timestamp específico.
        """
        query = """
        MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)
        WHERE seg.timestamp_start_ms <= $timestamp_ms AND seg.timestamp_end_ms >= $timestamp_ms
        
        OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
        OPTIONAL MATCH (seg)-[:SEEN]->(seen_p:Product)
        OPTIONAL MATCH (seg)-[:HEARD]->(heard_p:Product)
        OPTIONAL MATCH (seg)-[:MATCH_CONFIRMED]->(match_p:Product)
        
        RETURN seg, 
               audio, 
               collect(DISTINCT seen_p) as seen_products,
               collect(DISTINCT heard_p) as heard_products,
               collect(DISTINCT match_p) as confirmed_matches
        LIMIT 1
        """
        
        result = self.run_query(query, {
            "session_id": session_id,
            "timestamp_ms": timestamp_ms,
        })
        
        if result:
            return result[0]
        return {}
    
    def query_product_mentions(
        self,
        session_id: str,
        product_sku: str = None,
        product_name: str = None,
    ) -> List[Dict[str, Any]]:
        """
        Consulta todos los momentos donde se mencionó/vio un producto.
        """
        where_clause = "s.session_id = $session_id"
        params = {"session_id": session_id}
        
        if product_sku:
            where_clause += " AND p.sku = $sku"
            params["sku"] = product_sku
        elif product_name:
            where_clause += " AND toLower(p.nombre) CONTAINS toLower($name)"
            params["name"] = product_name
        
        query = f"""
        MATCH (s:Session)-[:HAS_SEGMENT]->(seg:TimelineSegment)
        MATCH (seg)-[r:SEEN|HEARD|MATCH_CONFIRMED]->(p:Product)
        WHERE {where_clause}
        
        OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
        
        RETURN seg.segment_id as segment_id,
               seg.timestamp_start_ms as start_ms,
               seg.timestamp_end_ms as end_ms,
               type(r) as interaction_type,
               p.sku as sku,
               p.nombre as nombre,
               audio.text as audio_text
        ORDER BY seg.timestamp_start_ms
        """
        
        return self.run_query(query, params)
    
    def query_correlations(
        self,
        session_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Obtiene todas las correlaciones audio-video de una sesión.
        """
        query = """
        MATCH (s:Session {session_id: $session_id})-[:HAS_SEGMENT]->(seg:TimelineSegment)
        MATCH (seg)-[r:MATCH_CONFIRMED]->(p:Product)
        
        RETURN seg.segment_id as segment_id,
               seg.timestamp_start_ms as start_ms,
               seg.timestamp_end_ms as end_ms,
               r.match_type as tipo,
               r.confidence as confianza,
               p.nombre as product_name,
               p.sku as product_sku
        ORDER BY seg.timestamp_start_ms
        """
        
        return self.run_query(query, {"session_id": session_id})
    
    def get_session_summary(
        self,
        session_id: str,
    ) -> Dict[str, Any]:
        """
        Obtiene un resumen completo de la sesión desde Neo4j.
        """
        query = """
        MATCH (s:Session {session_id: $session_id})
        OPTIONAL MATCH (s)-[:AT_LOCATION]->(l:Location)
        OPTIONAL MATCH (s)-[:TOTAL_PRODUCTS]->(p:Product)
        
        WITH s, l, count(DISTINCT p) as unique_products, collect(DISTINCT p.nombre) as product_names
        
        RETURN s.session_id as session_id,
               l.id as location_id,
               s.session_type as session_type,
               s.started_at as started_at,
               s.total_segments as total_segments,
               s.cobertura_audio_video as cobertura,
               unique_products,
               product_names[0..5] as top_products_sample
        """
        
        result = self.run_query(query, {"session_id": session_id})
        if result:
            return result[0]
        return {}
    
    def delete_session(self, session_id: str) -> bool:
        """
        Elimina una sesión y todos sus nodos relacionados.
        """
        query = """
        MATCH (s:Session {session_id: $session_id})
        OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg)
        OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio)
        // No borramos productos ni locations porque son compartidos
        DETACH DELETE audio, seg, s
        RETURN count(*) as deleted
        """
        
        result = self.run_query(query, {"session_id": session_id})
        if result and result[0].get("deleted", 0) > 0:
            logger.info(f"Deleted session {session_id} from Neo4j")
            return True
        return False


# ============================================================================
# SINGLETON Y HELPERS
# ============================================================================

_neo4j_service: Optional[Neo4jService] = None


def get_neo4j_service() -> Neo4jService:
    """
    Obtiene la instancia singleton del servicio Neo4j.
    
    Returns:
        Instancia de Neo4jService
    """
    global _neo4j_service
    
    if _neo4j_service is None:
        _neo4j_service = Neo4jService()
    
    return _neo4j_service


def check_neo4j_connection() -> bool:
    """
    Verifica si Neo4j está disponible y conectado.
    
    Returns:
        True si está conectado
    """
    if not check_neo4j_available():
        return False
    
    service = get_neo4j_service()
    return service.connect()
