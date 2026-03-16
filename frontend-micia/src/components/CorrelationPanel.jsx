import { formatDurationMs, toneByConfidence } from '../lib/formatters'

export function CorrelationPanel({ sessionId, correlations, loading }) {
  const items = correlations?.correlations || []

  return (
    <section className="panel-card">
      <div className="card-title-row">
        <div>
          <h3>Correlaciones</h3>
          <small>{items.length ? `${items.length} correlaciones destacadas` : 'Sin cargar'}</small>
        </div>
      </div>

      {loading ? <p className="muted">Cargando correlaciones...</p> : null}

      <div className="correlations-list">
        {items.slice(0, 12).map((item) => (
          <div className="correlation-item" key={`${item.segment_idx}-${item.timestamp_start_ms}`}>
            <div className="correlation-row">
              <h4>{item.tipo || 'Correlacion'}</h4>
              <span className={`correlation-badge ${item.confianza || 'baja'} tone-${toneByConfidence(item.confianza)}`}>
                {item.confianza}
              </span>
            </div>
            <p>{item.audio_text || item.producto_audio || 'Sin texto de apoyo'}</p>
            <div className="correlation-foot">
              <span>{item.producto_video || item.producto_sku || 'No especificado'}</span>
              <span>Score {Math.round((item.score || 0) * 100)}%</span>
              <span>
                {formatDurationMs(item.timestamp_start_ms)} - {formatDurationMs(item.timestamp_end_ms)}
              </span>
            </div>
          </div>
        ))}
        {!loading && items.length === 0 ? (
          <p className="placeholder-text">No hay correlaciones destacables para esta sesion.</p>
        ) : null}
      </div>
    </section>
  )
}
