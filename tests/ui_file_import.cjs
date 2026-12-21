// The batch fixture starts empty, disables sync and blocks external requests.
const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

withBrowser('batch', async (newPage, url) => {
  const page = await newPage({viewport: {width: 1366, height: 850}})
  page.setDefaultTimeout(6000)
  const errors = [], unexpected = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (new URL(request.url()).origin !== url ||
        (request.method() === 'POST' && request.url() !== url + '/import-file')) {
      unexpected.push(request.url())
    }
  })
  const papers = async () => (await (await page.request.get(url + '/api')).json()).items
  const dialog = page.locator('dialog[open]')
  const rows = dialog.locator('#citation-list li')
  const submit = dialog.locator('#dialog-form button[type=submit]')
  async function open() {
    await page.click('#add')
    await dialog.locator('[data-action=import-file]').click()
  }
  const choose = (name, text) => dialog.locator('#citation-file').setInputFiles({
    name, mimeType: 'text/plain', buffer: Buffer.from(text),
  })

  await page.goto(url)
  await page.waitForSelector('#home h1')
  await open()
  await choose('library.bib', '@article{garden, title={Garden Study}, author={Lee, Sam}}')
  await rows.filter({hasText: 'Garden Study'}).waitFor()
  assert.deepEqual(await papers(), [], 'Preview must not save any records')
  await page.keyboard.press('Escape')
  await dialog.waitFor({state: 'hidden'})
  assert.deepEqual(await papers(), [])

  await open()
  await choose('zotero.csv', [
    'Title,DOI,Abstract Note,Manual Tags,Notes',
    'Orchard Study,10.1234/orchard,"A short, fictional abstract.",果园示例,private-note',
    'Another title,10.1234/orchard,,,',
    'Skip me <img src=x>,10.1234/skip,,,',
    ',10.1234/missing,,,',
  ].join('\r\n'))
  await rows.filter({hasText: 'Orchard Study'}).waitFor()
  const states = await rows.evaluateAll(list => list.map(el => el.dataset.state).sort())
  assert.deepEqual(states, ['duplicate', 'invalid', 'new', 'new'])
  assert.equal(await dialog.locator('#citation-list img').count(), 0)
  await rows.filter({hasText: 'Skip me'}).locator('input[type=checkbox]').uncheck()
  assert.deepEqual(await papers(), [])
  await submit.click()
  await dialog.waitFor({state: 'hidden'})
  await page.locator('#papers article').filter({hasText: 'Orchard Study'}).waitFor()
  const imported = await papers()
  assert.equal(imported.length, 1)
  assert.equal(imported[0].abstract, 'A short, fictional abstract.')
  assert(imported[0].tags.includes('果园示例'))
  assert(!JSON.stringify(imported).includes('private-note'))

  await page.click('#language')
  await page.setViewportSize({width: 360, height: 800})
  await open()
  assert.match(await dialog.locator('h2').innerText(), /import/i)
  await choose('bad.csv', 'Unknown,Other\n1,2')
  await dialog.locator('#error:not(:empty)').waitFor()
  await choose('endnote.ris', 'TY  - JOUR\nTI  - Renamed Study\nDO  - 10.1234/orchard\nER  - \n')
  await dialog.locator('#citation-list li[data-state=existing]').waitFor()
  assert(await submit.isDisabled())
  assert(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1))
  assert.deepEqual(await papers(), imported)
  assert.deepEqual(unexpected, [])
  assert.deepEqual(errors, [])
  console.log('Local file import passed: preview, cancellation, selection, duplicate detection, tags and mobile.')
}).catch(error => { console.error(error); process.exitCode = 1 })
