import { t, locale } from './i18n'
import { useEffect, useState } from 'react'
import type { components } from './contract'

export type Data = components['schemas']
export type Source = Data['Description'] & { period?: Data['Period'] }
export const names = { helsinki: 'Helsinki', bdg2: 'BDG2', demo: 'Demo' }
export const fmt = (n: number | null, decimals = 0) =>
  n === null
    ? '—'
    : n.toLocaleString(locale, {
        useGrouping: 'always',
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })
export const date = (value: string) =>
  new Date(value.slice(0, 10) + 'T12:00').toLocaleDateString(locale, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
export const signed = (n: number) => (n > 0 ? '+' : '') + fmt(n, 2)
export const usage = (b: Data['Building']) =>
  b.use === 'Education' ? t('Centro educativo') : b.use === 'Office' ? t('Oficina') : b.use
export const href = (src: Source, page = 'resumen') =>
  '#/' + src.source + '/' + page + (src.period ? '?' + new URLSearchParams(src.period) : '')

export function url(src: Source, path: string, params: Record<string, string> = {}) {
  return (
    '/' +
    src.source +
    '/' +
    path +
    '?' +
    new URLSearchParams({ run_id: src.run_id, ...(path === 'buildings' ? {} : src.period), ...params })
  )
}

type Result<T> = { path: string | null; value?: T; error?: string }
async function read(path: string, signal: AbortSignal) {
  const r = await fetch('/web/v2/sources' + path, { signal, cache: 'no-store' })
  if (!r.ok)
    throw new Error(
      r.status === 409
        ? t('Se actualizó la fuente. Recarga para ver la última ejecución.')
        : r.status === 401
          ? t('La sesión ha caducado.')
          : t('No se pudo consultar la fuente.'),
    )
  return r.json()
}

async function collect(path: string, signal: AbortSignal) {
  const first: Pick<Data['Series'], 'total' | 'run_id' | 'source' | 'next_cursor'> & {
    items: unknown[]
  } = await read(path, signal)
  let cursor = first.next_cursor
  while (cursor) {
    const next: typeof first = await read(path + '&cursor=' + encodeURIComponent(cursor), signal)
    if (
      next.run_id !== first.run_id ||
      next.source !== first.source ||
      !next.items.length ||
      first.items.length + next.items.length > first.total
    )
      throw new Error(t('Serie inconsistente.'))
    first.items.push(...next.items)
    cursor = next.next_cursor
  }
  if (first.items.length !== first.total) throw new Error(t('Serie incompleta.'))
  return { ...first, next_cursor: null }
}

export function useQuery<T>(path: string | null, allPages = false) {
  const [result, set] = useState<Result<T>>({ path })
  useEffect(() => {
    if (path === null) return
    const controller = new AbortController()
    const request = allPages ? collect(path, controller.signal) : read(path, controller.signal)
    request
      .then((value: T) => {
        if (!controller.signal.aborted) set({ path, value })
      })
      .catch((e: Error) => {
        if (!controller.signal.aborted)
          set({ path, error: e instanceof TypeError ? t('No hay conexión con la API.') : e.message })
      })
    return () => controller.abort()
  }, [path, allPages])
  return result.path === path ? result : { path }
}
