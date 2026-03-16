import { formatDurationMs, formatNumber } from '../lib/formatters'

export function ProductsPanel({ sessionId, productsSummary, loading }) {
  const topProducts = productsSummary?.top_products || productsSummary?.products || []

  return (
    <section className="panel-card">
      <div className="card-title-row">
        <div>
          <h3>Productos</h3>
          <small>{topProducts.length ? `${topProducts.length} productos resumidos` : 'Sin cargar'}</small>
        </div>
      </div>

      {loading ? <p className="muted">Cargando productos...</p> : null}
      <div className="products-grid">
        {topProducts.slice(0, 10).map((product) => (
          <div className="product-card" key={`${product.sku}-${product.nombre}`}>
            <h4>{product.nombre}</h4>
            <div className="sku">{product.sku || 'Sin SKU'}</div>
            <div className="product-stats">
              <span>Detecciones: {formatNumber(product.count || product.detections)}</span>
              <span>
                Primera vez:{' '}
                {formatDurationMs(product.first_seen_ms || product.last_seen_ms || 0)}
              </span>
            </div>
          </div>
        ))}
        {!loading && topProducts.length === 0 ? (
          <p className="placeholder-text">No hay productos resumidos para esta sesion.</p>
        ) : null}
      </div>
    </section>
  )
}
