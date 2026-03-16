export function KpiOverview({ kpis, loading, error }) {
  const items = kpis || []

  return (
    <section>
      <div className="card-title-row section-title-row">
        <div>
          <h2>KPIs ejecutivos</h2>
          <p className="muted">Fuente: `/api/charts/multimodal/summary`</p>
        </div>
      </div>

      {loading ? <p className="muted">Cargando overview...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      <div className="kpi-grid">
        {items.map((kpi) => (
          <article key={kpi.label} className={`kpi-card ${kpi.tone || 'sky'}`}>
            <div className="kpi-head">
              <span className={`kpi-icon ${kpi.tone || 'sky'}`}>{kpi.icon}</span>
              <span className={`kpi-change ${kpi.positive ? 'positive' : 'negative'}`}>
                {kpi.positive ? '▲' : '▼'} {Math.abs(Number(kpi.change || 0)).toFixed(1)}%
              </span>
            </div>
            <div className="kpi-label">{kpi.label}</div>
            <div className="kpi-value">{kpi.value}</div>
            <div className="kpi-sub">{kpi.sub}</div>
          </article>
        ))}
      </div>
    </section>
  )
}
