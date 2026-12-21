const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

// Topics and keywords default to English in the Chinese interface. Stored values stay unchanged.
withBrowser('batch', async (newPage, url) => {
  const page = await newPage()
  page.setDefaultTimeout(5000)
  const response = await page.request.post(url + '/batch', { headers: { Origin: url }, data: { items: [{
    new: ['Label study', 'https://example.org/labels'],
    changes: { groups: ['KV Cache 压缩'], categories: ['驱逐与剪枝'], tags: ['稀疏检索', 'custom 术语'], state: '在读' },
  }] } })
  assert.equal(response.status(), 200, await response.text())
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(url + '/#list')
  await page.getByText('Label study', { exact: true }).filter({ visible: true }).first().click()
  const detail = page.locator('#detail')
  const text = async () => (await detail.innerText()).replace(/\s+/g, ' ')
  for (const label of ['KV cache compression', 'Eviction & pruning', 'Sparse retrieval', 'custom 术语'])
    assert((await text()).includes(label), label)
  assert(!(await text()).includes('稀疏检索'))
  assert((await text()).includes('分类与关键词'), 'the interface stays in Chinese')
  assert.equal(await detail.locator('.toggle .on').innerText(), '在读', 'reading states follow the interface')

  await page.locator('[data-action=settings]').first().click()
  await page.locator('select[name=labelLanguage]').selectOption('zh')
  await page.locator('#dialog-form button[type=submit]').click()
  await page.locator('#modal').waitFor({ state: 'hidden' })
  await page.getByText('Label study', { exact: true }).filter({ visible: true }).first().click()
  assert((await text()).includes('稀疏检索'))
  await page.reload()
  await page.getByText('Label study', { exact: true }).filter({ visible: true }).first().click()
  assert((await text()).includes('稀疏检索'), 'the choice persists')
  const stored = (await (await page.request.get(url + '/api')).json()).items[0]
  assert.deepEqual(stored.tags, ['稀疏检索', 'custom 术语'])
  const settings = (await (await page.request.get(url + '/api')).json()).settings
  assert(!('labelLanguage' in settings), 'browser preference stays out of settings.json')
  assert.deepEqual(errors, [])
  console.log('Label language passed: English by default, Chinese on request, persistence and stored values.')
})
