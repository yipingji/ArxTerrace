// Node 18+, playwright-core, Chrome and Python 3. No user data required.
const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

const kvGroup = 'KV Cache 压缩'

async function verifyGraph(page, expected) {
  const network = page.locator('#network')
  const count = network.locator('.count')
  await count.waitFor({ state: 'visible' })
  assert.equal((await count.innerText()).trim(), expected.length + ' 篇')
  // Verify membership as well as totals. The jump menu lists every node.
  const titles = await network.locator('.jump option').allTextContents()
  assert.deepEqual(titles.sort(), expected.map(p => p.f[1]).sort())
  const canvas = network.locator('canvas')
  await canvas.waitFor({ state: 'visible' })
  // ResizeObserver can clear the canvas during startup. Wait for the actual
  // painted pixels rather than assuming it takes a fixed number of frames.
  await page.waitForFunction(el => {
    const { width, height } = el.getBoundingClientRect()
    if (width < 100 || height < 80) return false
    return el.getContext('2d').getImageData(0, 0, el.width, el.height).data.some(value => value !== 0)
  }, await canvas.elementHandle())
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    'Graph exceeds viewport width')
}

async function verifyFilters(page, items) {
  const kv = items.filter(p => p.autoGroups.includes(kvGroup))
  const videos = kv.filter(p => /视频|video/i.test([p.f[1], p.f[5], ...p.autoModels].join(' ')))
  const generation = videos.filter(p => p.autoModels.includes('视频生成'))
  assert.deepEqual([items.length, kv.length, videos.length, generation.length], [16, 15, 4, 2])
  const bar = page.locator('#graph-filters')
  const choice = (scope, value) =>
    scope.locator('[data-action="graph-choice"][data-val="' + value + '"]').click()
  await page.locator('nav [data-action="graph"]').click()
  await verifyGraph(page, items)
  await choice(bar, kvGroup)
  await verifyGraph(page, kv)
  await choice(bar, '视频')
  await verifyGraph(page, videos)
  await bar.locator('[data-action="graph-picker"]').click()
  const dialog = page.locator('dialog[open]')
  await dialog.locator('#graph-find').fill('video')
  await choice(dialog, '视频生成')
  assert(await dialog.isVisible(), 'Picker must remain open for additional selections')
  await dialog.locator('[data-action="close"]').first().click()
  await dialog.waitFor({ state: 'hidden' })
  await verifyGraph(page, generation)
  // Interact with the redrawn canvas and compare nodes from the new scope.
  const graph = page.locator('#network')
  const before = await graph.locator('.selected h2').innerText()
  await graph.locator('canvas').press('ArrowRight')
  assert.notEqual(await graph.locator('.selected h2').innerText(), before)
  await graph.locator('.neighbor').first().click()
  await graph.locator('.compare .side h3').first().waitFor()
  assert.equal(await graph.locator('.compare .side h3').count(), 2)
  await bar.locator('[data-action="graph-clear"]').click()
  await verifyGraph(page, items)
  assert.equal(await graph.locator('.compare').isVisible(), false)
  await bar.locator('[data-action="graph-picker"]').click()
  await dialog.locator('#graph-find').fill('ruler')
  await dialog.locator('[data-kind="数据集"][data-val="RULER"]').click()
  await dialog.locator('#graph-result-count').click()
  const ruler = items.filter(p => p.datasets.includes('RULER'))
  assert(ruler.length > 1 && page.url().includes('dataset=RULER'))
  await verifyGraph(page, ruler)
  await page.reload()
  await verifyGraph(page, ruler)
  await choice(bar, kvGroup)
  await verifyGraph(page, kv.filter(p=>p.datasets.includes('RULER')))
  await bar.locator('[data-action="graph-clear"]').click()
  console.log('Graph filters passed at', page.viewportSize().width, 'px:',
    [items, kv, videos, generation, items].map(rows => rows.length).join(' → '))
}

withBrowser('seeded', async (newPage, url) => {
  for (const viewport of [{ width: 1366, height: 850 }, { width: 390, height: 844 }]) {
    const page = await newPage({ viewport, hasTouch: viewport.width < 600 })
    assert.deepEqual(page.viewportSize(), viewport)
    page.setDefaultTimeout(6000)
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    const { items, syncState } = await (await page.request.get(url + '/api')).json()
    assert.equal(syncState, 'offline')
    await page.goto(url)
    await page.locator('.cover').first().waitFor()
    await verifyFilters(page, items)
    assert.deepEqual(errors, [])
    await page.close()
  }
}).catch(error => { console.error(error); process.exitCode = 1 })
