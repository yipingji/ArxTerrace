// Run with node tests/test_graph.js. No browser, test runner or packages needed.
'use strict'
const assert = require('assert').strict
const {network, layout, difference, distanceToSegment, graphLabel} = require('../graph')

function paper(title, method = '', overrides = {}) {
  const f = Array(13).fill('')
  f[1] = title
  f[6] = method
  return {f, group:'分组', ...overrides}
}

function test(name, fn) {
  fn()
  console.log('ok', name)
}

test('empty and sparse literature does not acquire artificial edges', () => {
  assert.deepEqual(layout([],[]), [])
  assert.deepEqual(layout([paper('a')],[]), [{x:.5,y:.5,degree:0}])
  const graph = network([
    paper('KV Cache Compression'),paper('KV cache'),paper(''),
    paper('A neural classifier'),paper('Aerial images'),
  ])
  assert.equal(graph.edges.length, 0)
  assert(graph.nearest.every(a => a.length === 0))
})

test('identical text has cosine 1 and unordered edges are unique', () => {
  const items = [paper('LoRA adapter'), paper('lora adapter'), paper('LoRA routing')]
  const graph = network(items)
  assert(Math.abs(graph.nearest[0][0].score - 1) < 1e-10)
  assert.equal(graph.nearest[0][0].j, 1)
  assert.equal(graph.nearest[2][0].score, graph.nearest[0][1].score)
  assert.equal(graph.edges.length, 3)
  assert(graph.edges.every(({i,j,score}) => i!==j && score > 0 && score <= 1))
  assert.deepEqual(graph.reasons(0,2), ['LoRA'])
})

test('Chinese methods, benchmarks and confirmed tags contribute, group does not', () => {
  const a = paper('', '向量合并', {tags:['长文本检索']})
  const b = paper('', '层级合并', {group:'新分组',tags:['长文本检索']})
  a.f[9] = b.f[9] = 'RULER'
  const graph = network([a,b])
  assert.deepEqual(graph.reasons(0,1), ['长文本检索','RULER'])
  assert.equal(graph.edges.length,1)
  assert.equal(network([paper('','向量合并'),paper('','层级合并')]).edges.length,1)
})

test('dismissed tags and replaced categories stay out; metadata is not mutated', () => {
  const p = paper('', '', {suggestedTags:['RULER'],suggestedCategories:['量化']})
  const q = {...p, categories:[], dismissed:['ruler']}
  const initial = JSON.stringify([p,q])
  assert.equal(network([p,q]).edges.length,0)
  assert.equal(JSON.stringify([p,q]),initial)
})

test('shared datasets explain edges without being counted again as keywords', () => {
  const a = paper('Alpha', '', {datasets:['TestBench'], tags:['TestBench']})
  const b = paper('Beta', '', {datasets:['TestBench']})
  const pair = network([a,b]).pair(0,1)
  assert(pair.description.includes('共同数据集 · TestBench'))
  assert(!pair.description.includes('共同词'))
  assert.equal(pair.score, network([{...a, tags:[]},b]).pair(0,1).score)
})

test('bounded neighbors, stable layout and finite normalized coordinates', () => {
  const items = Array.from({length:48}, (_,i) => paper('AnchorKV: test', '', {group:String(i%4)}))
  const {edges,nearest} = network(items)
  assert(nearest.every(a => a.length === 10))
  assert(edges.length <= items.length*3)
  const first = layout(items,edges,1.5)
  assert.deepEqual(first,layout(items,edges,1.5))
  assert(first.every(p => p.x>=0 && p.x<=1 && p.y>=0 && p.y<=1))
  assert.equal(new Set(first.map(p => p.x+','+p.y)).size,items.length)
})

test('comparison prefers source methods, then modality and known benchmarks', () => {
  const a = paper('alpha','按层量化。补充说明'), b = paper('beta','按头量化')
  a.f[5] = '文本'
  b.f[5] = '视频'
  assert.deepEqual(difference(a,b), {label:'方法',values:['按层量化','按头量化']})
  a.f[6] = ''
  assert.equal(difference(a,b).label, '模态')
  a.f[5] = b.f[5]
  a.f[9] = '未知，摘要未列具体基准'
  b.f[9] = 'RULER'
  assert.deepEqual(difference(a,b), {label:'',values:[]})
  a.f[9] = 'NIAH'
  assert.equal(difference(a,b).label, '基准')
})

test('edge hit testing measures the finite segment, not an infinite line', () => {
  const a = {x:0,y:0}, b = {x:6,y:8}
  assert.equal(distanceToSegment(3,4,a,b),0)
  assert.equal(distanceToSegment(9,12,a,b),5)
  assert.equal(distanceToSegment(-3,-4,a,b),5)
  assert.equal(distanceToSegment(3,4,a,a),5)
})

test('field comparisons share graph edges, show evidence and ignore the legacy note', () => {
  const a=paper('AlphaKV','语义打分',{categories:['驱逐与剪枝'],tags:['分层预算']})
  const b=paper('BetaKV','位置打分',{categories:['驱逐与剪枝'],tags:['分层预算']})
  const c=paper('GammaImage')
  a.f[10]=b.f[10]=c.f[10]='高：与 Example-Cache 比较'
  const g=network([a,b,c])
  const rows=g.related(0)
  assert.equal(rows.length,1)
  assert.equal(rows[0].paper,b)
  assert.equal(rows[0].score,g.nearest[0][0].score)
  assert(rows[0].description.includes('驱逐与剪枝')&&rows[0].description.includes('分层预算'))
  assert.deepEqual(rows[0].diff.values,['语义打分','位置打分'])
  assert.deepEqual(g.related(2),[])
})

test('manual comparison can reach papers beyond the 10 recommendations', () => {
  const items = Array.from({length:16}, (_,id) => paper('AnchorKV residual', '', {id}))
  const g = network(items)
  const top = g.related(0)
  assert.equal(top.length,10)
  assert.deepEqual(g.related(0,3),top.slice(0,3))
  assert.deepEqual(g.related(0,0),[])
  assert.deepEqual(g.related(0,12),top)
  for (const [i,{j,score}] of g.nearest[0].entries()) {
    assert.equal(top[i].score,score)
    assert.deepEqual(g.pair(0,j),top[i])
  }
  assert(!top.some(row => row.paper.id === 15))
  const row = g.pair(0,15)
  assert.equal(row.paper,items[15])
  assert(row.score > .99 && row.description.includes('AnchorKV'))
  assert(!g.edges.some(({i,j}) => [i,j].includes(4) && [i,j].includes(5)))
  assert.deepEqual(g.related(0),top)
})

test('manual comparison below threshold uses the same vectors and no artificial edges', () => {
  const groups = ['共同方向']
  const tags = Array.from({length:15}, (_,i) => 'keyword'+i)
  const a = paper('Alpha','向量聚合',{groups,tags})
  const b = paper('Beta','按头投影',{groups,tags:tags.map(t => 'other'+t)})
  const c = paper('Gamma','图像重建',{groups})
  a.f[9] = b.f[9] = 'RULER'
  const g = network([a,b,c])
  const weak = g.pair(0,1)
  assert(weak.score > 0 && weak.score < .05)
  assert.equal(weak.score,g.pair(1,0).score)
  assert(weak.description.includes('较低') && weak.description.includes('RULER'))
  assert(!weak.description.includes('共同方向'))
  assert.deepEqual(weak.diff.values,['向量聚合','按头投影'])
  const none = g.pair(0,2)
  assert.equal(none.score,0)
  assert.equal(none.description,'无明显共同特征')
  assert.deepEqual(none.diff.values,['向量聚合','图像重建'])
  assert.deepEqual(g.related(0),[])
  assert.deepEqual(g.edges,[])
})

test('method similarity crosses domains but a shared task, model or dataset is not a technique', () => {
  const context = {groups:['KV Cache 压缩'], models:['LLM'], datasets:['SharedBench'],
    tags:['SharedBench','LLM','免训练','KV Cache 压缩','YOCO 相关工作','ignored'], dismissed:['Ignored']}
  const papers = [
    paper('KV Cache Compression for LLMs', '逐层量化', context),
    paper('KV Cache Compression for LLMs', '合并与池化', context),
    paper('Video KV Cache Compression', 'Layerwise quantization', {models:['视频理解']}),
    paper('Image Classification', '', {abstract:'We propose quantization for image classifiers.'}),
    paper('Unrelated', '', {abstract:'Prior work uses quantization. We present a new method without quantization.'})
  ]
  const before = JSON.stringify(papers)
  const g = network(papers,'method')
  assert.deepEqual(g.nearest[0].map(row=>row.j).sort(),[2,3])
  assert.equal(g.pair(0,1).score,0)
  assert(g.pair(0,2).description.includes('量化'))
  assert.equal(JSON.stringify(papers),before)
})

test('problem matching partitions video, language, vision and speech KV even with identical evidence', () => {
  const common = {groups:['KV Cache 压缩'], datasets:['SameBench'], tags:['蒸馏','SameBench'], models:['LLM']}
  const papers = [
    paper('Video LLMs for Video Understanding','蒸馏',common),
    paper('LLM KV Cache Compression','蒸馏',common),
    paper('Video Generation','蒸馏',common),
    paper('视觉语言模型的 KV 缓存压缩','蒸馏',common),
    paper('语音 KV Cache 压缩','蒸馏',common),
    paper('视频理解中的压缩','剪枝',{groups:common.groups}),
    paper('Language models with long context','',common),
    paper('Sparse video understanding without caching','蒸馏'),
    paper('Agent', '', {models:['LLM'], datasets:['SameBench']}),
  ]
  papers[6].abstract='Previous work on video understanding uses the same benchmark.'
  const g = network(papers,'problem')
  assert.equal(g.profiles[0].name,'视频 KV Cache 压缩')
  assert.equal(g.profiles[1].name,'LLM KV Cache 压缩')
  assert.deepEqual(g.nearest[0].map(x=>x.j),[5,2])
  assert.deepEqual(g.nearest[1].map(x=>x.j),[6])
  assert(g.pair(0,1).description.includes('研究问题不同'))
  for(const {i,j} of g.edges)assert.equal(g.profiles[i].name,g.profiles[j].name)
  assert.equal(g.pair(0,1).score,0)
  assert.equal(g.pair(0,3).score,0)
  assert.equal(g.pair(0,4).score,0)
  assert.equal(g.pair(0,7).score,0)
})

test('problem similarity distinguishes image classification, retrieval and segmentation without filling empty slots', () => {
  const papers = [
    paper('Fine-grained Image Classification','蒸馏'),
    paper('图像分类','卷积'),
    paper('Image Segmentation','蒸馏'),
    paper('Image Retrieval','蒸馏'),
    paper('Unspecified','',{datasets:['ImageNet']}),
    paper('Unspecified','',{datasets:['ImageNet']}),
    paper('Other Task','',{abstract:'We present a new framework for image classification.'})
  ]
  const g = network(papers,'problem')
  assert.deepEqual(g.nearest[0].map(x=>x.j),[1,6])
  assert(g.pair(0,1).description.includes('图像分类'))
  assert.equal(g.pair(4,5).score,0)
  assert.deepEqual(g.related(2),[])
  assert.deepEqual(g.related(4),[])
})

test('switching languages translates graph explanations without changing similarity or custom labels', () => {
  const custom = '我的视频笔记'
  const labels = {categories:['驱逐与剪枝'], tags:[custom], datasets:['Bench A', 'Bench B']}
  const items = [
    paper('Long video KV cache compression', '按分数保留', labels),
    paper('Long video KV cache compression', '按位置保留', labels),
    paper('LLM KV cache compression', 'Windowing')
  ]
  const original = JSON.stringify(items)
  const graph = network(items)
  const method = network(items, 'method')
  const problem = network(items, 'problem')
  const before = problem.pair(0,1)
  const stored = JSON.stringify([problem.edges, problem.nearest, problem.profiles])
  assert(before.description.includes('视频 KV Cache 压缩'))
  try {
    globalThis.tr = (zh, en) => en
    globalThis.uiLabel = v => v === '驱逐与剪枝' ? 'Eviction & pruning' : v
    assert.equal(graphLabel('图像分类'), 'Image classification')
    assert.equal(graphLabel('视频理解'), 'Video understanding')
    assert.equal(graphLabel('视频自定义'), '视频自定义')
    assert.equal(graphLabel(custom), custom)
    const related = problem.related(0)[0]
    assert.equal(related.score, before.score)
    assert(related.description.includes('Same research problem · Video KV cache compression'))
    assert(related.description.includes('Long video'))
    assert(problem.pair(0,2).description.includes('Different research problems · Video KV cache compression / LLM KV cache compression'))
    assert.deepEqual(related.diff, {label:'Method',values:['按分数保留','按位置保留']})
    const general = graph.pair(0,1).description
    assert(general.includes('Similar methods · Eviction & pruning'))
    assert(general.includes('Shared datasets · Bench A, Bench B'))
    assert(general.includes(custom))
    assert(method.pair(0,1).description.includes('Shared methods · Eviction & pruning'))
    assert.equal(JSON.stringify([problem.edges, problem.nearest, problem.profiles]), stored)
    assert.equal(JSON.stringify(items), original)
  } finally {
    delete globalThis.tr
    delete globalThis.uiLabel
  }
  assert.deepEqual(problem.pair(0,1), before)
})
