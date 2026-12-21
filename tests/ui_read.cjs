const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

const titles = ['Cedar', 'Maple', 'Oak', 'Ash', 'Pine', 'Elm'].map(name => name + ' study')
const added = ['逐头预算', '自适应合并']

async function seed(page, url) {
  const items = titles.map((title, index) => {
    const f = Array(13).fill('')
    f[1] = title
    f[10] = 'private-column'
    f[11] = 'https://arxiv.org/abs/2403.0100' + (index + 1) + 'v2'
    return { new: [title, f[11]], changes: {
      f, tags: ['原有词'], dismissed: ['已移除词'], datasets: ['RULER'],
      note: 'private-note-' + index, state: '在读', star: true,
    } }
  })
  const response = await page.request.post(url + '/batch', { headers: { Origin: url }, data: { items } })
  assert.equal(response.status(), 200, await response.text())
}

withBrowser('reading', async (newPage, url) => {
  const page = await newPage({ viewport: { width: 1366, height: 850 } })
  page.setDefaultTimeout(7000)
  const api = async () => (await page.request.get(url + '/api')).json()
  const empty = await api()
  assert.equal(empty.syncState, 'offline')
  assert.equal(empty.items.length, 0)
  await seed(page, url)
  const before = (await api()).items
  const errors = [], posts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (request.method() === 'POST') posts.push(request.url())
  })
  const all = () => page.click('nav [data-action=all]')
  const row = title => page.locator('#papers article').filter({ hasText: title })
  const single = async () => {
    await all()
    await row(titles[0]).locator('.row-content').click()
  }
  const read = scope => page.locator(scope + ' [data-action=deep-read]').click()
  const content = page.locator('dialog[open] #deep-content')
  const close = () => page.locator('dialog[open] [data-action=close]').first().click()
  const summary = content.getByText('Summary of ' + titles[0] + ' (run 1)')
  async function verifyChanges(count) {
    await content.locator('[data-action=deep-refresh]').waitFor()
    const { items } = await api()
    assert.equal(items.length, before.length)
    for (const old of before) {
      const paper = items.find(p => p.id === old.id)
      const changed = titles.slice(0, count).includes(old.f[1])
      const expected = changed ? [...old.tags, ...added] : [...old.tags]
      assert.deepEqual([...paper.tags].sort(), expected.sort(), old.f[1])
      for (const field of ['state', 'star', 'note', 'datasets', 'dismissed']) {
        assert.deepEqual(paper[field], old[field])
      }
      if (!changed) assert.equal(paper.rev, old.rev)
    }
  }

  await page.goto(url)
  await page.locator('#home .recent-row').first().waitFor()
  await single()
  await page.keyboard.press('d')
  assert(await content.isHidden())
  assert.deepEqual(posts, [])

  // Keep the first request pending until the dialog has been closed and reopened.
  let release
  const gate = new Promise(resolve => { release = resolve })
  await page.route('**/*', async route => {
    if (route.request().method() === 'POST') await gate
    await route.fallback()
  })
  try {
    await read('#detail')
    await content.waitFor()
    await close()
    await row(titles[1]).locator('.row-content').click()
    await read('#detail')
    await page.locator('#toast').filter({ hasText: '上一批精读' }).waitFor()
    await page.click('#deep-status')
    await content.waitFor()
  } finally {
    release()
  }
  await summary.waitFor()
  assert.match(await content.textContent(), /按注意力头确定预算并合并 token/)
  assert.match(await content.textContent(), /预算 512 时准确率 87%/)
  await content.getByText('新增关键词').first().waitFor()
  assert.match(await content.locator('.deep-summary a').getAttribute('href'), /2403\.01001v2#page=1$/)
  await verifyChanges(1)
  await close()
  await page.locator('#detail h2').filter({ hasText: titles[1] }).waitFor()

  // A saved report keeps its original per-paper run number after reload.
  await page.reload()
  await page.locator('#home .recent-row').first().waitFor()
  await single()
  await read('#detail')
  await summary.waitFor()
  await verifyChanges(1)
  await close()

  // Read two different pairs and leave the last, unselected paper untouched.
  for (const [width, scope, start] of [[1366, '#detail', 1], [390, '#states', 3]]) {
    await page.setViewportSize({ width, height: 844 })
    await all()
    for (const title of titles.slice(start, start + 2)) await row(title).locator('[data-check]').click()
    await read(scope)
    await content.waitFor()
    await verifyChanges(start + 2)
    const picker = page.locator('#deep-controls select')
    await picker.selectOption('1')
    await content.getByText('Summary of ' + titles[start + 1] + ' (run 1)').waitFor()
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    if (width === 390) {
      const undo = content.locator('[data-action=deep-undo]')
      await undo.click()
      await undo.waitFor({ state: 'detached' })
      const updated = (await api()).items.find(p => p.f[1] === titles[start + 1])
      const original = before.find(p => p.id === updated.id)
      for (const field of ['tags', 'state', 'star', 'note', 'datasets', 'dismissed']) {
        assert.deepEqual(updated[field], original[field])
      }
      assert(updated.hasReading)
    }
    await close()
  }
  assert.deepEqual(errors, [])
  console.log('GPT reading passed: background result, keyword updates, cache, selection and mobile.')
}).catch(error => { console.error(error); process.exitCode = 1 })
