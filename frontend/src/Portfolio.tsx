import { t } from './i18n'
import { lazy, useState } from 'react'
import { ArrowLeft, ArrowRight, CalendarDays, ChevronDown, GitCompareArrows } from 'lucide-react'
import type { Panel } from './main'
import { fmt, href, date, signed, url, usage, useQuery, type Source, type Data } from './api'
const Chart = lazy(() => import('./Chart'))
type Site = Data['Building']
type Point = Data['Point']
type Period = Data['Period']
const DAY = 86400000
function valid(d: string) {
  return (
    /^\d{4}-\d{2}-\d{2}$/.test(d) &&
    Number.isFinite(Date.parse(d)) &&
    new Date(d).toISOString().slice(0, 10) === d
  )
}
export function selectedPeriod(src: Source, search: string) {
  const params = new URLSearchParams(search)
  const start = params.get('start') ?? '',
    end = params.get('end') ?? ''
  if (
    valid(start) &&
    valid(end) &&
    start >= src.evaluation.start &&
    end <= src.evaluation.end &&
    start <= end
  )
    return { start, end }
}

export function PeriodFilter({ src, route }: { src: Source; route: string }) {
  const period = src.period ?? src.evaluation
  const [start, from] = useState(period.start),
    [end, to] = useState(period.end)
  const [open, toggle] = useState(false)
  const { start: min, end: max } = src.evaluation
  function apply(p?: Period) {
    location.hash = href({ ...src, period: p }, route)
    from(p?.start ?? min)
    to(p?.end ?? max)
    toggle(false)
  }
  return (
    <div
      className="period"
      onKeyDown={(e) => {
        if (open && e.key === 'Escape') {
          toggle(false)
          e.currentTarget.querySelector('button')?.focus()
        }
      }}
      onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) toggle(false)
      }}
    >
      <button className="picker" aria-expanded={open} onClick={() => toggle(!open)}>
        <CalendarDays size={17} />
        {date(period.start)} – {date(period.end)}
        <ChevronDown size={15} />
      </button>
      {open && (
        <form
          className="panel dates"
          onSubmit={(e) => {
            e.preventDefault()
            apply({ start, end })
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') toggle(false)
          }}
        >
          <h3>{t('Periodo de evaluación')}</h3>
          <p>
            {date(min)} – {date(max)} {t('· Hora local')}{' '}
          </p>
          <div className="flex gap-2 flex-wrap">
            {[7, 30, 90].map((days) => (
              <button
                type="button"
                className="chip"
                key={days}
                onClick={() => {
                  const d = new Date(Date.parse(max) - (days - 1) * DAY).toISOString().slice(0, 10)
                  apply({ start: d < min ? min : d, end: max })
                }}
              >
                {t('Últimos')} {days} {t('días')}{' '}
              </button>
            ))}
          </div>
          <div className="dates-grid">
            <label>
              {t('Desde')}{' '}
              <input
                type="date"
                required
                min={min}
                max={max}
                value={start}
                onChange={(e) => from(e.target.value)}
              />
            </label>
            <label>
              {t('Hasta')}{' '}
              <input
                type="date"
                required
                min={min}
                max={max}
                value={end}
                onChange={(e) => to(e.target.value)}
              />
            </label>
          </div>
          {start > end && <p role="alert">{t('La fecha inicial supera la final.')}</p>}
          <div className="row">
            <button type="button" className="link" onClick={() => apply()}>
              {t('Todo el periodo')}{' '}
            </button>
            <button className="primary" disabled={!start || !end || start > end}>
              {t('Aplicar')}{' '}
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
const perArea = (kwh: number, site: Site) =>
  site.area_m2 && site.area_m2 > 0 ? kwh / site.area_m2 : null
const pct = (n: number, total: number) => (total ? fmt((n * 100) / total, 1) + ' %' : '—')
const metrics = { energy: 'kWh', intensity: 'kWh/m²', power: 'W/m²' }
type Metric = keyof typeof metrics
function measured(kwh: number, hours: number, site: Site, metric: Metric) {
  if (metric === 'energy') return kwh
  const intensity = perArea(kwh, site)
  if (metric === 'intensity' || intensity === null) return intensity
  return hours ? (1000 * intensity) / hours : null
}

type RankProps = Pick<Panel, 'buildings' | 'overview' | 'src'> & { compact?: boolean }
export function Ranking({ buildings, overview, src, compact = false }: RankProps) {
  const [metric, choose] = useState<Metric>(() => {
    const previous = sessionStorage.getItem('ranking.' + src.source)
    return previous === 'intensity' || previous === 'power' ? previous : 'energy'
  })
  const [ascending, sort] = useState(false),
    [filter, set] = useState(''),
    [kind, category] = useState('')
  const [complete, requireComplete] = useState(false)
  const expected = overview.expected_hours / buildings.length
  const list = buildings
    .filter(
      (b) =>
        (!kind || b.use === kind) &&
        (b.id + ' ' + usage(b)).toLowerCase().includes(filter.trim().toLowerCase()),
    )
    .map((b) => {
      const record = overview.buildings.find((r) => r.id === b.id)
      return {
        b,
        hours: record?.hours ?? 0,
        value: record ? measured(record.actual_kwh, record.hours, b, metric) : null,
      }
    })
    .filter((r) => !complete || r.hours === expected)
  list.sort((a, b) =>
    a.value === null
      ? Number(b.value !== null)
      : b.value === null
        ? -1
        : (ascending ? 1 : -1) * (a.value - b.value) || a.b.id.localeCompare(b.b.id),
  )
  const peak = Math.max(1, ...list.map((r) => r.value ?? 0))
  return (
    <article className="ranking">
      <div className="row flex-wrap">
        <h2>{compact ? t('Top 5 · Consumo') : t('Ranking de consumo')}</h2>
        <div className="modes">
          {(Object.keys(metrics) as Metric[]).map((k) => (
            <button
              key={k}
              aria-pressed={metric === k}
              onClick={() => {
                sessionStorage.setItem('ranking.' + src.source, k)
                choose(k)
              }}
            >
              {metrics[k]}
            </button>
          ))}
        </div>
      </div>
      {!compact && (
        <div className="flex gap-3 flex-wrap items-center mt-4">
          <input
            aria-label={t('Buscar edificio')}
            value={filter}
            onChange={(e) => set(e.target.value)}
            placeholder={t('Buscar por código o uso')}
          />
          <select
            aria-label={t('Uso del edificio')}
            value={kind}
            onChange={(e) => category(e.target.value)}
          >
            <option value="">{t('Todos los usos')}</option>
            {Array.from(new Set(buildings.map((b) => b.use))).map((k) => (
              <option key={k} value={k}>
                {usage(buildings.find((b) => b.use === k)!)}
              </option>
            ))}
          </select>
          <select
            aria-label={t('Orden')}
            value={ascending ? 'asc' : 'desc'}
            onChange={(e) => sort(e.target.value === 'asc')}
          >
            <option value="desc">{t('Mayor a menor')}</option>
            <option value="asc">{t('Menor a mayor')}</option>
          </select>
          <label className="flex gap-2">
            <input
              type="checkbox"
              checked={complete}
              onChange={(e) => requireComplete(e.target.checked)}
            />
            {t('Solo cobertura completa')}{' '}
          </label>
        </div>
      )}
      <p>
        {metric === 'power'
          ? t('Potencia media por m² en las horas disponibles.')
          : metric === 'energy'
            ? t('Consumo total en horas evaluadas.')
            : t('Consumo por m² del periodo, sin anualizar.')}{' '}
        {t('La cobertura puede variar entre edificios.')}{' '}
      </p>
      {list.length === 0 && <p>{t('Sin edificios para estos filtros.')}</p>}
      {list.slice(0, compact ? 5 : list.length).map(({ b, hours, value }, i) => (
        <a key={b.id} className="panel ranked" href={href(src, 'edificios/' + b.id)}>
          <small>{value === null ? '—' : String(i + 1).padStart(2, '0')}</small>
          <div>
            <b>{b.id}</b>
            <small>{usage(b)}</small>
          </div>
          <div className="track">
            <div style={{ width: Math.max(0, (100 * (value ?? 0)) / peak) + '%' }} />
          </div>
          <b>
            {value === null
              ? hours
                ? t('Sin superficie')
                : t('Sin horas')
              : fmt(value, 2) + ' ' + metrics[metric]}
          </b>
          <small>
            {pct(hours, expected)} {t('cubierto')}
          </small>
          <ArrowRight size={16} />
        </a>
      ))}
      <div className="row mt-4 flex-wrap">
        {compact ? (
          <a className="link" href={href(src, 'edificios')}>
            {t('Ranking completo')} <ArrowRight size={17} />
          </a>
        ) : (
          <small>
            {list.length} {t('edificios')}
          </small>
        )}
        <a className="link" href={href(src, 'comparar')}>
          <GitCompareArrows size={17} />
          {t('Comparar edificios')}{' '}
        </a>
      </div>
    </article>
  )
}
export function Inventory(props: Panel) {
  return <Ranking {...props} />
}

function useHours(src: Source, b: Site) {
  return useQuery<Data['Series']>(
    url(src, 'buildings/' + b.id + '/series', { resolution: 'hour', limit: '5000' }),
    true,
  )
}
const sum = (items: Point[]) => items.reduce((acc, p) => acc + p.actual_kwh, 0)
function stats(items: Point[], site: Site, expected: number) {
  const total = sum(items)
  const predicted = items.reduce((s, p) => s + p.predicted_kwh!, 0)
  const abs = items.reduce((s, p) => s + Math.abs(p.actual_kwh - p.predicted_kwh!), 0)
  const base = items.reduce((s, p) => s + Math.abs(p.actual_kwh), 0)
  const intensity = perArea(total, site)
  return [
    [t('Consumo real'), fmt(total, 2) + ' kWh'],
    [
      t('Consumo por superficie'),
      intensity === null ? t('Sin superficie') : fmt(intensity, 2) + ' kWh/m²',
    ],
    [
      t('Potencia media'),
      intensity === null ? '—' : fmt((1000 * intensity) / items.length, 2) + ' W/m²',
    ],
    [t('Consumo estimado'), fmt(predicted, 2) + ' kWh'],
    [t('Desvío acumulado'), signed(total - predicted) + ' kWh'],
    ['WAPE', pct(abs, base)],
    [t('Cobertura'), pct(items.length, expected) + ' · ' + fmt(items.length) + ' h'],
  ]
}

function profile(items: Point[], side?: Point[], scale = 1, otherScale = 1) {
  const bins = Array.from({ length: 24 }, () => ({ a: 0, b: 0, n: 0 }))
  items.forEach((v, i) => {
    const bin = bins[Number(v.timestamp.slice(11, 13))]
    bin.a += v.actual_kwh
    bin.b += side ? side[i].actual_kwh : v.predicted_kwh!
    bin.n++
  })
  return bins.map(({ a, b, n }, hour) => ({
    label: String(hour).padStart(2, '0') + ':00',
    actual_kwh: n ? (a / n) * scale : null,
    predicted_kwh: n ? (b / n) * otherScale : null,
  }))
}

function Stats({ rows }: { rows: string[][] }) {
  return (
    <dl className="stats">
      {rows.map(([k, v]) => (
        <div className="row" key={k}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  )
}

export function Comparison({
  src,
  buildings,
  light,
  pair,
}: Omit<Panel, 'overview'> & { pair?: string }) {
  const [first, second] = pair?.split(',') ?? []
  const left = buildings.find((b) => b.id === first) ?? buildings[0]
  const right = buildings.find((b) => b.id === second && b !== left) ?? buildings.find((b) => b !== left)
  const [relative, normalize] = useState(false)
  if (!left || !right) return <article>{t('Se necesitan dos edificios para comparar.')}</article>
  const select = (current: Site, other: Site, label: string) => (
    <label>
      {label}
      <select
        aria-label={label}
        value={current.id}
        onChange={(e) => {
          const selection = current === left ? [e.target.value, right.id] : [left.id, e.target.value]
          location.hash = href(src, 'comparar/' + selection.join(','))
        }}
      >
        {buildings.map((b) => (
          <option disabled={b === other} key={b.id} value={b.id}>
            {b.id} · {usage(b)}
          </option>
        ))}
      </select>
    </label>
  )
  return (
    <>
      <div className="pair">
        {select(left, right, t('Edificio A'))}
        {select(right, left, t('Edificio B'))}
      </div>
      <Matched
        src={src}
        left={left}
        right={right}
        light={light}
        relative={relative}
        normalize={normalize}
      />
    </>
  )
}

function Matched({
  src,
  left,
  right,
  light,
  relative,
  normalize,
}: {
  src: Source
  left: Site
  right: Site
  light: boolean
  relative: boolean
  normalize: (value: boolean) => void
}) {
  const a = useHours(src, left),
    b = useHours(src, right)
  if (!a.value || !b.value)
    return <article role="status">{a.error || b.error || t('Buscando horas comunes…')}</article>
  const byTime = new Map(b.value.items.map((r) => [r.timestamp, r]))
  const x = a.value.items.filter((r) => byTime.has(r.timestamp))
  const y = x.map((r) => byTime.get(r.timestamp)!)
  if (!x.length) return <article>{t('Sin horas comunes. Prueba otro periodo o edificio.')}</article>
  const available = !!left.area_m2 && left.area_m2 > 0 && !!right.area_m2 && right.area_m2 > 0
  const scaled = relative && available
  const factor = (b: Site) => (scaled ? 1000 / b.area_m2! : 1)
  const delta = sum(x) * factor(left) - sum(y) * factor(right)
  const expected = a.value.expected_hours
  return (
    <>
      <article className="match">
        <div className="row flex-wrap">
          <h2>
            {fmt(x.length)} {t('horas comunes ·')} {pct(x.length, expected)}
          </h2>
          <div className="modes">
            <button aria-pressed={!scaled} onClick={() => normalize(false)}>
              {t('Consumo')}{' '}
            </button>
            <button disabled={!available} aria-pressed={scaled} onClick={() => normalize(true)}>
              {t('Por m²')}{' '}
            </button>
          </div>
        </div>
        <p>
          {t('Misma fecha y hora local en ambos edificios.')}{' '}
          {left.timezone !== right.timezone
            ? ' ' + t('Zonas horarias distintas, sin simultaneidad garantizada.')
            : ''}{' '}
          {left.use !== right.use ? t('Los usos son diferentes.') : ''}
        </p>
        <b>
          {left.id} {t('frente a')} {right.id} ·{' '}
          {scaled ? signed(delta / 1000) + ' kWh/m²' : signed(delta) + ' kWh'}
        </b>
      </article>
      <div className="pair">
        {[left, right].map((building, i) => (
          <article key={building.id}>
            <a className="link" href={href(src, 'edificios/' + building.id)}>
              {building.id} <ArrowRight size={17} />
            </a>
            <p>
              {usage(building)} · {fmt(building.area_m2)} m² ·{' '}
              {fmt((i ? b.value! : a.value!).hours - x.length)} {t('h excluidas')}{' '}
            </p>
            <Stats rows={stats(i ? y : x, building, expected)} />
          </article>
        ))}
      </div>
      <Chart
        light={light}
        rows={profile(x, y, factor(left), factor(right))}
        legends={[left.id, right.id]}
        unit={scaled ? 'W/m²' : 'kWh'}
        title={t('Perfil horario comparado')}
        caption={t(
          'Media por hora local en las horas comunes. El consumo por m² también depende del uso y la ocupación.',
        )}
      />
    </>
  )
}

function trend(rows: Point[], period: Period) {
  const days = 1 + (Date.parse(period.end) - Date.parse(period.start)) / DAY
  const daily = days <= 62
  const values = new Map<string, { actual_kwh: number | null; predicted_kwh: number | null }>()
  for (let i = 0; i < days; i++) {
    const key = new Date(Date.parse(period.start) + DAY * i).toISOString().slice(0, daily ? 10 : 7)
    values.set(key, { actual_kwh: null, predicted_kwh: null })
  }
  for (const p of rows) {
    const v = values.get(p.timestamp.slice(0, daily ? 10 : 7))!
    v.actual_kwh = (v.actual_kwh ?? 0) + p.actual_kwh
    v.predicted_kwh = (v.predicted_kwh ?? 0) + p.predicted_kwh!
  }
  return Array.from(values, ([label, value]) => ({ label, ...value }))
}

export function Building({ src, building: b, light, overview, buildings }: Panel & { building: Site }) {
  const [showProfile, change] = useState(false)
  const query = useHours(src, b)
  const alerts = useQuery<Data['Alerts']>(url(src, 'alerts', { building_id: b.id, limit: '1' }))
  const rows = query.value?.items ?? []
  const peak = rows.reduce<Point | undefined>(
    (best, r) => (!best || best.actual_kwh < r.actual_kwh ? r : best),
    undefined,
  )
  const totals = overview.buildings.slice().sort((a, b) => b.actual_kwh - a.actual_kwh)
  const position = totals.findIndex((e) => e.id === b.id) + 1
  const peer =
    buildings.find((other) => other.id !== b.id && other.use === b.use) ??
    buildings.find((other) => other.id !== b.id)
  return (
    <>
      <div className="row mb-4 flex-wrap">
        <a className="link" href={href(src, 'edificios')}>
          <ArrowLeft size={17} /> {t('Inventario')}{' '}
        </a>
        <a className="link" href={href(src, 'consumo/' + b.id)}>
          {t('Consumo horario')} <ArrowRight size={17} />
        </a>
        {peer && (
          <a className="link" href={href(src, 'comparar/' + b.id + ',' + peer.id)}>
            <GitCompareArrows size={17} />
            {t('Comparar')} {b.id}
          </a>
        )}
      </div>
      <article className="row flex-wrap mb-4">
        <div>
          <h2>
            {b.id} · {usage(b)}
          </h2>
          <p className="mb-0">
            {fmt(b.area_m2, 1)} m² · {b.timezone} · {src.model}
          </p>
        </div>
        <a className="link" href={href(src, 'alertas/' + b.id)}>
          {t('Alertas de')} {b.id} ({alerts.value?.total ?? '—'}) <ArrowRight size={18} />
        </a>
      </article>
      {!query.value ? (
        <article role="status">{query.error || t('Consultando lecturas…')}</article>
      ) : !peak ? (
        <article>{t('Sin horas evaluadas en este periodo. Prueba con otras fechas.')}</article>
      ) : (
        <>
          <div className="split">
            <div className="min-w-0">
              <div className="modes mb-3 w-fit">
                <button aria-pressed={!showProfile} onClick={() => change(false)}>
                  {t('Evolución')}{' '}
                </button>
                <button aria-pressed={showProfile} onClick={() => change(true)}>
                  {t('Perfil horario')}{' '}
                </button>
              </div>
              <Chart
                title={
                  showProfile
                    ? t('Perfil de consumo')
                    : query.value.expected_hours <= 62 * 24
                      ? t('Consumo diario')
                      : t('Consumo mensual')
                }
                caption={
                  showProfile
                    ? t('Media por hora local')
                    : t('Suma de horas evaluadas · Puede incluir periodos parciales')
                }
                light={light}
                rows={showProfile ? profile(rows) : trend(rows, overview.period)}
              />
            </div>
            <article>
              <h2>{t('Indicadores')}</h2>
              <Stats rows={stats(rows, b, query.value.expected_hours)} />
            </article>
          </div>
          <div className="pair">
            <article>
              <h2>{t('Máximo horario')}</h2>
              <strong>
                {fmt(peak.actual_kwh, 2)} <span>kWh</span>
              </strong>
              <p>
                {date(peak.timestamp)} · {peak.timestamp.slice(11, 16)} {t('· Estimado')}{' '}
                {fmt(peak.predicted_kwh, 2)} kWh
              </p>
            </article>
            <article>
              <h2>{t('Posición por consumo')}</h2>
              <strong>
                {position}{' '}
                <span>
                  {t('de')} {totals.length}
                </span>
              </strong>
              <p>
                {t('Orden descendente por kWh observados. Modelos disponibles ·')} {b.models.join(' · ')}
              </p>
            </article>
          </div>
        </>
      )}
    </>
  )
}
