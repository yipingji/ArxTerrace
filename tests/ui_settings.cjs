// Run against the batch server's empty temporary library and fake arXiv responses.
const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

withBrowser('batch', async (newPage, url) => {
  const page = await newPage({viewport: {width: 1366, height: 850}})
  page.setDefaultTimeout(6000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const writes = []
  page.on('request', request => {
    if (request.method() === 'POST') writes.push(request.url())
  })
  const api = async () => {
    const response = await page.request.get(url + '/api')
    assert.equal(response.status(), 200)
    return response.json()
  }
  const settings = page.locator('header [data-action=settings]')
  const dialog = page.locator('dialog[open]')
  const field = name => dialog.locator('[name=' + name + ']')
  const submit = () => dialog.locator('[type=submit]').click()
  const name = '测试文献库'
  const topic = '我的主题'

  await page.goto(url)
  await page.locator('#home h1').first().waitFor()
  const initial = await api()
  assert.equal(initial.syncState, 'offline')
  assert.deepEqual(initial.items, [])
  const welcome = page.locator('#home .welcome')
  const example = welcome.locator('[data-action=example]')
  const source = dialog.locator('#arxiv-source')
  assert.match(await welcome.innerText(), /本机.*Google Drive/)
  await page.setViewportSize({width: 320, height: 740})
  assert(await welcome.evaluate(el => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().right <= innerWidth))
  await example.click()
  assert.equal(await source.inputValue(), 'https://arxiv.org/abs/1706.03762')
  await dialog.locator('[data-action=close]').click()
  await welcome.locator('[data-action=add]').click()
  assert.equal(await source.inputValue(), '')
  await dialog.locator('[data-action=close]').click()
  assert.deepEqual(writes, [], 'Showing or dismissing an example must not submit an import')
  assert.deepEqual((await api()).items, [])
  await page.setViewportSize({width: 1366, height: 850})
  // A previous library at the same origin must never restore its queue or layout here.
  await page.evaluate(() => {
    for (const prefix of ['arxterrace.another-library.']) {
      sessionStorage.setItem(prefix + 'pendingImports', JSON.stringify([['2403.01001', '']]))
      localStorage.setItem(prefix + 'detailWidth', '52')
    }
  })
  await page.reload()
  await page.locator('#home h1').first().waitFor()
  assert.equal(await page.locator('#batch-status').isVisible(), false)
  assert.equal(await page.locator('#divider').getAttribute('aria-valuenow'), '38')
  assert.deepEqual((await api()).items, [])

  await welcome.locator('[data-action=settings]').click()
  await field('name').fill(name)
  await field('startPage').selectOption('list')
  await field('sort').selectOption('title')
  await field('rules').fill('漏掉了等号')
  await submit()
  await dialog.locator('#error:not(:empty)').waitFor()
  assert.deepEqual((await api()).settings, initial.settings, 'Invalid rules must not partially save')
  assert.equal(await field('name').inputValue(), name)

  await field('rules').fill(topic + ' = demo kv\n其他主题 = unmatched-marker')
  await submit()
  await dialog.waitFor({state: 'hidden'})
  const saved = (await api()).settings
  assert.equal(saved.name, name)
  assert.equal(saved.startPage, 'list')
  assert.equal(saved.sort, 'title')

  // Confirm the example in the ordinary import dialog using a fake arXiv response.
  await example.click()
  await submit()
  await dialog.waitFor({state: 'hidden'})
  await page.locator('#detail h2').filter({hasText: 'Demo KV Cache 1706.03762'}).waitFor()
  assert.equal(writes.filter(path => path === url + '/import').length, 1)

  // Both examples are created locally. The later import would come first
  // under the default recent-first order, but not when sorted by title.
  const response = await page.request.post(url + '/import', {
    headers: {Origin: url}, data: {source: '2403.01003'},
  })
  assert.equal(response.status(), 200)
  assert.equal((await response.json()).created, true)
  const {items} = await api()
  assert.equal(items.length, 2)
  for (const paper of items) {
    assert(paper.autoGroups.includes(topic))
    assert(!paper.autoGroups.includes('其他主题'))
  }

  await page.reload()
  const titles = page.locator('#papers article .row-content b')
  await titles.first().waitFor()
  assert.equal(await page.locator('#sort').inputValue(), 'title')
  assert.deepEqual(await titles.allTextContents(), ['Demo KV Cache 1706.03762', 'Demo KV Cache 2403.01003'])
  await page.locator('nav [data-action=home]').click()
  assert.equal(await welcome.count(), 0)
  const card = page.locator('#home .cover').filter({hasText: topic})
  await card.waitFor()
  await card.click()
  assert.equal(await page.locator('#heading').innerText(), topic)
  assert.equal(await titles.count(), 2)
  await settings.click()
  assert.equal(await field('name').inputValue(), name)
  assert.equal(await field('startPage').inputValue(), 'list')
  assert.equal(await field('sort').inputValue(), 'title')
  assert.match(await field('rules').inputValue(), /我的主题\s*=\s*demo kv/i)
  assert.deepEqual(errors, [])
  console.log('Settings passed: empty library, opt-in sample import, validation, persistence, automatic grouping and title order.')
}).catch(error => { console.error(error); process.exitCode = 1 })
