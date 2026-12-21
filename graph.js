/* Local, deterministic similarity map. No citation data or network requests. */
(() => {
'use strict'
// Resolve the current language only when displaying results. The same network
// may be reused after switching languages or in the standalone Node tests.
const t = (zh, en) => typeof tr === 'function' ? tr(zh, en) : zh
const labelForUI = value => typeof uiLabel === 'function' ? uiLabel(value) : value
const stop = new Set(('a an and are as at be by can cache caches compression compressing efficient for from how in into is kv language large llm llms model models of on or the their to transformer transformers using via with without through based long context more towards over tokens token new that via not 摘要 基准 模型 论文 未列').split(' '))
const norm = s => String(s).normalize('NFKC').trim().toLowerCase().replace(/[‐‑–—]/g, '-')
const neighborLimit = 10, minScore = .05

// Keep the application out of the method vector. Method categories and tags are
// supplied by the library, including edits made after reading a paper.
const contextTerms = new Set((
  '多模态 纯文本 视觉语言 流式视频 语音 音频 长上下文 长推理 推理解码 免训练 文本 其他 智能体 ' +
  '分析与评测 训练与引导 系统与架构 记忆与状态 训练与分析 量化与低秩 多跳问答 文档检索 ' +
  'video streaming visual image images classification segmentation text audio vision multimodal ' +
  'understanding generation training free inference caching attention key value our we propose method approach'
).split(' '))
function contextOnly(key) {
  return contextTerms.has(key) ||
    /^(?:m?llms?|vlms?|qwen[\d.]*|llama[\d.]*|mistral|gemma\d*)(?:-.*)?$/.test(key) ||
    /^(?:(?:视频|图像|llm|vlm|video|image|text)[ -]*)?kv[ -]?cache(?:[ -]?(?:压缩|compression))?$/.test(key) ||
    /^(?:视频|图像|video|image)[ -]?(?:分类|分割|理解|生成|问答|classification|segmentation|understanding|generation|qa)?$/.test(key)
}
// For sparse imports, use author claims as a fallback instead of indexing
// background sections or the list of methods used as evaluation baselines.
function claims(p) {
  return norm(p.abstract || '').split(/[.!?。]\s*/)
    .filter(s => /^(?:we (?:propose|introduce|present|study|address|develop|use|design)|this (?:paper|work)|本文|我们)/.test(s))
    .map(s => s.split(/\b(?:compared (?:to|with)|unlike|versus|outperforms?|rather than|without)\b/)[0])
    .join(' ')
}
const methodCues = [
  ['蒸馏', /蒸馏|distill/], ['低秩', /低秩|low[ -]rank|\bsvd\b/],
  ['量化', /量化|quantiz|quantis/], ['驱逐', /驱逐|evict/], ['剪枝', /剪枝|prun(?:e|ing)/],
  ['跨层 KV 共享', /跨层.{0,8}(?:共享|复用)|cross[ -]layer (?:kv sharing|attention)/],
  ['稀疏注意力', /稀疏注意力|sparse attention/], ['滑动窗口', /滑动窗口|sliding[ -]window/],
  ['Token 合并', /token\s*合并|token merg/], ['分层预算', /分层预算|layer[ -]?wise budget/],
  ['线性探针', /线性探针|linear prob/], ['测试时训练', /测试时训练|test[ -]time training/]
]
function methodTerms(p, add, words) {
  const f = p.f || []
  const seen = new Set()
  function signal(label, weight) {
    const key = norm(label)
    if (seen.has(key) || key.endsWith('相关工作')) return
    seen.add(key)
    add(label, weight)
  }
  for (const cat of p.categories ?? p.suggestedCategories ?? []) signal(cat, 2.4)
  for (const tag of p.tags || []) signal(tag, 1.9)
  const text = norm([f[1], f[6] || claims(p)].join(' '))
  for (const [name, rule] of methodCues) if (rule.test(text)) signal(name, 1.9)
  words((f[6] || '').replace(/视频|文本|语言模型|图像|视觉|多模态|压缩|缓存|使用|通过|提出|方法|模型|未说明|未提供/g, ' '), .85)
}

// One problem key per paper. A video LLM is a video application, even if it
// has an LLM tag as well. Do not infer the task from a benchmark or a baseline.
const applications = [
  ['视频', /视频|video/], ['语音', /音频|语音|\b(?:audio|speech)\b/],
  ['图像', /图像|图片|影像|\bimages?\b/],
  ['VLM', /视觉[ -]?语言|(?:visual|vision)[ -]language|\bvlms?\b/],
  ['多模态', /多模态|全模态|multi[ -]?modal|\bmllms?\b/],
  ['LLM', /纯文本|语言模型|\b(?:text|llms?|language models?|llama\d*|qwen\d*)\b/]
]
const problems = [
  ['KV Cache 压缩', /\bkv[ -]?(?:cache|caching|压缩|缓存|compress|evict|quantiz|prun)|key[ /-]?value(?: \(kv\))?[ -]cach|键值(?:对)?缓存|prefix cache compression/],
  ['分类', /分类|\bclassif(?:ication|ying|iers?)\b|image recognition/],
  ['分割', /分割|\bsegmentation\b/], ['目标检测', /目标检测|object detection/],
  ['语音识别', /语音识别|speech recognition|\basr\b/],
  ['问答', /问答|question answering|\b(?:vqa|qa)\b/],
  ['检索', /检索|\bretrieval\b/],
  ['生成', /生成|(?:video|image|speech)[ -](?:generation|synthesis|diffusion|world model)/],
  ['理解', /理解|(?:video|image)[ -]understanding/],
  ['智能体记忆', /(?:智能体|agent).*?(?:记忆|memory)|(?:记忆|memory).*?(?:智能体|agent)/],
  ['记忆与状态', /记忆与状态|长期记忆|long[ -]term memory/],
  ['智能体', /智能体|\bagents?\b|\bagentic\b/]
]
const contexts = [
  ['流式', /流式|streaming/], ['长视频', /长视频|long[ -]video/],
  ['长上下文', /长上下文|long[ -]context/], ['长推理', /长推理|reasoning/],
  ['多轮', /多轮|multi[ -]turn/], ['细粒度', /细粒度|fine[ -]grained/]
]

// Translate only known graph terms and the problem names assembled below.
// Keep the original labels as matching keys, including user-defined topics.
const graphTerms = new Map(Object.entries({
  '视频':'Video', '语音':'Speech', '图像':'Image', '多模态':'Multimodal',
  'KV Cache 压缩':'KV cache compression', '分类':'Classification', '分割':'Segmentation',
  '目标检测':'Object detection', '语音识别':'Speech recognition', '问答':'Question answering',
  '检索':'Retrieval', '生成':'Generation', '理解':'Understanding', '智能体记忆':'Agent memory',
  '记忆与状态':'Memory and state', '智能体':'Agents',
  '流式':'Streaming', '长视频':'Long video', '长上下文':'Long context',
  '长推理':'Long reasoning', '多轮':'Multi-turn', '细粒度':'Fine-grained',
  '蒸馏':'Distillation', '低秩':'Low rank', '量化':'Quantization', '驱逐':'Eviction',
  '剪枝':'Pruning', '跨层 KV 共享':'Cross-layer KV sharing', '稀疏注意力':'Sparse attention',
  '滑动窗口':'Sliding window', 'Token 合并':'Token merging', '分层预算':'Layer-wise budgets',
  '线性探针':'Linear probing', '测试时训练':'Test-time training'
}))
function graphLabel(value) {
  if (!value) return value
  const label = labelForUI(value)
  if (label !== value) return label
  if (graphTerms.has(value)) return t(value, graphTerms.get(value))
  const domain = applications.find(([key]) => value.startsWith(key))?.[0]
  if (!domain) return value
  const task = value.slice(domain.length).trim()
  if (!problems.some(([name]) => name === task)) return value
  const text = graphTerms.get(task)
  return t(value, (graphTerms.get(domain) || domain) + ' ' + (task === 'KV Cache 压缩' ? text : text.toLowerCase()))
}
const termList = values => values.map(graphLabel).join(t('、', ', '))

function problemProfile(p) {
  const f = p.f || []
  const groups = p.groups?.length ? p.groups : p.autoGroups || []
  const models = p.models?.length ? p.models : p.autoModels || []
  const dismissed = new Set((p.dismissed || []).map(norm))
  const excluded = new Set([...(p.datasets || []).map(norm), ...dismissed])
  const tags = (p.tags || []).filter(t => !excluded.has(norm(t)) && !t.endsWith('相关工作'))
  const primary = norm([f[1], f[5], p.modality, ...models].join(' '))
  const labels = norm([...groups, ...tags].join(' '))
  const match = (rules, text) => rules.find(([,rule]) => rule.test(text))?.[0]
  const details = norm([f[6], claims(p)].join(' '))
  const setting = primary + ' ' + labels
  const domain = match(applications, setting) || match(applications, details)
  const objective = norm([f[1], ...groups].join(' '))
  const task = match(problems, objective) || match(problems, primary) ||
    match(problems, labels) || match(problems, details) ||
    groups.find(g => !['量化与低秩','多模态','训练与分析','其他'].includes(g))
  const kv = task === 'KV Cache 压缩'
  const name = !task ? '' : !domain || task.startsWith(domain) ? task :
    domain + (kv || /^[A-Z]/.test(domain) ? ' ' : '') + task
  let subtype = ''
  if (domain === '视频' && kv) {
    if (/视频生成|video[ -](?:generation|world model|diffusion|synthesis)/.test(setting)) subtype = '视频生成'
    else if (/视频理解|视频问答|video[ -](?:understanding|qa|question answering)/.test(setting)) subtype = '视频理解'
  }
  const cues = contexts.filter(([,rule]) => rule.test(setting)).map(([name]) => name)
  return {name, subtype, cues, datasets:(p.datasets || []).filter(t => !dismissed.has(norm(t)))}
}

function problemTerms({name, subtype, cues, datasets}) {
  const terms = new Map()
  if (!name) return terms
  // Every signal is scoped to the problem. Even a shared dataset cannot
  // create a match between video and text. Bound the total dataset weight.
  function add(kind, labels, weight) {
    for (const label of labels) {
      const key = JSON.stringify([norm(name), kind, norm(label)])
      terms.set(key, {label, tf:weight / Math.sqrt(labels.length)})
    }
  }
  add('task', [name], 4)
  if (subtype) add('subtype', [subtype], 2.5)
  add('context', cues, 1.5)
  add('dataset', datasets, 1)
  return terms
}

// A shared benchmark is weaker evidence than a shared technique.
// Count each tag only once and keep its original spelling for explanations.
function features(p, methodOnly = false) {
  const terms = new Map(), f = p.f || []
  const excluded = methodOnly && new Set([...(p.datasets || []), ...(p.dismissed || []),
    ...(p.models || []), ...(p.groups || [])].map(norm))
  function add(label, weight, count = 1, visible = true) {
    const key = norm(label)
    if (!key || stop.has(key) || (methodOnly && (excluded.has(key) || contextOnly(key)))) return
    const previous = terms.get(key)
    terms.set(key, {
      label: previous?.label || (visible ? label : undefined),
      tf: (previous?.tf || 0) + weight * (1 + Math.log(count))
    })
  }
  function words(text, weight) {
    const counts = new Map()
    for (const part of (text || '').match(/[a-zA-Z][a-zA-Z0-9+.]*(?:-[a-zA-Z0-9]+)*|[\u3400-\u9fff]+/g) || []) {
      if (/^[a-z]/i.test(part)) {
        const word = part.replace(/\.+$/, '')
        if (word.length >= 2) counts.set(word, (counts.get(word) || 0) + 1)
      } else {
        // Chinese bigrams aid recall but aren't always meaningful labels.
        for (let j = 1; j < part.length; j++) add(part.slice(j-1, j+1), weight * .28, 1, false)
      }
    }
    for (const [word, count] of counts) add(word, weight, count)
  }
  if (methodOnly) {
    methodTerms(p, add, words)
    return terms
  }
  words(f[1], 1)
  words(f[6], .72)
  words(f[9], .38)
  if(p.abstract) words(p.abstract, .16)
  const datasets = new Set((p.datasets || []).map(norm))
  const dismissed = new Set((p.dismissed || []).map(norm))
  const seen = new Set(dismissed)
  for (const tag of [...(p.datasets || []), ...(p.tags || [])]) {
    const key = norm(tag)
    if (seen.has(key)) continue
    seen.add(key)
    // A curated reading list is not itself technical evidence of similarity.
    if (!tag.endsWith('相关工作')) add(tag, datasets.has(key) ? .85 : 2.1)
  }
  for (const cat of new Set(p.categories ?? p.suggestedCategories ?? [])) {
    if (!dismissed.has(norm(cat))) add(cat, 1.5)
  }
  return terms
}

function network(items, mode = 'general') {
  const n = items.length
  const profiles = mode === 'problem' ? items.map(problemProfile) : null
  const vectors = profiles ? profiles.map(problemTerms) : items.map(p => features(p, mode === 'method'))
  const index = new Map()
  for (const v of vectors) {
    for (const key of v.keys()) index.set(key, (index.get(key) || 0) + 1)
  }
  const postings = new Map(), nearest = items.map(() => [])
  vectors.forEach((v,i) => {
    let length = 0
    for (const [key,t] of v) {
      t.weight = profiles ? t.tf : t.tf * (1 + Math.log((1 + n) / (1 + index.get(key))))
      length += t.weight ** 2
    }
    const scores = new Map()
    for (const [key,t] of v) {
      t.weight /= Math.sqrt(length)
      if (!postings.has(key)) postings.set(key, [])
      const matches = postings.get(key)
      for (const j of matches) {
        scores.set(j, (scores.get(j) || 0) + t.weight * vectors[j].get(key).weight)
      }
      matches.push(i)
    }
    for (const [j, value] of scores) {
      const score = Math.min(1, value)
      if (score < minScore) continue
      nearest[i].push({j, score})
      nearest[j].push({j:i, score})
    }
  })
  const edges = [], seen = new Set()
  nearest.forEach((list, i) => {
    list.sort((a,b) => b.score - a.score || a.j - b.j)
    list.length = Math.min(neighborLimit, list.length)
    for (const {j,score} of list.slice(0, 3)) {
      const key = Math.min(i,j) * n + Math.max(i,j)
      if (seen.has(key)) continue
      seen.add(key)
      edges.push({i,j,score})
    }
  })
  function reasons(i,j) {
    return Array.from(vectors[i].entries())
      .filter(([k]) => vectors[j].has(k))
      .map(([k,t]) => ({name:t.label || vectors[j].get(k).label, value:t.weight * vectors[j].get(k).weight}))
      .filter(t => t.name)
      .sort((a,b) => b.value - a.value)
      .slice(0,3).map(t => t.name)
  }
  // Hand-picked pairs reuse the corpus IDF, even outside the displayed k
  // neighbors. Iterate in the same order as the original dot product.
  function pair(i,j) {
    const a = items[i], b = items[j]
    const source = vectors[Math.max(i,j)], target = vectors[Math.min(i,j)]
    let score = 0
    for (const [key,term] of source) {
      if (target.has(key)) score += term.weight * target.get(key).weight
    }
    score = Math.min(score,1)
    const shared = reasons(i,j)
    let description = t('无明显共同特征', 'No clear overlap')
    if (profiles) {
      description = shared.length ? t('同一问题 · ', 'Same research problem · ') + shared.map(graphLabel).join(' · ') :
        profiles[i].name && profiles[j].name ? t('研究问题不同 · ', 'Different research problems · ') +
          graphLabel(profiles[i].name) + ' / ' + graphLabel(profiles[j].name) :
          t('现有资料不足以判断研究问题', 'Too little information to identify the research problem')
    } else if (mode === 'method') {
      description = shared.length ? t('共同方法 · ', 'Shared methods · ') + termList(shared) :
        score > 0 ? t('方法概述中有相同的词组', 'The method summaries share some phrases') :
          t('暂无明确的共同方法', 'No clear method in common')
    } else if (score >= minScore) {
      // Distinguish a shared method from a shared evaluation setting.
      const categories = p => p.categories ?? p.suggestedCategories ?? []
      const other = new Set(categories(b).map(norm))
      const methods = categories(a).filter(c => other.has(norm(c)))
      const otherDatasets = new Set((b.datasets || []).map(norm))
      const datasets = (a.datasets || []).filter(t => otherDatasets.has(norm(t)))
      const known = new Set([...methods, ...datasets].map(norm))
      const evidence = shared.filter(t => !known.has(norm(t)))
      const topics = (a.groups || []).filter(g => g !== '其他' && b.groups?.includes(g))
      description = [
        methods.length ? t('同类方法 · ', 'Similar methods · ') + termList(methods.slice(0,2)) :
          topics.length ? t('共同方向 · ', 'Shared topic · ') + graphLabel(topics[0]) : '',
        evidence.length ? t('共同词 · ', 'Shared terms · ') + termList(evidence) : '',
        datasets.length ? t('共同数据集 · ', 'Shared datasets · ') + datasets.slice(0,2).join(t('、', ', ')) : ''
      ].filter(Boolean).join(t('　', '  •  ')) || t('有相同的中文词组', 'The papers share some Chinese phrases')
    } else if (score > 0) {
      description = shared.length ? t('相似度较低，仅匹配到部分词 · ', 'Low similarity, matching terms · ') + termList(shared) :
        t('相似度较低，仅有少量词组重合', 'Low similarity, only a few phrases match')
    }
    return {paper:b, score, description, diff:difference(a,b)}
  }
  function related(i, limit=neighborLimit) {
    return nearest[i].slice(0, Math.max(0,limit)).map(({j}) => pair(i,j))
  }
  return {nearest, edges, reasons, related, pair, mode, profiles}
}

// Seed groups around the canvas, then let attraction follow actual similarity.
// Use normalized positions so that panning or resizing never moves a cluster.
function layout(items, edges, aspect = 1) {
  const n = items.length
  if (n < 2) return items.map(() => ({x:.5,y:.5, degree:0}))
  const groups = [...new Set(items.map(p => p.group))]
  const scale = Math.sqrt(n), ratio = Math.min(2.5, Math.max(.4, aspect))
  const points = items.map((p,i) => {
    const angle = groups.indexOf(p.group) * Math.PI*2 / groups.length - Math.PI*.65
    const radius = .9 * Math.sqrt(i+1)
    const x0 = Math.cos(angle)*scale, y0 = Math.sin(angle)*scale
    return {x:x0 + radius*Math.cos(i*2.4), y:y0 + radius*Math.sin(i*2.4),
      x0, y0, dx:0, dy:0, degree:0}
  })
  for (const {i,j} of edges) { points[i].degree++; points[j].degree++ }
  const rounds = Math.max(10, Math.min(180, Math.floor(28000/n)))
  for (let round=0; round < rounds; round++) {
    const heat = 1 - round/rounds
    for (const a of points) {
      a.dx = (.25*a.x0 - a.x) * .045 / ratio
      a.dy = (.25*a.y0 - a.y) * .045 * ratio
    }
    for (let i=0; i<n; i++) {
      const a = points[i]
      for (let j=i+1; j<n; j++) {
        const b = points[j], dx = a.x-b.x, dy = a.y-b.y
        const d2 = dx*dx + dy*dy + .00001
        const weight = (.1 + 1 / Math.sqrt(d2)) / d2
        a.dx += dx*weight; b.dx -= dx*weight
        a.dy += dy*weight; b.dy -= dy*weight
      }
    }
    for (const {i,j,score} of edges) {
      const a = points[i], b = points[j], weight = score * .42
      const dx = (a.x-b.x)*weight, dy = (a.y-b.y)*weight
      a.dx -= dx; b.dx += dx
      a.dy -= dy; b.dy += dy
    }
    for (const a of points) {
      const step = Math.min(.45, heat / (Math.hypot(a.dx,a.dy)+.001))
      a.x += step*a.dx; a.y += step*a.dy
    }
  }
  for (const axis of ['x','y']) {
    const values = points.map(p => p[axis])
    const lo = Math.min(...values), hi = Math.max(...values)
    const span = Math.min(1, (hi-lo)/(1.4*scale))
    points.forEach(p => { p[axis] = hi === lo ? .5 : .5 + span*((p[axis]-lo)/(hi-lo) - .5) })
  }
  return points
}

function distanceToSegment(x,y,a,b) {
  const dx = b.x-a.x, dy = b.y-a.y
  const t = Math.max(0,Math.min(1,((x-a.x)*dx+(y-a.y)*dy)/(dx*dx+dy*dy || 1)))
  return Math.hypot(x-(a.x+t*dx), y-(a.y+t*dy))
}

function difference(a,b) {
  for (const [index, zh, en] of [[6,'方法','Method'],[5,'模态','Modality'],[9,'基准','Benchmark'],[7,'训练方式','Training']]) {
    const values = [a,b].map(p => (p.f[index] || (index===9 && p.datasets?.join('、')) || '').trim())
    if (values.some(v => !v || /未列|未说明|未提供|不详/.test(v))) continue
    if (norm(values[0]) === norm(values[1])) continue
    // Shorten only at sentence boundaries. If the summaries look the same,
    // choose the next distinguishing field instead.
    const snippets = values.map(v => v.split(/[。；]/)[0] || v)
    const distinct = snippets[0] === snippets[1] ? values : snippets
    return {label:t(zh, en), values:distinct.map((v,i) => {
      const p = i ? b : a
      if (index === 9 && !p.f[9]) return t(v, p.datasets.join(', '))
      return index === 5 ? graphLabel(v) : v
    })}
  }
  return {label:'',values:[]}
}

if (typeof window === 'undefined') {
  module.exports = {network, layout, difference, distanceToSegment, graphLabel}
  return
}

const template = () => `
<style>
:host{display:block;container:map/inline-size;height:100%;min-height:0;width:100%;font:14px/1.5 system-ui,sans-serif;color:#e6eaf2;background:#101218;color-scheme:dark}
*{box-sizing:border-box}
.map{display:grid;grid-template-columns:minmax(0,1fr) clamp(305px,26%,390px);height:100%;overflow:hidden}
.plot{position:relative;min-width:0;min-height:0;display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr) auto;
background:radial-gradient(ellipse at 43% 48%,#19202c61,transparent 69%),radial-gradient(#32374585 .7px,transparent .8px);background-size:auto,24px 24px}
.bar,.tools,.badge,.row,.legend,.title,.neighborTop{display:flex;align-items:center}
.bar{padding:23px 24px 0;gap:12px;justify-content:space-between}
.title{gap:3px 10px;font-size:19px;font-weight:650;letter-spacing:.3px;flex-wrap:wrap}
.count{font-size:12px;font-weight:500;padding:2px 8px;background:#20252f;color:#abb7c9;border-radius:8px;white-space:nowrap}
button,select{font:inherit;color:inherit;cursor:pointer;background:none;border:0;text-align:left;padding:0}
button:focus-visible,select:focus-visible,canvas:focus-visible{outline:2px solid #60dfc9;outline-offset:-2px}
.tools{background:#191e28;border:1px solid #2c313d;border-radius:10px;overflow:hidden;flex:none}
.tools button{display:grid;place-items:center;min-width:34px;height:32px;font-size:19px}
.tools .reset{font-size:12px;min-width:53px;font-variant-numeric:tabular-nums;color:#bcc7d8}
.tools button:hover,.legend button:hover,.legend button[aria-pressed=true],.neighbor:hover{background:#272e3b;color:#fff}
canvas{display:block;width:100%;height:100%;cursor:grab;touch-action:none}
.legend{overflow:auto;gap:3px;white-space:nowrap;padding:4px 18px 17px;scrollbar-width:thin;scrollbar-color:#323947 transparent}
.legend button{font-size:12px;color:#c6cedc;display:flex;align-items:center;gap:7px;border-radius:8px;padding:6px 9px}
.dot{display:inline-block;width:8px;height:8px;flex:none;border-radius:50%;background:var(--dot)}
.help{font-size:12px;color:#95a0b4;margin:0 24px 8px;line-height:1.65}
.presentations,.presentation-badge{display:inline-flex;align-items:center;gap:5px;white-space:nowrap;vertical-align:middle}
.presentation-badge{gap:4px;padding:1px 6px;border-radius:5px;line-height:1.5;font-size:11px;font-weight:650}
.presentation-badge.oral{color:#ffd37a;background:#ffd37a18}
.presentation-badge.spotlight{color:#c6b2ff;background:#c6b2ff18}
.presentation-badge [aria-hidden]{font-size:10px}
.help .presentations,.reason .presentations{margin-right:8px}
.selected>.presentations{margin-top:9px}
.selected>.presentations+h2{margin-top:6px}
.side>.presentations{margin-bottom:6px}
aside{min-height:0;overflow:auto;border-left:1px solid #282c38;background:#151820;scrollbar-color:#333947 transparent;scrollbar-width:thin}
.selected{padding:24px 21px 21px;border-bottom:1px solid #2b313e}
.row{gap:10px;justify-content:space-between}
.badge{font-size:12px;color:var(--dot);gap:8px;overflow-wrap:anywhere}
.jump{position:relative;font-size:12px;color:#a5afc1;white-space:nowrap}
.jump:hover,.jump:focus-within{color:#60dfc9}
.jump select{position:absolute;inset:0;width:100%;opacity:0}
h2{line-height:1.45;font-size:17px;margin:12px 0 15px;overflow-wrap:anywhere;font-weight:620}
.open{font-size:13px;border-radius:8px;padding:7px 13px;background:#60dfc9;color:#092821;font-weight:650}
.open:hover{background:#8ef6e2}
.related{padding:17px 10px}
.related>.row{font-size:14px;font-weight:650;margin:0 11px 10px}
.small{font-size:12px;color:#98a3b6;font-weight:400}
.neighbor{padding:11px;width:100%;display:block;border-radius:9px}
.neighborTop{align-items:baseline;gap:9px}
.neighborTop .dot{transform:translateY(-1px)}
.name{flex:1;line-height:1.45;font-size:13px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.score{font-variant-numeric:tabular-nums;color:#60dfc9;font-weight:600;font-size:13px}
.reason{margin:5px 0 0 17px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.blank{display:grid;place-items:center;color:#a6afc1;height:100%}
.none{padding:12px}
.compare{border-bottom:1px solid #2b313e;padding:20px}
.compare .head{color:#60dfc9;font-size:14px;font-weight:600}
.back{color:#aab8cc;font-size:12px;flex:none}
.compare .shared{margin:5px 0 15px;font-size:12px;color:#9eacbf;overflow-wrap:anywhere}
.side{border-left:2px solid var(--dot);padding-left:12px;margin-top:16px;font-size:13px;overflow-wrap:anywhere}
.side h3{font-size:13px;line-height:1.4;margin:0 0 6px;color:var(--dot)}
.side p{margin:0;color:#d7dce6}
.side button{font-size:12px;margin:8px 12px 0 0;color:#9bacbf}
.side button:hover,.back:hover{color:#60dfc9}
.neighbor[aria-pressed=true]{background:#233339}
@container map (max-width:810px){
.map{grid-template-columns:100%;grid-template-rows:minmax(0,1fr) 37%}
aside{border:0;border-top:1px solid #2b313e}
.bar{padding:10px 14px 0}
.title{font-size:16px;gap:2px 6px;line-height:1.3}
.legend{padding:2px 8px 7px;flex-wrap:wrap;max-height:61px}
.legend button{font-size:11px;gap:5px;padding:4px 6px}
.help{margin:0 14px 4px;font-size:11px}
.selected{padding:13px 16px;position:relative}
h2{font-size:14px;margin:7px 103px 0 0}
h2:lang(en){margin-right:135px}
.open{position:absolute;right:14px;bottom:12px}
.related{padding:13px 6px}
}
</style>
<div class="map">
  <div class="plot">
    <div class="bar">
      <div class="title">${t('相似度网络','Similarity graph')}<span class="count"></span></div>
      <div class="tools">
        <button class="out" title="${t('缩小','Zoom out')}" aria-label="${t('缩小','Zoom out')}">−</button>
        <button class="reset" title="${t('重置视图','Reset view')}" aria-label="${t('重置视图','Reset view')}">100%</button>
        <button class="in" title="${t('放大','Zoom in')}" aria-label="${t('放大','Zoom in')}">+</button>
      </div>
    </div>
    <canvas tabindex="0" aria-label="${t('论文相似度网络。方向键切换，回车打开，拖动平移，滚轮缩放。','Paper similarity graph. Use the arrow keys to switch papers, Enter to open, drag to pan and scroll to zoom.')}"></canvas>
    <div>
      <div class="help"><strong style="color:#60dfc9">${t('点击连线看区别','Click a link to compare papers')}</strong> · ${t('拖动平移，滚轮缩放。相似度不代表引用关系。','Drag to pan, scroll to zoom. Links show similarity only. They do not imply a citation.')}</div>
      <div class="legend" aria-label="${t('按分类高亮','Highlight by topic')}"></div>
    </div>
  </div>
  <aside>
    <div class="compare" aria-live="polite" hidden></div>
    <div class="selected">
      <div class="row"><div class="badge"><i class="dot"></i><span></span></div>
        <label class="jump">${t('切换论文','Switch paper')} ⌄<select aria-label="${t('切换论文','Switch paper')}"></select></label>
      </div>
      <h2 aria-live="polite"></h2>
      <button class="open">${t('打开论文','Open paper')} ↗</button>
    </div>
    <div class="related">
      <div class="row">${t('相近论文','Similar papers')}<span class="small">${t('相似度','Similarity')}</span></div>
      <div class="list"></div>
      <div class="small none">${t('按标题、方法、基准和标签计算 TF-IDF 余弦相似度。每篇连接最相近的 3 篇，选中后显示最多 10 篇。自动推荐仅保留相似度达到 5% 的论文。','Cosine similarity uses TF-IDF weights for titles, methods, benchmarks and tags. Each paper links to its 3 closest matches. Select one to see up to 10. Recommendations require at least 5% similarity.')}</div>
    </div>
  </aside>
</div>`

function labelFor(title) {
  if (title.startsWith('You Only Cache Once:')) return 'YOCO'
  if (title.startsWith('You Only Index Once:')) return 'CLSA'
  if (title.endsWith('with Cross-Layer Attention')) return 'CLA'
  if (title.startsWith('Layer-Condensed KV Cache')) return 'LCKV'
  if (title.startsWith('Reconstructing KV Caches with Cross-layer Fusion')) return 'FusedKV'
  const name = title.split(/[:：]/)[0]
  if (name.length <= 22) return name
  const match = title.match(/\(([a-z][a-z0-9+-]{1,14})\)$/i)
  if (match) return match[1]
  return name.slice(0,20).replace(/\s+\S{0,8}$/,'') + '…'
}

window.graphLabel = graphLabel
window.paperNetwork = network
window.renderGraph = function renderGraph(container, items, selectedId, onOpen, compareId, model) {
  const host = document.createElement('div')
  container.replaceChildren(host)
  const root = host.attachShadow({mode:'open'})
  const $ = selector => root.querySelector(selector)
  root.innerHTML = template()
  if (!items.length) {
    $('.map').outerHTML = `<div class="blank">${t('没有匹配论文，请调整搜索条件','No papers match. Try changing your search or filters.')}</div>`
    return () => host.remove()
  }
  const canvas = $('canvas'), ctx = canvas.getContext('2d')
  const {edges, nearest, reasons, pair:pairInfo, mode} = model || network(items)
  if (mode === 'method' || mode === 'problem') {
    const problem = mode === 'problem'
    $('.title').firstChild.nodeValue = problem ? t('研究问题相似度','Research problem similarity') : t('方法相似度','Method similarity')
    $('.related>.none').textContent = (problem ?
      t('只连接研究任务和模态一致的论文。子任务、应用场景和数据集用于排序。','Papers must share a task and modality. Subtasks, contexts and datasets determine the ranking. ') :
      t('按方法概述、技术关键词和方法分类计算相似度，允许跨领域匹配。','Method summaries, technical keywords and method categories help find similar approaches across fields. ')) +
      t('每篇连接最相近的 3 篇，选中后显示最多 10 篇。','Each paper links to its 3 closest matches. Select one to see up to 10.')
  }
  const names = items.map(p => p.f[1]), labels = names.map(labelFor)
  // Presentation type is a visual annotation, independent of topic color and similarity.
  const types = ['Oral', 'Spotlight']
  const marks = items.map(p => types.filter(t => p.presentations?.includes(t)))
  const badges = marks.map((presentations, i) => presentations.length ? window.presentationBadges(items[i]) : '')
  const markedTypes = types.filter(t => marks.some(list => list.includes(t)))
  if (markedTypes.length) {
    $('.help').insertAdjacentHTML('afterbegin', window.presentationBadges({presentations:markedTypes}))
  }
  const markedName = i => marks[i].length ? marks[i].join(' / ') + ' · ' + names[i] : names[i]
  const groups = items.map(p => p.group || '其他')
  const memberships = items.map((p,i) => p.groups?.length ? p.groups : [groups[i]])
  const matches = i => !highlight || memberships[i].includes(highlight)
  const colors = items.map(p => /^#[0-9a-f]{6}$/i.test(p.color) ? p.color : '#90a1b7')
  const initial = items.findIndex(p => p.id === selectedId)
  let selected = Math.max(0, initial), expanded = false
  let points, width, height, zoom = 1, panX = 0, panY = 0
  let hover = -1, highlight = null, drag = null, frame = 0
  let hoveredEdge = null, comparison = null
  $('.count').textContent = items.length + t(' 篇',items.length === 1 ? ' paper' : ' papers')
  for (const group of new Set(memberships.flat())) {
    const b = document.createElement('button')
    b.setAttribute('aria-pressed','false')
    b.style.setProperty('--dot', colors[groups.indexOf(group)] || '#90a1b7')
    b.innerHTML = '<i class="dot"></i>'
    const label = graphLabel(group)
    b.append(label)
    b.title = t(`高亮${label}，再次点击取消`, `Highlight ${label}. Click again to clear.`)
    b.onclick = () => {
      highlight = highlight === group ? null : group
      for (const other of $('.legend').children) other.setAttribute('aria-pressed', String(highlight !== null && b === other))
      repaint()
    }
    $('.legend').append(b)
  }
  names.forEach((title,i) => $('select').add(new Option(title,String(i))))
  $('select').onchange = e => select(Number(e.target.value))
  $('.open').onclick = () => onOpen(items[selected].id)

  function activeEdges() {
    return expanded ? [...edges, ...nearest[selected].map(n => ({...n, i:selected}))] : edges
  }
  function compare({i,j}) {
    if (selected === j) [i,j] = [j,i]
    const {score, description, diff:{label,values}} = pairInfo(i,j)
    select(i)
    comparison = {i,j,score}
    if (points) {
      const p = screen(points[j])
      if (p.x < 16 || p.y < 16 || p.x > width-16 || p.y > height-16) {
        panX = panY = 0
        scale(1/zoom)
      }
    }
    $('.selected').hidden = true
    const box = $('.compare')
    box.hidden = false
    box.innerHTML = `<div class="row"><div class="head"></div><button class="back">${t('返回单篇','Back to paper')}</button></div><div class="shared"></div>`
    const percent = score > 0 && score < minScore ? '<5' : Math.round(score*100)
    const heading = label ? label + t('差异',' differences') : t('论文对比','Paper comparison')
    $('.head').textContent = heading + ' · ' + percent + t('% 相似','% similar')
    $('.back').onclick = () => select(i)
    $('.shared').textContent = description +
      (label ? '' : t('。现有字段不足以区分两篇论文的方法、模态或基准。','. The available metadata shows no clear difference in method, modality or benchmark.'))
    ;[i,j].forEach((index,k) => {
      const side = document.createElement('div')
      side.className = 'side'
      side.style.setProperty('--dot',colors[index])
      side.innerHTML = `<h3></h3><p></p><button>${t('打开论文','Open paper')} ↗</button><button>${t('聚焦节点','Focus on node')}</button>`
      side.querySelector('h3').textContent = (k ? 'B' : 'A')+' · '+names[index]
      if (badges[index]) side.querySelector('h3').insertAdjacentHTML('afterend', badges[index])
      side.querySelector('p').textContent = values[k] || ''
      side.querySelector('button').onclick = () => onOpen(items[index].id)
      side.lastElementChild.onclick = () => select(index)
      box.append(side)
    })
    for (const row of $('.list').children) {
      if (row.dataset.index === String(j)) row.setAttribute('aria-pressed','true')
    }
    $('.related .row').firstChild.nodeValue = t('与 A 相近的论文','Papers similar to A')
    $('aside').scrollTop = 0
    repaint()
  }

  function select(i, expand=true) {
    hoveredEdge = comparison = null
    $('.selected').hidden = false
    $('.compare').hidden = true
    $('.related .row').firstChild.nodeValue = t('相近论文','Similar papers')
    selected = i
    expanded = expand
    hover = -1
    $('h2').textContent = names[i]
    $('.selected>.presentations')?.remove()
    if (badges[i]) $('h2').insertAdjacentHTML('beforebegin',badges[i])
    $('.badge').style.setProperty('--dot',colors[i])
    $('.badge span').textContent = memberships[i].map(graphLabel).join(' · ')
    $('select').value = i
    const list = $('.list')
    list.replaceChildren()
    if (!nearest[i].length) list.innerHTML = `<div class="small none">${t('当前范围内没有相似度达到 5% 的其他论文。','No other paper in this selection reaches 5% similarity.')}</div>`
    for (const {j,score} of nearest[i]) {
      const row = document.createElement('button')
      row.className = 'neighbor'
      row.style.setProperty('--dot',colors[j])
      row.innerHTML = '<div class="neighborTop"><i class="dot"></i><span class="name"></span><span class="score"></span></div><div class="small reason"></div>'
      row.querySelector('.name').textContent = names[j]
      row.querySelector('.score').textContent = Math.round(score*100) + '%'
      const common = reasons(i,j).map(graphLabel).join(' · ') || t('相同的中文词组','Shared Chinese phrases')
      row.querySelector('.reason').textContent = common
      if (badges[j]) row.querySelector('.reason').insertAdjacentHTML('afterbegin',badges[j])
      row.title = markedName(j) + t('\n共同特征 · ','\nShared features · ') + common
      row.dataset.index = j
      row.onclick = () => compare({i,j,score})
      row.onmouseenter = () => { hoveredEdge = {i,j,score}; repaint() }
      row.onmouseleave = () => { hoveredEdge = null; repaint() }
      list.append(row)
    }
    $('aside').scrollTop = 0
    if (points) {
      const p = screen(points[i])
      if (p.x < 15 || p.y < 15 || p.x > width-15 || p.y > height-15) {
        panX += width/2-p.x
        panY += height/2-p.y
      }
    }
    repaint()
  }

  function screen(p) {
    const x = width/2 + panX + (p.x-.5) * zoom * (width-56)
    const y = height/2 + panY + (p.y-.5) * zoom * (height-52)
    const unit = Math.min(1.18, Math.max(.62, Math.sqrt(width*height/items.length)/71))
    const r = unit * Math.min(1.55, Math.sqrt(zoom)) * (4.4 + Math.min(p.degree,11) * .49)
    return {x,y,r}
  }
  function repaint() {
    if (!frame) frame = requestAnimationFrame(draw)
  }
  function markerOffset(r) {
    return Math.max(5, r*.8+1)
  }
  function isKeyNode(i,pair) {
    return pair ? i === pair.i || i === pair.j : i === selected || i === hover
  }
  function draw() {
    frame = 0
    if (!points) return
    const positions = points.map(screen)
    const neighbors = expanded ? nearest[selected] : nearest[selected].slice(0,3)
    const near = new Set(neighbors.map(n => n.j))
    const pair = hoveredEdge || comparison
    ctx.clearRect(0,0,width,height)
    function connect(i,j,alpha,lineWidth,accent) {
      const a = positions[i], b = positions[j]
      ctx.beginPath()
      ctx.moveTo(a.x,a.y)
      ctx.lineTo(b.x,b.y)
      ctx.lineWidth = lineWidth
      ctx.strokeStyle = accent || (colors[i] === colors[j] ? colors[i] : '#a4b7d7')
      ctx.globalAlpha = alpha
      ctx.stroke()
    }
    for (const {i,j,score} of edges) {
      const faded = pair || (!matches(i) && !matches(j))
      connect(i,j,faded ? .035 : .12 + score*.38, .7+score*1.9)
    }
    if (pair) {
      // A manual comparison highlights A/B, without creating a similarity
      // edge for papers that do not pass the normal score threshold.
      if (pair.score >= minScore) {
        connect(pair.i,pair.j,.14,10,'#60dfc9')
        connect(pair.i,pair.j,1,3,'#60dfc9')
      }
    } else for (const {j,score} of neighbors) {
      connect(selected,j,hover === j ? 1 : .58,1.1+score*3,'#60dfc9')
    }
    function circle(p,r) {
      ctx.beginPath()
      ctx.arc(p.x,p.y,r,0,2*Math.PI)
    }
    // Offset the two shapes above the node rim so A/B and the selection ring stay legible.
    function drawMarks(i,p,r,key) {
      const size = key ? 5.5 : 4.5
      const offset = markerOffset(r)
      ctx.save()
      ctx.lineJoin = 'round'
      ctx.strokeStyle = '#101218'
      ctx.lineWidth = 3
      for (const type of marks[i]) {
        const oral = type === 'Oral'
        const x = p.x + (oral || marks[i].length === 1 ? offset : -offset)
        const y = p.y - offset
        ctx.beginPath()
        ctx.moveTo(x,y-size)
        ctx.lineTo(x+size,y+(oral ? 0 : size*.75))
        if (oral) ctx.lineTo(x,y+size)
        ctx.lineTo(x-size,y+(oral ? 0 : size*.75))
        ctx.closePath()
        ctx.stroke()
        ctx.fillStyle = oral ? '#ffd37a' : '#c6b2ff'
        ctx.fill()
      }
      ctx.restore()
    }
    const order = points.map((_,i) => i).sort((a,b) => points[b].degree - points[a].degree)
    // The active nodes stay above the faint background, even on small screens.
    const foreground = pair ? [pair.i,pair.j] : [selected]
    for (const i of [...order.filter(i => !foreground.includes(i)), ...foreground]) {
      const p = positions[i]
      const key = isKeyNode(i,pair)
      ctx.globalAlpha = !key && (pair || !matches(i)) ? .26 : 1
      ctx.fillStyle = colors[i]
      if (key || near.has(i)) {
        ctx.shadowBlur = key ? 26 : 12
        ctx.shadowColor = colors[i]
      }
      const r = key ? Math.max(9,p.r + 2) : p.r
      circle(p,r)
      ctx.fill()
      ctx.shadowBlur = 0
      ctx.lineWidth = key ? 2 : 1.1
      ctx.strokeStyle = '#101218'
      ctx.stroke()
      if (key || (!pair && near.has(i))) {
        circle(p,r + (key ? 3 : 2))
        ctx.strokeStyle = key ? '#fff' : '#60dfc9'
        ctx.stroke()
      }
      if (key && pair) {
        ctx.fillStyle = '#101218'
        ctx.font = 'bold 11px system-ui'
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.fillText(pair.i === i ? 'A' : 'B',p.x,p.y)
        ctx.textAlign = 'left'
      }
      if (marks[i].length) drawMarks(i,p,r,key)
    }
    // Labels occupy empty space only. Never cover an adjacent node.
    const occupied = positions.map((p,i) => {
      const pad = marks[i].length ? 8 : 4
      return [p.x-p.r-pad,p.y-p.r-pad,p.x+p.r+pad,p.y+p.r+4]
    })
    const labelOrder = pair ? foreground : new Set([selected, ...near, ...order])
    let count = 0
    ctx.globalAlpha = 1
    ctx.textBaseline = 'middle'
    ctx.lineJoin = 'round'
    for (const i of labelOrder) {
      if (!pair && i !== selected && !matches(i)) continue
      const p = positions[i], focus = pair || i === selected || near.has(i)
      const {x,y} = p, r = Math.max(p.r+9,16)
      if (x<0 || y<0 || x>width || y>height) continue
      if (count > width*height*zoom/26000 && !focus) break
      ctx.font = focus ? '600 12px system-ui' : '12px system-ui'
      const label = labels[i]
      const w = ctx.measureText(label).width
      for (const [left,cy] of [[x+r,y],[x-r-w,y],[x-w/2,y+r+5],[x-w/2,y-r-5]]) {
        const right = left+w
        if (left<4 || right>width-4 || cy<11 || cy>height-11) continue
        if (occupied.some(([l,t,rr,b],j) => (!pair || j>=positions.length || foreground.includes(j)) &&
          left<rr && right>l && cy-8<b && cy+8>t)) continue
        occupied.push([left-9,cy-12,right+9,cy+12])
        ctx.strokeStyle = '#101218'
        ctx.lineWidth = 5
        ctx.strokeText(label,left,cy)
        ctx.fillStyle = focus ? '#f3f7ff' : '#a9b5ca'
        ctx.fillText(label,left,cy)
        count++
        break
      }
    }
    if (hover !== -1) {
      const p = positions[hover]
      if (p.x<0 || p.x>width || p.y<0 || p.y>height) return
      ctx.font = '600 12px system-ui'
      const max = Math.min(380,width-28)
      const fullName = markedName(hover)
      let title = fullName.slice(0,100)
      while (title.length > 1 && ctx.measureText(title+'…').width > max) title = title.slice(0,-1)
      if (title !== fullName) title += '…'
      const w = ctx.measureText(title).width+20
      const left = Math.max(3,Math.min(width-w-3,p.x-w/2))
      const top = p.y > 59 ? p.y-54 : p.y+22
      ctx.fillStyle = '#eff5fa'
      ctx.beginPath()
      ctx.roundRect(left,top,w,30,7)
      ctx.fill()
      ctx.fillStyle = '#101218'
      ctx.fillText(title,left+10,top+15)
    }
  }

  function resize() {
    width = canvas.clientWidth
    height = canvas.clientHeight
    if (!width || !height) return
    const ratio = Math.min(2, window.devicePixelRatio || 1)
    canvas.width = Math.ceil(width * ratio)
    canvas.height = Math.ceil(height * ratio)
    ctx.setTransform(ratio,0,0,ratio,0,0)
    if (!points) points = layout(items,edges,width/height)
    repaint()
  }
  function scale(factor, x = width/2, y = height/2) {
    const next = Math.max(.65, Math.min(5, zoom * factor))
    panX = x - width/2 + (panX - x + width/2) * next/zoom
    panY = y - height/2 + (panY - y + height/2) * next/zoom
    zoom = next
    $('.reset').textContent = Math.round(zoom * 100) + '%'
    repaint()
  }
  $('.out').onclick = () => scale(1/1.28)
  $('.in').onclick = () => scale(1.28)
  $('.reset').onclick = () => { panX = panY = 0; scale(1/zoom) }
  canvas.onwheel = e => {
    e.preventDefault()
    scale(Math.exp(Math.max(-.3, Math.min(.3, -e.deltaY*.0018))), e.offsetX,e.offsetY)
  }
  canvas.onkeydown = e => {
    if (['ArrowRight','ArrowDown'].includes(e.key)) select((selected+1)%items.length)
    else if (['ArrowLeft','ArrowUp'].includes(e.key)) select((selected+items.length-1)%items.length)
    else if (e.key === 'Enter') onOpen(items[selected].id)
    else if (e.key === '+') scale(1.28)
    else if (e.key === '-') scale(1/1.28)
    else return
    e.stopPropagation()
    e.preventDefault()
  }
  function hit(e) {
    const positions = points.map(screen)
    const x = e.offsetX, y = e.offsetY
    const touch = e.pointerType === 'touch'
    let best = Infinity, node = -1
    positions.forEach((p,i) => {
      const d = Math.hypot(p.x-x,p.y-y)
      if (d < best && d < p.r+(touch?8:4)) { node=i; best=d }
    })
    // A badge outside the rim should open its paper, not a passing edge.
    if (node === -1 && markedTypes.length) positions.forEach((p,i) => {
      if (!marks[i].length) return
      const key = isKeyNode(i,hoveredEdge || comparison)
      const offset = markerOffset(key ? Math.max(9,p.r+2) : p.r)
      const dx = marks[i].length === 2 ? Math.abs(x-p.x) : x-p.x
      const d = Math.hypot(dx-offset,y-p.y+offset)
      if (d < best && d < (key ? 6 : 5)) { node=i; best=d }
    })
    if (node !== -1) return {node}
    let edge = null
    best = touch ? 9 : 5
    for (const link of activeEdges()) {
      const dist = distanceToSegment(x,y,positions[link.i],positions[link.j])
      if (dist < best) { edge = link; best = dist }
    }
    return {node,edge}
  }
  canvas.onpointerdown = e => {
    if (drag || e.button !== 0) return
    canvas.setPointerCapture(e.pointerId)
    drag = {id:e.pointerId, x:e.clientX, y:e.clientY, panX, panY}
  }
  canvas.onpointermove = e => {
    if (drag) {
      if (drag.id !== e.pointerId) return
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y
      if (Math.abs(dx)+Math.abs(dy)>5) drag.moved = true
      if (!drag.moved) return
      canvas.style.cursor = 'grabbing'
      panX = drag.panX + dx
      panY = drag.panY + dy
      hover = -1
      hoveredEdge = null
    } else {
      const {node,edge} = hit(e)
      canvas.style.cursor = node !== -1 || edge ? 'pointer' : 'grab'
      hover = node
      hoveredEdge = edge
    }
    repaint()
  }
  canvas.onpointerup = e => {
    if (!drag || drag.id !== e.pointerId) return
    if (!drag.moved) {
      const {node,edge} = hit(e)
      if (node !== -1) select(node)
      else if (edge) compare(edge)
      else select(selected)
    }
    drag = null
    canvas.style.cursor = 'grab'
  }
  canvas.onlostpointercapture = e => { if (drag?.id === e.pointerId) drag = null }
  canvas.onpointerleave = () => { hover = -1; hoveredEdge = null; repaint() }
  const observer = new ResizeObserver(resize)
  observer.observe(canvas)
  select(selected,initial !== -1)
  resize()
  if (compareId && items[selected].id === selectedId) {
    const j = items.findIndex(item => item.id === compareId)
    if (j !== -1 && j !== selected) compare({i:selected,j})
  }
  return () => {
    observer.disconnect()
    cancelAnimationFrame(frame)
    host.remove()
  }
}
})()
