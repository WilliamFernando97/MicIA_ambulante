import { formatDate, formatNumber, formatPercent } from './formatters'

export const QUESTION_LIBRARY = [
  'Que pidio el cliente y como termino la interaccion',
  'Que productos pidio por audio y cuales se vieron en video',
  'Hubo venta efectiva, rechazo o venta perdida',
  'Que discrepancias hay entre audio y video',
]

export const OVERVIEW_PRESETS = {
  7: {
    generatedAt: '2026-03-12T17:00:00Z',
    kpis: [
      {
        label: 'Volumen Interacciones',
        value: '280',
        change: 6.8,
        positive: true,
        sub: 'Sesiones y segmentos procesados',
        tone: 'sky',
        icon: 'VI',
      },
      {
        label: 'Correlaciones Detectadas',
        value: '112',
        change: 9.3,
        positive: true,
        sub: 'Hallazgos AV consolidados',
        tone: 'purple',
        icon: 'CO',
      },
      {
        label: 'Cobertura AV',
        value: '78.6%',
        change: 3.1,
        positive: true,
        sub: 'Promedio audio-video',
        tone: 'green',
        icon: 'AV',
      },
      {
        label: 'Alertas Criticas',
        value: '26',
        change: 7.4,
        positive: false,
        sub: 'Eventos de alto impacto',
        tone: 'red',
        icon: 'AL',
      },
      {
        label: 'Venta Perdida Est.',
        value: '$184',
        change: 4.2,
        positive: false,
        sub: 'Rotura y friccion operativa',
        tone: 'amber',
        icon: 'VP',
      },
    ],
    analysis: [
      { label: 'Lun', interacciones: 42, correlaciones: 14, alertas: 4 },
      { label: 'Mar', interacciones: 46, correlaciones: 16, alertas: 3 },
      { label: 'Mie', interacciones: 48, correlaciones: 17, alertas: 3 },
      { label: 'Jue', interacciones: 51, correlaciones: 18, alertas: 4 },
      { label: 'Vie', interacciones: 55, correlaciones: 19, alertas: 5 },
      { label: 'Sab', interacciones: 39, correlaciones: 14, alertas: 3 },
      { label: 'Dom', interacciones: 32, correlaciones: 10, alertas: 2 },
    ],
    coverage: [
      { label: 'B1', cobertura: 74, confianza: 69 },
      { label: 'B2', cobertura: 77, confianza: 72 },
      { label: 'B3', cobertura: 80, confianza: 75 },
      { label: 'B4', cobertura: 79, confianza: 73 },
      { label: 'B5', cobertura: 83, confianza: 78 },
      { label: 'B6', cobertura: 76, confianza: 71 },
      { label: 'B7', cobertura: 72, confianza: 67 },
    ],
  },
  30: {
    generatedAt: '2026-03-12T17:00:00Z',
    kpis: [
      {
        label: 'Volumen Interacciones',
        value: '582',
        change: 14.2,
        positive: true,
        sub: 'Sesiones y segmentos analizados',
        tone: 'sky',
        icon: 'VI',
      },
      {
        label: 'Correlaciones Detectadas',
        value: '246',
        change: 11.6,
        positive: true,
        sub: 'Audio-video sincronizado',
        tone: 'purple',
        icon: 'CO',
      },
      {
        label: 'Cobertura AV',
        value: '81.3%',
        change: 4.5,
        positive: true,
        sub: 'Cobertura promedio del pipeline',
        tone: 'green',
        icon: 'AV',
      },
      {
        label: 'Alertas Criticas',
        value: '108',
        change: 8.9,
        positive: false,
        sub: 'Riesgos operativos priorizados',
        tone: 'red',
        icon: 'AL',
      },
      {
        label: 'Venta Perdida Est.',
        value: '$768',
        change: 6.2,
        positive: false,
        sub: 'Friccion, falta stock y abandono',
        tone: 'amber',
        icon: 'VP',
      },
    ],
    analysis: [
      { label: 'Sem 1', interacciones: 121, correlaciones: 54, alertas: 26 },
      { label: 'Sem 2', interacciones: 138, correlaciones: 61, alertas: 24 },
      { label: 'Sem 3', interacciones: 152, correlaciones: 64, alertas: 29 },
      { label: 'Sem 4', interacciones: 171, correlaciones: 67, alertas: 29 },
    ],
    coverage: [
      { label: 'B1', cobertura: 76, confianza: 71 },
      { label: 'B2', cobertura: 78, confianza: 73 },
      { label: 'B3', cobertura: 81, confianza: 76 },
      { label: 'B4', cobertura: 84, confianza: 79 },
      { label: 'B5', cobertura: 82, confianza: 78 },
      { label: 'B6', cobertura: 85, confianza: 80 },
      { label: 'B7', cobertura: 79, confianza: 74 },
      { label: 'B8', cobertura: 83, confianza: 77 },
    ],
  },
  90: {
    generatedAt: '2026-03-12T17:00:00Z',
    kpis: [
      {
        label: 'Volumen Interacciones',
        value: '894',
        change: 18.4,
        positive: true,
        sub: 'Acumulado trimestral analizado',
        tone: 'sky',
        icon: 'VI',
      },
      {
        label: 'Correlaciones Detectadas',
        value: '388',
        change: 15.2,
        positive: true,
        sub: 'Hallazgos multimodales',
        tone: 'purple',
        icon: 'CO',
      },
      {
        label: 'Cobertura AV',
        value: '82.9%',
        change: 5.1,
        positive: true,
        sub: 'Cobertura consolidada',
        tone: 'green',
        icon: 'AV',
      },
      {
        label: 'Alertas Criticas',
        value: '362',
        change: 11.2,
        positive: false,
        sub: 'Eventos de alto impacto',
        tone: 'red',
        icon: 'AL',
      },
      {
        label: 'Venta Perdida Est.',
        value: '$924',
        change: 7.8,
        positive: false,
        sub: 'Acumulado por fricciones detectadas',
        tone: 'amber',
        icon: 'VP',
      },
    ],
    analysis: [
      { label: 'Mes 1', interacciones: 284, correlaciones: 118, alertas: 118 },
      { label: 'Mes 2', interacciones: 298, correlaciones: 126, alertas: 121 },
      { label: 'Mes 3', interacciones: 312, correlaciones: 144, alertas: 123 },
    ],
    coverage: [
      { label: 'B1', cobertura: 77, confianza: 73 },
      { label: 'B2', cobertura: 79, confianza: 75 },
      { label: 'B3', cobertura: 81, confianza: 76 },
      { label: 'B4', cobertura: 84, confianza: 79 },
      { label: 'B5', cobertura: 86, confianza: 81 },
      { label: 'B6', cobertura: 85, confianza: 80 },
      { label: 'B7', cobertura: 83, confianza: 78 },
    ],
  },
}

export const CATEGORY_DATA = [
  { name: 'Consultas y asesoramiento', value: 26, color: '#0ea5e9' },
  { name: 'Disponibilidad y busqueda', value: 21, color: '#22d3ee' },
  { name: 'Validacion de recetas', value: 17, color: '#8b5cf6' },
  { name: 'Interrupciones', value: 13, color: '#f59e0b' },
  { name: 'Productos especiales', value: 12, color: '#ef4444' },
  { name: 'Seguimiento y recordatorios', value: 11, color: '#94a3b8' },
]

export const ALERTS = [
  {
    severity: 'high',
    title: 'Producto defectuoso',
    body: 'En session_1773172511153_bfwni0 se descarta un producto de gripe por estar defectuoso y sin stock.',
    time: 'Ultima corrida',
  },
  {
    severity: 'medium',
    title: 'Venta parcialmente perdida',
    body: 'En session_1773173611185_1domia hubo aceptacion parcial del bundle dermocosmetico.',
    time: 'Ultima corrida',
  },
  {
    severity: 'medium',
    title: 'Fallback de protocolo',
    body: 'Ambas sesiones cayeron a evaluacion determinista con score 70/100.',
    time: 'Harmony prompt 10',
  },
  {
    severity: 'low',
    title: 'Cross-selling aceptado',
    body: 'Oralit y Efeclar se detectan como complementos aceptados dentro de la interaccion.',
    time: 'Analisis consolidado',
  },
]

export const SCENARIOS = [
  {
    id: 'disponibilidad-busqueda',
    title: 'Disponibilidad y Busqueda',
    tone: 'sky',
    impact: 'alto',
    description: 'Escenarios de busqueda, falta de stock o reemplazo inmediato durante la atencion.',
    examples: [
      'Producto defectuoso descartado antes de la venta.',
      'Alternativa Lemon Flu ofrecida por ausencia del producto inicial.',
      'Busqueda de otro sabor de suero oral no disponible.',
    ],
  },
  {
    id: 'validacion-recetas',
    title: 'Validacion de Recetas',
    tone: 'purple',
    impact: 'alto',
    description: 'Eventos donde la dispensacion regulada o la precision del producto afecta la respuesta del asesor.',
    examples: [
      'Consulta final sobre ILTUX 20mg para presion arterial.',
      'Precision del producto en higado y sobres disponibles.',
      'Confirmacion de disponibilidad antes del cierre.',
    ],
  },
  {
    id: 'consultas-asesoramiento',
    title: 'Consultas y Asesoramiento',
    tone: 'green',
    impact: 'medio',
    description: 'Conversaciones donde se orienta al cliente sobre gripe, higado, piel y alivio complementario.',
    examples: [
      'Gripe brutal con recomendacion alternativa.',
      'Combo de GenFar Grip, Lemon Flu y Oralit.',
      'Recomendacion de Kufer Q para higado.',
    ],
  },
  {
    id: 'interrupciones',
    title: 'Interrupciones',
    tone: 'amber',
    impact: 'medio',
    description: 'Momentos donde la interaccion cambia de necesidad o se abre un nuevo frente de recomendacion.',
    examples: [
      'Paso de gripe a higado y luego a dermocosmetica.',
      'Cambio de objetivo por producto para el esposo.',
      'Consulta adicional por protector labial y manteca de cacao.',
    ],
  },
  {
    id: 'procesamiento-pagos',
    title: 'Procesamiento de Pagos',
    tone: 'green',
    impact: 'bajo',
    description: 'Cierre comercial, promociones aplicadas y conversion efectiva o mixta de la recomendacion.',
    examples: [
      'Cuatro productos facturados en la sesion bfwni0.',
      'Cierre con pago despues de seleccion parcial en 1domia.',
      'Promocion detectada en GenFar Grip y Kufer Q.',
    ],
  },
  {
    id: 'productos-especiales',
    title: 'Productos Especiales',
    tone: 'red',
    impact: 'alto',
    description: 'Productos de mayor especificidad o combinaciones sensibles dentro de la recomendacion.',
    examples: [
      'La Roche-Posay Anthelios y crema Efeclar en cross-selling.',
      'ILTUX 20mg como necesidad puntual adicional.',
      'Combinacion de productos para piel con aceptacion parcial.',
    ],
  },
  {
    id: 'problemas-tecnicos',
    title: 'Problemas Tecnicos',
    tone: 'amber',
    impact: 'alto',
    description: 'Fricciones del pipeline analitico que afectan la lectura consolidada, no la atencion comercial.',
    examples: [
      "audio_anonymize falla con 'str' object has no attribute 'get'.",
      'Correlacion timestamp-based en cero en ambas sesiones.',
      'Prompt 02 y 10 de Harmony caen a fallback.',
    ],
  },
  {
    id: 'seguimiento-recordatorios',
    title: 'Seguimiento y Recordatorios',
    tone: 'sky',
    impact: 'bajo',
    description: 'Recomendaciones complementarias o continuidad sugerida desde la conversacion comercial.',
    examples: [
      'Cross-selling de Efeclar junto con bloqueador.',
      'Oralit como complemento de deshidratacion.',
      'Continuidad del alivio sintomatico y cuidado de piel.',
    ],
  },
]

export const SESSION_SCENARIO_MAP = {
  session_1773172511153_bfwni0: [
    'disponibilidad-busqueda',
    'consultas-asesoramiento',
    'procesamiento-pagos',
    'seguimiento-recordatorios',
  ],
  session_1773173611185_1domia: [
    'validacion-recetas',
    'consultas-asesoramiento',
    'interrupciones',
    'productos-especiales',
  ],
}

export const TOP_PRODUCTS_FALLBACK = [
  {
    nombre: 'Lemon Flu',
    sessionId: 'session_1773172511153_bfwni0',
    location: 'Sucursal principal',
    count: 6,
    trend: 11.2,
    category: 'Gripe',
  },
  {
    nombre: 'Kufer Q',
    sessionId: 'session_1773172511153_bfwni0',
    location: 'Sucursal principal',
    count: 4,
    trend: 7.1,
    category: 'Higado',
  },
  {
    nombre: 'GenFar Grip',
    sessionId: 'session_1773173611185_1domia',
    location: 'Sucursal principal',
    count: 7,
    trend: 8.6,
    category: 'Gripe',
  },
  {
    nombre: 'Oralit',
    sessionId: 'session_1773173611185_1domia',
    location: 'Sucursal principal',
    count: 5,
    trend: 6.4,
    category: 'Hidratacion',
  },
]

export function getOverviewPreset(periodDays) {
  return OVERVIEW_PRESETS[periodDays] || OVERVIEW_PRESETS[30]
}

export function getScenarioIdsForSession(sessionId) {
  return SESSION_SCENARIO_MAP[sessionId] || []
}

export function buildTopProducts(videoDetectedProducts) {
  const liveItems = Array.isArray(videoDetectedProducts?.data) ? videoDetectedProducts.data : []
  const filteredLive = liveItems
    .filter((item) => Number(item?.detections || 0) > 0)
    .slice(0, 4)
    .map((item, index) => ({
      nombre: item.nombre || item.sku || `Producto ${index + 1}`,
      sessionId: item.session_id || 'sesion_visible',
      location: item.location_name || 'Sucursal principal',
      count: Number(item.detections || 0),
      trend: 5 + index * 1.4,
      category: item.category || 'Detectado',
    }))

  return filteredLive.length ? filteredLive : TOP_PRODUCTS_FALLBACK
}

export function buildSessionNarrative(session, timeline, productsSummary, correlations, scenarioIds) {
  const scenarioTitles = scenarioIds
    .map((scenarioId) => SCENARIOS.find((item) => item.id === scenarioId)?.title)
    .filter(Boolean)

  const firstAudio = timeline?.[0]?.audio?.text || 'No hay extracto disponible'
  const topProduct = productsSummary?.top_products?.[0]?.nombre || productsSummary?.products?.[0]?.nombre

  return [
    `La sesion ${session?.session_id || 'activa'} pertenece a ${session?.location_name || session?.location_id || 'la ubicacion seleccionada'}.`,
    `Resume ${formatNumber(timeline?.length || 0)} segmentos, ${formatNumber(correlations?.length || 0)} correlaciones y ${formatNumber(productsSummary?.unique_products || 0)} productos unicos.`,
    `El producto principal para contar la historia es ${topProduct || 'el conjunto de productos detectados'}.`,
    `Escenarios sugeridos: ${scenarioTitles.join(', ') || 'Sin clasificacion visible'}.`,
    `Extracto clave: ${firstAudio}`,
  ]
}

export function buildEvidenceItems(session, graphSummary, productsSummary, correlations, scenarioIds) {
  const scenarioTitles = scenarioIds
    .map((scenarioId) => SCENARIOS.find((item) => item.id === scenarioId)?.title)
    .filter(Boolean)

  const topCorrelation = [...(correlations || [])].sort((a, b) => (b.score || 0) - (a.score || 0))[0]
  const topProduct = productsSummary?.top_products?.[0]?.nombre || productsSummary?.products?.[0]?.nombre

  return [
    {
      title: 'Producto prioritario',
      body: topProduct || 'No se identifico un producto principal.',
      note: 'Usa este producto como ancla entre dashboard y chat.',
    },
    {
      title: 'Correlacion dominante',
      body: topCorrelation
        ? `${topCorrelation.tipo || 'Correlacion'} con score ${formatPercent((topCorrelation.score || 0) * 100)}`
        : 'No se identifico una correlacion dominante.',
      note: 'Sirve para abrir correlaciones y justificar el hallazgo.',
    },
    {
      title: 'Escenarios vinculados',
      body: scenarioTitles.join(', ') || 'Sin clasificacion visible.',
      note: 'Mantiene la lectura alineada al dashboard de eventos.',
    },
    {
      title: 'Cobertura operativa',
      body: `Cobertura estimada ${formatPercent(graphSummary?.cobertura)} con ${formatNumber(productsSummary?.unique_products || 0)} productos unicos.`,
      note: 'Complementa el contexto del caso activo.',
    },
  ]
}

export function buildSessionHeroCopy(session, timeline, productsSummary, correlations, scenarioIds) {
  const scenarioTitle =
    SCENARIOS.find((item) => item.id === scenarioIds?.[0])?.title || 'escenarios operativos'
  const topProduct = productsSummary?.top_products?.[0]?.nombre || 'sus productos detectados'
  const topCorrelation = [...(correlations || [])].sort((a, b) => (b.score || 0) - (a.score || 0))[0]

  return `Sesion en ${session?.location_name || 'ubicacion no especificada'} con ${formatNumber(
    timeline?.length || 0,
  )} segmentos, foco en ${topProduct} y lectura alineada a ${scenarioTitle}. ${
    topCorrelation ? `Hallazgo sugerido: ${topCorrelation.tipo}.` : ''
  }`
}

export function getGeneratedAtLabel(periodDays) {
  return formatDate(getOverviewPreset(periodDays).generatedAt)
}
