#!/bin/bash
# ============================================================================
# MongoDB Initialization Script
# ============================================================================
# Script ejecutado automáticamente por MongoDB al iniciar por primera vez
# Crea las colecciones y índices necesarios para MicIA Multimodal
# ============================================================================

echo "🏗️ Inicializando MongoDB para MicIA Multimodal..."

mongosh --username ${MONGO_INITDB_ROOT_USERNAME} --password ${MONGO_INITDB_ROOT_PASSWORD} --authenticationDatabase admin <<EOF
use ${MONGO_INITDB_DATABASE:-development}

// ============================================================================
// CREAR COLECCIONES
// ============================================================================
print("📦 Creando colecciones...")

// Sessions - Sesiones de grabación
db.createCollection("sessions")
print("  ✓ Colección 'sessions' creada")

// Analyses - Análisis completos
db.createCollection("analyses")
print("  ✓ Colección 'analyses' creada")

// Fusion Metrics - Métricas agregadas
db.createCollection("fusion_metrics")
print("  ✓ Colección 'fusion_metrics' creada")

// Opportunities - Oportunidades detectadas
db.createCollection("opportunities")
print("  ✓ Colección 'opportunities' creada")

// Unified Timeline - Timeline unificado
db.createCollection("unified_timeline")
print("  ✓ Colección 'unified_timeline' creada")

// ============================================================================
// CREAR ÍNDICES
// ============================================================================
print("📇 Creando índices...")

// Sessions
db.sessions.createIndex({ "location_id": 1 })
db.sessions.createIndex({ "status": 1 })
db.sessions.createIndex({ "session_type": 1 })
db.sessions.createIndex({ "created_at": -1 })
db.sessions.createIndex({ "location_id": 1, "created_at": -1 })
db.sessions.createIndex({ "location_id": 1, "status": 1 })
print("  ✓ Índices de 'sessions' creados")

// Analyses
db.analyses.createIndex({ "session_id": 1 }, { unique: true })
db.analyses.createIndex({ "location_id": 1 })
db.analyses.createIndex({ "created_at": -1 })
db.analyses.createIndex({ "location_id": 1, "created_at": -1 })
db.analyses.createIndex({ "metrics.compras_impulsivas": -1 })
db.analyses.createIndex({ "metrics.oportunidades_perdidas": -1 })
db.analyses.createIndex({ "metrics.valor_perdido_estimado": -1 })
db.analyses.createIndex({ "metrics.score_protocolo": -1 })
db.analyses.createIndex({ "unified_timeline.correlation_metrics.correlation_score": -1 })
print("  ✓ Índices de 'analyses' creados")

// Fusion Metrics
db.fusion_metrics.createIndex({ "location_id": 1, "date": -1 })
db.fusion_metrics.createIndex({ "location_id": 1, "period": 1, "date": -1 })
db.fusion_metrics.createIndex({ "date": -1 })
print("  ✓ Índices de 'fusion_metrics' creados")

// Opportunities
db.opportunities.createIndex({ "session_id": 1 })
db.opportunities.createIndex({ "location_id": 1 })
db.opportunities.createIndex({ "tipo": 1 })
db.opportunities.createIndex({ "prioridad": 1 })
db.opportunities.createIndex({ "created_at": -1 })
db.opportunities.createIndex({ "location_id": 1, "tipo": 1, "created_at": -1 })
db.opportunities.createIndex({ "impacto_estimado_usd": -1 })
print("  ✓ Índices de 'opportunities' creados")

// Unified Timeline
db.unified_timeline.createIndex({ "session_id": 1 }, { unique: true })
db.unified_timeline.createIndex({ "created_at": -1 })
db.unified_timeline.createIndex({ "correlation_metrics.correlation_score": -1 })
print("  ✓ Índices de 'unified_timeline' creados")

// ============================================================================
// INSERTAR DATOS DE EJEMPLO
// ============================================================================
print("📝 Insertando datos de ejemplo...")

var sampleSession = {
    "_id": "sess_20260126_100000_sample",
    "audio_paths": ["minio://micia-audio/sample/audio.wav"],
    "frames_paths": ["minio://micia-frames/sample/"],
    "location_id": "farmacia_demo_caja1",
    "session_type": "counter_station",
    "status": "completed",
    "progress": 100,
    "current_stage": "completed",
    "created_at": new Date(),
    "updated_at": new Date(),
    "completed_at": new Date()
}

try {
    db.sessions.insertOne(sampleSession)
    print("  ✓ Sesión de ejemplo insertada")
} catch (e) {
    print("  ⚠ Sesión de ejemplo ya existe")
}

print("")
print("=" .repeat(60))
print("✅ INICIALIZACIÓN DE MONGODB COMPLETADA")
print("=" .repeat(60))

// Mostrar resumen
print("")
print("📊 Resumen de colecciones:")
print("   sessions: " + db.sessions.countDocuments({}) + " documentos")
print("   analyses: " + db.analyses.countDocuments({}) + " documentos")
print("   fusion_metrics: " + db.fusion_metrics.countDocuments({}) + " documentos")
print("   opportunities: " + db.opportunities.countDocuments({}) + " documentos")
print("   unified_timeline: " + db.unified_timeline.countDocuments({}) + " documentos")
EOF

echo ""
echo "✅ Script de inicialización completado"
