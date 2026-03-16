import { formatNumber } from '../lib/formatters'

function BarChartCard({ data }) {
  const maxValue = Math.max(
    ...data.flatMap((item) => [item.interacciones, item.correlaciones, item.alertas]),
    1,
  )

  return (
    <div className="simple-chart">
      <div className="chart-bars">
        {data.map((item) => (
          <div className="chart-group" key={item.label}>
            <div className="chart-columns">
              <span
                className="chart-bar sky"
                style={{ height: `${(item.interacciones / maxValue) * 100}%` }}
              />
              <span
                className="chart-bar purple"
                style={{ height: `${(item.correlaciones / maxValue) * 100}%` }}
              />
              <span
                className="chart-bar amber"
                style={{ height: `${(item.alertas / maxValue) * 100}%` }}
              />
            </div>
            <span className="chart-x-label">{item.label}</span>
          </div>
        ))}
      </div>
      <div className="chart-legend">
        <span>
          <i className="legend-swatch sky" />
          Interacciones
        </span>
        <span>
          <i className="legend-swatch purple" />
          Correlaciones
        </span>
        <span>
          <i className="legend-swatch amber" />
          Alertas
        </span>
      </div>
    </div>
  )
}

function DonutChartCard({ data }) {
  const total = data.reduce((sum, item) => sum + Number(item.value || 0), 0) || 1
  const gradient = data
    .map((item, index) => {
      const start = data
        .slice(0, index)
        .reduce((sum, current) => sum + Number(current.value || 0), 0)
      const end = start + Number(item.value || 0)
      return `${item.color} ${(start / total) * 100}% ${(end / total) * 100}%`
    })
    .join(', ')

  return (
    <div className="donut-card">
      <div className="donut-visual" style={{ background: `conic-gradient(${gradient})` }}>
        <div className="donut-hole" />
      </div>
      <div className="donut-legend">
        {data.map((item) => (
          <span key={item.name}>
            <i className="legend-swatch" style={{ background: item.color }} />
            {item.name}
          </span>
        ))}
      </div>
    </div>
  )
}

function LineChartCard({ data }) {
  const width = 420
  const height = 180
  const padding = 18
  const values = data.flatMap((item) => [item.cobertura, item.confianza])
  const maxValue = Math.max(...values, 100)
  const stepX = data.length > 1 ? (width - padding * 2) / (data.length - 1) : 0

  const buildPath = (key) =>
    data
      .map((item, index) => {
        const x = padding + index * stepX
        const y = height - padding - (Number(item[key] || 0) / maxValue) * (height - padding * 2)
        return `${index === 0 ? 'M' : 'L'} ${x} ${y}`
      })
      .join(' ')

  return (
    <div className="line-chart-card">
      <svg viewBox={`0 0 ${width} ${height}`} className="line-chart-svg">
        <path d={buildPath('cobertura')} className="line-path sky" />
        <path d={buildPath('confianza')} className="line-path purple" />
        {data.map((item) => {
          const index = data.indexOf(item)
          const x = padding + index * stepX
          const coverageY =
            height - padding - (Number(item.cobertura || 0) / maxValue) * (height - padding * 2)
          const confidenceY =
            height - padding - (Number(item.confianza || 0) / maxValue) * (height - padding * 2)

          return (
            <g key={item.label}>
              <circle cx={x} cy={coverageY} r="3.5" className="line-point sky" />
              <circle cx={x} cy={confidenceY} r="3.5" className="line-point purple" />
            </g>
          )
        })}
      </svg>
      <div className="chart-x-labels">
        {data.map((item) => (
          <span key={item.label}>{item.label}</span>
        ))}
      </div>
      <div className="chart-legend">
        <span>
          <i className="legend-swatch sky" />
          Cobertura
        </span>
        <span>
          <i className="legend-swatch purple" />
          Confianza
        </span>
      </div>
    </div>
  )
}

export function ChartPanels({ analysisSeries, categoryData, coverageSeries, topProducts, alerts, loading }) {
  return (
    <>
      <div className="hero-grid">
        <article className="panel-card chart-card chart-wide">
          <div className="card-title-row">
            <div>
              <h3>Evolucion del analisis</h3>
              <small>Interacciones, correlaciones y alertas por periodo</small>
            </div>
          </div>
          {loading ? <p className="muted">Cargando...</p> : <BarChartCard data={analysisSeries} />}
        </article>

        <article className="panel-card chart-card">
          <div className="card-title-row">
            <div>
              <h3>Distribucion de escenarios</h3>
              <small>Categorias operativas mas frecuentes</small>
            </div>
          </div>
          <DonutChartCard data={categoryData} />
        </article>
      </div>

      <div className="insight-grid">
        <article className="panel-card chart-card">
          <div className="card-title-row">
            <div>
              <h3>Cobertura y confianza</h3>
              <small>Lectura de calidad por bloque analitico</small>
            </div>
          </div>
          <LineChartCard data={coverageSeries} />
        </article>

        <article className="panel-card">
          <div className="card-title-row">
            <div>
              <h3>Top productos</h3>
              <small>Congruentes con las sesiones visibles</small>
            </div>
          </div>
          <div className="top-products-list">
            {topProducts.map((product, index) => (
              <div className="top-product-item" key={`${product.sessionId}-${product.nombre}`}>
                <div className="top-product-row">
                  <span className="top-product-rank">{index + 1}</span>
                  <span className="chip-pill">{product.category}</span>
                </div>
                <div className="top-product-name">{product.nombre}</div>
                <div className="top-product-meta">
                  {product.sessionId} · {product.location}
                </div>
                <div className="top-product-row">
                  <span className="top-product-value">
                    {formatNumber(product.count)} detecciones
                  </span>
                  <span className={`trend ${product.trend >= 0 ? 'positive' : 'negative'}`}>
                    {product.trend >= 0 ? '+' : ''}
                    {Number(product.trend || 0).toFixed(1)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </article>

        <article className="panel-card">
          <div className="card-title-row">
            <div>
              <h3>Alertas activas</h3>
              <small>Lectura operativa del entorno</small>
            </div>
          </div>
          <div className="alerts-list">
            {alerts.map((alert) => (
              <div className={`alert-item ${alert.severity}`} key={`${alert.title}-${alert.time}`}>
                <div className="alert-row">
                  <strong>{alert.title}</strong>
                  <span className="alert-time">{alert.time}</span>
                </div>
                <p>{alert.body}</p>
              </div>
            ))}
          </div>
        </article>
      </div>
    </>
  )
}
