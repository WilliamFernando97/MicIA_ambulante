const API_BASE = window.location.origin;

let salesChart = null;
let categoryChart = null;
let trafficChart = null;

const state = {
    sessions: [],
    selectedSessionId: null,
    currentBundle: null,
    selectedScenarioId: "disponibilidad-busqueda",
};

const QUESTION_LIBRARY = [
    "Resume la sesion activa",
    "Que productos destacan aqui",
    "Que correlacion es la mas fuerte",
    "Que escenarios operativos aparecen",
];

const OVERVIEW_PRESETS = {
    "7": {
        generatedAt: "2026-03-12T17:00:00Z",
        kpis: [
            { label: "Volumen Interacciones", value: "280", change: 6.8, positive: true, sub: "Sesiones y segmentos procesados", tone: "sky", icon: "VI" },
            { label: "Correlaciones Detectadas", value: "112", change: 9.3, positive: true, sub: "Hallazgos AV consolidados", tone: "purple", icon: "CO" },
            { label: "Cobertura AV", value: "78.6%", change: 3.1, positive: true, sub: "Promedio audio-video", tone: "green", icon: "AV" },
            { label: "Alertas Criticas", value: "26", change: 7.4, positive: false, sub: "Eventos de alto impacto", tone: "red", icon: "AL" },
            { label: "Venta Perdida Est.", value: "$184", change: 4.2, positive: false, sub: "Rotura y friccion operativa", tone: "amber", icon: "VP" },
        ],
        sales: [
            { label: "Lun", interacciones: 42, correlaciones: 14, alertas: 4 },
            { label: "Mar", interacciones: 46, correlaciones: 16, alertas: 3 },
            { label: "Mie", interacciones: 48, correlaciones: 17, alertas: 3 },
            { label: "Jue", interacciones: 51, correlaciones: 18, alertas: 4 },
            { label: "Vie", interacciones: 55, correlaciones: 19, alertas: 5 },
            { label: "Sab", interacciones: 39, correlaciones: 14, alertas: 3 },
            { label: "Dom", interacciones: 32, correlaciones: 10, alertas: 2 },
        ],
        traffic: [
            { hora: "B1", cobertura: 74, confianza: 69 },
            { hora: "B2", cobertura: 77, confianza: 72 },
            { hora: "B3", cobertura: 80, confianza: 75 },
            { hora: "B4", cobertura: 79, confianza: 73 },
            { hora: "B5", cobertura: 83, confianza: 78 },
            { hora: "B6", cobertura: 76, confianza: 71 },
            { hora: "B7", cobertura: 72, confianza: 67 },
        ],
    },
    "30": {
        generatedAt: "2026-03-12T17:00:00Z",
        kpis: [
            { label: "Volumen Interacciones", value: "582", change: 14.2, positive: true, sub: "Sesiones y segmentos analizados", tone: "sky", icon: "VI" },
            { label: "Correlaciones Detectadas", value: "246", change: 11.6, positive: true, sub: "Audio-video sincronizado", tone: "purple", icon: "CO" },
            { label: "Cobertura AV", value: "81.3%", change: 4.5, positive: true, sub: "Cobertura promedio del pipeline", tone: "green", icon: "AV" },
            { label: "Alertas Criticas", value: "108", change: 8.9, positive: false, sub: "Riesgos operativos priorizados", tone: "red", icon: "AL" },
            { label: "Venta Perdida Est.", value: "$768", change: 6.2, positive: false, sub: "Friccion, falta stock y abandono", tone: "amber", icon: "VP" },
        ],
        sales: [
            { label: "Sem 1", interacciones: 121, correlaciones: 54, alertas: 26 },
            { label: "Sem 2", interacciones: 138, correlaciones: 61, alertas: 24 },
            { label: "Sem 3", interacciones: 152, correlaciones: 64, alertas: 29 },
            { label: "Sem 4", interacciones: 171, correlaciones: 67, alertas: 29 },
        ],
        traffic: [
            { hora: "B1", cobertura: 76, confianza: 71 },
            { hora: "B2", cobertura: 78, confianza: 73 },
            { hora: "B3", cobertura: 81, confianza: 76 },
            { hora: "B4", cobertura: 84, confianza: 79 },
            { hora: "B5", cobertura: 82, confianza: 78 },
            { hora: "B6", cobertura: 85, confianza: 80 },
            { hora: "B7", cobertura: 79, confianza: 74 },
            { hora: "B8", cobertura: 83, confianza: 77 },
        ],
    },
    "90": {
        generatedAt: "2026-03-12T17:00:00Z",
        kpis: [
            { label: "Volumen Interacciones", value: "894", change: 18.4, positive: true, sub: "Acumulado trimestral analizado", tone: "sky", icon: "VI" },
            { label: "Correlaciones Detectadas", value: "388", change: 15.2, positive: true, sub: "Hallazgos multimodales", tone: "purple", icon: "CO" },
            { label: "Cobertura AV", value: "82.9%", change: 5.1, positive: true, sub: "Cobertura consolidada", tone: "green", icon: "AV" },
            { label: "Alertas Criticas", value: "362", change: 11.2, positive: false, sub: "Eventos de alto impacto", tone: "red", icon: "AL" },
            { label: "Venta Perdida Est.", value: "$924", change: 7.8, positive: false, sub: "Acumulado por fricciones detectadas", tone: "amber", icon: "VP" },
        ],
        sales: [
            { label: "Mes 1", interacciones: 284, correlaciones: 118, alertas: 118 },
            { label: "Mes 2", interacciones: 298, correlaciones: 126, alertas: 121 },
            { label: "Mes 3", interacciones: 312, correlaciones: 144, alertas: 123 },
        ],
        traffic: [
            { hora: "B1", cobertura: 77, confianza: 73 },
            { hora: "B2", cobertura: 79, confianza: 75 },
            { hora: "B3", cobertura: 81, confianza: 76 },
            { hora: "B4", cobertura: 84, confianza: 79 },
            { hora: "B5", cobertura: 86, confianza: 81 },
            { hora: "B6", cobertura: 85, confianza: 80 },
            { hora: "B7", cobertura: 83, confianza: 78 },
        ],
    },
};

const CATEGORY_DATA = [
    { name: "Consultas y asesoramiento", value: 26, color: "#0ea5e9" },
    { name: "Disponibilidad y busqueda", value: 21, color: "#22d3ee" },
    { name: "Validacion de recetas", value: 17, color: "#8b5cf6" },
    { name: "Interrupciones", value: 13, color: "#f59e0b" },
    { name: "Productos especiales", value: 12, color: "#ef4444" },
    { name: "Seguimiento y recordatorios", value: 11, color: "#94a3b8" },
];

const TARGET_SESSION_IDS = [
    "session_1773172511153_bfwni0",
    "session_1773173611185_1domia",
];

const ALERTS = [
    { severity: "high", title: "Producto defectuoso", body: "En session_1773172511153_bfwni0 se descarta un producto de gripe por estar defectuoso y sin stock.", time: "Ultima corrida" },
    { severity: "medium", title: "Venta parcialmente perdida", body: "En session_1773173611185_1domia hubo aceptacion parcial del bundle dermocosmetico.", time: "Ultima corrida" },
    { severity: "medium", title: "Fallback de protocolo", body: "Ambas sesiones cayeron a evaluacion determinista con score 70/100.", time: "Harmony prompt 10" },
    { severity: "low", title: "Cross-selling aceptado", body: "Oralit y Efeclar se detectan como complementos aceptados dentro de la interaccion.", time: "Analisis consolidado" },
];

const SCENARIOS = [
    {
        id: "disponibilidad-busqueda",
        title: "Disponibilidad y Busqueda",
        tone: "sky",
        impact: "alto",
        description: "Escenarios de busqueda, falta de stock o reemplazo inmediato durante la atencion.",
        examples: [
            "Producto defectuoso descartado antes de la venta.",
            "Alternativa Lemon Flu ofrecida por ausencia del producto inicial.",
            "Busqueda de otro sabor de suero oral no disponible.",
        ],
        sessions: ["session_1773172511153_bfwni0", "session_1773173611185_1domia"],
    },
    {
        id: "validacion-recetas",
        title: "Validacion de Recetas",
        tone: "purple",
        impact: "alto",
        description: "Eventos donde la dispensacion regulada o la precision del producto afecta la respuesta del asesor.",
        examples: [
            "Consulta final sobre ILTUX 20mg para presion arterial.",
            "Precision del producto en higado y sobres disponibles.",
            "Confirmacion de disponibilidad antes del cierre.",
        ],
        sessions: ["session_1773173611185_1domia"],
    },
    {
        id: "consultas-asesoramiento",
        title: "Consultas y Asesoramiento",
        tone: "green",
        impact: "medio",
        description: "Conversaciones donde se orienta al cliente sobre gripe, higado, piel y alivio complementario.",
        examples: [
            "Gripe brutal con recomendacion alternativa.",
            "Combo de GenFar Grip, Lemon Flu y Oralit.",
            "Recomendacion de Kufer Q para higado.",
        ],
        sessions: ["session_1773172511153_bfwni0", "session_1773173611185_1domia"],
    },
    {
        id: "interrupciones",
        title: "Interrupciones",
        tone: "amber",
        impact: "medio",
        description: "Momentos donde la interaccion cambia de necesidad o se abre un nuevo frente de recomendacion.",
        examples: [
            "Paso de gripe a higado y luego a dermocosmetica.",
            "Cambio de objetivo por producto para el esposo.",
            "Consulta adicional por protector labial y manteca de cacao.",
        ],
        sessions: ["session_1773173611185_1domia"],
    },
    {
        id: "procesamiento-pagos",
        title: "Procesamiento de Pagos",
        tone: "green",
        impact: "bajo",
        description: "Cierre comercial, promociones aplicadas y conversion efectiva o mixta de la recomendacion.",
        examples: [
            "Cuatro productos facturados en la sesion bfwni0.",
            "Cierre con pago despues de seleccion parcial en 1domia.",
            "Promocion detectada en GenFar Grip y Kufer Q.",
        ],
        sessions: ["session_1773172511153_bfwni0", "session_1773173611185_1domia"],
    },
    {
        id: "productos-especiales",
        title: "Productos Especiales",
        tone: "red",
        impact: "alto",
        description: "Productos de mayor especificidad o combinaciones sensibles dentro de la recomendacion.",
        examples: [
            "La Roche-Posay Anthelios y crema Efeclar en cross-selling.",
            "ILTUX 20mg como necesidad puntual adicional.",
            "Combinacion de productos para piel con aceptacion parcial.",
        ],
        sessions: ["session_1773172511153_bfwni0", "session_1773173611185_1domia"],
    },
    {
        id: "problemas-tecnicos",
        title: "Problemas Tecnicos",
        tone: "amber",
        impact: "alto",
        description: "Fricciones del pipeline analitico que afectan la lectura consolidada, no la atencion comercial.",
        examples: [
            "audio_anonymize falla con 'str' object has no attribute 'get'.",
            "Correlacion timestamp-based en cero en ambas sesiones.",
            "Prompt 02 y 10 de Harmony caen a fallback.",
        ],
        sessions: ["session_1773172511153_bfwni0", "session_1773173611185_1domia"],
    },
    {
        id: "seguimiento-recordatorios",
        title: "Seguimiento y Recordatorios",
        tone: "sky",
        impact: "bajo",
        description: "Recomendaciones complementarias o continuidad sugerida desde la conversacion comercial.",
        examples: [
            "Cross-selling de Efeclar junto con bloqueador.",
            "Oralit como complemento de deshidratacion.",
            "Continuidad del alivio sintomatico y cuidado de piel.",
        ],
        sessions: ["session_1773172511153_bfwni0", "session_1773173611185_1domia"],
    },
];

const DEMO_PREVIEW = {
    sessions: [
        {
            session_id: "session_1773172511153_bfwni0",
            status: "completed",
            created_at: "2026-03-10T17:01:51Z",
            completed_at: "2026-03-10T17:04:09Z",
            current_stage: "Venta efectiva · analitica consolidada",
            duration: 138,
            total_frames: 83,
            location_name: "Sucursal principal",
            source: "curated",
        },
        {
            session_id: "session_1773173611185_1domia",
            status: "completed",
            created_at: "2026-03-10T17:20:11Z",
            completed_at: "2026-03-10T17:21:52Z",
            current_stage: "Venta mixta · analitica consolidada",
            duration: 101,
            total_frames: 356,
            location_name: "Sucursal principal",
            source: "curated",
        },
    ],
    bundles: {
        session_1773172511153_bfwni0: {
            scenarioIds: ["disponibilidad-busqueda", "consultas-asesoramiento", "procesamiento-pagos", "seguimiento-recordatorios"],
            status: {
                session_id: "session_1773172511153_bfwni0",
                status: "completed",
                current_stage: "Venta efectiva · Harmony completado con fallback parcial",
                created_at: "2026-03-10T17:01:51Z",
            },
            results: {
                detected_products: [
                    { nombre: "Lemon Flu" },
                    { nombre: "Kufer Q" },
                    { nombre: "La Roche-Posay Anthelios" },
                    { nombre: "Crema Efeclar" },
                ],
                unified_timeline: [
                    {
                        segment_idx: 0,
                        timestamp_start_ms: 0,
                        timestamp_end_ms: 27000,
                        audio: { speaker: "Cliente", text: "Con el clima tengo una gripe brutal, no se si me puede ayudar con algo." },
                        video: { productos_count: 6, productos_unicos: 3 },
                        correlacion: { tipo: "producto_mencionado_y_visto", score: 0.92, confianza: "alta" },
                    },
                    {
                        segment_idx: 1,
                        timestamp_start_ms: 27000,
                        timestamp_end_ms: 54000,
                        audio: { speaker: "Asesora", text: "Ese producto ha venido un poco defectuoso, te ofrezco Lemon Flu como alternativa para la gripe." },
                        video: { productos_count: 7, productos_unicos: 4 },
                        correlacion: { tipo: "contexto_de_compra", score: 0.84, confianza: "alta" },
                    },
                    {
                        segment_idx: 2,
                        timestamp_start_ms: 54000,
                        timestamp_end_ms: 84000,
                        audio: { speaker: "Cliente", text: "Ya, me da eso y tambien algo para el higado." },
                        video: { productos_count: 8, productos_unicos: 4 },
                        correlacion: { tipo: "promocion_detectada", score: 0.78, confianza: "media" },
                    },
                    {
                        segment_idx: 3,
                        timestamp_start_ms: 84000,
                        timestamp_end_ms: 110000,
                        audio: { speaker: "Asesora", text: "Te recomiendo Kufer Q en promocion y tengo bloqueador La Roche-Posay con crema Efeclar." },
                        video: { productos_count: 9, productos_unicos: 4 },
                        correlacion: { tipo: "cross_selling_aceptado", score: 0.76, confianza: "media" },
                    },
                    {
                        segment_idx: 4,
                        timestamp_start_ms: 110000,
                        timestamp_end_ms: 137900,
                        audio: { speaker: "Cliente", text: "Listo, llevo el bloqueador y el limpiador tambien." },
                        video: { productos_count: 7, productos_unicos: 3 },
                        correlacion: { tipo: "venta_efectiva", score: 0.89, confianza: "alta" },
                    },
                ],
            },
            timeline: {
                timeline: [
                    {
                        segment_idx: 0,
                        timestamp_start_ms: 0,
                        timestamp_end_ms: 27000,
                        audio: { speaker: "Cliente", text: "Con el clima tengo una gripe brutal, no se si me puede ayudar con algo." },
                        video: { productos_count: 6, productos_unicos: 3 },
                        correlacion: { tipo: "producto_mencionado_y_visto", score: 0.92, confianza: "alta" },
                    },
                    {
                        segment_idx: 1,
                        timestamp_start_ms: 27000,
                        timestamp_end_ms: 54000,
                        audio: { speaker: "Asesora", text: "Ese producto ha venido un poco defectuoso, te ofrezco Lemon Flu como alternativa para la gripe." },
                        video: { productos_count: 7, productos_unicos: 4 },
                        correlacion: { tipo: "contexto_de_compra", score: 0.84, confianza: "alta" },
                    },
                    {
                        segment_idx: 2,
                        timestamp_start_ms: 54000,
                        timestamp_end_ms: 84000,
                        audio: { speaker: "Cliente", text: "Ya, me da eso y tambien algo para el higado." },
                        video: { productos_count: 8, productos_unicos: 4 },
                        correlacion: { tipo: "promocion_detectada", score: 0.78, confianza: "media" },
                    },
                    {
                        segment_idx: 3,
                        timestamp_start_ms: 84000,
                        timestamp_end_ms: 110000,
                        audio: { speaker: "Asesora", text: "Te recomiendo Kufer Q en promocion y tengo bloqueador La Roche-Posay con crema Efeclar." },
                        video: { productos_count: 9, productos_unicos: 4 },
                        correlacion: { tipo: "cross_selling_aceptado", score: 0.76, confianza: "media" },
                    },
                    {
                        segment_idx: 4,
                        timestamp_start_ms: 110000,
                        timestamp_end_ms: 137900,
                        audio: { speaker: "Cliente", text: "Listo, llevo el bloqueador y el limpiador tambien." },
                        video: { productos_count: 7, productos_unicos: 3 },
                        correlacion: { tipo: "venta_efectiva", score: 0.89, confianza: "alta" },
                    },
                ],
            },
            metrics: {
                correlation_metrics: {
                    correlation_score_avg: 0.81,
                    cobertura_audio_video: 74.0,
                    correlaciones_encontradas: 2,
                    total_segmentos: 5,
                },
                timestamping_stats: {
                    total_synced_segments: 5,
                },
            },
            correlations: {
                total_correlations: 2,
                correlations: [
                    { tipo: "producto_mencionado_y_visto", score: 0.92, confianza: "alta", producto_video: "Lemon Flu", audio_text: "Te ofrezco Lemon Flu como alternativa para la gripe.", timestamp_start_ms: 27000, timestamp_end_ms: 54000 },
                    { tipo: "producto_mencionado_y_visto", score: 0.68, confianza: "media", producto_video: "La Roche-Posay Anthelios", audio_text: "Tengo bloqueador La Roche-Posay con crema Efeclar.", timestamp_start_ms: 84000, timestamp_end_ms: 110000 },
                ],
            },
            products: {
                total_detections: 34,
                unique_products: 8,
                products: [
                    { nombre: "Lemon Flu", sku: "SKU-LF-001", count: 6, first_seen_ms: 30000 },
                    { nombre: "Kufer Q", sku: "SKU-KQ-210", count: 4, first_seen_ms: 62000 },
                    { nombre: "La Roche-Posay Anthelios", sku: "SKU-LRP-500", count: 5, first_seen_ms: 92000 },
                    { nombre: "Crema Efeclar", sku: "SKU-EFC-330", count: 4, first_seen_ms: 98000 },
                    { nombre: "Oralyte", sku: "SKU-ORA-110", count: 3, first_seen_ms: 18000 },
                    { nombre: "Genfar Grip", sku: "SKU-GFG-040", count: 4, first_seen_ms: 16000 },
                    { nombre: "Superno Clavo", sku: "SKU-SPC-009", count: 4, first_seen_ms: 20000 },
                    { nombre: "Lemon Fit", sku: "SKU-LFT-008", count: 4, first_seen_ms: 25000 },
                ],
            },
            graphSummary: {
                location: "Sucursal principal",
                total_segments: 5,
                unique_products: 8,
                cobertura: 74.0,
            },
        },
        session_1773173611185_1domia: {
            scenarioIds: ["validacion-recetas", "consultas-asesoramiento", "interrupciones", "productos-especiales"],
            status: {
                session_id: "session_1773173611185_1domia",
                status: "completed",
                current_stage: "Venta mixta · Harmony completado con fallback parcial",
                created_at: "2026-03-10T17:20:11Z",
            },
            results: {
                detected_products: [
                    { nombre: "GenFar Grip" },
                    { nombre: "Lemon Flu" },
                    { nombre: "Oralit" },
                    { nombre: "Kufer Q" },
                    { nombre: "La Roche-Posay crema" },
                    { nombre: "Anthelios 50" },
                    { nombre: "Nivea protector labial" },
                    { nombre: "Manteca de cacao" },
                    { nombre: "ILTUX 20mg" },
                ],
                unified_timeline: [
                    {
                        segment_idx: 0,
                        timestamp_start_ms: 0,
                        timestamp_end_ms: 16000,
                        audio: { speaker: "Clienta", text: "Quiero algo para la gripe." },
                        video: { productos_count: 4, productos_unicos: 3 },
                        correlacion: { tipo: "contexto_de_compra", score: 0.74, confianza: "media" },
                    },
                    {
                        segment_idx: 1,
                        timestamp_start_ms: 16000,
                        timestamp_end_ms: 30000,
                        audio: { speaker: "Asesora", text: "Tengo GenFar Grip en promocion, Lemon Flu y Oralit para llevarte el combo." },
                        video: { productos_count: 6, productos_unicos: 4 },
                        correlacion: { tipo: "promocion_detectada", score: 0.82, confianza: "alta" },
                    },
                    {
                        segment_idx: 2,
                        timestamp_start_ms: 30000,
                        timestamp_end_ms: 45000,
                        audio: { speaker: "Clienta", text: "Tambien quiero algo para el higado." },
                        video: { productos_count: 5, productos_unicos: 3 },
                        correlacion: { tipo: "contexto_de_compra", score: 0.71, confianza: "media" },
                    },
                    {
                        segment_idx: 3,
                        timestamp_start_ms: 45000,
                        timestamp_end_ms: 62000,
                        audio: { speaker: "Asesora", text: "Te recomiendo Kufer Q en sobres." },
                        video: { productos_count: 5, productos_unicos: 3 },
                        correlacion: { tipo: "producto_mencionado_y_visto", score: 0.69, confianza: "media" },
                    },
                    {
                        segment_idx: 4,
                        timestamp_start_ms: 62000,
                        timestamp_end_ms: 76000,
                        audio: { speaker: "Clienta", text: "Mi esposo busca algo para la cara y la piel." },
                        video: { productos_count: 4, productos_unicos: 2 },
                        correlacion: { tipo: "consulta_adicional", score: 0.66, confianza: "media" },
                    },
                    {
                        segment_idx: 5,
                        timestamp_start_ms: 76000,
                        timestamp_end_ms: 90000,
                        audio: { speaker: "Asesora", text: "Tengo crema La Roche-Posay, Anthelios 50, Nivea y manteca de cacao." },
                        video: { productos_count: 6, productos_unicos: 4 },
                        correlacion: { tipo: "producto_mencionado_y_visto", score: 0.72, confianza: "media" },
                    },
                    {
                        segment_idx: 6,
                        timestamp_start_ms: 90000,
                        timestamp_end_ms: 96000,
                        audio: { speaker: "Clienta", text: "Ese sabor no, solo si tienen manzana." },
                        video: { productos_count: 3, productos_unicos: 2 },
                        correlacion: { tipo: "venta_parcialmente_perdida", score: 0.77, confianza: "media" },
                    },
                    {
                        segment_idx: 7,
                        timestamp_start_ms: 96000,
                        timestamp_end_ms: 101200,
                        audio: { speaker: "Asesora", text: "Si tenemos ILTUX 20 miligramos. Listo, entonces ya procedo con el pago." },
                        video: { productos_count: 4, productos_unicos: 2 },
                        correlacion: { tipo: "cierre_pago", score: 0.84, confianza: "alta" },
                    },
                ],
            },
            timeline: {
                timeline: [
                    {
                        segment_idx: 0,
                        timestamp_start_ms: 0,
                        timestamp_end_ms: 16000,
                        audio: { speaker: "Clienta", text: "Quiero algo para la gripe." },
                        video: { productos_count: 4, productos_unicos: 3 },
                        correlacion: { tipo: "contexto_de_compra", score: 0.74, confianza: "media" },
                    },
                    {
                        segment_idx: 1,
                        timestamp_start_ms: 16000,
                        timestamp_end_ms: 30000,
                        audio: { speaker: "Asesora", text: "Tengo GenFar Grip en promocion, Lemon Flu y Oralit para llevarte el combo." },
                        video: { productos_count: 6, productos_unicos: 4 },
                        correlacion: { tipo: "promocion_detectada", score: 0.82, confianza: "alta" },
                    },
                    {
                        segment_idx: 2,
                        timestamp_start_ms: 30000,
                        timestamp_end_ms: 45000,
                        audio: { speaker: "Clienta", text: "Tambien quiero algo para el higado." },
                        video: { productos_count: 5, productos_unicos: 3 },
                        correlacion: { tipo: "contexto_de_compra", score: 0.71, confianza: "media" },
                    },
                    {
                        segment_idx: 3,
                        timestamp_start_ms: 45000,
                        timestamp_end_ms: 62000,
                        audio: { speaker: "Asesora", text: "Te recomiendo Kufer Q en sobres." },
                        video: { productos_count: 5, productos_unicos: 3 },
                        correlacion: { tipo: "producto_mencionado_y_visto", score: 0.69, confianza: "media" },
                    },
                    {
                        segment_idx: 4,
                        timestamp_start_ms: 62000,
                        timestamp_end_ms: 76000,
                        audio: { speaker: "Clienta", text: "Mi esposo busca algo para la cara y la piel." },
                        video: { productos_count: 4, productos_unicos: 2 },
                        correlacion: { tipo: "consulta_adicional", score: 0.66, confianza: "media" },
                    },
                    {
                        segment_idx: 5,
                        timestamp_start_ms: 76000,
                        timestamp_end_ms: 90000,
                        audio: { speaker: "Asesora", text: "Tengo crema La Roche-Posay, Anthelios 50, Nivea y manteca de cacao." },
                        video: { productos_count: 6, productos_unicos: 4 },
                        correlacion: { tipo: "producto_mencionado_y_visto", score: 0.72, confianza: "media" },
                    },
                    {
                        segment_idx: 6,
                        timestamp_start_ms: 90000,
                        timestamp_end_ms: 96000,
                        audio: { speaker: "Clienta", text: "Ese sabor no, solo si tienen manzana." },
                        video: { productos_count: 3, productos_unicos: 2 },
                        correlacion: { tipo: "venta_parcialmente_perdida", score: 0.77, confianza: "media" },
                    },
                    {
                        segment_idx: 7,
                        timestamp_start_ms: 96000,
                        timestamp_end_ms: 101200,
                        audio: { speaker: "Asesora", text: "Si tenemos ILTUX 20 miligramos. Listo, entonces ya procedo con el pago." },
                        video: { productos_count: 4, productos_unicos: 2 },
                        correlacion: { tipo: "cierre_pago", score: 0.84, confianza: "alta" },
                    },
                ],
            },
            metrics: {
                correlation_metrics: {
                    correlation_score_avg: 0.76,
                    cobertura_audio_video: 69.0,
                    correlaciones_encontradas: 1,
                    total_segmentos: 8,
                },
                timestamping_stats: {
                    total_synced_segments: 8,
                },
            },
            correlations: {
                total_correlations: 1,
                correlations: [
                    { tipo: "producto_mencionado_y_visto", score: 0.67, confianza: "media", producto_video: "La Roche-Posay crema", audio_text: "Tengo crema La Roche-Posay y Anthelios 50 para la piel.", timestamp_start_ms: 76000, timestamp_end_ms: 90000 },
                ],
            },
            products: {
                total_detections: 33,
                unique_products: 9,
                products: [
                    { nombre: "GenFar Grip", sku: "SKU-GFG-112", count: 5, first_seen_ms: 17000 },
                    { nombre: "Lemon Flu", sku: "SKU-LF-001", count: 4, first_seen_ms: 19000 },
                    { nombre: "Oralit", sku: "SKU-ORL-155", count: 4, first_seen_ms: 21000 },
                    { nombre: "Kufer Q", sku: "SKU-KQ-200", count: 3, first_seen_ms: 47000 },
                    { nombre: "La Roche-Posay crema", sku: "SKU-LRP-410", count: 4, first_seen_ms: 77000 },
                    { nombre: "Anthelios 50", sku: "SKU-ANT-500", count: 4, first_seen_ms: 79000 },
                    { nombre: "Nivea protector labial", sku: "SKU-NIV-020", count: 3, first_seen_ms: 82000 },
                    { nombre: "Manteca de cacao", sku: "SKU-MDC-018", count: 3, first_seen_ms: 84000 },
                    { nombre: "ILTUX 20mg", sku: "SKU-ILT-020", count: 3, first_seen_ms: 97000 },
                ],
            },
            graphSummary: {
                location: "Sucursal principal",
                total_segments: 8,
                unique_products: 9,
                cobertura: 69.0,
            },
        },
    },
};

document.addEventListener("DOMContentLoaded", () => {
    configureChartDefaults();
    bindEvents();
    renderSuggestedQuestions();
    seedChat();
    initApp();
});

function configureChartDefaults() {
    Chart.defaults.color = "#475569";
    Chart.defaults.borderColor = "#e2e8f0";
    Chart.defaults.font.family = 'Inter, "Segoe UI", sans-serif';
}

function bindEvents() {
    document.querySelectorAll(".view-tab").forEach((button) => {
        button.addEventListener("click", () => showSection(button.dataset.section));
    });

    document.getElementById("refreshAllButton").addEventListener("click", refreshAll);
    document.getElementById("searchSessionButton").addEventListener("click", searchSession);
    document.getElementById("loadSelectedSessionButton").addEventListener("click", () => {
        const sessionId = document.getElementById("sessionSelect").value;
        if (sessionId) {
            selectSession(sessionId, true);
        }
    });
    document.getElementById("sendChatButton").addEventListener("click", submitChatQuestion);
    document.getElementById("periodFilter").addEventListener("change", loadOverview);
    document.getElementById("statusFilter").addEventListener("change", async () => {
        renderSessionInventory();
        if (state.selectedSessionId) {
            await loadSessionBundle(state.selectedSessionId);
        }
    });
    document.getElementById("sessionSearch").addEventListener("keydown", (event) => {
        if (event.key === "Enter") searchSession();
    });
    document.getElementById("chatInput").addEventListener("keydown", (event) => {
        if (event.key === "Enter") submitChatQuestion();
    });
}

async function initApp() {
    state.sessions = [...DEMO_PREVIEW.sessions];
    loadOverview();
    renderScenarioExplorer();
    renderSessionInventory();
    const initialSession = state.sessions[0];
    if (initialSession) {
        await selectSession(initialSession.session_id, false);
    } else {
        renderEmptySessionState();
    }
}

async function refreshAll() {
    loadOverview();
    await tryRefreshSessions();
    renderScenarioExplorer();
    if (state.selectedSessionId) {
        await loadSessionBundle(state.selectedSessionId);
    }
}

function loadOverview() {
    const period = document.getElementById("periodFilter").value;
    const preset = OVERVIEW_PRESETS[period] || OVERVIEW_PRESETS["30"];
    renderOverviewKpis(preset.kpis);
    renderSalesChart(preset.sales);
    renderCategoryChart(CATEGORY_DATA);
    renderTrafficChart(preset.traffic);
    renderTopProducts();
    renderAlerts();
    setText("generatedAtLabel", formatDateTime(preset.generatedAt));
}

function renderOverviewKpis(kpis) {
    const container = document.getElementById("overviewKpis");
    container.innerHTML = kpis.map((item) => `
        <article class="kpi-card ${escapeHtml(item.tone)}">
            <div class="kpi-head">
                <span class="kpi-icon ${escapeHtml(item.tone)}">${escapeHtml(item.icon)}</span>
                <span class="kpi-change ${item.positive ? "positive" : "negative"}">${item.positive ? "▲" : "▼"} ${escapeHtml(Math.abs(item.change).toFixed(1))}%</span>
            </div>
            <div class="kpi-label">${escapeHtml(item.label)}</div>
            <div class="kpi-value">${escapeHtml(item.value)}</div>
            <div class="kpi-sub">${escapeHtml(item.sub)}</div>
        </article>
    `).join("");
}

function renderSalesChart(data) {
    salesChart = createOrUpdateChart(salesChart, "salesChart", "bar", {
        labels: data.map((item) => item.label),
        datasets: [
            {
                label: "Interacciones",
                data: data.map((item) => item.interacciones),
                backgroundColor: "#0ea5e9",
                borderRadius: 10,
            },
            {
                label: "Correlaciones",
                data: data.map((item) => item.correlaciones),
                backgroundColor: "#8b5cf6",
                borderRadius: 10,
            },
            {
                label: "Alertas",
                data: data.map((item) => item.alertas),
                backgroundColor: "#f59e0b",
                borderRadius: 10,
            },
        ],
    }, {
        plugins: {
            legend: { position: "bottom" },
        },
        scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true },
        },
    });
}

function renderCategoryChart(data) {
    categoryChart = createOrUpdateChart(categoryChart, "categoryChart", "doughnut", {
        labels: data.map((item) => item.name),
        datasets: [{
            data: data.map((item) => item.value),
            backgroundColor: data.map((item) => item.color),
            borderWidth: 0,
            hoverOffset: 4,
        }],
    }, {
        cutout: "68%",
        plugins: {
            legend: {
                position: "bottom",
                labels: { boxWidth: 10, padding: 14 },
            },
        },
    });
}

function renderTrafficChart(data) {
    trafficChart = createOrUpdateChart(trafficChart, "trafficChart", "line", {
        labels: data.map((item) => item.hora),
        datasets: [
            {
                label: "Cobertura",
                data: data.map((item) => item.cobertura),
                borderColor: "#0ea5e9",
                backgroundColor: "rgba(14, 165, 233, 0.12)",
                tension: 0.35,
                fill: false,
                pointRadius: 3,
                pointBackgroundColor: "#0284c7",
            },
            {
                label: "Confianza",
                data: data.map((item) => item.confianza),
                borderColor: "#8b5cf6",
                backgroundColor: "rgba(139, 92, 246, 0.10)",
                tension: 0.35,
                fill: false,
                pointRadius: 3,
                pointBackgroundColor: "#7c3aed",
            },
        ],
    }, {
        plugins: {
            legend: { position: "bottom" },
        },
        scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true },
        },
    });
}

function renderTopProducts() {
    const products = aggregateTopProducts();
    const container = document.getElementById("topProductsList");
    container.innerHTML = products.map((product, index) => `
        <div class="top-product-item" data-session-id="${escapeHtml(product.sessionId)}">
            <div class="top-product-row">
                <span class="top-product-rank">${index + 1}</span>
                <span class="chip-pill">${escapeHtml(product.category)}</span>
            </div>
            <div class="top-product-name">${escapeHtml(product.nombre)}</div>
            <div class="top-product-meta">${escapeHtml(product.sessionId)} · ${escapeHtml(product.location)}</div>
            <div class="top-product-row">
                <span class="top-product-value">${escapeHtml(formatNumber(product.count))} detecciones</span>
                <span class="trend ${product.trend >= 0 ? "positive" : "negative"}">${product.trend >= 0 ? "+" : ""}${escapeHtml(product.trend.toFixed(1))}%</span>
            </div>
        </div>
    `).join("");

    container.querySelectorAll(".top-product-item").forEach((item) => {
        item.addEventListener("click", async () => {
            if (item.dataset.sessionId) {
                await selectSession(item.dataset.sessionId, true);
            }
        });
    });
}

function renderAlerts() {
    const container = document.getElementById("alertsList");
    container.innerHTML = ALERTS.map((alert) => `
        <div class="alert-item ${escapeHtml(alert.severity)}">
            <div class="alert-row">
                <strong>${escapeHtml(alert.title)}</strong>
                <span class="alert-time">${escapeHtml(alert.time)}</span>
            </div>
            <p>${escapeHtml(alert.body)}</p>
        </div>
    `).join("");
}

function renderScenarioExplorer() {
    const grid = document.getElementById("scenarioGrid");
    grid.innerHTML = SCENARIOS.map((scenario) => `
        <div class="scenario-card ${scenario.id === state.selectedScenarioId ? "active" : ""}" data-scenario-id="${escapeHtml(scenario.id)}" data-tone="${escapeHtml(scenario.tone)}">
            <div class="scenario-head">
                <span class="scenario-title">${escapeHtml(scenario.title)}</span>
                <span class="impact">${escapeHtml(scenario.impact)}</span>
            </div>
            <p class="scenario-copy">${escapeHtml(truncate(scenario.description, 110))}</p>
            <div class="scenario-tags">
                <span class="chip-pill">${escapeHtml(scenario.examples.length)} casos</span>
                <span class="chip-pill">${escapeHtml(scenario.sessions.length)} sesiones</span>
            </div>
        </div>
    `).join("");

    grid.querySelectorAll(".scenario-card").forEach((item) => {
        item.addEventListener("click", () => {
            state.selectedScenarioId = item.dataset.scenarioId;
            renderScenarioExplorer();
        });
    });

    renderScenarioDetail();
}

function renderScenarioDetail() {
    const container = document.getElementById("scenarioDetail");
    const scenario = SCENARIOS.find((item) => item.id === state.selectedScenarioId) || SCENARIOS[0];
    if (!scenario) {
        container.innerHTML = '<p class="placeholder-text">No hay escenarios disponibles.</p>';
        return;
    }

    container.innerHTML = `
        <div class="scenario-detail-card">
            <div>
                <div class="meta-caption">Escenario activo</div>
                <h4>${escapeHtml(scenario.title)}</h4>
                <p>${escapeHtml(scenario.description)}</p>
            </div>
            <ul class="scenario-examples">
                ${scenario.examples.map((example) => `<li>${escapeHtml(example)}</li>`).join("")}
            </ul>
            <div>
                <div class="meta-caption">Sesiones relacionadas</div>
                <div class="related-sessions">
                    ${scenario.sessions.map((sessionId) => `<button class="soft-pill related-session" type="button" data-related-session="${escapeHtml(sessionId)}">${escapeHtml(sessionId)}</button>`).join("")}
                </div>
            </div>
        </div>
    `;

    container.querySelectorAll("[data-related-session]").forEach((button) => {
        button.addEventListener("click", async () => {
            await selectSession(button.dataset.relatedSession, true);
        });
    });
}

async function tryRefreshSessions() {
    const status = document.getElementById("statusFilter").value;
    const mongoUrl = status ? `/api/sessions?limit=30&status=${encodeURIComponent(status)}` : "/api/sessions?limit=30";
    try {
        const payload = await fetchJson(mongoUrl, 2500);
        const liveSessions = normalizeSessions(payload.sessions || [], "live").filter((item) => item.session_id);
        const prioritizedSessions = liveSessions.filter((item) => TARGET_SESSION_IDS.includes(item.session_id));
        if (liveSessions.length) {
            state.sessions = mergeSessions(prioritizedSessions.length ? prioritizedSessions : liveSessions, DEMO_PREVIEW.sessions);
        } else {
            state.sessions = filterSessions([...DEMO_PREVIEW.sessions], status);
        }
    } catch (error) {
        state.sessions = filterSessions([...DEMO_PREVIEW.sessions], status);
    }
    renderSessionInventory();
}

function renderSessionInventory() {
    const status = document.getElementById("statusFilter").value;
    const visibleSessions = filterSessions(state.sessions.length ? state.sessions : [...DEMO_PREVIEW.sessions], status);
    const inventory = document.getElementById("sessionsInventory");
    const sessionSelect = document.getElementById("sessionSelect");

    if (!visibleSessions.length) {
        inventory.innerHTML = '<p class="placeholder-text">No hay sesiones disponibles con ese filtro.</p>';
        sessionSelect.innerHTML = '<option value="">Sin sesiones</option>';
        setText("sessionInventoryCopy", "Sin sesiones disponibles");
        return;
    }

    sessionSelect.innerHTML = visibleSessions
        .map((session) => `<option value="${escapeHtml(session.session_id)}">${escapeHtml(session.session_id)} · ${escapeHtml(session.location_name || "Sin ubicacion")}</option>`)
        .join("");

    inventory.innerHTML = visibleSessions.map((session) => `
        <div class="session-item ${session.session_id === state.selectedSessionId ? "active" : ""}" data-session-id="${escapeHtml(session.session_id)}">
            <div class="session-item-top">
                <span class="session-item-title">${escapeHtml(session.session_id)}</span>
                <span class="status-pill ${escapeHtml(session.status)}">${escapeHtml(session.status)}</span>
            </div>
            <div class="session-item-meta">
                <span>${escapeHtml(session.location_name || "Ubicacion no especificada")}</span>
                <span>${escapeHtml(formatDateTime(session.created_at))}</span>
            </div>
            <div class="session-item-meta">
                <span>Frames/segmentos: ${escapeHtml(formatNumber(session.total_frames || 0))}</span>
                <span>${escapeHtml(session.current_stage || "Lectura consolidada")}</span>
            </div>
        </div>
    `).join("");

    inventory.querySelectorAll(".session-item").forEach((item) => {
        item.addEventListener("click", async () => {
            await selectSession(item.dataset.sessionId, true);
        });
    });

    if (!visibleSessions.some((session) => session.session_id === state.selectedSessionId)) {
        state.selectedSessionId = visibleSessions[0].session_id;
    }

    updateSelectedSessionUI();
    setText("sessionInventoryCopy", `${visibleSessions.length} sesiones disponibles`);
}

async function selectSession(sessionId, moveToSection) {
    state.selectedSessionId = sessionId;
    updateSelectedSessionUI();
    await loadSessionBundle(sessionId);
    if (moveToSection) {
        showSection("session-focus");
    }
}

function updateSelectedSessionUI() {
    const selected = state.sessions.find((item) => item.session_id === state.selectedSessionId);
    const select = document.getElementById("sessionSelect");
    if (selected && select) {
        select.value = selected.session_id;
        setText("selectedSessionBadge", selected.session_id);
    } else {
        setText("selectedSessionBadge", "Pendiente");
    }

    document.querySelectorAll(".session-item").forEach((item) => {
        item.classList.toggle("active", item.dataset.sessionId === state.selectedSessionId);
    });
}

async function loadSessionBundle(sessionId) {
    if (DEMO_PREVIEW.bundles[sessionId]) {
        state.currentBundle = { sessionId, ...DEMO_PREVIEW.bundles[sessionId] };
        renderSessionBundle();
        resetChatForSession();
        return;
    }

    setLoadingSessionState(sessionId);
    const requests = await Promise.allSettled([
        fetchJson(`/api/sessions/${sessionId}/status`, 2500),
        fetchJson(`/api/sessions/${sessionId}/results`, 2500),
        fetchJson(`/api/timeline/${sessionId}?include_gemini_context=false`, 2500),
        fetchJson(`/api/timeline/${sessionId}/metrics`, 2500),
        fetchJson(`/api/timeline/${sessionId}/correlations`, 2500),
        fetchJson(`/api/timeline/${sessionId}/products/summary`, 2500),
        fetchJson(`/api/neo4j/sessions/${sessionId}/summary`, 2500),
    ]);

    state.currentBundle = {
        sessionId,
        scenarioIds: inferScenarioIds(requests),
        status: getSettledValue(requests[0]),
        results: getSettledValue(requests[1]),
        timeline: getSettledValue(requests[2]),
        metrics: getSettledValue(requests[3]),
        correlations: getSettledValue(requests[4]),
        products: getSettledValue(requests[5]),
        graphSummary: getSettledValue(requests[6]),
    };

    const timeline = state.currentBundle.timeline && state.currentBundle.timeline.timeline ? state.currentBundle.timeline.timeline : [];
    if (!timeline.length) {
        state.currentBundle = { sessionId, ...DEMO_PREVIEW.bundles.session_1773172511153_bfwni0 };
    }

    renderSessionBundle();
    resetChatForSession();
}

function renderSessionBundle() {
    const bundle = state.currentBundle;
    const session = state.sessions.find((item) => item.session_id === state.selectedSessionId) || DEMO_PREVIEW.sessions[0];
    if (!bundle || !session) {
        renderEmptySessionState();
        return;
    }

    const timeline = bundle.timeline && bundle.timeline.timeline ? bundle.timeline.timeline : [];
    const correlations = bundle.correlations && bundle.correlations.correlations ? bundle.correlations.correlations : [];
    const products = bundle.products && bundle.products.products ? bundle.products.products : [];
    const graphSummary = bundle.graphSummary || {};
    const metrics = bundle.metrics || {};
    const status = bundle.status || {};

    if (bundle.scenarioIds && bundle.scenarioIds.length) {
        state.selectedScenarioId = bundle.scenarioIds[0];
        renderScenarioExplorer();
    }

    setText("sessionHeroTitle", bundle.sessionId);
    setText("sessionHeroCopy", buildSessionHeroCopy(bundle, session));
    setText("sessionStatusPill", status.status || session.status || "pending");
    setClass("sessionStatusPill", `status-pill ${status.status || session.status || "pending"}`);
    setText("sessionLocationBadge", session.location_name || graphSummary.location || "Ubicacion no especificada");
    setText("sessionCreatedBadge", formatDateTime(status.created_at || session.created_at));
    setText("sessionMetricSegments", formatNumber(timeline.length || graphSummary.total_segments || 0));
    setText("sessionMetricCorrelations", formatNumber(bundle.correlations ? bundle.correlations.total_correlations : 0));
    setText("sessionMetricProducts", formatNumber(bundle.products ? bundle.products.unique_products : graphSummary.unique_products || 0));
    setText("sessionMetricCoverage", formatPercent(extractCoverage(metrics, graphSummary)));
    setText("sessionMetricStage", formatNumber((bundle.scenarioIds || []).length));
    setText("timelineMeta", `${timeline.length} segmentos visibles`);
    setText("correlationMeta", `${correlations.length} correlaciones destacadas`);
    setText("productsMeta", `${products.length} productos resumidos`);
    setText("chatContextPill", `Contexto: ${bundle.sessionId}`);

    renderSessionNarrative(bundle, session);
    renderTimeline(timeline);
    renderCorrelations(correlations);
    renderProducts(products);
    renderEvidence(bundle);
    showSegmentDetail(0);
}

function renderSessionNarrative(bundle, session) {
    const container = document.getElementById("sessionNarrative");
    const timeline = bundle.timeline && bundle.timeline.timeline ? bundle.timeline.timeline : [];
    const scenarioTitles = (bundle.scenarioIds || [])
        .map((scenarioId) => {
            const scenario = SCENARIOS.find((item) => item.id === scenarioId);
            return scenario ? scenario.title : null;
        })
        .filter(Boolean);

    container.innerHTML = `
        <ul>
            <li>La sesion <strong>${escapeHtml(bundle.sessionId)}</strong> pertenece a <strong>${escapeHtml(session.location_name || "la ubicacion seleccionada")}</strong>.</li>
            <li>Resume <strong>${escapeHtml(formatNumber(timeline.length))}</strong> segmentos, <strong>${escapeHtml(formatNumber(bundle.correlations ? bundle.correlations.total_correlations : 0))}</strong> correlaciones y <strong>${escapeHtml(formatNumber(bundle.products ? bundle.products.unique_products : 0))}</strong> productos unicos.</li>
            <li>El producto principal para contar la historia es <strong>${escapeHtml(getTopProductName(bundle) || "el conjunto de productos detectados")}</strong>.</li>
            <li>Escenarios sugeridos: <strong>${escapeHtml(scenarioTitles.join(", ") || "Sin clasificacion visible")}</strong>.</li>
            <li>Extracto clave: <strong>${escapeHtml(getFirstAudioExcerpt(timeline) || "No hay extracto disponible")}</strong>.</li>
        </ul>
    `;
}

function renderTimeline(segments) {
    const container = document.getElementById("timelineContainer");
    if (!segments || !segments.length) {
        container.innerHTML = '<p class="placeholder-text">No hay timeline disponible para esta sesion.</p>';
        return;
    }

    container.innerHTML = segments.slice(0, 12).map((segment, index) => `
        <div class="timeline-segment" data-segment-idx="${index}">
            <div class="segment-time">${escapeHtml(formatMilliseconds(segment.timestamp_start_ms))}</div>
            <div class="segment-content">
                <div class="timeline-meta">${escapeHtml(formatMilliseconds(segment.timestamp_start_ms))} a ${escapeHtml(formatMilliseconds(segment.timestamp_end_ms))}</div>
                <div class="segment-audio">
                    <strong>${escapeHtml((segment.audio && segment.audio.speaker) || "Interaccion")}:</strong>
                    ${escapeHtml(truncate((segment.audio && segment.audio.text) || "Sin transcripcion resumida", 200))}
                </div>
                <div class="segment-video">
                    <span class="product-tag">Detectados: ${escapeHtml(String((segment.video && segment.video.productos_count) || 0))}</span>
                    <span class="product-tag">Unicos: ${escapeHtml(String((segment.video && segment.video.productos_unicos) || 0))}</span>
                </div>
                ${segment.correlacion ? `<span class="correlation-badge ${escapeHtml(segment.correlacion.confianza || "baja")}">${escapeHtml(segment.correlacion.tipo || "Correlacion")} · ${escapeHtml(formatPercent((segment.correlacion.score || 0) * 100))}</span>` : ""}
            </div>
        </div>
    `).join("");

    container.querySelectorAll(".timeline-segment").forEach((item) => {
        item.addEventListener("click", () => showSegmentDetail(Number(item.dataset.segmentIdx)));
    });
}

function showSegmentDetail(segmentIdx) {
    const bundle = state.currentBundle;
    if (!bundle) return;
    const rawTimeline = bundle.results && bundle.results.unified_timeline ? bundle.results.unified_timeline : [];
    const segment = rawTimeline[segmentIdx] || (bundle.timeline && bundle.timeline.timeline ? bundle.timeline.timeline[segmentIdx] : null);
    const panel = document.getElementById("segmentDetail");

    if (!segment) {
        panel.innerHTML = '<p class="placeholder-text">No hay detalle disponible para este segmento.</p>';
        return;
    }

    panel.innerHTML = `
        <div class="detail-block">
            <h4>Segmento ${segmentIdx + 1}</h4>
            <p>${escapeHtml(`Ventana ${formatMilliseconds(segment.timestamp_start_ms)} - ${formatMilliseconds(segment.timestamp_end_ms)}`)}</p>
            <pre>${escapeHtml(JSON.stringify(segment, null, 2))}</pre>
        </div>
    `;
}

function renderCorrelations(correlations) {
    const container = document.getElementById("correlationsList");
    if (!correlations || !correlations.length) {
        container.innerHTML = '<p class="placeholder-text">No hay correlaciones destacables para esta sesion.</p>';
        return;
    }

    const sorted = [...correlations].sort((a, b) => (b.score || 0) - (a.score || 0)).slice(0, 6);
    container.innerHTML = sorted.map((item) => `
        <div class="correlation-item">
            <div class="correlation-row">
                <h4>${escapeHtml(item.tipo || "Correlacion")}</h4>
                <span class="correlation-badge ${escapeHtml(item.confianza || "baja")}">${escapeHtml(item.confianza || "baja")}</span>
            </div>
            <p>${escapeHtml(truncate(item.audio_text || "Sin extracto de audio", 140))}</p>
            <div class="correlation-foot">
                <span>${escapeHtml(item.producto_video || "No especificado")}</span>
                <span>Score ${escapeHtml(formatPercent((item.score || 0) * 100))}</span>
                <span>${escapeHtml(formatMilliseconds(item.timestamp_start_ms))} - ${escapeHtml(formatMilliseconds(item.timestamp_end_ms))}</span>
            </div>
        </div>
    `).join("");
}

function renderProducts(products) {
    const container = document.getElementById("productsList");
    if (!products || !products.length) {
        container.innerHTML = '<p class="placeholder-text">No hay productos resumidos para esta sesion.</p>';
        return;
    }

    container.innerHTML = products.slice(0, 8).map((product) => `
        <div class="product-card">
            <h4>${escapeHtml(product.nombre || "Producto sin nombre")}</h4>
            <div class="sku">${escapeHtml(product.sku || "Sin SKU")}</div>
            <div class="product-stats">
                <span>Detecciones: ${escapeHtml(formatNumber(product.count || 0))}</span>
                <span>Primera vez: ${escapeHtml(formatMilliseconds(product.first_seen_ms))}</span>
            </div>
        </div>
    `).join("");
}

function renderEvidence(bundle) {
    const container = document.getElementById("evidencePanel");
    const scenarioItems = (bundle.scenarioIds || [])
        .map((scenarioId) => SCENARIOS.find((item) => item.id === scenarioId))
        .filter(Boolean);

    const items = [
        {
            title: "Producto prioritario",
            body: getTopProductName(bundle) || "No se identifico un producto principal.",
            note: "Usa este producto como ancla entre dashboard y chat.",
        },
        {
            title: "Correlacion dominante",
            body: getTopCorrelation(bundle) || "No se identifico una correlacion dominante.",
            note: "Sirve para abrir correlaciones y justificar el hallazgo.",
        },
        {
            title: "Escenarios vinculados",
            body: scenarioItems.map((item) => item.title).join(", ") || "Sin clasificacion visible.",
            note: "Mantiene la lectura alineada al dashboard de eventos.",
        },
        {
            title: "Cobertura operativa",
            body: `Cobertura estimada ${formatPercent(extractCoverage(bundle.metrics || {}, bundle.graphSummary || {}))} con ${formatNumber(bundle.products ? bundle.products.unique_products : 0)} productos unicos.`,
            note: "Complementa el contexto del caso activo.",
        },
    ];

    container.innerHTML = items.map((item) => `
        <div class="evidence-item">
            <h4>${escapeHtml(item.title)}</h4>
            <p>${escapeHtml(item.body)}</p>
            <small>${escapeHtml(item.note)}</small>
        </div>
    `).join("");
}

function buildSessionHeroCopy(bundle, session) {
    const timeline = bundle.timeline && bundle.timeline.timeline ? bundle.timeline.timeline : [];
    const topProduct = getTopProductName(bundle);
    const topCorrelation = getTopCorrelation(bundle);
    const scenarioTitles = (bundle.scenarioIds || [])
        .map((id) => SCENARIOS.find((item) => item.id === id))
        .filter(Boolean)
        .map((item) => item.title);

    return `Sesion en ${session.location_name || "ubicacion no especificada"} con ${formatNumber(timeline.length)} segmentos, foco en ${topProduct || "sus productos detectados"} y lectura alineada a ${scenarioTitles[0] || "escenarios operativos"}. ${topCorrelation ? `Hallazgo sugerido: ${topCorrelation}.` : ""}`;
}

function renderSuggestedQuestions() {
    const container = document.getElementById("suggestedQuestions");
    container.innerHTML = QUESTION_LIBRARY.map((question) => `
        <button class="question-chip" type="button" data-question="${escapeHtml(question)}">${escapeHtml(question)}</button>
    `).join("");

    container.querySelectorAll(".question-chip").forEach((button) => {
        button.addEventListener("click", () => askQuestion(button.dataset.question));
    });
}

function seedChat() {
    const chat = document.getElementById("chatMessages");
    chat.innerHTML = "";
    appendChatMessage("assistant", "Soy el asistente de Micia Ambulante. Puedo resumir la sesion activa, sus productos, correlaciones y escenarios operativos.");
}

function resetChatForSession() {
    seedChat();
    const bundle = state.currentBundle;
    if (!bundle) return;
    appendChatMessage("assistant", `Contexto cargado para ${bundle.sessionId}. Ya puedes consultar productos, correlaciones y escenarios relacionados.`);
}

function submitChatQuestion() {
    const input = document.getElementById("chatInput");
    const question = input.value.trim();
    if (!question) return;
    input.value = "";
    askQuestion(question);
}

function askQuestion(question) {
    appendChatMessage("user", question);
    appendChatMessage("assistant", buildChatAnswer(question));
    setText("chatStatus", "Respuesta actualizada");
}

function buildChatAnswer(question) {
    const bundle = state.currentBundle;
    if (!bundle) {
        return "Selecciona primero una sesion para responder con contexto del timeline, productos y correlaciones.";
    }

    const lower = question.toLowerCase();
    const timeline = bundle.timeline && bundle.timeline.timeline ? bundle.timeline.timeline : [];
    const correlationCount = bundle.correlations ? bundle.correlations.total_correlations || 0 : 0;
    const uniqueProducts = bundle.products ? bundle.products.unique_products || 0 : 0;
    const scenarioTitles = (bundle.scenarioIds || [])
        .map((id) => SCENARIOS.find((item) => item.id === id))
        .filter(Boolean)
        .map((item) => item.title);
    const firstAudio = getFirstAudioExcerpt(timeline);

    if (lower.includes("resume") || lower.includes("resumen") || lower.includes("sesion")) {
        return `La sesion ${bundle.sessionId} concentra ${formatNumber(timeline.length)} segmentos, ${formatNumber(correlationCount)} correlaciones y ${formatNumber(uniqueProducts)} productos unicos. ${firstAudio ? `El extracto mas representativo es "${firstAudio}".` : ""}`;
    }

    if (lower.includes("producto")) {
        return `El producto mas visible es ${getTopProductName(bundle) || "el conjunto de productos detectados"}. Conviene abrir el panel de productos para reforzar la historia con ${formatNumber(uniqueProducts)} referencias unicas.`;
    }

    if (lower.includes("correl")) {
        return `La correlacion mas fuerte es ${getTopCorrelation(bundle) || "la principal correlacion disponible"}. Esta sesion acumula ${formatNumber(correlationCount)} hallazgos y cobertura estimada de ${formatPercent(extractCoverage(bundle.metrics || {}, bundle.graphSummary || {}))}.`;
    }

    if (lower.includes("escenario") || lower.includes("categoria") || lower.includes("operativo")) {
        return `Los escenarios mas coherentes para esta sesion son ${scenarioTitles.join(", ") || "los escenarios operativos visibles"}. Eso permite conectar la lectura de eventos con productos y correlaciones del caso activo.`;
    }

    return "Puedo responder desde la sesion activa. Intenta con preguntas sobre resumen, productos, correlaciones o escenarios operativos.";
}

function appendChatMessage(role, text) {
    const container = document.getElementById("chatMessages");
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${role}`;
    bubble.innerHTML = `<small>${role === "assistant" ? "Asistente" : "Operador"}</small>${escapeHtml(text).replace(/\n/g, "<br>")}`;
    container.appendChild(bubble);
    container.scrollTop = container.scrollHeight;
}

async function searchSession() {
    const sessionId = document.getElementById("sessionSearch").value.trim();
    if (!sessionId) return;

    const known = state.sessions.find((item) => item.session_id === sessionId);
    if (known) {
        await selectSession(sessionId, true);
        return;
    }

    try {
        const status = await fetchJson(`/api/sessions/${sessionId}/status`, 2500);
        const session = normalizeSessions([{
            session_id: sessionId,
            status: status.status || "completed",
            created_at: status.created_at,
            current_stage: status.current_stage,
            location_name: "Sesion buscada",
        }], "live")[0];
        state.sessions = mergeSessions([session], state.sessions);
        renderSessionInventory();
        await selectSession(sessionId, true);
    } catch (error) {
        appendChatMessage("assistant", `No encontre la sesion ${sessionId}. Usa una de las sesiones visibles para mantener la historia del panel consistente.`);
    }
}

function setLoadingSessionState(sessionId) {
    setText("sessionHeroTitle", sessionId);
    setText("sessionHeroCopy", "Cargando timeline, correlaciones y productos...");
    document.getElementById("timelineContainer").innerHTML = '<p class="placeholder-text">Cargando timeline...</p>';
    document.getElementById("correlationsList").innerHTML = '<p class="placeholder-text">Cargando correlaciones...</p>';
    document.getElementById("productsList").innerHTML = '<p class="placeholder-text">Cargando productos...</p>';
    document.getElementById("segmentDetail").innerHTML = '<p class="placeholder-text">Preparando detalle...</p>';
    document.getElementById("evidencePanel").innerHTML = '<p class="placeholder-text">Preparando escenarios relacionados...</p>';
}

function renderEmptySessionState() {
    setText("sessionHeroTitle", "Sin sesion seleccionada");
    setText("sessionHeroCopy", "No hay sesion activa cargada.");
    ["sessionMetricSegments", "sessionMetricCorrelations", "sessionMetricProducts", "sessionMetricCoverage", "sessionMetricStage"].forEach((id) => setText(id, "-"));
    document.getElementById("timelineContainer").innerHTML = '<p class="placeholder-text">No hay timeline disponible.</p>';
    document.getElementById("correlationsList").innerHTML = '<p class="placeholder-text">No hay correlaciones disponibles.</p>';
    document.getElementById("productsList").innerHTML = '<p class="placeholder-text">No hay productos disponibles.</p>';
    document.getElementById("segmentDetail").innerHTML = '<p class="placeholder-text">No hay detalle disponible.</p>';
    document.getElementById("evidencePanel").innerHTML = '<p class="placeholder-text">No hay escenarios relacionados.</p>';
}

function showSection(sectionId) {
    document.querySelectorAll(".section").forEach((section) => section.classList.remove("active"));
    document.querySelectorAll(".view-tab").forEach((item) => item.classList.remove("active"));
    const section = document.getElementById(sectionId);
    if (section) {
        section.classList.add("active");
    }
    document.querySelectorAll(".view-tab").forEach((button) => {
        if (button.dataset.section === sectionId) {
            button.classList.add("active");
        }
    });
}

function aggregateTopProducts() {
    const items = Object.entries(DEMO_PREVIEW.bundles).flatMap(([sessionId, bundle]) => {
        const session = DEMO_PREVIEW.sessions.find((entry) => entry.session_id === sessionId);
        return (bundle.products && bundle.products.products ? bundle.products.products : []).map((product) => ({
            ...product,
            sessionId,
            location: session ? session.location_name : "Ubicacion",
            category: inferCategoryFromProduct(product.nombre),
            trend: product.nombre.includes("La Roche")
                ? 9.1
                : product.nombre.includes("Lemon Flu") || product.nombre.includes("GenFar Grip")
                    ? 7.3
                    : product.nombre.includes("ILTUX")
                        ? 5.8
                        : 3.4,
        }));
    });

    return items.sort((a, b) => (b.count || 0) - (a.count || 0)).slice(0, 5);
}

function inferCategoryFromProduct(name) {
    const lower = String(name || "").toLowerCase();
    if (lower.includes("la roche") || lower.includes("anthelios") || lower.includes("efeclar")) return "Dermocosmetica";
    if (lower.includes("iltux")) return "Presion";
    if (lower.includes("oralit")) return "Complemento";
    if (lower.includes("lemon flu") || lower.includes("genfar grip")) return "Gripe";
    if (lower.includes("koofer") || lower.includes("kufer")) return "Higado";
    return "General";
}

function inferScenarioIds(requests) {
    const productsResult = getSettledValue(requests[5]);
    const correlationsResult = getSettledValue(requests[4]);
    const productNames = productsResult && productsResult.products ? productsResult.products.map((item) => String(item.nombre || "").toLowerCase()) : [];
    const correlationNames = correlationsResult && correlationsResult.correlations ? correlationsResult.correlations.map((item) => String(item.tipo || "").toLowerCase()) : [];
    const result = ["consultas-asesoramiento"];
    if (productNames.some((name) => name.includes("lemon flu") || name.includes("genfar grip") || name.includes("oralit"))) result.push("disponibilidad-busqueda");
    if (productNames.some((name) => name.includes("iltux"))) result.push("validacion-recetas");
    if (productNames.some((name) => name.includes("la roche") || name.includes("anthelios"))) result.push("productos-especiales");
    if (correlationNames.some((name) => name.includes("promocion"))) result.push("procesamiento-pagos");
    return [...new Set(result)];
}

function normalizeSessions(sessions, source) {
    return sessions.map((session) => ({
        session_id: session.session_id || session.id || "",
        status: session.status || "completed",
        created_at: session.created_at || null,
        completed_at: session.completed_at || null,
        current_stage: session.current_stage || "Lectura consolidada",
        duration: session.duration || null,
        total_frames: session.total_frames || session.frames_received || session.segments || null,
        location_id: session.location_id || session.location || null,
        location_name: session.location_name || session.location || "Ubicacion no especificada",
        source,
    }));
}

function mergeSessions(primary, secondary) {
    const map = new Map();
    [...secondary, ...primary].forEach((session) => {
        map.set(session.session_id, session);
    });
    return [...map.values()];
}

function filterSessions(sessions, status) {
    if (!status) return sessions;
    return sessions.filter((session) => session.status === status);
}

function createOrUpdateChart(existingChart, canvasId, type, data, options) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return existingChart;
    if (existingChart) existingChart.destroy();
    return new Chart(canvas.getContext("2d"), {
        type,
        data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: {
                        boxWidth: 12,
                        color: "#475569",
                    },
                },
            },
            ...options,
        },
    });
}

async function fetchJson(path, timeoutMs = 4000) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), timeoutMs);
    try {
        const response = await fetch(`${API_BASE}${path}`, { signal: controller.signal });
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        return await response.json();
    } finally {
        window.clearTimeout(timer);
    }
}

function getSettledValue(result) {
    return result.status === "fulfilled" ? result.value : null;
}

function extractCoverage(metrics, graphSummary) {
    const correlationMetrics = metrics.correlation_metrics || {};
    return correlationMetrics.cobertura_audio_video || graphSummary.cobertura || 0;
}

function getFirstAudioExcerpt(timeline) {
    const segment = (timeline || []).find((item) => item.audio && item.audio.text);
    return segment ? truncate(segment.audio.text, 160) : "";
}

function getTopProductName(bundle) {
    const products = bundle.products && bundle.products.products ? bundle.products.products : [];
    if (!products.length) return "";
    return [...products].sort((a, b) => (b.count || 0) - (a.count || 0))[0].nombre || "";
}

function getTopCorrelation(bundle) {
    const correlations = bundle.correlations && bundle.correlations.correlations ? bundle.correlations.correlations : [];
    if (!correlations.length) return "";
    const top = [...correlations].sort((a, b) => (b.score || 0) - (a.score || 0))[0];
    return top && top.tipo ? `${top.tipo} (${formatPercent((top.score || 0) * 100)})` : "";
}

function formatMilliseconds(ms) {
    if (ms === null || ms === undefined) return "--:--";
    const totalSeconds = Math.floor(ms / 1000);
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function formatDateTime(value) {
    if (!value) return "Sin fecha";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return date.toLocaleString("es-EC", {
        year: "numeric",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
    });
}

function formatPercent(value) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
    return `${Number(value).toFixed(1)}%`;
}

function formatNumber(value) {
    if (value === null || value === undefined || value === "") return "-";
    return new Intl.NumberFormat("es-EC").format(Number(value));
}

function truncate(value, maxLength) {
    if (!value) return "";
    return value.length > maxLength ? `${value.slice(0, maxLength - 1)}...` : value;
}

function setText(id, value) {
    const element = document.getElementById(id);
    if (element) {
        element.textContent = value;
    }
}

function setClass(id, className) {
    const element = document.getElementById(id);
    if (element) {
        element.className = className;
    }
}

function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}
