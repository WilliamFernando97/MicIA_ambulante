const API_PREFIX = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || ''

async function request(path, options = {}) {
  const response = await fetch(`${API_PREFIX}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })

  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Request failed: ${response.status}`)
  }

  return response.json()
}

export const apiClient = {
  getHealth() {
    return request('/health')
  },
  listSessions() {
    return request('/api/sessions')
  },
  getMultimodalSummary(periodDays) {
    return request(`/api/charts/multimodal/summary?period_days=${periodDays}`)
  },
  getCorrelationDistribution(periodDays) {
    return request(`/api/charts/correlation/distribution?period_days=${periodDays}`)
  },
  getCorrelationScores(periodDays) {
    return request(`/api/charts/correlation/scores?period_days=${periodDays}`)
  },
  getTimelineCoverage(periodDays) {
    return request(`/api/charts/timeline/coverage?period_days=${periodDays}`)
  },
  getVideoDetectedProducts(periodDays) {
    return request(`/api/charts/products/video-detected?period_days=${periodDays}`)
  },
  getSessionStatus(sessionId) {
    return request(`/api/sessions/${sessionId}/status`)
  },
  getSessionResults(sessionId) {
    return request(`/api/sessions/${sessionId}/results`)
  },
  getSessionTimeline(sessionId) {
    return request(`/api/timeline/${sessionId}`)
  },
  getProductsSummary(sessionId) {
    return request(`/api/timeline/${sessionId}/products/summary`)
  },
  getSessionCorrelations(sessionId) {
    return request(`/api/timeline/${sessionId}/correlations`)
  },
  getSessionMetrics(sessionId) {
    return request(`/api/timeline/${sessionId}/metrics`)
  },
  getSessionGraphSummary(sessionId) {
    return request(`/api/neo4j/sessions/${sessionId}/summary`)
  },
  chatGraph(payload) {
    return request('/api/chat/graph', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
}

export function normalizeSessionsResponse(response) {
  return Array.isArray(response?.sessions) ? response.sessions : []
}

export function normalizeKpis(response) {
  return Array.isArray(response?.kpis) ? response.kpis : []
}
