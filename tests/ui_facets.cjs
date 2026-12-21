const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

const a = 'Birch study', b = 'Cedar study', c = 'Maple study'
const tag = '稀疏检索', alternate = '残差编码', dataset = 'ScopeBench'

async function seed(page, url) {
  const items = [
    [a, [tag, alternate], dataset, 'LLM'],
    [b, [tag], dataset + ' Plus', 'VLM'],
    [c, [tag + '增强', alternate], dataset, 'LLM'],
  ].map(([title, tags, benchmark, model], index) => ({
    new: [title, 'https://example.org/facet/' + index],
    changes: {
      tags, datasets: [benchmark], models: [model],
      groups: [title === c ? '量化与低秩' : 'KV Cache 压缩'],
      categories: [title === c ? '低秩分解' : '分层量化'],
      presentation: ['oral', 'spotlight', 'none'][index],
    },
  }))
  const response = await page.request.post(url + '/batch', { headers: { Origin: url }, data: { items } })
  assert.equal(response.status(), 200, await response.text())
}

withBrowser('batch', async (newPage, url) => {
  const page = await newPage()
  page.setDefaultTimeout(5000)
  const api = async () => (await page.request.get(url + '/api')).json()
  const empty = await api()
  assert.equal(empty.syncState, 'offline')
  assert.equal(empty.items.length, 0)
  await seed(page, url)
  const errors = [], posts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (request.method() === 'POST') posts.push(new URL(request.url()).pathname)
  })
  // These checks cover Chinese labels in the Chinese interface. English labels are the default.
  await page.addInitScript(() => localStorage.setItem('arxterrace.labelLanguage', 'auto'))
  await page.goto(url)
  await page.locator('#home .recent-row').first().waitFor()
  const detail = page.locator('#detail')
  const panel = page.locator('#filter-panel')
  const chip = (kind, value) => page.locator(`[data-action=filter-facet][data-kind="${kind}"][data-val="${value}"]`)
  const filter = kind => panel.locator(`button[data-filter="${kind}"]`)
  const names = { groups: '方向', models: '模型', categories: '方法', datasets: '数据集', tags: '关键词', presentations: '报告形式' }
  async function selected(kind, ...values) {
    const button = filter(kind)
    assert.equal(await button.getAttribute('data-count'), String(values.length), kind)
    const label = await button.getAttribute('aria-label')
    for (const name of [names[kind], ...values]) assert(label.includes(name), label + ' lacks ' + name)
  }
  const open = () => page.locator('#papers .row-content').filter({ hasText: a }).click()
  const rows = async (...titles) => {
    await page.locator('#papers').waitFor()
    const actual = await page.locator('#papers .row-content b').allTextContents()
    assert.deepEqual(actual.sort(), titles.sort())
    assert.deepEqual(posts, [])
  }
  const picker = page.locator('#filter-picker')
  const choice = value => picker.locator(`input[type=checkbox][value="${value}"]`)
  async function choose(kind, value, values, ...expected) {
    await choice(value).click()
    assert(await picker.isVisible())
    assert.equal(await choice(value).isChecked(), values.includes(value))
    await selected(kind, ...values)
    await rows(...expected)
  }
  async function closePicker(escape = false) {
    if (escape) await page.keyboard.press('Escape')
    else await picker.locator('button[data-action=filter-done]').click()
    await picker.waitFor({ state: 'hidden' })
  }
  async function clear(kind, ...expected) {
    await picker.locator('button[data-action=filter-clear]').click()
    if (await picker.isVisible()) await closePicker()
    await selected(kind)
    await rows(...expected)
  }
  for (const viewport of [{ width: 1366, height: 850 }, { width: 390, height: 844 }]) {
    await page.setViewportSize(viewport)
    await page.click('nav [data-action=all]')
    await rows(a, b, c)
    assert(await panel.isHidden())
    await open()
    const mobile = viewport.width === 390
    async function toggle(kind, value, values, ...expected) {
      if (mobile && await detail.isHidden()) await open()
      const button = chip(kind, value)
      await button.click()
      await panel.waitFor()
      await rows(...expected)
      assert.equal(await detail.isHidden(), mobile)
      assert.equal(await button.getAttribute('aria-pressed'), String(values.includes(value)))
      await selected(kind, ...values)
      assert.equal(await page.inputValue('#query'), '')
    }
    // Neither the longer tag on C nor the dataset suffix on B is an exact match.
    await toggle('tags', tag, [tag], a, b)
    await toggle('datasets', dataset, [dataset], a)
    await selected('tags', tag)
    await toggle('tags', alternate, [tag, alternate], a, c)
    await selected('datasets', dataset)
    assert.equal(await chip('tags', tag).getAttribute('aria-pressed'), 'true')
    await toggle('tags', tag, [alternate], a, c)
    assert.equal(await chip('tags', alternate).getAttribute('aria-pressed'), 'true')
    await toggle('datasets', dataset, [], a, c)
    await toggle('tags', alternate, [], a, b, c)
    await toggle('groups', 'KV Cache 压缩', ['KV Cache 压缩'], a, b)
    await toggle('models', 'LLM', ['LLM'], a)
    await toggle('groups', 'KV Cache 压缩', [], a, c)
    await toggle('categories', '分层量化', ['分层量化'], a)
    await toggle('categories', '分层量化', [], a, c)
    await toggle('models', 'LLM', [], a, b, c)

    // Searching choices must preserve checked values and the filtered library.
    await filter('tags').click()
    const search = picker.locator('input[type=search]')
    await search.fill(tag)
    assert(await choice(alternate).isHidden())
    await choose('tags', tag, [tag], a, b)
    await search.fill(alternate)
    await rows(a, b)
    await choose('tags', alternate, [tag, alternate], a, b, c)
    await search.fill('')
    assert(await choice(tag).isChecked())
    assert(await choice(alternate).isChecked())
    await choose('tags', alternate, [tag], a, b)
    await closePicker(true)
    await selected('tags', tag)

    // Dataset union intersects the current tag. Clearing it leaves the tag intact.
    await filter('datasets').click()
    await choose('datasets', dataset, [dataset], a)
    const plus = dataset + ' Plus'
    await choose('datasets', plus, [dataset, plus], a, b)
    await closePicker()
    await filter('datasets').click()
    assert(await choice(dataset).isChecked() && await choice(plus).isChecked())
    await choose('datasets', dataset, [plus], b)
    await clear('datasets', a, b)
    await selected('tags', tag)
    await filter('tags').click()
    await clear('tags', a, b, c)

    for (const [kind, first, second, initial, union] of [
      ['groups', 'KV Cache 压缩', '量化与低秩', [a, b], [a, b, c]],
      ['models', 'LLM', 'VLM', [a, c], [a, b, c]],
      ['categories', '分层量化', '低秩分解', [a, b], [a, b, c]],
      ['presentations', 'Oral', 'Spotlight', [a], [a, b]],
    ]) {
      await filter(kind).click()
      await choose(kind, first, [first], ...initial)
      await choose(kind, second, [first, second], ...union)
      await clear(kind, a, b, c)
    }
    // Incompatible choices can be removed even when no paper is visible.
    await filter('models').click()
    await choose('models', 'VLM', ['VLM'], b)
    await filter('datasets').click()
    await choose('datasets', dataset, [dataset])
    await closePicker()
    await panel.locator('[data-action=filter-off][data-kind=datasets]').click()
    await rows(b)
    await selected('models', 'VLM')
    await filter('models').click()
    await page.click('#heading')
    assert(await picker.isHidden())
    await panel.locator('[data-action=reset]').click()
    await rows(a, b, c)
    assert(await panel.isHidden())
    if (!mobile) {
      await open()
      await chip('tags', tag).press('Enter')
      await rows(a, b)
      assert(await chip('tags', tag).evaluate(el => document.activeElement === el))
      await page.keyboard.press('Enter')
      await rows(a, b, c)
    }
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }

  // Only the separate × changes data. Check persistence and undo on narrow screens.
  await page.click('nav [data-action=all]')
  await open()
  const text = chip('tags', tag)
  const remove = detail.locator('.chip').filter({ has: text }).locator('[data-action=remove]')
  assert.equal(await remove.getAttribute('data-val'), null)
  await remove.click()
  await text.waitFor({ state: 'detached' })
  const find = async title => (await api()).items.find(p => p.f[1] === title)
  const removed = await find(a)
  assert(!removed.tags.includes(tag) && removed.dismissed.includes(tag))
  assert(removed.tags.includes(alternate) && removed.datasets.includes(dataset))
  assert((await find(b)).tags.includes(tag))
  assert.deepEqual(posts, ['/batch'])
  await page.click('#toast [data-action=undo]')
  await text.waitFor()
  const restored = await find(a)
  assert(restored.tags.includes(tag) && !restored.dismissed?.includes(tag))
  assert.deepEqual(posts, ['/batch', '/batch'])
  assert.deepEqual(errors, [])
  console.log('Facet filters passed: all six groups, search, chips, clear, keyboard, mobile, remove and undo.')
}).catch(error => { console.error(error); process.exitCode = 1 })
