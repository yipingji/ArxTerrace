// Node 18+, playwright-core, Chrome and Python 3. No user data required.
const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

async function test(page, url) {
  const errors = [], calls = []
  page.on('pageerror', e => errors.push(e.message))
  page.setDefaultTimeout(6000)
  const api = async () => (await page.request.get(url + '/api')).json()
  const click = selector => page.locator(selector).first().click()
  const paste = text => page.evaluate(text => {
    const clipboardData = new DataTransfer()
    clipboardData.setData('text/plain', text)
    document.body.dispatchEvent(new ClipboardEvent('paste', {clipboardData, bubbles:true, cancelable:true}))
  }, text)
  const waitForResults = () => page.waitForSelector('#batch-list li[data-state=running]', {state:'hidden'})
  const states = () => page.locator('#batch-list li').evaluateAll(rows => rows.map(el => el.dataset.state))
  const noOverflow = async () => {
    assert(await page.evaluate(() => ['header','dialog[open]','#batch-list'].every(selector => {
      const el = document.querySelector(selector)
      return !el || el.scrollWidth <= el.clientWidth + 1
    })))
  }
  const verifyHeader = async () => {
    const previous = page.viewportSize()
    for (const width of [320,390,920,921,1150,1151]) {
      await page.setViewportSize({width,height:844})
      await page.locator('.brand').hover()
      await noOverflow()
      const layout = await page.evaluate(() => {
        const boxes = [...document.querySelectorAll('header>button, nav button, .search')]
          .map(el => el.getBoundingClientRect()).filter(rect => rect.width)
        return {
          visibleBrand:parseFloat(getComputedStyle(document.querySelector('.brand')).fontSize)>0,
          searchWidth:document.querySelector('#query').clientWidth,
          overlap:boxes.some((r,i) => boxes.slice(i+1).some(s =>
            r.x<s.right && s.x<r.right && r.y<s.bottom && s.y<r.bottom))
        }
      })
      assert(layout.visibleBrand && layout.searchWidth>=42 && !layout.overlap,
        'Header at '+width+' px: '+JSON.stringify(layout))
    }
    await page.setViewportSize(previous)
  }
  let gate
  await page.route('**/import', async route => {
    const source = route.request().postDataJSON().source
    calls.push(source)
    if (gate && source === gate.id) await gate.ready
    await route.continue()
  })
  await page.goto(url)
  await page.waitForSelector('#home h1')
  assert.equal((await api()).syncState, 'offline')
  assert.equal(await page.title(), 'ArxTerrace · 文献库')
  assert.equal(await page.locator('.brand').innerText(), 'ArxTerrace')
  assert.equal(await page.locator('.brand').getAttribute('aria-label'), 'ArxTerrace 首页')
  assert.equal(await page.locator('.brand').getAttribute('title'), 'ArxTerrace 首页')
  await verifyHeader()
  const source = '2403.01001\nhttps://arxiv.org/pdf/2403.01001v2.pdf，arXiv: 2403.01002 2403.01003'
  await paste(source)
  assert.equal(await page.locator('#arxiv-source').inputValue(), source)
  assert.deepEqual(calls, [])
  assert((await page.locator('dialog [type=submit]').innerText()).includes('4'))
  await click('dialog [type=submit]')
  await waitForResults()
  assert.deepEqual(await states(), ['created','existing','failed','created'])
  assert.deepEqual(calls, ['2403.01001','https://arxiv.org/pdf/2403.01001v2.pdf','arXiv:2403.01002','2403.01003'])
  assert.equal((await api()).items.length, 2)
  assert.equal(await page.locator('#batch-list img').count(), 0)
  assert((await page.locator('.batch-error').innerText()).includes('测试失败'))
  await click('#batch-retry')
  await waitForResults()
  assert.deepEqual(await states(), ['created','existing','created','created'])
  assert.deepEqual(calls.slice(4), ['arXiv:2403.01002'])
  assert.equal((await api()).items.length, 3)
  await click('#batch-list li[data-state=existing] button')
  await page.waitForSelector('#detail h2')
  assert((await page.locator('#detail h2').innerText()).includes('2403.01001'))
  await page.setViewportSize({width:390,height:844})
  await click('#add')
  await page.fill('#arxiv-source', '2403.01004')
  await page.press('#arxiv-source', 'Shift+Enter')
  await page.keyboard.insertText('2403.01005, 2403.01006')
  let release
  const ready = new Promise(resolve => { release = resolve })
  gate = {id:'2403.01004',ready}
  await page.press('#arxiv-source', 'Control+Enter')
  await page.waitForSelector('#batch-list li[data-state=running]')
  await noOverflow()
  await click('#batch-stop')
  await click('#batch-dismiss')
  await verifyHeader()
  await click('[data-action=help]')
  await page.waitForSelector('dialog[open] h2')
  assert.deepEqual(calls.slice(5), ['2403.01004'])
  release()
  await page.waitForFunction(() => document.querySelector('#batch-status').textContent === '已停止')
  assert.equal(await page.locator('dialog[open] h2').innerText(), '使用 ArxTerrace')
  await click('dialog [data-action=close]')
  await click('#batch-status')
  assert.deepEqual(await states(), ['created','skipped','skipped'])
  assert.equal((await api()).items.length, 4)
  await click('#batch-resume')
  await waitForResults()
  assert.deepEqual(await states(), ['created','created','created'])
  assert.deepEqual(calls.slice(5), ['2403.01004','2403.01005','2403.01006'])
  assert.equal((await api()).items.length, 6)
  await noOverflow()
  await page.locator('.batch-title').last().click()
  await page.waitForFunction(() => document.querySelector('#detail h2')?.textContent.includes('2403.01006'))
  const link='https://example.org/articles/title?pages=1,2'
  await paste(link)
  assert.equal(await page.locator('dialog [type=submit]').innerText(),'填写标题')
  await page.press('#arxiv-source','Enter')
  assert.equal(await page.locator('dialog [name="11"]').inputValue(),link)
  await page.fill('dialog [name="1"]','Manual Article')
  await click('dialog [type=submit]')
  await page.waitForFunction(()=>document.querySelector('#detail h2')?.textContent==='Manual Article')
  await paste(link)
  await click('dialog [type=submit]')
  await page.waitForSelector('dialog',{state:'hidden'})
  assert.equal((await api()).items.length,7)
  assert.equal(calls.length,8)
  await paste('2403.01007\ninvalid')
  await click('dialog [type=submit]')
  await waitForResults()
  assert.deepEqual(await states(),['created','failed'])
  await page.reload()
  await page.waitForSelector('#home h1')
  await click('#batch-status')
  assert.deepEqual(await states(),['failed'])
  assert.equal(calls.length,10)
  assert.deepEqual(errors, [])
  console.log('Batch imports passed: paste, duplicate detection, retry, stop, resume, background, mobile and results.')
}

withBrowser('batch', async (newPage, url) => {
  const page = await newPage({viewport:{width:1366,height:850}})
  await test(page, url)
}).catch(error => { console.error(error); process.exitCode = 1 })
