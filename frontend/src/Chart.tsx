import { t } from './i18n'
import { useEffect, useRef } from 'react'
import { init, use, graphic } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import { fmt } from './api'

use([LineChart, GridComponent, TooltipComponent, LegendComponent, SVGRenderer])
export type Sample = { label: string; actual_kwh: number | null; predicted_kwh: number | null }

export default function Chart({
  rows,
  light,
  title,
  caption,
  legends = [t('Real'), t('Estimado')],
  unit = 'kWh',
}: {
  rows: Sample[]
  light: boolean
  title: string
  caption: string
  legends?: string[]
  unit?: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const node = ref.current
    if (!node || !rows.length) return
    const chart = init(node, undefined, { renderer: 'svg' })
    const css = getComputedStyle(node)
    const color = (key: string) => css.getPropertyValue('--' + key).trim()
    const main = color('green'),
      secondary = color('purple')
    const labels = { color: color('dim'), fontFamily: 'Segoe UI', fontSize: 12 }
    chart.setOption({
      animation: false,
      grid: {
        left: 6,
        top: 15,
        right: 22,
        bottom: 45,
        outerBoundsMode: 'same',
        outerBoundsContain: 'axisLabel',
      },
      tooltip: {
        trigger: 'axis',
        confine: true,
        backgroundColor: color('card'),
        borderColor: color('edge'),
        textStyle: { color: color('text') },
        valueFormatter: (v: number | null) => fmt(v, 2) + ' ' + unit,
      },
      legend: {
        bottom: 0,
        textStyle: labels,
        itemGap: 24,
        icon: 'roundRect',
        itemWidth: 18,
        itemHeight: 4,
      },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label),
        boundaryGap: false,
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: { ...labels, margin: 13, hideOverlap: true },
      },
      yAxis: {
        type: 'value',
        splitNumber: 4,
        axisLabel: labels,
        splitLine: { lineStyle: { type: 'dashed', color: color('edge') } },
      },
      series: [
        {
          type: 'line',
          name: legends[0],
          data: rows.map((r) => r.actual_kwh),
          symbolSize: 7,
          showSymbol: rows.length === 1 || rows.some((r) => r.actual_kwh === null),
          color: main,
          lineStyle: { width: 3 },
          areaStyle: {
            color: new graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: light ? '#009a8944' : '#64ffd57a' },
              { offset: 1, color: main + '04' },
            ]),
          },
        },
        {
          type: 'line',
          name: legends[1],
          data: rows.map((r) => r.predicted_kwh),
          showSymbol: rows.length === 1 || rows.some((r) => r.actual_kwh === null),
          color: secondary,
          lineStyle: { width: 2.5, type: 'dashed' },
        },
      ],
    })
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(node)
    return () => {
      observer.disconnect()
      chart.dispose()
    }
  }, [rows, light, legends[0], legends[1], unit])
  return (
    <article className="graph">
      <div className="flex items-center justify-between">
        <h2>{title}</h2>
        <small>{unit}</small>
      </div>
      <p>{caption}</p>
      {rows.length ? (
        <div ref={ref} className="plot" role="img" aria-label={title} />
      ) : (
        <p>{t('Sin lecturas comparables.')}</p>
      )}
      <details>
        <summary>{t('Ver datos del gráfico')}</summary>
        <table>
          <thead>
            <tr>
              <th>{t('Periodo')}</th>
              <th>{legends[0]}</th>
              <th>{legends[1]}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label}>
                <td>{r.label}</td>
                <td>{fmt(r.actual_kwh, 2)}</td>
                <td>{fmt(r.predicted_kwh, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </article>
  )
}
