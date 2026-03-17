import { useEffect, useMemo, useState } from 'react'
import { AppShell } from './components/AppShell'
import { SessionInventoryPanel } from './components/SessionInventoryPanel'
import { KpiOverview } from './components/KpiOverview'
import { ChartPanels } from './components/ChartPanels'
import { ScenarioExplorer } from './components/ScenarioExplorer'
import { SessionTimeline } from './components/SessionTimeline'
import { ProductsPanel } from './components/ProductsPanel'
import { CorrelationPanel } from './components/CorrelationPanel'
import { ChatPanel } from './components/ChatPanel'
import { useDashboardData } from './hooks/useDashboardData'
import { formatDate, formatDurationMs, formatPercent } from './lib/formatters'
import {
  ALERTS,
  CATEGORY_DATA,
  SCENARIOS,
  buildEvidenceItems,
  buildSessionHeroCopy,
  buildSessionNarrative,
  buildTopProducts,
  getGeneratedAtLabel,
  getOverviewPreset,
  getScenarioIdsForSession,
} from './lib/demoContent'

function App() {
  const [periodDays, setPeriodDays] = useState(30)
  const [activeSection, setActiveSection] = useState('overview')
  const [searchValue, setSearchValue] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sessionSelectValue, setSessionSelectValue] = useState('')
  const [selectedScenarioId, setSelectedScenarioId] = useState(SCENARIOS[0]?.id || null)
  const [selectedSegmentIdx, setSelectedSegmentIdx] = useState(0)
  const dashboard = useDashboardData(periodDays)

  const activeSessionSummary = useMemo(() => {
    return dashboard.sessions.find(
      (session) => session.session_id === dashboard.activeSessionId,
    )
  }, [dashboard.activeSessionId, dashboard.sessions])

  const overviewPreset = useMemo(() => getOverviewPreset(periodDays), [periodDays])

  const filteredSessions = useMemo(() => {
    return dashboard.sessions.filter((session) => {
      const matchesSearch = searchValue
        ? session.session_id?.toLowerCase().includes(searchValue.toLowerCase())
        : true
      const matchesStatus = statusFilter ? session.status === statusFilter : true
      return matchesSearch && matchesStatus
    })
  }, [dashboard.sessions, searchValue, statusFilter])

  const scenarioIds = useMemo(() => {
    const fromResults = Array.isArray(dashboard.sessionResults?.scenarios)
      ? dashboard.sessionResults.scenarios
          .map((scenario) => scenario?.id)
          .filter(Boolean)
      : []
    const fromTimeline = (dashboard.sessionTimeline?.timeline || []).flatMap((segment) =>
      Array.isArray(segment?.scenario_ids) ? segment.scenario_ids : [],
    )
    const liveIds = [...new Set([...fromResults, ...fromTimeline])]
    if (liveIds.length) {
      return liveIds
    }
    return getScenarioIdsForSession(dashboard.activeSessionId)
  }, [dashboard.activeSessionId, dashboard.sessionResults?.scenarios, dashboard.sessionTimeline?.timeline])

  const relatedScenarios = useMemo(() => {
    if (!scenarioIds.length) {
      return SCENARIOS
    }
    return SCENARIOS.filter((scenario) => scenarioIds.includes(scenario.id))
  }, [scenarioIds])

  const timeline = dashboard.sessionTimeline?.timeline || []
  const correlations = dashboard.sessionCorrelations?.correlations || []
  const evidenceItems = useMemo(() => {
    return buildEvidenceItems(
      activeSessionSummary,
      dashboard.sessionGraphSummary,
      dashboard.productsSummary,
      correlations,
      scenarioIds,
    )
  }, [
    activeSessionSummary,
    correlations,
    dashboard.productsSummary,
    dashboard.sessionGraphSummary,
    scenarioIds,
  ])

  const activeSegment = timeline.find((segment) => segment.segment_idx === selectedSegmentIdx) || timeline[0]

  const activeSessionNarrative = useMemo(() => {
    return buildSessionNarrative(
      activeSessionSummary,
      timeline,
      dashboard.productsSummary,
      correlations,
      scenarioIds,
    )
  }, [activeSessionSummary, correlations, dashboard.productsSummary, scenarioIds, timeline])

  const sessionMetrics = [
    {
      label: 'Segmentos',
      value: timeline.length || dashboard.sessionTimeline?.total_segments || 0,
    },
    {
      label: 'Correlaciones',
      value: dashboard.sessionCorrelations?.total_correlations ?? 0,
    },
    {
      label: 'Productos',
      value: dashboard.productsSummary?.unique_products ?? 0,
    },
    {
      label: 'Cobertura',
      value: formatPercent(dashboard.sessionGraphSummary?.cobertura),
    },
    {
      label: 'Escenarios',
      value: scenarioIds.length,
    },
  ]

  const topProducts = useMemo(() => buildTopProducts(dashboard.videoDetectedProducts), [dashboard.videoDetectedProducts])

  function handleSearchSubmit() {
    if (!searchValue.trim()) {
      return
    }
    const match = dashboard.sessions.find((session) =>
      session.session_id?.toLowerCase().includes(searchValue.toLowerCase()),
    )
    if (match) {
      setSessionSelectValue(match.session_id)
      dashboard.setActiveSessionId(match.session_id)
      setActiveSection('session-focus')
    }
  }

  function handleOpenSelectedSession() {
    if (!sessionSelectValue) {
      return
    }
    dashboard.setActiveSessionId(sessionSelectValue)
    setActiveSection('session-focus')
  }

  useEffect(() => {
    if (!relatedScenarios.some((scenario) => scenario.id === selectedScenarioId)) {
      setSelectedScenarioId(relatedScenarios[0]?.id || null)
    }
  }, [relatedScenarios, selectedScenarioId])

  useEffect(() => {
    if (!filteredSessions.some((session) => session.session_id === sessionSelectValue)) {
      setSessionSelectValue(filteredSessions[0]?.session_id || '')
    }
  }, [filteredSessions, sessionSelectValue])

  useEffect(() => {
    setSelectedSegmentIdx(0)
  }, [dashboard.activeSessionId])

  return (
    <AppShell
      periodDays={periodDays}
      onPeriodChange={setPeriodDays}
      onRefresh={dashboard.refreshAll}
      generatedAtLabel={getGeneratedAtLabel(periodDays)}
      searchValue={searchValue}
      onSearchChange={setSearchValue}
      onSearchSubmit={handleSearchSubmit}
      statusFilter={statusFilter}
      onStatusFilterChange={setStatusFilter}
    >
      <main className="workspace">
        <section className="analytics-pane">
          <div className="pane-toolbar">
            <div className="view-tabs">
              <button
                className={`view-tab ${activeSection === 'overview' ? 'active' : ''}`}
                onClick={() => setActiveSection('overview')}
                type="button"
              >
                Vista general
              </button>
              <button
                className={`view-tab ${activeSection === 'session-focus' ? 'active' : ''}`}
                onClick={() => setActiveSection('session-focus')}
                type="button"
              >
                Sesion activa
              </button>
            </div>
            <div className="session-controls">
              <span className="soft-pill">
                Activa: <strong>{dashboard.activeSessionId || 'pendiente'}</strong>
              </span>
              <select
                value={sessionSelectValue}
                onChange={(event) => setSessionSelectValue(event.target.value)}
              >
                {filteredSessions.map((session) => (
                  <option key={session.session_id} value={session.session_id}>
                    {session.session_id} ·{' '}
                    {session.location_name || session.location_id || 'Sin ubicacion'}
                  </option>
                ))}
              </select>
              <button type="button" className="primary-button" onClick={handleOpenSelectedSession}>
                Abrir sesion
              </button>
            </div>
          </div>

          <section className={`section ${activeSection === 'overview' ? 'active' : ''}`}>
            <KpiOverview
              kpis={overviewPreset.kpis}
              loading={dashboard.loadingOverview}
              error={dashboard.overviewError}
            />
            <ChartPanels
              analysisSeries={overviewPreset.analysis}
              categoryData={CATEGORY_DATA}
              coverageSeries={overviewPreset.coverage}
              topProducts={topProducts}
              alerts={ALERTS}
              loading={dashboard.loadingOverview}
            />

            <div className="overview-bottom">
              <ScenarioExplorer
                scenarios={relatedScenarios}
                selectedScenarioId={selectedScenarioId}
                onSelectScenario={setSelectedScenarioId}
                relatedSessions={
                  [dashboard.activeSessionId, dashboard.comparisonSessionId].filter(Boolean)
                }
              />

              <div className="overview-stack">
                <SessionInventoryPanel
                  sessions={filteredSessions}
                  activeSessionId={dashboard.activeSessionId}
                  loading={dashboard.loadingSessions}
                  error={dashboard.sessionsError}
                  onSelect={dashboard.setActiveSessionId}
                />

                <section className="panel-card compact-card">
                  <div className="card-title-row">
                    <div>
                      <h3>Resumen de sesion</h3>
                      <small>
                        {activeSessionSummary?.session_id
                          ? `Contexto: ${activeSessionSummary.session_id}`
                          : 'Sin contexto'}
                      </small>
                    </div>
                  </div>
                  <div className="narrative-list">
                    <ul>
                      {activeSessionNarrative.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  </div>
                </section>
              </div>
            </div>
          </section>

          <section className={`section ${activeSection === 'session-focus' ? 'active' : ''}`}>
            <div className="session-summary-hero">
              <div>
                <div className="section-kicker">Sesion seleccionada</div>
                <h2>{dashboard.activeSessionId || 'Sin sesion seleccionada'}</h2>
                <p className="muted">
                  {dashboard.sessionError ||
                    buildSessionHeroCopy(
                      activeSessionSummary,
                      timeline,
                      dashboard.productsSummary,
                      correlations,
                      scenarioIds,
                    )}
                </p>
              </div>
              <div className="session-badges">
                <span className="status-pill">
                  {dashboard.sessionStatus?.status || activeSessionSummary?.status || 'sin estado'}
                </span>
                <span className="soft-pill">
                  {activeSessionSummary?.location_name || activeSessionSummary?.location_id || 'Ubicacion pendiente'}
                </span>
                <span className="soft-pill">
                  {formatDate(activeSessionSummary?.created_at)}
                </span>
              </div>
            </div>

            <div className="mini-stats-grid">
              {sessionMetrics.map((metric) => (
                <div className="mini-card" key={metric.label}>
                  <span className="mini-label">{metric.label}</span>
                  <strong>{metric.value}</strong>
                </div>
              ))}
            </div>

            <div className="session-grid">
              <SessionTimeline
                sessionId={dashboard.activeSessionId}
                sessionTimeline={dashboard.sessionTimeline}
                loading={dashboard.loadingSession}
                error={dashboard.sessionError}
                selectedSegmentIdx={selectedSegmentIdx}
                onSelectSegment={setSelectedSegmentIdx}
              />

              <div className="session-side">
                <CorrelationPanel
                  sessionId={dashboard.activeSessionId}
                  correlations={dashboard.sessionCorrelations}
                  loading={dashboard.loadingSession}
                />
                <ProductsPanel
                  sessionId={dashboard.activeSessionId}
                  productsSummary={dashboard.productsSummary}
                  loading={dashboard.loadingSession}
                />
              </div>
            </div>

            <div className="session-bottom">
              <section className="panel-card">
                <div className="card-title-row">
                  <div>
                    <h3>Detalle de interaccion</h3>
                    <small>Selecciona un segmento para ampliar</small>
                  </div>
                </div>
                <div className="detail-panel">
                  {activeSegment ? (
                    <div className="detail-block">
                      <h4>Segmento {activeSegment.segment_idx + 1}</h4>
                      <p>
                        Ventana {formatDurationMs(activeSegment.timestamp_start_ms)} -{' '}
                        {formatDurationMs(activeSegment.timestamp_end_ms)} ·{' '}
                        {formatPercent((activeSegment.correlacion?.score || 0) * 100)}
                      </p>
                      <pre>{JSON.stringify(activeSegment, null, 2)}</pre>
                    </div>
                  ) : (
                    <p className="placeholder-text">
                      Haz clic sobre un segmento del timeline para ver su detalle.
                    </p>
                  )}
                </div>
              </section>

              <section className="panel-card">
                <div className="card-title-row">
                  <div>
                    <h3>Escenarios relacionados</h3>
                    <small>Hallazgos y categorias sugeridas</small>
                  </div>
                </div>
                <div className="evidence-panel">
                  {evidenceItems.map((item) => (
                    <div className="evidence-item" key={item.title}>
                      <h4>{item.title}</h4>
                      <p>{item.body}</p>
                      <small>{item.note}</small>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          </section>
        </section>

        <aside className="chat-pane">
          <ChatPanel
            sessionId={dashboard.activeSessionId}
            comparisonSessionId={dashboard.comparisonSessionId}
            activeSession={activeSessionSummary}
            sessionTimeline={dashboard.sessionTimeline}
            sessionCorrelations={dashboard.sessionCorrelations}
            productsSummary={dashboard.productsSummary}
          />
        </aside>
      </main>
    </AppShell>
  )
}

export default App
