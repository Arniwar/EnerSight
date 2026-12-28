import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 1370, height: 940 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e)))
  page.setDefaultTimeout(15000)
  const base = 'http://127.0.0.1:8544/#/'
  const shot = async (name) => {
    if (process.env.ENER_CAPTURE)
      await page.screenshot({ path: '../reports/fase4/' + name + '.png', fullPage: true })
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await page.goto(base + 'helsinki/alertas')
  await page.waitForSelector('text=912 alertas')
  await shot('alerts47')
  await page.getByRole('combobox', { name: 'Revisión' }).selectOption('both')
  await page.waitForSelector('text=294 alertas')
  await page.getByLabel('Sentido').selectOption('excess')
  await page.getByLabel('Orden').selectOption('energy')
  await page.click('text=Simular umbrales')
  await page.locator('.thresholds input').first().fill('4')
  assert(await page.getByText('Ejecutar simulación').isDisabled())
  await page.locator('.thresholds input').first().fill('3.25')
  await page.click('text=Ejecutar simulación')
  await page.waitForSelector('.sim-result')
  assert.match(await page.innerText('.sim-result'), /764 alertas[\s\S]*221 críticas/)
  await shot('simulation47')
  await page.goto(base + 'helsinki/alertas/64')
  await page.waitForSelector('.shap-bars')
  assert.match(await page.innerText('.review'), /6 edificios/)
  assert.match(await page.innerText('.shap'), /-86,72/)
  await page.click('button:text-is("Pico σ · 09:00")')
  assert.match(await page.innerText('.shap'), /13,47/)
  await page.click('button:text-is("Episodio")')
  await shot('shap47')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.click('.shap summary')
  await shot('mobile47')
  await page.goto(base + 'demo/alertas')
  await page.waitForSelector('text=12 alertas')
  await page.locator('.episode').first().click()
  await page.waitForSelector('text=SHAP no disponible')
  assert.deepEqual(errors, [])
  console.log('Review, sensitivity, SHAP and unsupported source OK')
} finally {
  await browser.close()
}
