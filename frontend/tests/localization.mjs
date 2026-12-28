import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import fs from 'node:fs'
const browser = await chromium.launch({ channel: 'chrome' })
const base = 'http://127.0.0.1:8544/#/helsinki/'
const errors = []
const capture = process.env.ENER_CAPTURE
const routes = [
  'resumen',
  'edificios',
  'edificios/ED-005',
  'comparar/ED-001,ED-005',
  'consumo/ED-005',
  'alertas',
  'alertas/64',
  'datos/modelos',
  'datos/deriva',
  'datos/calidad',
]
try {
  const page = await browser.newPage({ reducedMotion: 'reduce' })
  page.on('pageerror', (e) => errors.push(String(e)))
  page.setDefaultTimeout(25000)
  await page.goto(base + 'resumen')
  await page.waitForSelector('.feature')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Enter')
  assert.equal(await page.evaluate(() => document.activeElement.tagName), 'H1')
  for (const [width, lang] of [
    [1440, 'en'],
    [768, 'es'],
    [390, 'ca'],
    [320, 'es'],
  ]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto(base + 'resumen')
    await page.waitForSelector('.feature')
    await page.selectOption('.language', lang)
    await page.reload()
    await page.waitForSelector('.feature')
    assert.equal(await page.getAttribute('html', 'lang'), lang)
    await page
      .locator('header button')
      .nth(width === 390 ? 0 : 1)
      .click()
    await page.addScriptTag({ path: 'node_modules/axe-core/axe.min.js' })
    for (const [i, route] of routes.entries()) {
      await page.goto(base + route)
      await page.waitForSelector(
        [
          '.feature',
          '.ranking',
          '.graph',
          '.match',
          '.heat',
          '.afilters',
          '.shap',
          '.scroll-table',
          '.scroll-table',
          '.checks',
        ][i],
      )
      await page.waitForLoadState('networkidle')
      const id = width + '-' + i
      const result = await page.evaluate(async () => {
        const issues = []
        if (document.documentElement.scrollWidth > innerWidth)
          issues.push('overflow ' + document.documentElement.scrollWidth)
        {
          const report = await window.axe.run({
            runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
          })
          for (const v of report.violations)
            issues.push([
              v.id,
              v.nodes.slice(0, 3).map((n) => n.target.join(' ')),
              v.nodes[0].failureSummary,
            ])
        }
        return issues
      })
      if (result.length) {
        console.log(id, result)
        errors.push(id)
      }
      if (capture) {
        const path = '../reports/fase4/' + id
        fs.writeFileSync(path + '.txt', await page.innerText('body'))
        await page.screenshot({ path: path + '.png', fullPage: true })
      }
    }
  }
  await page.goto(base + 'consumo/ED-005')
  await page.click('.picker')
  await page.keyboard.press('Escape')
  assert.equal(await page.locator('.dates').count(), 0)
  await page.click('.hour-chart .modes button:first-child')
  await page.click('.keyboard-zoom summary')
  const start = page.locator('.keyboard-zoom input').first()
  const before = Number(await start.inputValue())
  await start.press('ArrowRight')
  await page.selectOption('.language', 'en')
  assert.equal(Number(await start.inputValue()), before + 1)
  assert.equal(await page.innerText('h1'), 'Consumption and predictions')
  await page.goto(base + 'datos/deriva')
  const filter = page.locator('select[aria-label="Drift status"]')
  await filter.selectOption('true')
  await page.selectOption('.language', 'ca')
  assert.equal(await page.locator('.monitor select').last().inputValue(), 'true')
  assert.deepEqual(errors, [])
  console.log('Languages, keyboard, layout and axe checks passed')
} finally {
  await browser.close()
}
