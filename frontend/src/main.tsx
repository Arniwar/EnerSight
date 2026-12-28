import { t, language, setLanguage, type Language } from './i18n'
import { useEffect, useLayoutEffect, useState, lazy, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  Bell,
  Building2,
  GitCompareArrows,
  ChevronDown,
  Database,
  LayoutDashboard,
  ChartSpline,
  MapPin,
  Moon,
  Sun,
  Zap,
} from 'lucide-react'
import { date, fmt, href, names, signed, url, useQuery, type Data, type Source } from './api'
import { Alerts } from './Anomalies'
import { District } from './District'
import './styles.css'
import { PeriodFilter, selectedPeriod, Inventory, Comparison, Building, Ranking } from './Portfolio'

const Monitoring = lazy(() => import('./Monitoring'))
const Chart = lazy(() => import('./Chart'))
const Consumption = lazy(() => import('./Consumption'))
const navigation = () =>
  [
    ['resumen', t('Resumen'), LayoutDashboard],
    ['edificios', t('Edificios'), Building2],
    ['consumo', t('Consumo'), ChartSpline],
    ['comparar', t('Comparar'), GitCompareArrows],
    ['alertas', t('Anomalías'), Bell],
    ['datos', t('Modelos y datos'), Database],
  ] as const
const modelName = (m: string) =>
  ({ xgboost: 'XGBoost', random_forest: 'Random Forest', ridge: 'Ridge' })[m] ?? m
const hour = (i: number) => String(i).padStart(2, '0') + ':00'

function Status({ error }: { error?: string }) {
  return (
    <article role="status">
      {error ? (
        <>
          {error}{' '}
          <button className="link" onClick={() => location.reload()}>
            {t('Volver a cargar')}{' '}
          </button>
        </>
      ) : (
        <span className="animate-pulse">{t('Consultando datos…')}</span>
      )}
    </article>
  )
}

function App() {
  const nav = navigation()
  const [lang, changeLanguage] = useState(language)
  const [light, setLight] = useState(() => localStorage.getItem('enerSight.mode') === 'claro')
  const [hash, setHash] = useState(location.hash)
  const catalog = useQuery<Data['Catalog']>('')
  useEffect(() => {
    const change = () => {
      setHash(location.hash)
      document.querySelector('h1')?.focus({ preventScroll: true })
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  useLayoutEffect(() => {
    localStorage.setItem('enerSight.mode', light ? 'claro' : 'oscuro')
    document.documentElement.dataset.mode = light ? 'light' : 'dark'
  }, [light])
  useEffect(() => {
    const heading = document.querySelector('h1')
    if (heading) document.title = heading.textContent + ' · EnerSight'
  }, [hash, lang, catalog.value])
  if (!catalog.value) return <Status error={catalog.error} />
  const { sources, unavailable } = catalog.value
  const [route, search] = hash.split('?')
  const [, code, section, id] = route.split('/')
  const source = sources.find((s) => s.source === code) ?? sources[0]
  if (!source) return <Status error={t('No hay fuentes procesadas disponibles.')} />
  const src: Source = { ...source, period: selectedPeriod(source, search) }
  const page = nav.find((n) => n[0] === section && src.source === code) ?? nav[0]
  return (
    <>
      <button
        className="skip"
        onClick={() => {
          const h = document.querySelector('h1')
          h?.focus()
          h?.scrollIntoView()
        }}
      >
        {t('Saltar al contenido')}
      </button>
      <aside>
        <a className="brand" href={href(src)}>
          <img src="/pulso.svg" width="38" alt="" />
          EnerSight
        </a>
        <nav aria-label={t('Navegación principal')}>
          {nav.map(([route, label, Icon]) => (
            <a key={route} href={href(src, route)} aria-current={page[0] === route ? 'page' : undefined}>
              <Icon size={20} />
              {label}
            </a>
          ))}
        </nav>
        <svg className="wave" viewBox="0 0 230 160" aria-hidden="true">
          <defs>
            <linearGradient id="tint">
              <stop stopColor="#64ffd5" />
              <stop offset="1" stopColor="#b09aff" />
            </linearGradient>
          </defs>
          {Array.from({ length: 24 }, (_, i) => (
            <path
              key={i}
              fill="none"
              stroke="url(#tint)"
              strokeWidth=".7"
              d={`M-5 ${50 + i * 3} C80 ${180 - i * 5} 150 ${-80 + i * 9} 240 ${70 + i * 2}`}
            />
          ))}
        </svg>
        <div className="version">
          EnerSight <span>2.0</span>
        </div>
      </aside>
      <main>
        <header className="row">
          <label className="source">
            <MapPin size={17} />
            <select
              aria-label={t('Fuente de datos')}
              value={src.source}
              onChange={(e) =>
                (location.hash =
                  '#/' +
                  e.target.value +
                  (page[0] === 'datos' ? '/datos/' + (id ?? 'modelos') : '/resumen'))
              }
            >
              {sources.map((s) => (
                <option key={s.source} value={s.source}>
                  {names[s.source]}
                </option>
              ))}
              {unavailable.map((s) => (
                <option key={s} disabled>
                  {names[s]} {t('· Sin datos')}{' '}
                </option>
              ))}
            </select>
            <ChevronDown size={16} />
          </label>
          <select
            className="language"
            aria-label={t('Idioma')}
            value={lang}
            onChange={(e) => {
              const next = e.target.value as Language
              setLanguage(next)
              changeLanguage(next)
            }}
          >
            <option lang="es" value="es">
              Español
            </option>
            <option lang="en" value="en">
              English
            </option>
            <option lang="ca" value="ca">
              Català
            </option>
          </select>
          <div role="group" aria-label={t('Apariencia')} className="modes">
            <button
              title={t('Claro')}
              aria-label={t('Claro')}
              aria-pressed={light}
              onClick={() => setLight(true)}
            >
              <Sun size={16} />
              {t('Claro')}{' '}
            </button>
            <button
              title={t('Oscuro')}
              aria-label={t('Oscuro')}
              aria-pressed={!light}
              onClick={() => setLight(false)}
            >
              <Moon size={16} />
              {t('Oscuro')}{' '}
            </button>
          </div>
        </header>
        <div className="heading row">
          <h1 tabIndex={-1}>
            {page[0] === 'resumen'
              ? t('Resumen energético')
              : page[0] === 'alertas'
                ? t('Centro de anomalías')
                : page[0] === 'consumo'
                  ? t('Consumo y predicciones')
                  : page[1]}
          </h1>
          {page[0] !== 'datos' && (
            <PeriodFilter
              key={hash}
              src={src}
              route={
                page[0] === 'alertas' && id && !id.startsWith('ED-')
                  ? 'alertas'
                  : route.split('/').slice(2).join('/') || 'resumen'
              }
            />
          )}
        </div>
        {page[0] === 'datos' ? (
          <Monitoring src={source} tab={id} light={light} key={source.source} />
        ) : (
          <Workspace
            key={src.source + src.run_id + search}
            src={src}
            page={page[0]}
            id={id}
            light={light}
          />
        )}
        <footer>
          EnerSight 2.0 · {src.source === 'demo' ? t('Simulación') : t('Análisis histórico')}{' '}
          {t('· Modelo de referencia ·')} {modelName(src.model)} · {src.attribution}
          {src.source === 'helsinki' ? ' · CC BY 4.0' : ''} · DataMakers + Arnau Guerra
        </footer>
      </main>
    </>
  )
}

export type Panel = {
  src: Source
  overview: Data['Overview']
  buildings: Data['Building'][]
  light: boolean
}
function Workspace({
  src,
  page,
  id,
  light,
}: {
  src: Source
  page: string
  id?: string
  light: boolean
}) {
  const needsOverview = page === 'resumen' || page === 'edificios'
  const summary = useQuery<Data['Overview']>(needsOverview ? url(src, 'overview') : null)
  const inventory = useQuery<Data['Inventory']>(url(src, 'buildings'))
  if (!inventory.value) return <Status error={inventory.error} />
  const buildings = inventory.value.items
  const common = { src, buildings, light }
  if (page === 'consumo') return <Consumption {...common} selection={id} />
  if (page === 'comparar') return <Comparison {...common} pair={id} />
  if (page === 'alertas') return <Alerts key={id} {...common} target={id} Detail={Episode} />
  if (!summary.value) return <Status error={summary.error} />
  const props = { ...common, overview: summary.value }
  const focus = buildings.find((b) => b.id === id)
  if (page === 'edificios' && id && !focus)
    return (
      <a className="link" href={href(src, 'edificios')}>
        {t('Edificio no disponible. Ver inventario →')}{' '}
      </a>
    )
  if (page === 'edificios' && focus) return <Building key={focus.id} {...props} building={focus} />
  if (page === 'edificios') return <Inventory {...props} />
  return <Dashboard {...props} />
}

function Dashboard({ src, overview: o, buildings, light }: Panel) {
  const education = buildings.filter((b) => b.use === 'Education').length
  const large = (o.actual_kwh ?? 0) >= 1e6
  const cards = [
    [
      Zap,
      t('Consumo real'),
      fmt(o.actual_kwh === null ? null : o.actual_kwh / (large ? 1e6 : 1000), 2),
      large ? 'GWh' : 'MWh',
      fmt(o.hours) + ' ' + t('horas comparables'),
    ],
    [
      Building2,
      t('Edificios'),
      fmt(buildings.length),
      '',
      education +
        ' ' +
        t('educativos ·') +
        ' ' +
        buildings.filter((b) => b.use === 'Office').length +
        ' ' +
        t('oficinas'),
    ],
    [
      Activity,
      t('WAPE global'),
      fmt(o.wape_pct, 2),
      '%',
      t('Mediana por edificio ·') + ' ' + fmt(o.median_wape_pct, 2) + ' %',
    ],
    [Bell, t('Alertas'), fmt(o.alerts), '', fmt(o.critical) + ' ' + t('críticas')],
  ] as const
  return (
    <>
      <div className="metrics">
        {cards.map(([Icon, title, value, units, hint], i) => (
          <a
            key={title}
            className="panel"
            href={href(src, ['datos/calidad', 'edificios', 'datos/modelos', 'alertas'][i])}
          >
            <div className="metric-name">
              <Icon />
              {title}
            </div>
            <strong>
              {value} <span>{units}</span>
            </strong>
            <small>{hint}</small>
          </a>
        ))}
      </div>
      <div className="split">
        <Chart
          light={light}
          rows={o.profile.map((r) => ({ ...r, label: hour(r.hour) }))}
          title={t('Perfil de consumo')}
          caption={t('Media por hora y edificio · Hora local')}
        />
        <District src={src} overview={o} buildings={buildings} />
      </div>
      {o.alerts > 0 && <Featured src={src} />}
      <Ranking src={src} buildings={buildings} overview={o} compact />
    </>
  )
}

function Featured({ src }: { src: Source }) {
  const params: Record<string, string> =
    src.source === 'helsinki' &&
    (src.period ?? src.evaluation).start <= '2026-02-16' &&
    (src.period ?? src.evaluation).end >= '2026-02-16'
      ? { building_id: 'ED-005', start: '2026-02-16', end: '2026-02-16', direction: 'excess' }
      : {}
  const query = useQuery<Data['Alerts']>(url(src, 'alerts', { ...params, limit: '1' }))
  const item = query.value?.items[0]
  if (!item)
    return query.value ? (
      <a className="link" href={href(src, 'alertas')}>
        {t('Ver alertas →')}{' '}
      </a>
    ) : (
      <Status error={query.error} />
    )
  return (
    <a className="panel feature" href={href(src, 'alertas/' + item.id)}>
      <Activity />
      <div>
        <small>
          {t('Caso destacado ·')} {item.building_id}
        </small>
        <h3>
          {t('Consumo')} {item.direction === 'excess' ? t('por encima') : t('por debajo')}{' '}
          {t('de lo esperado')}
        </h3>
      </div>
      <span>
        {date(item.start)} · {item.start.slice(11, 16)} · {item.hours} h
      </span>
      <b>{signed(item.delta_kwh)} kWh</b>
      <ArrowRight size={19} />
    </a>
  )
}

export function Episode({ src, item, light }: { src: Source; item: Data['Episode']; light: boolean }) {
  const start = item.start.slice(0, 10),
    end = item.end.slice(0, 10)
  const query = useQuery<Data['Series']>(
    url(src, 'buildings/' + item.building_id + '/series', {
      resolution: 'hour',
      start,
      end,
      limit: '5000',
    }),
  )
  const rows = query.value?.items ?? []
  const peak = rows
    .filter((r) => r.timestamp >= item.start && r.timestamp <= item.end)
    .sort(
      (a, b) => Math.abs(b.actual_kwh - b.predicted_kwh!) - Math.abs(a.actual_kwh - a.predicted_kwh!),
    )[0]
  return (
    <>
      <a className="link" href={href(src, 'alertas')}>
        <ArrowLeft size={17} /> {t('Todas las alertas')}{' '}
      </a>
      <div className="split mt-4">
        {query.value ? (
          <Chart
            light={light}
            title={item.building_id + ' ' + t('· Consumo horario')}
            caption={t('Hora local ·') + ' ' + date(start)}
            rows={rows.map((r) => ({
              ...r,
              label: (start === end ? '' : r.timestamp.slice(5, 10) + ' ') + r.timestamp.slice(11, 16),
            }))}
          />
        ) : (
          <Status error={query.error} />
        )}
        <article>
          <h2>
            {item.severity === 'critical' ? t('Crítica') : t('Atención')} · {item.hours} h
          </h2>
          <p>
            {date(start)} · {item.start.slice(11, 16)} – {start !== end ? date(end) + ' ' : ''}
            {item.end.slice(11, 16)}
          </p>
          <strong>
            {signed(item.delta_kwh)} <span>kWh</span>
          </strong>
          <p>
            {t('Desviación acumulada · Pico de')} {fmt(item.peak_sigma, 2)} σ
          </p>
          {peak && (
            <>
              <h3>
                {t('Mayor desvío ·')} {peak.timestamp.slice(11, 16)}
              </h3>
              <p>
                {t('Real')} {fmt(peak.actual_kwh, 2)} kWh
                <br />
                {t('Estimado')} {fmt(peak.predicted_kwh, 2)} kWh
              </p>
            </>
          )}
          <a className="link" href={href(src, 'edificios/' + item.building_id)}>
            {t('Ver')} {item.building_id} <ArrowRight size={18} />
          </a>
        </article>
      </div>
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <Suspense fallback={<Status />}>
    <App />
  </Suspense>,
)
