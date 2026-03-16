const PERIOD_OPTIONS = [
  { label: '7 dias', value: 7 },
  { label: '30 dias', value: 30 },
  { label: '90 dias', value: 90 },
]

export function AppShell({
  children,
  periodDays,
  onPeriodChange,
  onRefresh,
  generatedAtLabel,
  searchValue,
  onSearchChange,
  onSearchSubmit,
  statusFilter,
  onStatusFilterChange,
}) {
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-group">
          <div className="brand-mark">MA</div>
          <div>
            <div className="brand-title">
              Micia <span>Ambulante</span>
            </div>
            <div className="brand-subtitle">
              Panel analitico multimodal para sesiones, productos, correlaciones y chat guiado
            </div>
          </div>
        </div>

        <div className="topbar-actions">
          <div className="search-box">
            <input
              type="text"
              value={searchValue}
              onChange={(event) => onSearchChange(event.target.value)}
              placeholder="Buscar session ID..."
            />
            <button className="primary-button" type="button" onClick={onSearchSubmit}>
              Buscar
            </button>
          </div>

          <div className="control-row">
            <select
              value={periodDays}
              onChange={(event) => onPeriodChange(Number(event.target.value))}
            >
              {PERIOD_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <select
              value={statusFilter}
              onChange={(event) => onStatusFilterChange(event.target.value)}
            >
              <option value="">Todos los estados</option>
              <option value="completed">Completadas</option>
              <option value="processing">En proceso</option>
              <option value="uploading">Cargando</option>
              <option value="pending">Pendientes</option>
              <option value="failed">Fallidas</option>
            </select>
            <button className="primary-button" type="button" onClick={onRefresh}>
              Actualizar
            </button>
          </div>

          <div className="topbar-meta">
            <span className="meta-label">Actualizado</span>
            <strong>{generatedAtLabel}</strong>
          </div>
        </div>
      </header>

      {children}
    </div>
  )
}
