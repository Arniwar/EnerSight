import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'

const base = 'https://127.0.0.1:' + process.env.QA_PORT
const full = process.env.QA_MODE === 'helsinki'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  // Python already validated the ephemeral certificate and IP before launching Chrome.
  const page = await browser.newPage({
    ignoreHTTPSErrors: true,
    httpCredentials: { origin: base, username: 'qa', password: process.env.QA_PASSWORD },
  })
  page.setDefaultTimeout(30000)
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('response', (r) => {
    if (r.status() >= 400 && r.status() !== 401) errors.push([r.status(), new URL(r.url()).pathname])
  })
  const summaries = []
  page.on('request', (r) => {
    if (r.headers()['x-api-key']) errors.push('Client API key')
    if (new URL(r.url()).pathname.endsWith('/overview')) summaries.push(r.url())
  })
  async function visit(route, selector) {
    const t = performance.now()
    await page.goto(base + '/#/' + route)
    await page.waitForSelector(selector)
    console.log(route, Math.round(performance.now() - t), 'ms')
  }
  for (const [source, buildings, alerts] of full
    ? [
        ['helsinki', 40, 912],
        ['bdg2', 30, 256],
        ['demo', 6, 12],
      ]
    : [['demo', 6, 12]]) {
    await visit(source + '/resumen', '.feature')
    assert.equal(await page.locator('.city a').count(), buildings)
    assert.equal(Number(await page.locator('.metrics strong').last().innerText()), alerts)
    await visit(source + '/datos/modelos', '.scroll-table')
    await visit(source + '/datos/deriva', '.graph')
    await visit(source + '/datos/calidad', '.checks')
  }
  if (full) {
    const previous = summaries.length
    await visit('helsinki/consumo/ED-005', '.heat')
    await visit('helsinki/alertas/64', '.shap-bars')
    await visit('helsinki/alertas', '.afilters')
    await page.click('text=Simular umbrales')
    await page.click('text=Ejecutar simulación')
    await page.waitForSelector('.sim-result')
    assert.equal(summaries.length, previous)
  }
  await page.waitForLoadState('networkidle')
  const sizes = await page.evaluate(() =>
    performance
      .getEntriesByType('resource')
      .filter((r) => r.name.includes('/assets/'))
      .reduce((a, r) => [a[0] + r.encodedBodySize, a[1] + r.decodedBodySize], [0, 0]),
  )
  console.log('JS/CSS bytes transferred vs uncompressed', sizes)
  assert(sizes[0] > 0 && sizes[0] < sizes[1])
  await page.goto(base + '/legacy/')
  await page.getByRole('tab', { name: 'Qualitat de dades' }).click()
  assert.equal(await page.locator('[data-testid="stException"]').count(), 0)
  assert.deepEqual(errors, [])
  console.log('React and Streamlit OK')
} finally {
  await browser.close()
}
