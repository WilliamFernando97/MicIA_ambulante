export function formatNumber(value) {
  return new Intl.NumberFormat('es-EC').format(Number(value || 0))
}

export function formatPercent(value) {
  return `${Number(value || 0).toFixed(1)}%`
}

export function formatCurrency(value) {
  return new Intl.NumberFormat('es-EC', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(Number(value || 0))
}

export function formatDate(value) {
  if (!value) {
    return 'n/d'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  return new Intl.DateTimeFormat('es-EC', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function formatDurationMs(value) {
  const totalSeconds = Math.max(Math.floor(Number(value || 0) / 1000), 0)
  const minutes = String(Math.floor(totalSeconds / 60)).padStart(2, '0')
  const seconds = String(totalSeconds % 60).padStart(2, '0')
  return `${minutes}:${seconds}`
}

export function toneByConfidence(value) {
  const normalized = String(value || '').toLowerCase()
  if (normalized.includes('alta')) return 'success'
  if (normalized.includes('media')) return 'warning'
  return 'neutral'
}
