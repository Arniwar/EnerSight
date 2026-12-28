import { t } from './i18n'
import { useMemo, useState } from 'react'
import { ArrowRight, Download, ZoomIn } from 'lucide-react'
import { date, fmt, href, signed, url, usage, useQuery, type Data, type Source } from './api'
import { grid, totals, download, type Hour, type Span } from './hourly'
import Timeline from './Timeline'
import './consumption.css'

const modelLabel = (name: string) =>
  ({
    baseline: t('Referencia estacional'),
    xgboost: 'XGBoost',
    random_forest: 'Random Forest',
    ridge: 'Ridge',
    prophet: 'Prophet',
  })[name] ?? name
const display = (stamp: string) => date(stamp) + ' · ' + stamp.slice(11)
function Heatmap({ hours }: { hours: Hour[] }) {
  const labels = { actual: t('Real'), forecast: t('Estimado'), residual: t('Residuo') }
  const days = [t('Lun'), t('Mar'), t('Mié'), t('Jue'), t('Vie'), t('Sáb'), t('Dom')]
  const [metric, select] = useState<keyof typeof labels>('actual')
  const [focus, inspect] = useState<number | null>(null)
  const buckets = Array.from({ length: 168 }, () => ({ sum: 0, count: 0 }))
  for (const h of hours) {
    const value = h[metric]
    if (value === null) continue
    const day = (new Date(h.stamp.slice(0, 10)).getUTCDay() + 6) % 7
    const bucket = buckets[day * 24 + Number(h.stamp.slice(11, 13))]
    bucket.sum += value
    bucket.count++
  }
  const means = buckets.map((b) => (b.count ? b.sum / b.count : null))
  const peak = Math.max(...means.map((n) => Math.abs(n ?? 0)))
  const first = means.findIndex((v) => v !== null && Math.abs(v) === peak)
  const active = focus ?? first
  const describe = (i: number) =>
    days[Math.floor(i / 24)] +
    ' ' +
    String(i % 24).padStart(2, '0') +
    ':00 · ' +
    (means[i] === null
      ? t('Sin datos')
      : fmt(means[i], 3) +
        ' kWh · ' +
        buckets[i].count +
        (buckets[i].count === 1 ? ' ' + t('muestra') : ' ' + t('muestras')))
  const signedMap = metric === 'residual'
  return (
    <article className="heat">
      <div className="row flex-wrap">
        <h2>{t('Mapa de calor')}</h2>
        <div className="modes">
          {(Object.keys(labels) as (keyof typeof labels)[]).map((k) => (
            <button
              key={k}
              aria-pressed={metric === k}
              onClick={() => {
                select(k)
                inspect(null)
              }}
            >
              {labels[k]}
            </button>
          ))}
        </div>
      </div>
      <p>{t('Media por día de la semana y hora local en el intervalo visible.')}</p>
      <div className="matrix" onMouseLeave={() => inspect(null)}>
        <span />
        {Array.from({ length: 24 }, (_, i) => (
          <small key={i}>{String(i).padStart(2, '0')}</small>
        ))}
        {days.map((day, d) => (
          <div className="contents" key={day}>
            <small>{day}</small>
            {means.slice(d * 24, d * 24 + 24).map((value, h) => {
              const i = d * 24 + h
              const hue = signedMap ? (value !== null && value < 0 ? 'blue' : 'pink') : 'green'
              const intensity = peak && value !== null ? Math.abs(value) / peak : 0
              return (
                <button
                  key={i}
                  title={describe(i)}
                  aria-label={describe(i)}
                  className={value === null ? 'missing' : ''}
                  style={
                    value === null
                      ? {}
                      : {
                          background:
                            'color-mix(in srgb,var(--' +
                            hue +
                            ') ' +
                            (6 + 94 * intensity) +
                            '%,var(--edge))',
                        }
                  }
                  onMouseEnter={() => inspect(i)}
                  onClick={() => inspect(i)}
                  onFocus={() => inspect(i)}
                  tabIndex={i === (active < 0 ? 0 : active) ? 0 : -1}
                  onKeyDown={(e) => {
                    const offset: Record<string, number> = {
                      ArrowLeft: -1,
                      ArrowRight: 1,
                      ArrowUp: -24,
                      ArrowDown: 24,
                    }
                    if (offset[e.key]) {
                      e.preventDefault()
                      e.currentTarget
                        .closest('.matrix')
                        ?.querySelectorAll('button')
                        [i + offset[e.key]]?.focus()
                    }
                  }}
                />
              )
            })}
          </div>
        ))}
      </div>
      <div className="row flex-wrap mt-4">
        <b>{active < 0 ? t('Sin datos en este intervalo') : describe(active)}</b>
        <small className="scale">
          {signedMap ? '−' + fmt(peak, 2) : '0'}
          <i className={signedMap ? 'diverging' : ''} />
          {fmt(peak, 2)} {t('kWh · Rayado sin datos')}{' '}
        </small>
      </div>
    </article>
  )
}

function Analysis({
  series,
  timezone,
  light,
  zoom,
}: {
  series: Data['Series']
  timezone: string | null
  light: boolean
  zoom: [Span | null, (range: Span) => void]
}) {
  const hours = useMemo(() => grid(series), [series])
  const [window, setSpan] = zoom
  const span: Span = window ?? [0, hours.length - 1]
  const visible = hours.slice(span[0], span[1] + 1)
  const stats = totals(visible)
  if (!series.items.length)
    return (
      <article role="status">
        {t(
          'No hay horas evaluadas con este modelo en el periodo elegido. Prueba otras fechas o un modelo distinto.',
        )}{' '}
      </article>
    )
  const presets = [
    ['24 h', 24],
    [t('7 días'), 168],
    [t('30 días'), 720],
    [t('Todo'), hours.length],
  ] as const
  const kpis = [
    [t('Consumo real'), fmt(stats.actual, 2), 'kWh'],
    [t('Estimación'), fmt(stats.forecast, 2), 'kWh'],
    [t('Residuo neto'), stats.residual === null ? '—' : signed(stats.residual), 'kWh'],
    ['WAPE', fmt(stats.wape, 2), '%'],
  ]
  return (
    <>
      <div className="metrics hour-metrics">
        {kpis.map(([name, v, unit]) => (
          <div key={name} className="panel">
            <small>{name}</small>
            <strong>
              {v} <span>{unit}</span>
            </strong>
          </div>
        ))}
      </div>
      <article className="hour-chart">
        <div className="row flex-wrap">
          <h2>{t('Perfil horario · kWh')}</h2>
          <div className="modes">
            {presets
              .filter(([label, n]) => label === t('Todo') || n < hours.length)
              .map(([label, n]) => (
                <button
                  key={label}
                  aria-pressed={span[0] === hours.length - n && span[1] === hours.length - 1}
                  onClick={() => setSpan([hours.length - n, hours.length - 1])}
                >
                  {label}
                </button>
              ))}
          </div>
        </div>
        <p className="interval">
          {display(hours[span[0]].stamp)} → {display(hours[span[1]].stamp)} · {fmt(stats.count)}{' '}
          {t('de')} {fmt(visible.length)} {t('horas evaluadas')}{' '}
        </p>
        <Timeline hours={hours} light={light} span={span} onZoom={setSpan} />
        <details className="keyboard-zoom">
          <summary>{t('Ajustar intervalo por teclado')}</summary>
          {([0, 1] as const).map((i) => (
            <label key={i}>
              {t(i === 0 ? 'Inicio del zoom' : 'Fin del zoom')}
              <input
                type="range"
                min={i === 0 ? 0 : span[0]}
                max={i === 0 ? span[1] : hours.length - 1}
                value={span[i]}
                aria-valuetext={display(hours[span[i]].stamp)}
                onChange={(e) => {
                  const next: Span = [...span]
                  next[i] = e.target.valueAsNumber
                  setSpan(next)
                }}
              />
            </label>
          ))}
        </details>
        <div className="row flex-wrap zoom-note">
          <small>
            <ZoomIn size={15} />
            {t(
              'Ajusta la barra inferior o usa Ctrl + rueda. Los accesos rápidos muestran las últimas horas.',
            )}{' '}
          </small>
          <small>
            <i />
            {t('Por encima')} <i />
            {t('Por debajo')}{' '}
          </small>
        </div>
        {stats.count === 0 && (
          <p role="status">{t('No hay datos en el intervalo ampliado. Pulsa Todo para volver.')}</p>
        )}
        <div className="row flex-wrap export">
          <small>
            {timezone ?? series.time_basis} · {fmt(visible.length - stats.count)}{' '}
            {t('horas sin datos · Se exporta el intervalo visible')}{' '}
          </small>
          <button className="primary" onClick={() => download(series, timezone, visible)}>
            <Download size={16} />
            {t('Exportar CSV')}{' '}
          </button>
        </div>
      </article>
      <Heatmap hours={visible} />
      <details className="panel mt-4">
        <summary>
          {t('Consultar valores horarios ·')} {fmt(visible.length)} {t('filas')}
        </summary>
        <HourlyTable key={span.join('-')} rows={visible} />
      </details>
    </>
  )
}

function HourlyTable({ rows }: { rows: Hour[] }) {
  const [page, go] = useState(0)
  return (
    <>
      <div tabIndex={0} className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th>{t('Hora local')}</th>
              <th>{t('Real (kWh)')}</th>
              <th>{t('Estimado (kWh)')}</th>
              <th>{t('Residuo (kWh)')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.slice(page * 24, page * 24 + 24).map((h) => (
              <tr key={h.stamp}>
                <td>{h.stamp}</td>
                <td>{fmt(h.actual, 3)}</td>
                <td>{fmt(h.forecast, 3)}</td>
                <td>{fmt(h.residual, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row mt-3">
        <button className="link" disabled={!page} onClick={() => go(page - 1)}>
          {t('Anterior')}{' '}
        </button>
        <small>
          {page + 1} / {Math.ceil(rows.length / 24)}
        </small>
        <button className="link" disabled={(page + 1) * 24 >= rows.length} onClick={() => go(page + 1)}>
          {t('Siguiente')}{' '}
        </button>
      </div>
    </>
  )
}

function Results({
  src,
  b,
  model,
  light,
}: {
  src: Source
  b: Data['Building']
  model: string
  light: boolean
}) {
  const zoom = useState<Span | null>(null)
  const query = useQuery<Data['Series']>(
    url(src, 'buildings/' + b.id + '/series', { model, resolution: 'hour', limit: '5000' }),
    true,
  )
  if (!query.value)
    return <article role="status">{query.error ?? t('Cargando las series horarias…')}</article>
  return <Analysis series={query.value} timezone={b.timezone} light={light} zoom={zoom} />
}

export default function Consumption({
  src,
  buildings,
  selection,
  light,
}: {
  src: Source
  buildings: Data['Building'][]
  selection?: string
  light: boolean
}) {
  const [id, choice] = selection?.split(',') ?? []
  const b = buildings.find((b) => b.id === id) ?? buildings[0]
  if (!b) return <article>{t('Sin edificios disponibles.')}</article>
  const model = b.models.includes(choice)
    ? choice
    : b.models.includes(src.model)
      ? src.model
      : b.models[0]
  function navigate(site: Data['Building'], name: string) {
    location.hash = href(src, 'consumo/' + site.id + (site.models.includes(name) ? ',' + name : ''))
  }
  return (
    <section className="consumption">
      <div className="controls">
        <label>
          {t('Edificio')}{' '}
          <select
            value={b.id}
            onChange={(e) => navigate(buildings.find((s) => s.id === e.target.value)!, model)}
          >
            {buildings.map((site) => (
              <option key={site.id} value={site.id}>
                {site.id} · {usage(site)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('Modelo')}{' '}
          <select value={model} onChange={(e) => navigate(b, e.target.value)}>
            {b.models.map((m) => (
              <option key={m} value={m}>
                {modelLabel(m)}
                {m === src.model ? ' ' + t('· Seleccionado en validación') : ''}
              </option>
            ))}
          </select>
        </label>
        <a className="link" href={href(src, 'edificios/' + b.id)}>
          {t('Ficha de')} {b.id} <ArrowRight size={17} />
        </a>
      </div>
      {model ? (
        <Results key={b.id} src={src} b={b} model={model} light={light} />
      ) : (
        <article>{t('Este edificio no tiene modelos evaluados.')}</article>
      )}
    </section>
  )
}
