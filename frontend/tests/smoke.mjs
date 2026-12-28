// Runs against the 3.7 QA snapshot served by scripts/preview_44.py.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'

const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 910 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e)))
  page.on('request', (r) => {
    if (r.headers()['x-api-key']) errors.push('Client sent an API key')
  })
  page.setDefaultTimeout(10000)
  const base = 'http://127.0.0.1:8544/'
  await page.goto(base)
  await page.waitForSelector('.feature')
  assert.equal(await page.getAttribute('html', 'data-mode'), 'dark')
  await page.click('.feature')
  await page.waitForSelector('text=Mayor desvío · 09:00')
  assert.match(await page.innerText('.split'), /82,05 kWh/)
  await page.click('text=Ver ED-005')
  await page.click('text=Alertas de ED-005')
  await page.selectOption('select[aria-label=Edificio]', '')
  await page.selectOption('select[aria-label=Gravedad]', 'critical')
  await page.waitForSelector('text=212 alertas')
  await page.click('text=Siguiente')
  await page.click('text=Claro')
  await page.reload()
  await page.waitForSelector('.episode')
  assert.equal(await page.getAttribute('html', 'data-mode'), 'light')
  for (const [source, n, alerts] of [
    ['demo', 6, 12],
    ['bdg2', 30, 256],
    ['helsinki', 40, 912],
  ]) {
    await page.selectOption('.source select', source)
    await page.waitForSelector('.feature')
    assert.equal(await page.locator('.city a').count(), n)
    assert.equal(Number(await page.locator('.metrics strong').last().innerText()), alerts)
    console.log(source, n, alerts)
  }
  await page.setViewportSize({ width: 390, height: 844 })
  const fits = async () => {
    await page.waitForSelector('.plot svg')
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await fits()
  await page.click('nav a:nth-child(2)')
  await page.fill('input', 'ED-005')
  await page.click('a.panel')
  await fits()
  await page.route('**/web/v2/sources/demo/overview*', (route) => route.fulfill({ status: 409 }))
  await page.selectOption('.source select', 'demo')
  await page.waitForSelector('text=Se actualizó la fuente')
  assert.equal(await page.locator('.metrics').count(), 0)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
