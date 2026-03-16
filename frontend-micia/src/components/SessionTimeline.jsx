import { formatDurationMs } from '../lib/formatters'

export function SessionTimeline({
  sessionId,
  sessionTimeline,
  loading,
  error,
  selectedSegmentIdx,
  onSelectSegment,
}) {
  const timeline = sessionTimeline?.timeline || []

  return (
    <section className="panel-card panel-fill">
      <div className="card-title-row">
        <div>
          <h3>Timeline unificado</h3>
          <small>{timeline.length ? `${timeline.length} segmentos visibles` : 'Sin cargar'}</small>
        </div>
      </div>

      {loading ? <p className="muted">Cargando timeline...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      <div className="timeline-container">
        {timeline.slice(0, 12).map((segment) => (
          <div
            className={`timeline-segment ${selectedSegmentIdx === segment.segment_idx ? 'active' : ''}`}
            key={segment.segment_idx}
            onClick={() => onSelectSegment(segment.segment_idx)}
          >
            <div className="segment-time">{formatDurationMs(segment.timestamp_start_ms)}</div>
            <div className="segment-content">
              <div className="timeline-meta">
                {formatDurationMs(segment.timestamp_start_ms)} a{' '}
                {formatDurationMs(segment.timestamp_end_ms)}
              </div>
              <div className="segment-audio">
                <strong>{segment.audio?.speaker || 'Interaccion'}:</strong>{' '}
                {segment.audio?.text || 'Sin transcripcion resumida'}
              </div>
              <div className="segment-video">
                <span className="product-tag">
                  Detectados: {segment.video?.productos_count || 0}
                </span>
                <span className="product-tag">
                  Unicos: {segment.video?.productos_unicos || 0}
                </span>
              </div>
              {segment.correlacion ? (
                <span className={`correlation-badge ${segment.correlacion.confianza || 'baja'}`}>
                  {segment.correlacion.tipo} · {Math.round((segment.correlacion.score || 0) * 100)}%
                </span>
              ) : null}
            </div>
          </div>
        ))}
        {!loading && timeline.length === 0 ? (
          <p className="placeholder-text">
            {sessionId
              ? 'No hay timeline disponible para esta sesion.'
              : 'Selecciona una sesion para ver su timeline.'}
          </p>
        ) : null}
      </div>
    </section>
  )
}
