import { t } from './i18n'
import { useState } from 'react'
import { Activity, ChartColumn, ListChecks, CircleCheck, CircleAlert, ArrowRight } from 'lucide-react'
import { date, fmt, href, url, useQuery, type Source, type Data } from './api'
import Chart from './Chart'
import './monitoring.css'

const tabs = () =>
  [
    ['modelos', t('Modelos'), ChartColumn],
    ['deriva', t('Deriva'), Activity],
    ['calidad', t('Calidad y pipeline'), ListChecks],
  ] as const
const model = (key: string) =>
  ({
    baseline: t('Referencia estacional'),
    xgboost: 'XGBoost',
    random_forest: 'Random Forest',
    ridge: 'Ridge',
    prophet: 'Prophet',
  })[key] ?? key
const pct = (v: number | null) => (v === null ? '—' : fmt(v, 2) + ' %')
const period = (p: Data['Period']) => date(p.start) + ' – ' + date(p.end)
type Props = { src: Source; light: boolean }

function Loading({ error }: { error?: string }) {
  return (
    <article role="status">
      {error ?? t('Leyendo los resultados…')}
      {error && (
        <button className="link" onClick={() => location.reload()}>
          {t('Volver a cargar')}{' '}
        </button>
      )}
    </article>
  )
}
function Cards({ items }: { items: [string, string, string][] }) {
  return (
    <div className="metrics">
      {items.map(([k, v, hint]) => (
        <div className="panel" key={k}>
          <div className="metric-name">{k}</div>
          <strong>{v}</strong>
          <small>{hint}</small>
        </div>
      ))}
    </div>
  )
}

export default function Monitoring({ src, tab, light }: Props & { tab?: string }) {
  const active = tabs().find(([key]) => key === tab)?.[0] ?? 'modelos'
  return (
    <section className="monitor">
      <div className="row flex-wrap mb-5">
        <div className="monitor-tabs">
          {tabs().map(([key, label, Icon]) => (
            <a
              key={key}
              href={href(src, 'datos/' + key)}
              aria-current={key === active ? 'page' : undefined}
            >
              <Icon size={17} />
              {label}
            </a>
          ))}
        </div>
        <small>
          {active === 'calidad'
            ? t('Histórico ·') + ' ' + period(src.history)
            : t('Prueba ·') + ' ' + period(src.evaluation)}
        </small>
      </div>
      {active === 'modelos' ? (
        <Models src={src} />
      ) : active === 'deriva' ? (
        <Drift src={src} light={light} />
      ) : (
        <Quality src={src} />
      )}
      <details className="panel mt-4">
        <summary>{t('Información del lote y referencia horaria')}</summary>
        <p>
          {t('Revisión de datos ·')} {src.run_id}
          <br />
          {t('Histórico ·')} {period(src.history)}
          <br />
          {t('Prueba ·')} {period(src.evaluation)}
          <br />
          {t('Zona ·')}{' '}
          {src.time_basis === 'building_local' ? t('Hora local de cada edificio') : src.time_basis}
        </p>
        <small>
          {t(
            'Los informes se refieren al lote completo, independientemente de las fechas seleccionadas en otras secciones. Las estimaciones usan meteorología observada.',
          )}{' '}
        </small>
      </details>
    </section>
  )
}

function Models({ src }: { src: Source }) {
  const [id, pick] = useState('')
  const [test, change] = useState(true)
  const query = useQuery<Data['Comparison']>(url(src, 'models', id ? { building_id: id } : {}))
  if (!query.value) return <Loading error={query.error} />
  const { scores, selected, weights } = query.value
  const ids = [...new Set(scores.flatMap((s) => s.buildings.map((b) => b.id)))].sort()
  const rows = scores
    .filter((s) => s.split === (test ? 'test' : 'validation'))
    .map((s) => ({
      ...s,
      score: id ? s.buildings.find((r) => r.id === id) : s.median,
    }))
    .sort((a, b) => (a.score?.cv_rmse ?? Infinity) - (b.score?.cv_rmse ?? Infinity))
  const chosen = rows.find((s) => s.model === selected)?.score
  const max = Math.max(0.01, ...rows.map((s) => s.score?.cv_rmse ?? 0))
  return (
    <>
      <div className="row flex-wrap mb-4">
        <select
          aria-label={t('Edificio para comparar')}
          value={id}
          onChange={(e) => pick(e.target.value)}
        >
          <option value="">
            {t('Cartera ·')} {ids.length} {t('edificios')}
          </option>
          {ids.map((b) => (
            <option key={b}>{b}</option>
          ))}
        </select>
        <div className="modes">
          <button aria-pressed={!test} onClick={() => change(false)}>
            {t('Validación')}{' '}
          </button>
          <button aria-pressed={test} onClick={() => change(true)}>
            {t('Prueba')}{' '}
          </button>
        </div>
      </div>
      <Cards
        items={[
          [t('Modelo seleccionado'), model(selected), t('Selección en validación')],
          ['CV(RMSE)', pct(chosen?.cv_rmse ?? null), t('Error normalizado')],
          ['WAPE', pct(chosen?.wape ?? null), t('Error absoluto ponderado')],
          ['MAE', fmt(chosen?.mae ?? null, 2), t('kWh por hora evaluada')],
        ]}
      />
      <article>
        <h2>{t('Comparación de modelos')}</h2>
        <p>
          {id ? t('Resultados de') + ' ' + id : t('Medianas por edificio')} ·{' '}
          {test ? t('Prueba final') : t('Validación temporal')}
          {t('. Un CV(RMSE) menor indica menos error relativo.')}{' '}
        </p>
        <div tabIndex={0} className="scroll-table">
          <table>
            <thead>
              <tr>
                <th>{t('Modelo')}</th>
                <th>{id ? t('Horas') : t('Edificios')}</th>
                <th>CV(RMSE)</th>
                <th>WAPE</th>
                <th>MAE · kWh</th>
                <th>RMSE · kWh</th>
                <th>NMBE</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.model} className={s.model === selected ? 'chosen' : ''}>
                  <td>
                    {model(s.model)}
                    {s.model === selected && <small>{t('Seleccionado')}</small>}
                  </td>
                  <td>
                    {id
                      ? fmt(s.buildings.find((v) => v.id === id)?.hours ?? null)
                      : s.buildings.length + ' / ' + ids.length}
                  </td>
                  <td>
                    {pct(s.score?.cv_rmse ?? null)}
                    <div className="scorebar">
                      <i style={{ width: ((s.score?.cv_rmse ?? 0) * 100) / max + '%' }} />
                    </div>
                  </td>
                  <td>{pct(s.score?.wape ?? null)}</td>
                  <td>{fmt(s.score?.mae ?? null, 2)}</td>
                  <td>{fmt(s.score?.rmse ?? null, 2)}</td>
                  <td>{pct(s.score?.nmbe ?? null)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          {t(
            'La selección usa la mediana de CV(RMSE) en validación entre candidatos con cobertura completa. La referencia estacional sirve de comparación. Los resultados de prueba no cambian la selección.',
          )}{' '}
        </p>
        {rows.some((r) => r.buildings.length < ids.length) && (
          <small>
            {t(
              'Hay modelos con cobertura parcial. Sus medianas corresponden a un subconjunto de edificios.',
            )}{' '}
          </small>
        )}
      </article>
      {src.capabilities.includes('shap') && (
        <article className="mt-4">
          <h2>{t('Importancia de variables · XGBoost')}</h2>
          <p>
            {t('Media del valor absoluto de SHAP en prueba, normalizada al 100 % para un edificio.')}
          </p>
          {!id ? (
            <button className="link" onClick={() => pick(ids.includes('ED-005') ? 'ED-005' : ids[0])}>
              {t('Explorar')} {ids.includes('ED-005') ? 'ED-005' : ids[0]} <ArrowRight size={16} />
            </button>
          ) : weights.length ? (
            <div className="weights">
              {weights.map((w) => (
                <div key={w.label}>
                  <span>{t(w.label)}</span>
                  <div className="track">
                    <div style={{ width: w.percent + '%' }} />
                  </div>
                  <b>{pct(w.percent)}</b>
                </div>
              ))}
            </div>
          ) : (
            <small>{t('Sin contribuciones disponibles.')}</small>
          )}
        </article>
      )}
    </>
  )
}

function Drift({ src, light }: Props) {
  const [name, choose] = useState(src.model)
  const [id, pick] = useState('')
  const [filter, set] = useState('')
  const inventory = useQuery<Data['Inventory']>(url(src, 'buildings'))
  const query = useQuery<Data['Drift']>(
    url(src, 'drift', { model: name, ...(id ? { building_id: id } : {}) }),
  )
  if (!query.value || !inventory.value) return <Loading error={query.error || inventory.error} />
  const d = query.value
  const models = [...new Set(inventory.value.items.flatMap((b) => b.models))]
  const focus = d.buildings.find((b) => b.id === d.building_id)!
  const count = d.buildings.filter((b) => b.review).length
  const missing = d.buildings.filter((b) => b.review === null).length
  const index = new Map(d.history.map((r) => [r.day, r]))
  const start = Date.parse(src.evaluation.start)
  const rows = Array.from(
    { length: 1 + (Date.parse(src.evaluation.end) - start) / 86400000 },
    (_, i) => {
      const day = new Date(start + i * 86400000).toISOString().slice(0, 10)
      return { label: day, actual_kwh: index.get(day)?.rolling ?? null, predicted_kwh: focus.threshold }
    },
  )
  const status = (flag: boolean | null) =>
    flag === null ? t('Sin evaluación') : flag ? t('Revisar') : t('En rango')
  return (
    <>
      <div className="row flex-wrap mb-4">
        <select
          aria-label={t('Modelo de deriva')}
          value={name}
          onChange={(e) => {
            choose(e.target.value)
            pick('')
            set('')
          }}
        >
          {models.map((m) => (
            <option key={m} value={m}>
              {model(m)}
            </option>
          ))}
        </select>
        <small>
          {t('Corte ·')} {date(src.evaluation.end)} · {d.buildings.length} {t('de')}{' '}
          {inventory.value.items.length} {t('edificios con modelo')}{' '}
        </small>
      </div>
      <Cards
        items={[
          [t('Revisar'), String(count), t('Superan el umbral')],
          [t('En rango'), String(d.buildings.length - count - missing), t('Última ventana')],
          [t('Sin evaluación'), String(missing), t('Sin WAPE válido al cierre')],
          [
            t('Ventana'),
            d.window_days + ' ' + t('días'),
            t('Mínimo de') + ' ' + d.min_days + ' ' + t('días con datos'),
          ],
        ]}
      />
      <div className="split">
        <Chart
          rows={rows}
          light={light}
          title={focus.id + ' ' + t('· Evolución del error')}
          caption={t('WAPE móvil de') + ' ' + d.window_days + ' ' + t('días ·') + ' ' + model(name)}
          unit="%"
          legends={[t('WAPE móvil'), t('Umbral')]}
        />
        <article>
          <select
            aria-label={t('Edificio de deriva')}
            value={focus.id}
            onChange={(e) => pick(e.target.value)}
          >
            {d.buildings.map((b) => (
              <option key={b.id}>{b.id}</option>
            ))}
          </select>
          <strong className={focus.review ? 'critical' : ''}>{pct(focus.current)}</strong>
          <b>{status(focus.review)}</b>
          <dl className="stats">
            {[
              [t('WAPE validación'), pct(focus.reference)],
              [t('Umbral'), pct(focus.threshold)],
              [t('MAE móvil'), fmt(focus.mae, 2) + ' kWh'],
              [t('Horas en la ventana'), fmt(d.hours)],
              [t('Media real por hora'), fmt(d.actual_mean, 2) + ' kWh'],
              [t('Media estimada por hora'), fmt(d.forecast_mean, 2) + ' kWh'],
              [t('Último dato'), date(focus.last_day)],
            ].map(([key, v]) => (
              <div className="row" key={key}>
                <dt>{key}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <a className="link mt-3" href={href(src, 'consumo/' + focus.id + ',' + name)}>
            {t('Revisar residuos')} <ArrowRight size={16} />
          </a>
        </article>
      </div>
      <article>
        <div className="row flex-wrap">
          <h2>{t('Seguimiento por edificio')}</h2>
          <select
            aria-label={t('Estado de deriva')}
            value={filter}
            onChange={(e) => set(e.target.value)}
          >
            <option value="">{t('Todos los estados')}</option>
            <option value="true">{t('Revisar')}</option>
            <option value="false">{t('En rango')}</option>
            <option value="null">{t('Sin evaluación')}</option>
          </select>
        </div>
        <p>
          {t('Umbral = máximo entre')} {d.absolute} {t('% y')} {fmt(d.factor, 1)}{' '}
          {t(
            '× WAPE de validación. Superarlo indica que conviene revisar el error, la cobertura y el consumo antes de reentrenar.',
          )}{' '}
        </p>
        <div tabIndex={0} className="scroll-table">
          <table>
            <thead>
              <tr>
                <th>{t('Edificio')}</th>
                <th>{t('WAPE móvil')}</th>
                <th>{t('Umbral')}</th>
                <th>MAE · kWh</th>
                <th>{t('Último dato')}</th>
                <th>{t('Estado')}</th>
              </tr>
            </thead>
            <tbody>
              {d.buildings
                .filter((b) => !filter || String(b.review) === filter)
                .map((b) => (
                  <tr key={b.id} className={b.id === focus.id ? 'chosen' : ''}>
                    <td>
                      <button
                        className="link"
                        onClick={() => {
                          pick(b.id)
                          window.scrollTo(0, 0)
                        }}
                      >
                        {b.id}
                      </button>
                    </td>
                    <td>{pct(b.current)}</td>
                    <td>{pct(b.threshold)}</td>
                    <td>{fmt(b.mae, 2)}</td>
                    <td>{date(b.last_day)}</td>
                    <td className={b.review ? 'critical' : ''}>{status(b.review)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {filter && !d.buildings.some((b) => String(b.review) === filter) && (
          <p>{t('No hay edificios con este estado.')}</p>
        )}
      </article>
    </>
  )
}
function Run({ src }: { src: Source }) {
  const [refresh, check] = useState(0)
  const q = useQuery<Data['Latest']>('/' + src.source + '/runs?refresh=' + refresh)
  const run = q.value
  if (!run) return <Loading error={q.error} />
  const label = {
    complete: t('Completada'),
    failed: t('Error'),
    partial: t('Parcial'),
    unknown: t('Sin registro'),
  }[run.status]
  return (
    <article className="pipeline">
      <div className="row flex-wrap">
        <h2>
          {t('Última ejecución ·')}{' '}
          <span className={run.status === 'complete' ? 'good' : 'critical'}>{label}</span>
        </h2>
        <button className="link" onClick={() => check(refresh + 1)}>
          {t('Actualizar estado')}{' '}
        </button>
      </div>
      <p>
        {run.recorded
          ? date(run.recorded) +
            ' · ' +
            run.recorded.slice(11, 19) +
            ' · ' +
            fmt(run.seconds, 2) +
            ' ' +
            t('s · Hora del servidor')
          : t('No hay un resumen de ejecución legible.')}
      </p>
      <div className="stages">
        {run.stages.map((s) => (
          <div key={s.name}>
            {s.success ? <CircleCheck size={18} /> : <CircleAlert className="critical" size={18} />}
            <div>
              <b>{t(s.name)}</b>
              <small>
                {s.success ? t('Correcta') : t('Error')} · {fmt(s.seconds, 2)} s
              </small>
            </div>
          </div>
        ))}
      </div>
      <small>
        {t(
          'Último intento registrado al finalizar. Puede corresponder a una ejecución parcial o posterior al lote consultado.',
        )}{' '}
      </small>
    </article>
  )
}

function Quality({ src }: { src: Source }) {
  const query = useQuery<Data['Quality']>(url(src, 'quality'))
  const [only, set] = useState(false)
  const q = query.value
  if (!q)
    return (
      <>
        <Run key={src.source} src={src} />
        <Loading error={query.error} />
      </>
    )
  const sorted = q.buildings.slice().sort((a, b) => b.missing / b.hours - a.missing / a.hours)
  const total = sorted.reduce((n, b) => n + b.hours, 0)
  const gaps = sorted.reduce((n, b) => n + b.missing, 0)
  const fills = sorted.reduce((n, b) => n + b.interpolated, 0)
  const warnings = q.checks.filter((c) => c.status === 'warning').length
  const errors = q.checks.filter((c) => c.status === 'error').length
  const complete = sorted.length && sorted.every((b) => b.consistent)
  const hasDaily = sorted.some((b) => b.discrepant_days !== null)
  return (
    <>
      <Cards
        items={[
          [
            t('Cobertura final'),
            total ? pct((100 * (total - gaps)) / total) : '—',
            fmt(total) + ' ' + t('posiciones horarias'),
          ],
          [t('Sin lectura'), fmt(gaps), t('Tras la limpieza')],
          [t('Interpoladas'), fmt(fills), t('Incluidas en cobertura')],
          [
            t('Controles'),
            q.checks.length ? String(q.checks.length) : '—',
            warnings + ' ' + t('avisos ·') + ' ' + errors + ' ' + t('errores'),
          ],
        ]}
      />
      <Run key={src.source} src={src} />
      <article className="mt-4">
        <div className="row flex-wrap">
          <h2>{t('Validación de variables')}</h2>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={only} onChange={(e) => set(e.target.checked)} />
            {t('Solo incidencias')}{' '}
          </label>
        </div>
        <div className="checks">
          {q.checks
            .filter((c) => !only || c.status !== 'ok')
            .sort((a, b) => Number(a.status === 'ok') - Number(b.status === 'ok'))
            .map((c, i) => (
              <div key={i}>
                <span>{t(c.name)}</span>
                <b className={c.status}>
                  {c.status === 'ok' ? t('Correcto') : c.status === 'warning' ? t('Aviso') : t('Error')}
                </b>
              </div>
            ))}
        </div>
        {!q.checks.length ? (
          <p>{t('Informe no disponible.')}</p>
        ) : only && !warnings && !errors ? (
          <p>{t('Sin incidencias registradas.')}</p>
        ) : null}
        <p>{t('Los avisos requieren revisión. Los errores de validación interrumpen el pipeline.')}</p>
      </article>
      <article className="mt-4">
        <h2>{t('Calidad por edificio')}</h2>
        <p>
          {complete
            ? t('Los recuentos del histórico coinciden con el informe de limpieza.')
            : t('Revisa las filas sin informe o con discrepancias.')}{' '}
          {t('Orden por porcentaje de huecos finales.')}{' '}
        </p>
        <div tabIndex={0} className="scroll-table">
          <table>
            <thead>
              <tr>
                <th>{t('Edificio')}</th>
                <th>{t('Huecos iniciales')}</th>
                <th>{t('Interpoladas')}</th>
                <th>{t('Huecos finales')}</th>
                {hasDaily && <th>{t('Días discrepantes')}</th>}
                <th>{t('Cobertura')}</th>
                <th>{t('Informe')}</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((b) => (
                <tr key={b.id}>
                  <td>
                    <a className="link" href={href(src, 'edificios/' + b.id)}>
                      {b.id}
                    </a>
                  </td>
                  <td>{fmt(b.initial)}</td>
                  <td>{fmt(b.interpolated)}</td>
                  <td>{fmt(b.missing)}</td>
                  {hasDaily && <td>{fmt(b.discrepant_days)}</td>}
                  <td>{pct((100 * (b.hours - b.missing)) / b.hours)}</td>
                  <td>
                    {b.consistent === null
                      ? t('Sin informe')
                      : b.consistent
                        ? t('Coincide')
                        : t('Revisar')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>
    </>
  )
}
