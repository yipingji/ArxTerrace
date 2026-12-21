const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

const oral = 'OrchidKV: Layerwise residual retrieval'
const spotlight = 'CedarKV: Layerwise residual retrieval'
const poster = 'Temporal Image Segmentation'
const colors = { Oral: 'rgb(255, 211, 122)', Spotlight: 'rgb(198, 178, 255)' }

async function seed(page, url) {
  const items = [
    [oral, 'NeurIPS 2026（口头报告）'],
    [spotlight, 'ICLR 2026 Spotlight'],
    [poster, 'CVPR 2026 Poster'],
  ].map(([title, venue], i) => {
    const f = Array(13).fill('')
    f[1] = title
    f[4] = venue
    f[5] = title === poster ? '图像' : '纯文本'
    f[6] = title === poster ? '像素分割' : 'KV Cache 合并，分层预算与残差编码'
    f[11] = 'https://example.org/papers/' + i
    return { new: [title, f[11]], changes: { f } }
  })
  const response = await page.request.post(url + '/batch', { headers: { Origin: url }, data: { items } })
  assert.equal(response.status(), 200, await response.text())
  const library = await (await page.request.get(url + '/api')).json()
  assert.equal(library.syncState, 'offline')
  assert.equal(library.items.length, 3)
}

async function badge(scope, name) {
  const mark = scope.locator('.presentation-badge.' + name.toLowerCase()).first()
  await mark.waitFor()
  assert((await mark.innerText()).includes(name))
  assert.equal(await mark.evaluate(el => getComputedStyle(el).color), colors[name])
}

async function verifyLibrary(page) {
  const rows = page.locator('#papers article')
  const row = title => rows.filter({ hasText: title })
  const all = () => page.click('nav [data-action=all]')
  const only = async title => {
    assert.equal(await rows.count(), 1)
    assert.equal(await row(title).count(), 1)
  }
  for (const list of [page.locator('#home .recent-row'), rows]) {
    if (list === rows) await all()
    await badge(list.filter({ hasText: oral }), 'Oral')
    await badge(list.filter({ hasText: spotlight }), 'Spotlight')
    const plain = list.filter({ hasText: poster })
    assert.equal(await plain.count(), 1)
    assert.equal(await plain.locator('.presentation-badge').count(), 0)
    assert.equal(await list.locator('.starred').count(), 0)
  }
  await page.click('nav [data-action=home]')
  await page.click('#home [data-action=highlights]')
  assert.equal(await rows.count(), 2)
  assert.equal(await page.locator('[data-filter=presentations]').getAttribute('data-count'), '2')
  await all()
  await row(poster).locator('.row-content').click()
  await page.click('#detail [data-action=edit]')
  await page.selectOption('dialog [name=presentation]', 'both')
  await page.click('dialog [type=submit]')
  await badge(page.locator('#detail .presentation-info'), 'Oral')
  await badge(page.locator('#detail .presentation-info'), 'Spotlight')
  await page.click('[data-action=undo]')
  await row(poster).locator('.presentations').waitFor({ state: 'detached' })
  await all()
  for (const [title, name] of [[oral, 'Oral'], [spotlight, 'Spotlight']]) {
    await row(title).locator('.row-content').click()
    assert.equal(await page.locator('#detail h2').textContent(), title)
    await badge(page.locator('#detail'), name)
    await all()
  }

  // Neither a manual favorite nor its removal changes the presentation.
  for (const title of [poster, oral]) {
    const paper = row(title)
    await paper.locator('.star').click()
    await paper.locator('.star.starred').waitFor()
    if (title === oral) await badge(paper, 'Oral')
    else assert.equal(await paper.locator('.presentation-badge').count(), 0)
    await paper.locator('.star').click()
    await paper.locator('.star:not(.starred)').waitFor()
  }
  await badge(row(oral), 'Oral')
  await page.click('#filters')
  await page.click('[data-filter=presentations]')
  const oralOption = page.locator('#filter-picker input[value=Oral]')
  await oralOption.check()
  await only(oral)
  await page.check('#filter-picker input[value=Spotlight]')
  assert.equal(await rows.count(), 2)
  await oralOption.uncheck()
  await only(spotlight)
  await page.click('[data-action=filter-done]')
  await all()
  for (const [query, title] of [['oral', oral], ['spotlight', spotlight], ['temporal', poster]]) {
    await page.fill('#query', query)
    await only(title)
  }
  await all()
}

async function verifyGraph(page) {
  await page.click('nav [data-action=graph]')
  const graph = page.locator('#network')
  const jump = graph.locator('.jump select')
  await jump.selectOption({ label: oral })
  await badge(graph.locator('.selected'), 'Oral')
  const neighbor = graph.locator('.neighbor').filter({ hasText: spotlight })
  await badge(neighbor, 'Spotlight')
  await neighbor.click()
  const sides = graph.locator('.compare .side')
  await badge(sides.filter({ hasText: oral }), 'Oral')
  await badge(sides.filter({ hasText: spotlight }), 'Spotlight')
  await graph.locator('.compare .back').click()
  await jump.selectOption({ label: poster })
  assert.equal(await graph.locator('.selected h2').textContent(), poster)
  assert.equal(await graph.locator('.selected .presentation-badge').count(), 0)
  await page.click('[data-action=graph-picker]')
  await page.click('dialog [data-kind=报告形式][data-val=Oral]')
  await page.click('#graph-result-count')
  assert(page.url().includes('presentation=Oral'))
  assert.deepEqual(await jump.locator('option').allTextContents(), [oral])
  await page.reload()
  await badge(graph.locator('.selected'), 'Oral')
  assert.deepEqual(await jump.locator('option').allTextContents(), [oral])
}

withBrowser('batch', async (newPage, url) => {
  for (const viewport of [{ width: 1366, height: 850 }, { width: 390, height: 844 }]) {
    const page = await newPage({ viewport })
    page.setDefaultTimeout(6000)
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    if (viewport.width === 1366) await seed(page, url)
    await page.goto(url)
    for (const verify of [verifyLibrary, verifyGraph]) {
      await verify(page)
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    }
    assert.deepEqual(errors, [])
    console.log('Presentation badges, manual correction, search and graph filters passed at', viewport.width)
    await page.close()
  }
}).catch(error => { console.error(error); process.exitCode = 1 })
