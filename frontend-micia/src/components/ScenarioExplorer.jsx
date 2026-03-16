export function ScenarioExplorer({
  scenarios = [],
  selectedScenarioId,
  onSelectScenario,
  relatedSessions = [],
}) {
  const activeScenario =
    scenarios.find((item) => item.id === selectedScenarioId) || scenarios[0] || null

  return (
    <section className="panel-card">
      <div className="card-title-row">
        <div>
          <h3>Categorias y escenarios</h3>
          <small>Basado en el dashboard de eventos de referencia</small>
        </div>
      </div>

      <div className="scenario-layout">
        <div className="scenario-grid">
          {scenarios.map((scenario) => (
            <div
              key={scenario.id}
              className={`scenario-card ${scenario.id === selectedScenarioId ? 'active' : ''}`}
              data-tone={scenario.tone}
              onClick={() => onSelectScenario(scenario.id)}
            >
              <div className="scenario-head">
                <span className="scenario-title">{scenario.title}</span>
                <span className="impact">{scenario.impact}</span>
              </div>
              <p className="scenario-copy scenario-copy-compact">{scenario.description}</p>
              <div className="scenario-tags">
                <span className="chip-pill">{scenario.examples.length} casos</span>
                <span className="chip-pill">{relatedSessions.length} sesiones</span>
              </div>
            </div>
          ))}
        </div>

        <div className="scenario-detail">
          {!activeScenario ? (
            <p className="placeholder-text">No hay escenarios disponibles.</p>
          ) : (
            <div className="scenario-detail-card">
              <div>
                <div className="meta-caption">Escenario activo</div>
                <h4>{activeScenario.title}</h4>
                <p>{activeScenario.description}</p>
              </div>
              <ul className="scenario-examples">
                {activeScenario.examples.map((example) => (
                  <li key={example}>{example}</li>
                ))}
              </ul>
              <div>
                <div className="meta-caption">Sesiones relacionadas</div>
                <div className="related-sessions">
                  {relatedSessions.map((sessionId) => (
                    <span className="soft-pill" key={sessionId}>
                      {sessionId}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
