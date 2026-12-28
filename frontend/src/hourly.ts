import type { Data } from './api'

export type Hour = {
  stamp: string
  actual: number | null
  forecast: number | null
  residual: number | null
}
export type Span = [number, number]

// Use UTC arithmetic as a neutral grid for local civil labels. Never shift the building's time.
export function grid(series: Data['Series']): Hour[] {
  const start = Date.parse(series.period.start)
  const byTime = new Map(series.items.map((row) => [row.timestamp.slice(0, 13), row]))
  return Array.from({ length: series.expected_hours }, (_, i) => {
    const stamp = new Date(start + i * 3600000).toISOString().slice(0, 13)
    const point = byTime.get(stamp)
    const actual = point?.actual_kwh ?? null
    const forecast = point?.predicted_kwh ?? null
    return {
      stamp: stamp.replace('T', ' ') + ':00',
      actual,
      forecast,
      residual: actual !== null && forecast !== null ? actual - forecast : null,
    }
  })
}

export function totals(hours: Hour[]) {
  let actual = 0,
    forecast = 0,
    absolute = 0,
    base = 0,
    count = 0
  for (const h of hours) {
    if (h.actual === null || h.forecast === null || h.residual === null) continue
    actual += h.actual
    forecast += h.forecast
    absolute += Math.abs(h.residual)
    base += Math.abs(h.actual)
    count++
  }
  return {
    actual: count ? actual : null,
    forecast: count ? forecast : null,
    residual: count ? actual - forecast : null,
    wape: base ? (100 * absolute) / base : null,
    count,
  }
}

export function download(series: Data['Series'], timezone: string | null, hours: Hour[]) {
  const columns = [
    'fuente',
    'revision',
    'edificio',
    'modelo',
    'zona_horaria',
    'hora_local',
    'real_kwh',
    'estimado_kwh',
    'residuo_kwh',
  ]
  const number = (n: number | null) => (n === null ? '' : n.toFixed(6).replace('.', ','))
  const escape = (s: string) => '"' + (/^[=+@\-\t\r]/.test(s) ? "'" : '') + s.replaceAll('"', '""') + '"'
  const prefix = [
    series.source,
    series.run_id,
    series.building_id,
    series.model ?? '',
    timezone ?? series.time_basis,
  ].map(escape)
  const lines = hours.map((h) =>
    [...prefix, h.stamp, number(h.actual), number(h.forecast), number(h.residual)].join(';'),
  )
  const blob = new Blob(['\uFEFF', columns.join(';'), '\r\n', lines.join('\r\n')], {
    type: 'text/csv;charset=utf-8',
  })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  const label = (h: Hour) => h.stamp.slice(0, 13).replace(' ', '_')
  link.download =
    [
      series.source,
      series.building_id,
      series.model,
      label(hours[0]),
      label(hours[hours.length - 1]),
    ].join('_') + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 3000)
}
