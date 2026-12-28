import { t, language } from './i18n'
import { useEffect, useRef } from 'react'
import { init, use, type ECharts } from 'echarts/core'
import { LineChart, BarChart } from 'echarts/charts'
import { GridComponent, DataZoomComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { fmt } from './api'
import type { Hour, Span } from './hourly'

use([
  LineChart,
  BarChart,
  GridComponent,
  DataZoomComponent,
  TooltipComponent,
  LegendComponent,
  CanvasRenderer,
])

export default function Timeline({
  hours,
  light,
  span,
  onZoom,
}: {
  hours: Hour[]
  light: boolean
  span: Span
  onZoom: (range: Span) => void
}) {
  const ref = useRef<HTMLDivElement>(null)
  const chart = useRef<ECharts | null>(null)
  const last = useRef<Span>(span)
  useEffect(() => {
    const el = ref.current!
    const instance = init(el, undefined, { renderer: 'canvas' })
    chart.current = instance
    const css = getComputedStyle(el)
    const color = (key: string) => css.getPropertyValue('--' + key).trim()
    const labels = { color: color('dim'), fontFamily: 'Segoe UI', fontSize: 11 }
    const stamps = hours.map((h) => h.stamp)
    const axis = [0, 1].map((gridIndex) => ({
      type: 'category',
      gridIndex,
      data: stamps,
      boundaryGap: true,
      axisLabel: {
        ...labels,
        show: gridIndex === 1,
        hideOverlap: true,
        formatter: (s: string) => s.slice(8, 10) + '/' + s.slice(5, 7) + ' ' + s.slice(11, 13) + 'h',
      },
      axisLine: { lineStyle: { color: color('edge') } },
      axisTick: { show: false },
    }))
    const yAxis = [0, 1].map((gridIndex) => ({
      type: 'value',
      gridIndex,
      axisLabel: labels,
      splitNumber: gridIndex ? 3 : 4,
      splitLine: { lineStyle: { type: 'dashed', color: color('edge') } },
    }))
    const axes = {
      xAxisIndex: [0, 1],
      minValueSpan: 1,
      startValue: last.current[0],
      endValue: last.current[1],
      filterMode: 'filter',
    }
    instance.setOption({
      animation: false,
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      tooltip: {
        trigger: 'axis',
        confine: true,
        backgroundColor: color('card'),
        borderColor: color('edge'),
        textStyle: { color: color('text') },
        valueFormatter: (v: unknown) =>
          typeof v === 'number' && Number.isFinite(v) ? fmt(v, 3) + ' kWh' : t('Sin datos'),
      },
      legend: {
        top: 0,
        textStyle: labels,
        itemWidth: 16,
        itemHeight: 5,
        icon: 'roundRect',
        selectedMode: false,
      },
      grid: [
        { left: 50, right: 15, top: 40, height: 187 },
        { left: 50, right: 15, top: 271, height: 105 },
      ],
      xAxis: axis,
      yAxis,
      dataZoom: [
        {
          ...axes,
          type: 'inside',
          zoomOnMouseWheel: 'ctrl',
          moveOnMouseMove: true,
          preventDefaultMouseMove: false,
        },
        {
          ...axes,
          type: 'slider',
          bottom: 6,
          height: 32,
          left: 50,
          right: 15,
          showDetail: false,
          brushSelect: true,
          borderColor: color('edge'),
          fillerColor: color('green') + '22',
          handleStyle: { color: color('green'), borderColor: color('green') },
          dataBackground: { lineStyle: { color: color('dim') }, areaStyle: { color: color('dim') } },
        },
      ],
      series: [
        {
          type: 'line',
          name: t('Real'),
          data: hours.map((h) => h.actual),
          color: color('green'),
          symbolSize: 4,
          showSymbol: false,
          lineStyle: { width: 2 },
          areaStyle: { opacity: 0.08 },
        },
        {
          type: 'line',
          name: t('Estimado'),
          data: hours.map((h) => h.forecast),
          color: color('purple'),
          showSymbol: false,
          lineStyle: { width: 2, type: 'dashed' },
        },
        {
          type: 'bar',
          name: t('Residuo'),
          xAxisIndex: 1,
          yAxisIndex: 1,
          barMaxWidth: 28,
          data: hours.map((h) => h.residual),
          color: color('pink'),
          itemStyle: { color: ({ value }: { value: number }) => color(value < 0 ? 'blue' : 'pink') },
        },
      ],
    })
    instance.on('datazoom', () => {
      const zoom = (instance.getOption().dataZoom as { start: number; end: number }[])[0]
      const index = (percent: number) => Math.round((percent * (hours.length - 1)) / 100)
      const range: Span = [index(zoom.start), index(zoom.end)]
      last.current = range
      onZoom(range)
    })
    const observer = new ResizeObserver(() => instance.resize())
    observer.observe(el)
    return () => {
      observer.disconnect()
      instance.dispose()
      chart.current = null
    }
  }, [hours, light, onZoom, language])
  useEffect(() => {
    if (span[0] === last.current[0] && span[1] === last.current[1]) return
    last.current = span
    chart.current?.dispatchAction(
      { type: 'dataZoom', dataZoomIndex: 0, startValue: span[0], endValue: span[1] },
      { silent: true },
    )
  }, [span, language])
  return (
    <div className="timeline">
      <div
        ref={ref}
        role="img"
        aria-label={t('Consumo real y estimado arriba, residuos horarios abajo, en kWh')}
      />
      <small>{t('Residuo · real − estimado (kWh)')}</small>
    </div>
  )
}
