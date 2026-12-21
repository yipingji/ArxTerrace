const assert = require('node:assert/strict')
const withBrowser = require('./browser.cjs')

const video = 'Cedar: Video KV Cache Compression for Video LLMs'
const text = 'Birch: KV Cache Compression for LLMs'
const otherVideo = 'Juniper: KV Cache Compression for Video Understanding'
const otherText = 'Rowan: KV Cache Compression for Long Context LLMs'
const image = 'Aspen: Image Classification with Small Datasets'
const otherImage = 'Maple: Fine-Grained Image Classification'
const segmentation = 'Elm: Semantic Image Segmentation'

async function seed(page, url) {
  const empty = await (await page.request.get(url + '/api')).json()
  assert.equal(empty.syncState, 'offline')
  assert.equal(empty.items.length, 0)
  // Let the app infer topics and modalities. A Video LLM also has a language-model signal.
  const eviction = '查询感知驱逐，分层预算和注意力头打分，保留 top-k'
  const probing = '蒸馏教师特征，冻结编码器并训练线性探针'
  const items = [
    [video, '视频理解', eviction, ['查询感知', '分层预算', '注意力头']],
    [text, '纯文本', eviction, ['查询感知', '分层预算', '注意力头']],
    [otherVideo, '视频理解', '低比特向量量化和动态比特分配', ['向量量化']],
    [otherText, '纯文本', '相邻层跨层 KV 共享', ['跨层 KV 共享']],
    [image, '图像分类', probing, ['蒸馏', '线性探针']],
    [otherImage, '图像分类', '以多尺度卷积提取局部特征', ['多尺度卷积']],
    [segmentation, '图像分割', probing, ['蒸馏', '线性探针']],
  ].map(([title, modality, method, tags], index) => {
    const f = Array(13).fill('')
    f[1] = title
    f[5] = modality
    f[6] = method
    f[11] = 'https://example.org/similarity/' + index
    return { new: [title, f[11]], changes: { f, tags } }
  })
  const response = await page.request.post(url + '/batch', { headers: { Origin: url }, data: { items } })
  assert.equal(response.status(), 200, await response.text())
}

async function verify(page, url) {
  const errors = [], posts = []
  page.setDefaultTimeout(6000)
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (request.method() === 'POST') posts.push(new URL(request.url()).pathname)
  })
  const related = page.locator('#detail .relations')
  const mode = value => related.locator(`[data-action=similarity][data-val="${value}"]`)
  const titles = related.locator('.relation .rel-title')
  async function open(title) {
    await page.click('nav [data-action=all]')
    await page.locator('#papers .row-content').filter({ hasText: title }).click()
    assert.equal(await page.locator('#detail h2').textContent(), title)
  }
  async function active(value) {
    await mode(value).waitFor()
    for (const name of ['method', 'problem']) {
      assert.equal(await mode(name).getAttribute('aria-pressed'), String(name === value))
    }
  }
  async function methodFirst(title) {
    await active('method')
    assert.equal(await titles.first().textContent(), title)
  }
  async function sameProblem(title) {
    await active('problem')
    assert.deepEqual(await titles.allTextContents(), [title])
  }
  await page.goto(url)
  await page.locator('#home .recent-row').first().waitFor()
  await open(video)
  await methodFirst(text)
  await page.click('#detail [data-action=relations-view]')
  await mode('problem').click()
  await sameProblem(otherVideo)
  assert(await page.locator('#detail .paper-data').isHidden())

  await page.reload()
  await page.locator('#home .recent-row').first().waitFor()
  await open(text)
  await sameProblem(otherText)
  await mode('method').click()
  await methodFirst(video)
  await mode('problem').click()
  await sameProblem(otherText)

  // The same image modality alone does not make segmentation a classification task.
  await open(image)
  await sameProblem(otherImage)
  await mode('method').click()
  await methodFirst(segmentation)
  await mode('problem').click()
  await sameProblem(otherImage)

  // The reference, rather than the currently open image, anchors both rankings.
  await related.locator('.ref-name').click()
  await page.fill('#ref-query', video)
  await page.locator('dialog .ref-option').filter({ hasText: video }).click()
  await related.locator('.pair-info').waitFor()
  assert.equal(await related.locator('.ref-name span').textContent(), video)
  await sameProblem(otherVideo)
  await mode('method').click()
  await methodFirst(text)
  assert.equal(await page.locator('#detail h2').textContent(), image)
  await mode('problem').click()
  await open(text)
  assert.equal(await related.locator('.ref-name span').textContent(), video)
  await sameProblem(otherVideo)
  await related.locator('[data-action=ref-reset]').click()
  await sameProblem(otherText)

  // A custom reference still follows its explicit topic terms.
  await related.locator('.ref-name').click()
  await page.fill('#ref-query', 'Image Classification')
  await page.click('dialog [data-action=ref-topic]')
  assert.deepEqual((await titles.allTextContents()).sort(), [image, otherImage].sort())
  await related.locator('[data-action=ref-reset]').click()
  await sameProblem(otherText)
  assert((await related.locator('.rel-sub small').textContent()).includes('LLM KV Cache 压缩'))
  await related.locator('[data-action=compare-edge]').first().click()
  const graph = page.locator('#network')
  await graph.locator('.compare .side h3').first().waitFor()
  assert((await graph.locator('.title').textContent()).includes('研究问题'))
  assert((await graph.locator('.shared').textContent()).includes('LLM KV Cache 压缩'))
  assert.deepEqual(await graph.locator('.neighbor .name').allTextContents(), [otherText])
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.deepEqual(posts, [])
  assert.deepEqual(errors, [])
}

withBrowser('batch', async (newPage, url) => {
  const desktop = await newPage({ viewport: { width: 1366, height: 850 } })
  await seed(desktop, url)
  await verify(desktop, url)
  await desktop.close()
  const mobile = await newPage({ viewport: { width: 390, height: 844 } })
  await verify(mobile, url)
  await mobile.close()
  console.log('Similarity modes passed: methods across domains, separate research problems, pinned references, graph and mobile.')
}).catch(error => { console.error(error); process.exitCode = 1 })
