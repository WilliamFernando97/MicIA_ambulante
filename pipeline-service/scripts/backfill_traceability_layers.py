"""
Backfill de capas de trazabilidad para sesiones ya existentes.

Uso:
    python scripts/backfill_traceability_layers.py --session-id session_xxx

Recalcula y persiste:
- product_source_summary
- business_events
- scenarios
- unified_timeline enriquecido

Además, reconstruye el subgrafo de la sesión en Neo4j con las nuevas relaciones.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from typing import Any, Dict, Tuple

from pymongo import MongoClient

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.services.neo4j_service import get_neo4j_service
from graph.nodes.fusion_nodes import (
    _build_master_product_list,
    _enrich_timeline_with_traceability_layers,
    _enrich_products_with_sku,
    _persist_matched_products_neo4j,
)


DEFAULT_MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://development:development@mongodb:27017/development?authSource=admin",
)
DEFAULT_MONGO_DB = os.getenv("MONGO_DB", "development")


def _load_session_payload(db, session_id: str) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    session_doc = db["sessions"].find_one({"_id": session_id}) or {}
    analysis_doc = db["analyses"].find_one({"session_id": session_id}) or {}
    pipeline_doc = db["pipeline_results"].find_one({"session_id": session_id}) or {}
    if not session_doc:
        raise ValueError(f"No existe la sesión {session_id} en sessions.")
    if not analysis_doc and not pipeline_doc:
        raise ValueError(f"No hay análisis previo para la sesión {session_id}.")
    return session_doc, analysis_doc, pipeline_doc


def _rebuild_traceability_payload(
    session_doc: Dict[str, Any],
    analysis_doc: Dict[str, Any],
    pipeline_doc: Dict[str, Any],
) -> Dict[str, Any]:
    source_doc = analysis_doc or pipeline_doc
    final_analysis = dict(source_doc.get("final_analysis") or {})
    timeline = final_analysis.get("unified_timeline") or source_doc.get("unified_timeline") or []
    audio_analysis = source_doc.get("audio_analysis") or {}
    detected_products = source_doc.get("detected_products") or []
    gemini_analysis = source_doc.get("gemini_analysis") or []
    gemini_correlation = final_analysis.get("gemini_correlation") or source_doc.get("gemini_correlation") or {}
    warnings = list(source_doc.get("warnings") or [])
    errors = list(source_doc.get("errors") or [])

    productos_maestro = _build_master_product_list(
        audio_analysis=audio_analysis,
        detected_products=detected_products,
        gemini_analysis=gemini_analysis,
        gemini_correlation=gemini_correlation,
    )
    productos_maestro = _enrich_products_with_sku(productos_maestro)
    (
        enriched_timeline,
        product_source_summary,
        business_events,
        scenarios,
    ) = _enrich_timeline_with_traceability_layers(
        timeline=timeline,
        productos_maestro=productos_maestro,
        audio_analysis=audio_analysis,
        warnings=warnings,
        errors=errors,
    )

    updated_final_analysis = {
        **final_analysis,
        "unified_timeline": enriched_timeline,
        "productos_identificados": productos_maestro,
        "product_source_summary": product_source_summary,
        "business_events": business_events,
        "scenarios": scenarios,
        "scenario_summary": {
            "total_scenarios": len(scenarios),
            "scenario_ids": [item.get("id") for item in scenarios],
        },
    }

    return {
        "session_id": session_doc["_id"],
        "location_id": (session_doc.get("location") or {}).get("id"),
        "session_type": session_doc.get("session_type", "counter_station"),
        "started_at": session_doc.get("created_at") or source_doc.get("created_at"),
        "frames_count": session_doc.get("total_frames", source_doc.get("frames_count", 0)),
        "transcription_segments": source_doc.get("transcription_segments", []),
        "detected_products": detected_products,
        "audio_analysis": audio_analysis,
        "gemini_analysis": gemini_analysis,
        "warnings": warnings,
        "errors": errors,
        "correlation_metrics": source_doc.get("correlation_metrics") or final_analysis.get("correlation_metrics") or {},
        "unified_timeline": enriched_timeline,
        "product_source_summary": product_source_summary,
        "business_events": business_events,
        "scenarios": scenarios,
        "final_analysis": updated_final_analysis,
    }


def _persist_backfill_mongo(db, payload: Dict[str, Any]) -> datetime:
    persisted_at = datetime.utcnow()
    session_id = payload["session_id"]

    updates = {
        "unified_timeline": payload["unified_timeline"],
        "product_source_summary": payload["product_source_summary"],
        "business_events": payload["business_events"],
        "scenarios": payload["scenarios"],
        "final_analysis": payload["final_analysis"],
        "updated_at": persisted_at,
        "traceability_layers_backfilled_at": persisted_at,
    }

    db["analyses"].update_one(
        {"session_id": session_id},
        {"$set": updates},
        upsert=True,
    )
    db["pipeline_results"].update_one(
        {"session_id": session_id},
        {
            "$set": {
                **updates,
                "persisted_at": persisted_at,
            }
        },
        upsert=True,
    )
    db["sessions"].update_one(
        {"_id": session_id},
        {
            "$set": {
                "updated_at": persisted_at,
                "traceability_layers_backfilled_at": persisted_at,
                "scenario_count": len(payload["scenarios"]),
                "business_event_count": len(payload["business_events"]),
            }
        },
    )
    return persisted_at


def _clear_session_subgraph(neo4j, session_id: str) -> None:
    neo4j.run_query(
        """
        MATCH (s:Session {session_id: $session_id})
        OPTIONAL MATCH (s)-[:HAS_SEGMENT]->(seg:TimelineSegment)
        OPTIONAL MATCH (seg)-[:HAS_AUDIO]->(audio:AudioSegment)
        DETACH DELETE audio, seg
        """,
        {"session_id": session_id},
    )
    neo4j.run_query(
        """
        MATCH (s:Session {session_id: $session_id})-[r:TOTAL_PRODUCTS|HAS_BUSINESS_EVENT|HAS_SCENARIO|IDENTIFIED_PRODUCT|AT_LOCATION]->()
        DELETE r
        """,
        {"session_id": session_id},
    )
    neo4j.run_query(
        """
        MATCH (e:BusinessEvent)
        WHERE e.id STARTS WITH $prefix
        DETACH DELETE e
        """,
        {"prefix": f"{session_id}:"},
    )


def _rebuild_neo4j(payload: Dict[str, Any]) -> Dict[str, Any]:
    neo4j = get_neo4j_service()
    if neo4j is None or not neo4j.connect():
        raise RuntimeError("Neo4j no está disponible para reconstruir el grafo.")

    session_id = payload["session_id"]
    _clear_session_subgraph(neo4j, session_id)
    neo4j.create_session_node(
        session_id=session_id,
        location_id=payload.get("location_id"),
        session_type=payload.get("session_type", "counter_station"),
        started_at=str(payload.get("started_at") or ""),
        metadata={
            "frames_count": payload.get("frames_count", 0),
            "products_detected": len(payload.get("detected_products", [])),
            "audio_available": bool(payload.get("transcription_segments")),
        },
    )
    _persist_matched_products_neo4j(
        session_id=session_id,
        productos=payload.get("final_analysis", {}).get("productos_identificados", []),
    )
    return neo4j.persist_unified_timeline(
        session_id=session_id,
        unified_timeline=payload.get("unified_timeline", []),
        correlation_metrics=payload.get("correlation_metrics", {}),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill de trazabilidad para sesiones existentes.")
    parser.add_argument("--session-id", required=True, help="ID de la sesión a actualizar.")
    args = parser.parse_args()

    client = MongoClient(DEFAULT_MONGO_URI)
    db = client[DEFAULT_MONGO_DB]

    session_doc, analysis_doc, pipeline_doc = _load_session_payload(db, args.session_id)
    payload = _rebuild_traceability_payload(session_doc, analysis_doc, pipeline_doc)
    persisted_at = _persist_backfill_mongo(db, payload)
    neo4j_stats = _rebuild_neo4j(payload)

    db["analyses"].update_one(
        {"session_id": args.session_id},
        {"$set": {"neo4j_persist_stats": {"status": "success", **neo4j_stats, "backfilled_at": persisted_at}}},
    )
    db["pipeline_results"].update_one(
        {"session_id": args.session_id},
        {"$set": {"neo4j_persist_stats": {"status": "success", **neo4j_stats, "backfilled_at": persisted_at}}},
    )

    print("Sesión actualizada con capas de trazabilidad:")
    print(f"- session_id: {args.session_id}")
    print(f"- product_source_summary: {len(payload['product_source_summary'])}")
    print(f"- business_events: {len(payload['business_events'])}")
    print(f"- scenarios: {len(payload['scenarios'])}")
    print(f"- neo4j_segments: {neo4j_stats.get('segments_created', 0)}")

    client.close()


if __name__ == "__main__":
    main()
