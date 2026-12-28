import { t } from './i18n'
import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { fmt, href, type Data, type Source } from './api'

export function District({
  src,
  buildings,
  overview,
}: {
  src: Source
  buildings: Data['Building'][]
  overview: Data['Overview']
}) {
  const [hover, setHover] = useState('')
  const totals = new Map(overview.buildings.map((b) => [b.id, b.actual_kwh]))
  const peak = Math.max(1, ...totals.values())
  const cols = Math.ceil(Math.sqrt(buildings.length * 1.55)),
    rows = Math.ceil(buildings.length / cols)
  const focus =
    buildings.find((b) => b.id === hover) ?? buildings.find((b) => b.id === 'ED-005') ?? buildings[0]
  if (!focus) return <article>{t('Sin edificios disponibles')}</article>
  const label = (id: string) =>
    id + ' · ' + (totals.has(id) ? fmt(totals.get(id)! / 1000, 1) + ' MWh' : t('Sin datos'))
  return (
    <article className="district">
      <h2>{t('Distrito energético')}</h2>
      <p>{t('Altura según consumo · Vista esquemática')}</p>
      <svg
        className="city"
        viewBox={`-6 -132 ${(cols + rows) * 35 + 12} ${(cols + rows) * 16 + 145}`}
        aria-label={t('Edificios por consumo')}
      >
        {buildings.map(({ id, use }, i) => {
          const r = Math.floor(i / cols),
            c = i % cols,
            x = (rows - r + c) * 35,
            y = (r + c) * 16
          const h = totals.has(id) ? Math.round(115 * Math.sqrt(totals.get(id)! / peak)) : 3
          const color =
            id === focus.id ? 'var(--green)' : use === 'Office' ? 'var(--purple)' : 'var(--tower)'
          return (
            <a
              key={id}
              href={href(src, 'edificios/' + id)}
              aria-label={label(id)}
              onPointerEnter={() => setHover(id)}
              onPointerLeave={() => setHover('')}
              onFocus={() => setHover(id)}
              onBlur={() => setHover('')}
            >
              <g transform={`translate(${x} ${y})`} stroke={color} fill={color} strokeWidth=".85">
                <path d="M-32 0 0 -15 32 0 0 15Z" fillOpacity=".08" />
                <path d={`M-28 0v-${h}l28 13v${h}Z`} fillOpacity=".3" />
                <path d={`M28 0v-${h}l-28 13v${h}Z`} fillOpacity=".65" />
                <path d={`M-28 -${h}l28 -13 28 13 -28 13Z`} />
                {Array.from({ length: Math.floor(h / 5) }, (_, j) => (
                  <path key={j} d={`M-25 -${j * 5}l25 11.5 25-11.5`} fill="none" strokeDasharray="2 3" />
                ))}
              </g>
            </a>
          )
        })}
      </svg>
      <a className="row link" href={href(src, 'edificios/' + focus.id)}>
        {label(focus.id)}
        <ArrowRight size={18} />
      </a>
    </article>
  )
}
