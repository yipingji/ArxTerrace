// Switch languages entirely in the browser using the temporary offline fixture.
const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

const group = 'KV Cache 压缩'
const custom = '自定义技术词'
const note = '研究方向 · 关键词 · 我的阅读笔记'

withBrowser('seeded', async (newPage, url) => {
  for (const width of [1366, 390]) {
    const page = await newPage({ viewport: { width, height: 844 } })
    page.setDefaultTimeout(6500)
    const api = async () => (await page.request.get(url + '/api')).json()
    const original = await api()
    assert.equal(original.syncState, 'offline')
    const matches = original.items.filter(p => p.autoGroups.includes(group))
    assert(matches.length > 1 && matches.length < original.items.length)

    // Add a custom note and tag to the browser response only. Never edit the workbook.
    const target = matches[0]
    const items = original.items.map(p => p === target ? { ...p, note, tags: [...p.tags, custom] } : p)
    const errors = [], writes = []
    page.on('pageerror', error => errors.push(error.message))
    await page.route('**/*', route => {
      const req = route.request()
      if (req.method() !== 'GET') {
        writes.push(req.url())
        return route.abort()
      }
      if (req.url() === url + '/api') return route.fulfill({ json: { ...original, items } })
      return route.fallback()
    })

    const language = page.locator('header #language')
    const nav = action => page.locator(`nav [data-action="${action}"]`)
    async function verifyLocale(lang) {
      await page.locator(`html[lang="${lang}"]`).waitFor()
      const english = lang === 'en'
      assert.equal((await nav('all').textContent()).trim(), english ? 'Library' : '文献库')
      assert.equal((await nav('graph').textContent()).trim(), english ? 'Graph' : '关系图')
      assert.equal(await language.textContent(), english ? '中' : 'EN')
      assert(await language.isVisible())
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    }
    await page.goto(url)
    await page.locator('#home .cover').first().waitFor()
    await verifyLocale('zh-CN')
    await language.click()
    await verifyLocale('en')
    await page.reload()
    await page.locator('#home .cover').first().waitFor()
    await verifyLocale('en')

    await nav('all').click()
    await page.click('#filters')
    await page.click('#filter-buttons [data-filter=groups]')
    const option = page.locator(`#filter-picker input[value="${group}"]`)
    assert.match(await option.locator('..').innerText(), /KV cache compression/i)
    await option.check()
    await page.click('#filter-picker [data-action=filter-done]')
    assert.equal(await page.locator('#papers article').count(), matches.length)
    await page.locator(`#papers [data-id="${target.id}"] .row-content`).click()
    const detail = page.locator('#detail')
    const tag = detail.locator(`[data-action=filter-facet][data-kind=tags][data-val="${custom}"]`)
    assert.equal(await tag.innerText(), custom)
    assert.equal(await detail.locator('.note').textContent(), note)
    assert.equal(await detail.locator('h2').textContent(), target.f[1])
    await tag.click()
    assert.equal(await page.locator('#papers article').count(), 1)
    await page.click('header [data-action=settings]')
    const dialog = page.locator('dialog[open]')
    assert.match(await dialog.locator('h2').innerText(), /settings/i)
    await dialog.locator('[data-action=close]').first().click()

    await nav('graph').click()
    const graph = page.locator('#network')
    const choice = page.locator(`#graph-filters [data-action=graph-choice][data-val="${group}"]`)
    await choice.click()
    assert.equal(await graph.locator('.jump option').count(), matches.length)
    assert.match(await graph.locator('.title').innerText(), /similarity/i)
    await graph.locator('.neighbor').first().click()
    assert.match(await graph.locator('.compare .head').innerText(), /similar/i)
    await language.click()
    await verifyLocale('zh-CN')
    assert.equal(await choice.getAttribute('aria-pressed'), 'true')
    assert.equal(await graph.locator('.jump option').count(), matches.length)
    assert.match(await graph.locator('.title').innerText(), /相似度/)

    await nav('all').click()
    await page.locator(`#papers [data-id="${target.id}"] .row-content`).click()
    assert.equal(await tag.innerText(), custom)
    assert.equal(await detail.locator('.note').textContent(), note)
    assert.deepEqual((await api()).items, original.items)
    assert.deepEqual(writes, [])
    assert.deepEqual(errors, [])
    await page.close()
    console.log('Language switching, persistence, graph and read-only library filters passed at', width)
  }
}).catch(error => { console.error(error); process.exitCode = 1 })
