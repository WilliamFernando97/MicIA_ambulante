import { useCallback, useEffect, useState } from 'react'
import {
  apiClient,
  normalizeKpis,
  normalizeSessionsResponse,
} from '../api/client'

function firstFulfilled(result, fallback) {
  return result.status === 'fulfilled' ? result.value : fallback
}

export function useDashboardData(periodDays) {
  const [health, setHealth] = useState(null)
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [comparisonSessionId, setComparisonSessionId] = useState(null)
  const [comparisonSummary, setComparisonSummary] = useState(null)

  const [overviewSummary, setOverviewSummary] = useState(null)
  const [correlationDistribution, setCorrelationDistribution] = useState(null)
  const [correlationScores, setCorrelationScores] = useState(null)
  const [timelineCoverage, setTimelineCoverage] = useState(null)
  const [videoDetectedProducts, setVideoDetectedProducts] = useState(null)

  const [sessionStatus, setSessionStatus] = useState(null)
  const [sessionResults, setSessionResults] = useState(null)
  const [sessionTimeline, setSessionTimeline] = useState(null)
  const [productsSummary, setProductsSummary] = useState(null)
  const [sessionCorrelations, setSessionCorrelations] = useState(null)
  const [sessionMetrics, setSessionMetrics] = useState(null)
  const [sessionGraphSummary, setSessionGraphSummary] = useState(null)

  const [loadingOverview, setLoadingOverview] = useState(true)
  const [loadingSessions, setLoadingSessions] = useState(true)
  const [loadingSession, setLoadingSession] = useState(false)

  const [overviewError, setOverviewError] = useState(null)
  const [sessionsError, setSessionsError] = useState(null)
  const [sessionError, setSessionError] = useState(null)

  const loadOverview = useCallback(async () => {
    setLoadingOverview(true)
    setLoadingSessions(true)
    setOverviewError(null)
    setSessionsError(null)

    const [
      healthResult,
      summaryResult,
      distributionResult,
      scoresResult,
      coverageResult,
      productsResult,
      sessionsResult,
    ] = await Promise.allSettled([
      apiClient.getHealth(),
      apiClient.getMultimodalSummary(periodDays),
      apiClient.getCorrelationDistribution(periodDays),
      apiClient.getCorrelationScores(periodDays),
      apiClient.getTimelineCoverage(periodDays),
      apiClient.getVideoDetectedProducts(periodDays),
      apiClient.listSessions(),
    ])

    setHealth(firstFulfilled(healthResult, null))
    setOverviewSummary(firstFulfilled(summaryResult, null))
    setCorrelationDistribution(firstFulfilled(distributionResult, null))
    setCorrelationScores(firstFulfilled(scoresResult, null))
    setTimelineCoverage(firstFulfilled(coverageResult, null))
    setVideoDetectedProducts(firstFulfilled(productsResult, null))

    if (sessionsResult.status === 'fulfilled') {
      const normalizedSessions = normalizeSessionsResponse(sessionsResult.value)
      setSessions(normalizedSessions)
      setActiveSessionId((current) => current || normalizedSessions[0]?.session_id || null)
      setComparisonSessionId((current) => {
        if (current) {
          return current
        }
        if (normalizedSessions.length > 1) {
          return normalizedSessions[1].session_id
        }
        return null
      })
    } else {
      setSessions([])
      setSessionsError(sessionsResult.reason?.message || 'No se pudo cargar el inventario de sesiones')
    }

    if (summaryResult.status === 'rejected') {
      setOverviewError(summaryResult.reason?.message || 'No se pudo cargar el overview')
    }

    setLoadingOverview(false)
    setLoadingSessions(false)
  }, [periodDays])

  const loadSession = useCallback(async (sessionId) => {
    if (!sessionId) {
      return
    }

    setLoadingSession(true)
    setSessionError(null)

    const [
      statusResult,
      resultsResult,
      timelineResult,
      productsResult,
      correlationsResult,
      metricsResult,
      graphSummaryResult,
    ] = await Promise.allSettled([
      apiClient.getSessionStatus(sessionId),
      apiClient.getSessionResults(sessionId),
      apiClient.getSessionTimeline(sessionId),
      apiClient.getProductsSummary(sessionId),
      apiClient.getSessionCorrelations(sessionId),
      apiClient.getSessionMetrics(sessionId),
      apiClient.getSessionGraphSummary(sessionId),
    ])

    setSessionStatus(firstFulfilled(statusResult, null))
    setSessionResults(firstFulfilled(resultsResult, null))
    setSessionTimeline(firstFulfilled(timelineResult, null))
    setProductsSummary(firstFulfilled(productsResult, null))
    setSessionCorrelations(firstFulfilled(correlationsResult, null))
    setSessionMetrics(firstFulfilled(metricsResult, null))
    setSessionGraphSummary(firstFulfilled(graphSummaryResult, null))

    if (
      statusResult.status === 'rejected' &&
      resultsResult.status === 'rejected' &&
      timelineResult.status === 'rejected'
    ) {
      setSessionError(statusResult.reason?.message || 'No se pudo cargar la sesion activa')
    }

    setLoadingSession(false)
  }, [])

  const loadComparison = useCallback(async (sessionId) => {
    if (!sessionId) {
      setComparisonSummary(null)
      return
    }

    try {
      const response = await apiClient.getSessionGraphSummary(sessionId)
      setComparisonSummary(response)
    } catch {
      setComparisonSummary(null)
    }
  }, [])

  const refreshAll = useCallback(async () => {
    await loadOverview()
    if (activeSessionId) {
      await loadSession(activeSessionId)
    }
    if (comparisonSessionId) {
      await loadComparison(comparisonSessionId)
    }
  }, [activeSessionId, comparisonSessionId, loadComparison, loadOverview, loadSession])

  useEffect(() => {
    loadOverview()
  }, [loadOverview])

  useEffect(() => {
    loadSession(activeSessionId)
  }, [activeSessionId, loadSession])

  useEffect(() => {
    loadComparison(comparisonSessionId)
  }, [comparisonSessionId, loadComparison])

  return {
    health,
    sessions,
    activeSessionId,
    comparisonSessionId,
    comparisonSummary,
    overviewSummary: overviewSummary
      ? { ...overviewSummary, kpis: normalizeKpis(overviewSummary) }
      : null,
    correlationDistribution,
    correlationScores,
    timelineCoverage,
    videoDetectedProducts,
    sessionStatus,
    sessionResults,
    sessionTimeline,
    productsSummary,
    sessionCorrelations,
    sessionMetrics,
    sessionGraphSummary,
    loadingOverview,
    loadingSessions,
    loadingSession,
    overviewError,
    sessionsError,
    sessionError,
    refreshAll,
    setActiveSessionId,
    setComparisonSessionId,
  }
}
