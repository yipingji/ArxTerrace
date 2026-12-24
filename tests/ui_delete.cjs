const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

// Delete one paper from the edit dialog, undo it, then delete two from the batch view.
withBrowser('batch', async (newPage, url) => {
  const page = await newPage()
  page.setDefaultTimeout(5000)
  const items = ['Alpha', 'Beta', 'Gamma'].map(t => ({ new: [t + ' study', 'https://example.org/' + t] }))
  const response = await page.request.post(url + '/batch', { headers: { Origin: url }, data: { items } })
  assert.equal(response.status(), 200, await response.text())
  const titles = async () => (await (await page.request.get(url + '/api')).json()).items.map(p => p.f[1]).sort()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.addInitScript(() => localStorage.setItem('arxterrace.language', 'en'))
  await page.goto(url + '/#list')

  await page.getByText('Alpha study', { exact: true }).filter({ visible: true }).first().click()
  await page.locator('#detail [data-action=edit]').click()
  await page.locator('#modal [data-action=delete]').click()
  assert((await page.locator('#modal').innerText()).includes('Alpha study'))
  await page.locator('#dialog-form button[type=submit]').click()
  await page.locator('#modal').waitFor({ state: 'hidden' })
  assert.deepEqual(await titles(), ['Beta study', 'Gamma study'])
  assert.equal(await page.getByText('Alpha study', { exact: true }).filter({ visible: true }).count(), 0)

  await page.locator('#toast [data-action=undo]').click()
  await page.getByText('Alpha study', { exact: true }).filter({ visible: true }).first().waitFor()
  assert.deepEqual(await titles(), ['Alpha study', 'Beta study', 'Gamma study'])

  for (const t of ['Alpha study', 'Beta study']) {
    await page.getByLabel('Select ' + t).check()
  }
  await page.locator('#detail [data-action=delete]').click()
  assert((await page.locator('#modal').innerText()).includes('2'))
  await page.locator('#dialog-form button[type=submit]').click()
  await page.locator('#modal').waitFor({ state: 'hidden' })
  assert.deepEqual(await titles(), ['Gamma study'])
  assert.deepEqual(errors, [])
  console.log('Delete passed: edit dialog, undo, and batch deletion.')
})
