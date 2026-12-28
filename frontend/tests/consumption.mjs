import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 1390, height: 910 } })
  page.setDefaultTimeout(10000)
  const errors = []
  page.on('pageerror', (e) => {
    errors.push(String(e))
    console.log(e.message)
  })
  const base = 'http://127.0.0.1:8544/#/'
  const csv = async () => {
    const event = page.waitForEvent('download')
    await page.click('text=Exportar CSV')
    const file = await event
    const rows = (await readFile(await file.path(), 'utf8')).trim().split('\r\n')
    return rows.slice(1).map((row) => row.split(';'))
  }
  async function shot(name) {
    await page.waitForSelector('.timeline canvas')
    await page.waitForTimeout(300)
    if (process.env.ENER_CAPTURE)
      await page.screenshot({ path: '../reports/fase4/' + name + '.png', fullPage: true })
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await page.goto(base + 'helsinki/consumo/ED-001')
  await shot('full46')
  const all = await csv()
  assert.equal(all.length, 8016)
  assert.equal(all.filter((row) => row[6] !== '').length, 7417)
  assert.equal(all.filter((row) => row[6] === '' && row[8] === '').length, 599)
  await page.click('text=7 días')
  assert.equal((await csv()).length, 168)
  await page.click('text=24 h')
  assert.equal((await csv()).length, 24)
  await page.click('button:text-is("Todo")')
  await page.locator('.timeline canvas').first().scrollIntoViewIfNeeded()
  const box = await page.locator('.timeline canvas').first().boundingBox()
  await page.mouse.move(box.x + box.width / 2, box.y + 106)
  await page.keyboard.down('Control')
  await page.mouse.wheel(0, -300)
  await page.keyboard.up('Control')
  await page.waitForTimeout(450)
  const zoom = await csv()
  console.log('Zoom', zoom.length)
  assert(zoom.length < all.length && zoom.length > 24)
  await page.selectOption('.controls select >> nth=1', 'ridge')
  await page.waitForURL(/ED-001,ridge/)
  const ridge = await csv()
  assert.equal(ridge.length, zoom.length)
  assert.equal(ridge[0][5], zoom[0][5])
  await page.goto(base + 'helsinki/consumo/ED-005,xgboost?start=2026-02-16&end=2026-02-16')
  await page.waitForSelector('text=16 feb 2026 · 00:00')
  await page.click('.heat button:text-is("Residuo")')
  await shot('hourly46')
  const day = await csv()
  assert.equal(day.length, 24)
  assert.deepEqual(day[9].slice(5), ['2026-02-16 09:00', '28,783000', '13,471446', '15,311554'])
  assert.match(await page.locator('.matrix button').nth(9).getAttribute('title'), /15,312 kWh/)
  await page.selectOption('.controls select >> nth=1', 'ridge')
  await page.waitForURL(/ED-005,ridge/)
  const alternate = await csv()
  assert.notEqual(alternate[9][7], day[9][7])
  assert.equal(alternate[9][3], '"ridge"')
  await page.click('text=Claro')
  await page.setViewportSize({ width: 390, height: 844 })
  await shot('mobile46')
  for (const source of ['demo', 'bdg2']) {
    await page.goto(base + source + '/consumo/ED-001')
    await page.waitForSelector('.interval')
    const data = await csv()
    assert.equal(data.length, 2208)
    assert.equal(data[0][0], '"' + source + '"')
  }
  assert.deepEqual(errors, [])
  console.log('Hourly data, CSV, heatmap and model change OK')
} finally {
  await browser.close()
}
