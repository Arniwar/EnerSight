import { t } from './i18n'
import { useState, useEffect, useRef, type ComponentType } from 'react'
import { ArrowRight, SlidersHorizontal, ScanSearch } from 'lucide-react'
import { useQuery, fmt, signed, url, href, date, type Source, type Data } from './api'
import type { Panel } from './main'
import './anomalies.css'

type EventRow = Data['Episode']
type Detection = Data['Detection']
type Settings = Data['Thresholds']
const collective = (r: EventRow) => (r.coincident ?? 0) >= 5
const flagged = (r: EventRow) => r.sensitive || collective(r)
const critical = (list: Detection[]) => list.filter((r) => r.severity === 'critical').length
const fields = () =>
  [
    ['attention', t('Atención · σ'), 1.5, 6, 0.25],
    ['min_hours', t('Duración · h'), 1, 24, 1],
    ['critical', t('Crítica · σ'), 2, 8, 0.25],
    ['critical_hours', t('Duración crítica · h'), 1, 48, 1],
  ] as const

function Bars({ values }: { values: Data['Contribution'][] }) {
  const max = Math.max(0.001, ...values.map((v) => Math.abs(v.kwh)))
  return (
    <div className="shap-bars">
      {values.map(({ label, kwh }) => (
        <div key={label}>
          <span>{t(label)}</span>
          <div className="bar-axis">
            <i
              style={{
                width: (Math.abs(kwh) / max) * 49 + '%',
                ...(kwh < 0
                  ? { right: '50%', background: 'var(--purple)' }
                  : { left: '50%', background: 'var(--green)' }),
              }}
            />
          </div>
          <b>{signed(kwh)}</b>
        </div>
      ))}
    </div>
  )
}

function Explanation({ src, item }: { src: Source; item: EventRow }) {
  const [peak, select] = useState(false)
  const query = useQuery<Data['Explanation']>(
    url(src, 'buildings/' + item.building_id + '/explanations', { episode_id: String(item.id) }),
  )
  if (!query.value)
    return (
      <article className="mt-4" role="status">
        {query.error
          ? t('No hay una explicación SHAP verificada para este episodio.')
          : t('Verificando contribuciones SHAP…')}
      </article>
    )
  const e = query.value,
    d = peak ? e.peak : e.episode
  return (
    <article className="mt-4 shap">
      <div className="row flex-wrap">
        <h2>{t('¿Qué influyó en la estimación?')}</h2>
        <div className="modes">
          <button aria-pressed={!peak} onClick={() => select(false)}>
            {t('Episodio')}{' '}
          </button>
          <button aria-pressed={peak} onClick={() => select(true)}>
            {t('Pico σ ·')} {e.peak_time.slice(11, 16)}
          </button>
        </div>
      </div>
      <p>
        TreeSHAP · XGBoost ·{' '}
        {peak ? date(e.peak_time) + ' · ' + e.peak_time.slice(11, 16) : item.hours + ' ' + t('horas')}{' '}
        {t('· Aportaciones en kWh')}{' '}
      </p>
      <div className="shap-layout">
        <section>
          <div className="row">
            <small>
              {t('Base ·')} {fmt(d.base, 2)} kWh
            </small>
            <small>
              {t('Estimación ·')} {fmt(d.forecast, 2)} kWh
            </small>
          </div>
          <Bars values={peak ? d.contributions.slice(0, 5) : e.groups} />
          <small>
            {t('Violeta reduce la estimación y turquesa la aumenta. Ajuste a cero ·')}{' '}
            {signed(d.adjustment)} kWh.
          </small>
          <details>
            <summary>
              {t('Ver las')} {d.contributions.length} {t('variables y sus aportaciones')}
            </summary>
            <Bars values={d.contributions} />
          </details>
        </section>
        <section className="interpret">
          <h3>{t(d.contributions[0].label)}</h3>
          <strong>
            {signed(d.contributions[0].kwh)} <span>kWh</span>
          </strong>
          <p>
            {t('Variable con mayor aportación absoluta. Su efecto ya está incluido en la estimación.')}
          </p>
          <b>
            {t('Real ·')} {fmt(d.actual, 2)} kWh
          </b>
          <p>
            {t('Real − estimado ·')} {signed(d.actual - d.forecast)} kWh
          </p>
        </section>
      </div>
      <p>{t('SHAP explica la estimación del modelo. La causa del desvío requiere comprobación.')}</p>
      <div className="context">
        <b>{t('Contexto del episodio')}</b>
        <span>
          {e.holidays} {t('h de vacaciones escolares')}
        </span>
        <span>
          {e.interpolated} {t('h interpoladas')}
        </span>
        <span>
          {e.fallback} {t('h con respaldo semanal')}
        </span>
      </div>
      {e.holidays > 0 && (
        <p>{t('Contrasta el calendario con la ocupación real y las actividades extraordinarias.')}</p>
      )}
      {e.interpolated > 0 && (
        <p>{t('Verifica la lectura original del contador antes de interpretar el desvío.')}</p>
      )}
    </article>
  )
}

function Review({ item, src, settings }: { item: EventRow; src: Source; settings?: Settings | null }) {
  return (
    <>
      <article className="mt-4 review">
        <h2>
          <ScanSearch size={20} />
          {flagged(item) ? t('Revisar posible falso positivo') : t('Revisión del episodio')}
        </h2>
        {item.sensitive && settings && (
          <p>
            {t('Umbral sensible. Al exigir')} {fmt(settings.attention + 0.25, 2)} {t('σ durante')}{' '}
            {settings.min_hours} {t('h consecutivas, el episodio deja de detectarse.')}{' '}
          </p>
        )}
        {collective(item) && (
          <p>
            {t('Patrón colectivo.')} {item.coincident}{' '}
            {t(
              'edificios iniciaron un desvío del mismo signo ese día. Comprueba horarios y condiciones comunes.',
            )}{' '}
          </p>
        )}
        {!flagged(item) && (
          <p>
            {item.sensitive == null
              ? t('No hay calibración disponible.')
              : t('No se detectaron señales de sensibilidad ni coincidencia colectiva.')}
          </p>
        )}
        <small>{t('Estos indicios orientan la revisión. No confirman ni descartan una avería.')}</small>
      </article>
      {src.capabilities.includes('shap') ? (
        <Explanation src={src} item={item} />
      ) : (
        <article className="mt-4">{t('SHAP no disponible para esta fuente y modelo.')}</article>
      )}
      <a
        className="link mt-4"
        href={href(
          { ...src, period: { start: item.start.slice(0, 10), end: item.end.slice(0, 10) } },
          'consumo/' + item.building_id + ',' + src.model,
        )}
      >
        {t('Abrir consumo y residuos')} <ArrowRight size={16} />
      </a>
    </>
  )
}

function Row({ item: r }: { item: Detection }) {
  return (
    <>
      <b>{r.building_id}</b>
      <span>
        {date(r.start)} · {r.start.slice(11, 16)}
        <small className="block">{fmt(r.peak_sigma, 2)} σ</small>
      </span>
      <small>{r.hours} h</small>
      <span className={r.severity}>{r.severity === 'critical' ? t('Crítica') : t('Atención')}</span>
      <b>{signed(r.delta_kwh)} kWh</b>
    </>
  )
}
function Pagination({ page, go, total }: { page: number; go: (n: number) => void; total: number }) {
  return total === 0 ? (
    <p>{t('Sin episodios con estos filtros.')}</p>
  ) : (
    <div className="row mt-4">
      <button className="link" disabled={!page} onClick={() => go(page - 1)}>
        {t('Anterior')}{' '}
      </button>
      <small>
        {page + 1} / {Math.ceil(total / 10)}
      </small>
      <button className="link" disabled={(page + 1) * 10 >= total} onClick={() => go(page + 1)}>
        {t('Siguiente')}{' '}
      </button>
    </div>
  )
}

function Simulation({
  src,
  official,
  settings,
  building,
}: {
  src: Source
  official: EventRow[]
  settings: Settings
  building: string
}) {
  const [params, change] = useState(settings),
    [result, set] = useState<Data['Simulation']>(),
    [error, fail] = useState(''),
    [page, go] = useState(0),
    [busy, wait] = useState(false)
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])
  const invalid = params.critical <= params.attention || params.critical_hours < params.min_hours
  async function run() {
    const controller = new AbortController()
    active.current = controller
    wait(true)
    fail('')
    set(undefined)
    go(0)
    try {
      const response = await fetch(
        '/web/v2/sources' + url(src, 'alert-simulations', building ? { building_id: building } : {}),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(params),
          signal: controller.signal,
        },
      )
      if (!response.ok)
        throw new Error(
          response.status === 409
            ? t('Ha cambiado la ejecución. Recarga la página.')
            : t('No se pudo simular. Comprueba los umbrales.'),
        )
      set(await response.json())
    } catch (e) {
      if (!controller.signal.aborted) fail(e instanceof Error ? e.message : t('Error de simulación'))
    } finally {
      wait(false)
    }
  }
  return (
    <article className="sandbox">
      <h2>{t('Simular sensibilidad')}</h2>
      <p>
        {building || t('Todos los edificios')} · {src.model}{' '}
        {t(
          '· Se aplica el periodo superior. Los filtros de revisión y gravedad solo afectan al listado oficial.',
        )}{' '}
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          run()
        }}
      >
        <fieldset disabled={busy} className="thresholds">
          {fields().map(([key, label, min, max, step]) => (
            <label key={key}>
              {label}
              <input
                type="number"
                min={min}
                max={max}
                required
                step={step}
                value={params[key] || ''}
                onChange={(e) => {
                  change({ ...params, [key]: Number(e.target.value) })
                  set(undefined)
                  fail('')
                }}
              />
              <small>
                {t('Referencia ·')} {fmt(settings[key], step === 1 ? 0 : 2)}
              </small>
            </label>
          ))}
        </fieldset>
        {invalid && (
          <p role="alert">
            {t('La σ crítica debe superar la de atención y su duración debe ser igual o mayor.')}{' '}
          </p>
        )}
        <div className="row flex-wrap mt-4">
          <button
            type="button"
            className="link"
            disabled={busy}
            onClick={() => {
              change(settings)
              set(undefined)
              fail('')
            }}
          >
            {t('Restablecer')}{' '}
          </button>
          <button disabled={busy || invalid} className="primary">
            {busy ? t('Calculando…') : t('Ejecutar simulación')}
          </button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <div className="sim-result" role="status">
          <h3>{t('Escenario temporal · Sin guardar')}</h3>
          <div className="pair mt-4">
            <section>
              <small>{t('Oficial')}</small>
              <strong>
                {official.length} <span>{t('alertas')}</span>
              </strong>
              {critical(official)} {t('críticas')}{' '}
            </section>
            <section>
              <small>{t('Simulación')}</small>
              <strong>
                {result.items.length} <span>{t('alertas')}</span>
              </strong>
              {critical(result.items)} {t('críticas')}{' '}
            </section>
          </div>
          <p>
            {t(
              'Un umbral mayor puede dividir un episodio en varios. El número de alertas críticas también puede aumentar.',
            )}{' '}
          </p>
          {result.items.slice(page * 10, page * 10 + 10).map((r, i) => (
            <div className="episode" key={i}>
              <Row item={r} />
            </div>
          ))}
          <Pagination page={page} go={go} total={result.items.length} />
        </div>
      )}
    </article>
  )
}

type Props = Omit<Panel, 'overview'> & {
  target?: string
  Detail: ComponentType<{ src: Source; item: EventRow; light: boolean }>
}
const initial = { severity: '', direction: '', review: '', order: 'start', hours: '', energy: '' }
export function Alerts({ src, buildings, light, target, Detail }: Props) {
  const [building, choose] = useState(buildings.find((b) => b.id === target)?.id ?? '')
  const [f, update] = useState(initial)
  const [page, go] = useState(0),
    [simulation, toggle] = useState(false)
  const query = useQuery<Data['Alerts']>(url(src, 'alerts', { review: 'true', limit: '5000' }), true)
  if (!query.value)
    return <article role="status">{query.error ?? t('Analizando los episodios…')}</article>
  const { items, thresholds } = query.value
  const selected = items.find((r) => String(r.id) === target)
  if (selected)
    return (
      <>
        <Detail src={src} item={selected} light={light} />
        <Review item={selected} settings={thresholds} src={src} />
      </>
    )
  const scope = items.filter((r) => !building || r.building_id === building)
  const list = scope.filter(
    (r) =>
      (!f.severity || r.severity === f.severity) &&
      (!f.direction || r.direction === f.direction) &&
      r.hours >= Number(f.hours) &&
      Math.abs(r.delta_kwh) >= Number(f.energy) &&
      (!f.review ||
        (f.review === 'both' ? flagged(r) : f.review === 'sensitive' ? r.sensitive : collective(r))),
  )
  if (f.order === 'energy') list.sort((a, b) => Math.abs(b.delta_kwh) - Math.abs(a.delta_kwh))
  if (f.order === 'peak') list.sort((a, b) => b.peak_sigma - a.peak_sigma)
  if (f.order === 'hours') list.sort((a, b) => b.hours - a.hours)
  if (f.order === 'recent') list.reverse()
  function field(key: keyof typeof initial) {
    return {
      value: f[key],
      onChange: (e: { target: { value: string } }) => {
        update({ ...f, [key]: e.target.value })
        go(0)
      },
    }
  }
  return (
    <div className="anomalies">
      <div className="metrics">
        {[
          [t('Oficiales'), scope.length],
          [t('Críticas'), critical(scope)],
          [t('Sensibles a +0,25 σ'), thresholds ? scope.filter((a) => a.sensitive).length : '—'],
          [t('Patrón colectivo'), thresholds ? scope.filter(collective).length : '—'],
        ].map(([label, value]) => (
          <div key={label} className="panel">
            <div className="metric-name">{label}</div>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="row flex-wrap mb-4">
        <div className="modes">
          <button aria-pressed={!simulation} onClick={() => toggle(false)}>
            {t('Alertas oficiales')}{' '}
          </button>
          {thresholds && (
            <button aria-pressed={simulation} onClick={() => toggle(true)}>
              <SlidersHorizontal size={16} />
              {t('Simular umbrales')}{' '}
            </button>
          )}
        </div>
        <select
          aria-label={t('Edificio')}
          value={building}
          onChange={(e) => {
            choose(e.target.value)
            go(0)
          }}
        >
          <option value="">{t('Todos los edificios')}</option>
          {buildings.map((b) => (
            <option key={b.id}>{b.id}</option>
          ))}
        </select>
      </div>
      {simulation && thresholds ? (
        <Simulation
          key={building}
          src={src}
          settings={thresholds}
          official={scope}
          building={building}
        />
      ) : (
        <article>
          <div className="row flex-wrap">
            <h2>
              {list.length} {t('alertas')}
            </h2>
            <button
              className="link"
              onClick={() => {
                update(initial)
                choose('')
                go(0)
              }}
            >
              {t('Limpiar filtros')}{' '}
            </button>
          </div>
          <div className="afilters">
            <label>
              {t('Gravedad')}{' '}
              <select aria-label={t('Gravedad')} {...field('severity')}>
                <option value="">{t('Todas')}</option>
                <option value="critical">{t('Críticas')}</option>
                <option value="attention">{t('Atención')}</option>
              </select>
            </label>
            <label>
              {t('Sentido')}{' '}
              <select {...field('direction')}>
                <option value="">{t('Ambos')}</option>
                <option value="excess">{t('Exceso')}</option>
                <option value="deficit">{t('Déficit')}</option>
              </select>
            </label>
            <label>
              {t('Revisión')}{' '}
              <select {...field('review')} disabled={!thresholds}>
                <option value="">{t('Todas')}</option>
                <option value="both">{t('Con indicios')}</option>
                <option value="sensitive">{t('Sensibles')}</option>
                <option value="collective">{t('Colectivas')}</option>
              </select>
            </label>
            <label>
              {t('Mínimo de horas')} <input type="number" min="0" placeholder="0" {...field('hours')} />
            </label>
            <label>
              {t('|kWh| mínimos')}{' '}
              <input type="number" min="0" step="any" placeholder="0" {...field('energy')} />
            </label>
            <label>
              {t('Orden')}{' '}
              <select {...field('order')}>
                <option value="start">{t('Fecha ↑')}</option>
                <option value="recent">{t('Fecha ↓')}</option>
                <option value="energy">{t('Mayor |kWh|')}</option>
                <option value="peak">{t('Mayor σ')}</option>
                <option value="hours">{t('Duración')}</option>
              </select>
            </label>
          </div>
          {thresholds && (
            <p>
              {t('Revisión ·')} {scope.filter(flagged).length}{' '}
              {t(
                'episodios sensibles o con desvíos del mismo signo en al menos cinco edificios el mismo día. Pueden coincidir ambos indicios.',
              )}{' '}
            </p>
          )}
          {list.slice(page * 10, page * 10 + 10).map((r) => (
            <a key={r.id} className="episode" href={href(src, 'alertas/' + r.id)}>
              <Row item={r} />
              <ArrowRight size={17} />
              {flagged(r) && (
                <small className="flag">
                  {[
                    r.sensitive ? t('Sensible al umbral') : '',
                    collective(r) ? t('Colectiva ·') + ' ' + r.coincident + ' ' + t('edificios') : '',
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </small>
              )}
            </a>
          ))}
          <Pagination page={page} go={go} total={list.length} />
        </article>
      )}
    </div>
  )
}
