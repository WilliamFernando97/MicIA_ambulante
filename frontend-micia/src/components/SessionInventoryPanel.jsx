import { formatDate, formatDurationMs } from '../lib/formatters'

export function SessionInventoryPanel({
  sessions,
  activeSessionId,
  loading,
  error,
  onSelect,
}) {
  const orderedSessions = [...sessions].sort((left, right) => {
    if (left.session_id === activeSessionId) return -1
    if (right.session_id === activeSessionId) return 1
    return 0
  })

  return (
    <section className="panel-card compact-card">
      <div className="card-title-row">
        <div>
          <h3>Sesiones disponibles</h3>
          <small>{loading ? 'Cargando inventario...' : `${sessions.length} sesiones visibles`}</small>
        </div>
      </div>

      {error ? <p className="error-text">{error}</p> : null}

      <div className="session-list session-list-compact">
        {orderedSessions.map((session) => {
          const isActive = session.session_id === activeSessionId

          return (
            <div
              key={session.session_id}
              className={`session-item ${isActive ? 'active' : ''}`}
            >
              <div className="session-item-top">
                <span className="session-item-title">{session.session_id}</span>
                <span className={`status-pill ${session.status}`}>{session.status}</span>
              </div>
              <div className="session-item-meta">
                <span>{session.location_name || session.location_id || 'Ubicacion no especificada'}</span>
                <span>{formatDate(session.created_at)}</span>
              </div>
              <div className="session-item-meta session-item-meta-compact">
                <span>{formatDurationMs(session.duration)}</span>
                <span>{session.total_frames || 0} frames</span>
                <span className="session-stage-pill">{session.current_stage || 'n/d'}</span>
              </div>
              <div className="session-actions">
                <button type="button" onClick={() => onSelect(session.session_id)}>
                  {isActive ? 'Sesion activa' : 'Abrir sesion'}
                </button>
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}
