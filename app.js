
'use strict'
const $ = s => document.querySelector(s)
const esc = x => String(x ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const paths = {
  sparkle:'M10 3l2.5 7L20 13l-7.5 2.6L10 23l-2.6-7.4L1 13l6.4-3L10 3zM19 1v6m-3-3h6',
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  books:'M4 4v16M8 4v16M13 4v16M17 5l4 15',
  graph:'M7 7l3 10m4 0 4-6M8 5l8 3M8 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M15 19a3 3 0 1 1-6 0 3 3 0 1 1 6 0M22 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  plus:'M12 5v14M5 12h14',close:'M6 6l12 12M18 6L6 18',back:'M19 12H5m7-7-7 7 7 7',next:'M5 12h14m-7-7 7 7-7 7',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0m-2 5.5 5 5',
  cloud:'M6 18a5 5 0 0 1-.6-10 7 7 0 0 1 13.2 1.1A4.5 4.5 0 0 1 18 18M8 14l3 3 5-5',
  sync:'M3 4v6h6M21 20v-6h-6M4 9a8.5 8.5 0 0 1 16-1M4 16a8.5 8.5 0 0 0 16-1',
  settings:'M3 6h8m4 0h6M3 12h2m4 0h12M3 18h11m4 0h3M15 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M9 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  local:'M3 4h18v13H3zM12 17v3m-5 0h10',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3c-1 0-1 1-1 2m0 3h.01',
  sort:'M4 6h15M4 12h10M4 18h6',filter:'M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zM13 15h4v4h-4z',
  star:'m12 2 3.1 6.4 7 .9-5.1 5 1.3 7-6.3-3.4-6.3 3.4 1.3-7-5.1-5 7-.9z',
  edit:'M4 20h4L21 7l-4-4L4 16zM14 6l4 4',
  out:'M13 4h7v7m0-7L10 14m0-10H4v16h16v-6',
  chat:'M6 4h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H9l-5 3v-4a3 3 0 0 1-1-2V7a3 3 0 0 1 3-3M8 9h8m-8 4h5',
  file:'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4',
  check:'M4 12l5 5L20 6', down:'M6 9l6 6 6-6',right:'M9 6l6 6-6 6',
  copy:'M9 9h12v12H9zM5 15H3V3h12v2',
}
const icon = n=>`<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${paths[n]}"/></svg>`
document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon))
const btn = (action,html,val='',cls='',title='')=>`<button type="button" data-action="${action}" data-val="${esc(val)}" class="${cls}" title="${esc(title)}">${html}</button>`
const groups = ['KV Cache 压缩','量化与低秩','多模态','记忆与状态','智能体','训练与分析','其他']
const colors = ['#b49aff','#56e2cf','#ffad78','#7ab7ff','#f197cd','#f2d381','#90a1b7']
const colorIndex = g => groups.includes(g)?groups.indexOf(g):[...(g||'')].reduce((n,c)=>(31*n+c.codePointAt(0))%colors.length,0)
const states = ['未读','在读','已读']
const presentationTypes=['Oral','Spotlight']
const presentationTerms=new Map([['oral','Oral'],['口头报告','Oral'],['spotlight','Spotlight'],['聚光灯报告','Spotlight']])
const markVenue=(p,kind)=>p.sources?.[kind.toLowerCase()+'Venue']||p.f?.[4]||''
function presentationBadges(p){
  const badges=presentationTypes.filter(t=>p.presentations?.includes(t)).map(t=>{
    const venue=markVenue(p,t)
    const workshop=/workshop|研讨会/i.test(venue)
    return `<span class="presentation-badge ${t.toLowerCase()}" title="${esc(venue||t)}"><span aria-hidden="true">${t==='Oral'?'◆':'▲'}</span>${workshop?'WS ':''}${t}</span>`
  })
  return badges.length?'<span class="presentations">'+badges.join('')+'</span>':''
}
function presentationInfo(p){
  if(!p.presentations.length)return ''
  const links=p.presentations.map(t=>{
    const url=p.sources?.[t.toLowerCase()]
    const venue=p.sources?.[t.toLowerCase()+'Venue']
    if(!venue||!/^https:\/\//i.test(url))return ''
    return `<a class="link" target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(venue)} · ${t}${icon('out')}</a>`
  }).join('')
  return `<div class="presentation-info">${presentationBadges(p)}${links||'<small>'+esc(p.f[4])+'</small>'}</div>`
}
const unique = a=>[...new Set(a)]
const fold = a=>a.trim().normalize('NFKC').toLowerCase()
const merge = (...lists)=>{
  const seen=new Set()
  return lists.flat().map(s=>s.trim()).filter(s=>s&&!seen.has(fold(s))&&seen.add(fold(s)))
}
const words = s=>merge(s.split(/[,，、；;\n]+/))
const without = (a,b)=>a.filter(x=>!b.map(fold).includes(fold(x)))
const facetValues = (p,k)=>k==='tags'?without(p.tags,p.datasets):p[k]
const labelList = k=>merge(items.flatMap(p=>facetValues(p,k))).sort((a,b)=>a.localeCompare(b,'zh-CN',{numeric:true}))
const shortDate = s=>s.match(/(?:19|20)\d{2}(?:-\d\d(?:-\d\d)?)?/)?.[0] || ''
const groupList = ()=>unique([...customGroups,...groups,...items.flatMap(p=>p.groups)])
const methods = ()=>unique(items.flatMap(p=>[...p.categories,...p.suggestedCategories]))
const normal = p=>{
  const shelves=p.groups?.length?p.groups:p.autoGroups
  const group=shelves[0]
  return {tags:[],datasets:[],dismissed:[],note:'',star:false,state:'未读',presentation:'auto',presentations:[],...p,group,groups:shelves,models:p.models?.length?p.models:p.autoModels,manualGroups:p.groups||[],manualModels:p.models||[],
    color:colors[colorIndex(group)],categories:p.categories??p.suggestedCategories}
}
let items=[],visible=[],page='home',active='',chosen=new Set(),filters={},state='',lastCheck=''
let relationsOnly=false,similarity='method',graphMode='general',graphPair=''
const fullNetworks=new Map()
let chatEnabled=false,demoMode=false,cleanupGraph,graphFocus='',toastTimer,saving=false,loading=0,latestData='',undo=null
let settings={name:'',startPage:'home',sort:'original',rules:''},customGroups=[],settingsError=''
let libraryId='',storagePrefix='',initialized=false
const byId=id=>items.find(p=>p.id===id)
const targets=()=>chosen.size?items.filter(p=>chosen.has(p.id)):[byId(active)].filter(Boolean)
const modal=$('#modal')
const query=$('#query')
function toast(message,canUndo=false){
  const t=$('#toast')
  clearTimeout(toastTimer)
  t.innerHTML=esc(message)+(canUndo?btn('undo',tr('撤销','Undo')):'')
  t.hidden=false
  toastTimer=setTimeout(()=>t.hidden=true,canUndo?7200:4200)
}
async function api(path,body){
  const headers={'Content-Type':'application/json'}
  if(libraryId)headers['X-ArxTerrace-Library']=libraryId
  const r=await fetch(path,body===undefined?{}:{method:'POST',headers,body:JSON.stringify(body)})
  const data=await r.json()
  if(!r.ok)throw new Error(typeof data==='string'?translateError(data):tr('操作失败','Action failed'))
  return data
}
let lastSyncInfo
function showStatus(data){
  lastSyncInfo=data
  const el=$('#sync')
  el.dataset.state=data.syncState
  const local=data.syncState==='offline'
  el.innerHTML=icon(local?'local':data.syncState==='synced'?'cloud':'sync')+`<span>${esc(translateError(data.status))}</span>`
  el.title=local?tr('仅保存在本机 · 查看设置','Local only · Settings'):'Google Drive · '+translateError(data.status)+tr(' · 点击同步',' · Sync now')
}
async function load(force=false){
  const ticket=++loading
  const data=await api('/api')
  if(ticket!==loading)return
  if(initialized&&data.libraryId!==libraryId)throw new Error(tr('文献库已切换，请刷新页面','Library changed. Reload this page.'))
  if(!initialized){
    libraryId=data.libraryId
    storagePrefix='arxterrace.'+libraryId+'.'
    reference=readPreference('reference',{})
    similarity=readPreference('similarity','method')==='problem'?'problem':'method'
    resizeLibrary(readPreference('detailWidth',38),false)
    restoreBatch()
  }
  chatEnabled=data.chatEnabled
  demoMode=!!data.demo
  showStatus(data)
  const serial=JSON.stringify([data.items,data.settings,data.settingsError])
  if(!force&&(latestData===serial||modal.open||saving||document.activeElement.matches('main input:not([type="checkbox"]),main textarea')))return
  latestData=serial
  settings=data.settings||settings
  settingsError=data.settingsError||''
  customGroups=settings.rules.split(/\r?\n/).map(line=>line.split('=')[0].trim()).filter(Boolean)
  document.title='ArxTerrace · '+(demoMode?uiText(settings.name):settings.name||uiText('文献库'))
  items=data.items.map(normal)
  if(!initialized){
    initialized=true
    $('#sort').value=settings.sort
    if(items.length&&!location.hash)page=settings.startPage
    if(settingsError)toast(settingsError)
  }
  fullNetworks.clear()
  indexGraph()
  render()
}
// All chips use the same inverted index, with a distinct namespace for datasets.
let graphChoices=new Set(),graphIndex=new Map(),graphScope=[]
const aliases={
  'KV Cache 压缩':'kv cache compression kv缓存压缩',
  '视频':'video vidoe', '视频理解':'video understanding', '视频生成':'video generation',
  '多模态':'multimodal', '跨层 KV 共享':'cross-layer kv sharing yoco cla',
  '量化与编码':'quantization', '驱逐与剪枝':'eviction pruning'
}
const graphPrefix=kind=>kind==='数据集'?'dataset:':kind==='报告形式'?'presentation:':''
function indexGraph(){
  graphIndex=new Map()
  function add(p,label,kind){
    if(!fold(label)||label==='其他')return
    const key=graphPrefix(kind)+fold(label)
    if(!graphIndex.has(key))graphIndex.set(key,{label,kind,ids:new Set()})
    graphIndex.get(key).ids.add(p.id)
  }
  for(const p of items){
    for(const label of p.groups)add(p,label,'研究方向')
    for(const label of p.models)add(p,label,'模型与模态')
    if(/视频|video/i.test([p.f[1],p.f[5],...p.models,...p.tags].join(' ')))add(p,'视频','模型与模态')
    for(const label of p.categories)add(p,label,'方法')
    for(const label of p.datasets)add(p,label,'数据集')
    for(const label of p.presentations)add(p,label,'报告形式')
    for(const label of facetValues(p,'tags'))add(p,label,'关键词')
  }
  graphChoices=new Set([...graphChoices].filter(k=>graphIndex.has(k)))
}
function graphChip(key){
  const {label,kind,ids}=graphIndex.get(key)
  const selected=graphChoices.has(key)
  const count=graphScope.reduce((n,p)=>n+Number(ids.has(p.id)),0)
  return `<button class="graph-chip" data-action="graph-choice" data-kind="${kind}" data-val="${esc(label)}" aria-pressed="${selected}" ${!selected&&!count?'disabled':''}><span>${esc(uiLabel(label))}</span><small>${count}</small>${selected?icon('close'):''}</button>`
}
function graphToolbar(){
  const quick=['KV Cache 压缩','视频','YOCO 相关工作','跨层 KV 共享','VLM','LLM','视频理解','视频生成'].map(fold)
  const keys=unique([...graphChoices,...quick.filter(k=>graphIndex.has(k))])
  $('#graph-filters').innerHTML=btn('graph-picker',icon('filter')+tr('关键词','Keywords'),'','secondary')+
    `<div class="graph-strip">${keys.map(graphChip).join('')}</div>`+
    (graphChoices.size||query.value?btn('graph-clear',tr('清空','Clear'),'','link'):'')
}
function showGraphOptions(){
  const term=fold($('#graph-find').value)
  const choices=[...graphIndex.entries()].filter(([key,c])=>!term||graphChoices.has(key)||
    term.split(/\s+/).every(t=>[key,fold(uiLabel(c.label)),aliases[c.label]||''].join(' ').includes(t)))
  const sets=['研究方向','报告形式','模型与模态','方法','数据集','关键词']
  const content=sets.map(group=>{
    const keys=choices.filter(([,c])=>c.kind===group).sort((a,b)=>b[1].ids.size-a[1].ids.size)
    return keys.length?`<h3>${uiText(group)}</h3><div class="graph-tags">${keys.map(([key])=>graphChip(key)).join('')}</div>`:''
  }).join('')
  $('#graph-options').innerHTML=content||'<p class="muted">'+tr('未找到这个关键词。','Keyword not found.')+'</p>'
  $('#graph-result-count').textContent=tr('查看 '+graphScope.length+' 篇','View '+paperCount(graphScope.length))
}
function graphPicker(){
  rowDialog(tr('按关键词选择节点','Filter nodes by keyword'),`<input type="search" class="text" id="graph-find" placeholder="${tr('搜索关键词或数据集，如 video、YOCO、RULER','Search keywords or datasets, e.g. video, YOCO, RULER')}" autocomplete="off">
    <div class="block-title"><small>${tr('只显示同时满足所有选项的论文。数字表示匹配篇数。','Papers must match all selections. Counts show matching papers.')}</small>${btn('graph-clear',tr('清空','Clear'),'','link')}</div>
    <div id="graph-options"></div>
    <div class="buttons"><button class="primary" id="graph-result-count" type="submit">${tr('查看结果','View results')}</button></div>`,'')
  $('#graph-find').oninput=showGraphOptions
  submitHandler(()=>modal.close())
  showGraphOptions()
  $('#graph-find').focus()
}
function toggleGraphFacet(value){
  if(!value){graphChoices.clear();query.value=''}
  else{
    const key=fold(value)
    if(graphChoices.has(key))graphChoices.delete(key)
    else graphChoices.add(key)
  }
  graphFocus=graphPair=''
  const hash=new URLSearchParams()
  for(const key of graphChoices){
    const {kind,label}=graphIndex.get(key)
    hash.append(graphPrefix(kind).slice(0,-1)||'kw',label)
  }
  history.replaceState(null,'',location.pathname+location.search+(graphChoices.size?'#graph?'+hash:''))
  render()
  if(modal.open&&$('#graph-find'))showGraphOptions()
}

function matching(){
  const q=fold(query.value).split(/\s+/).filter(Boolean)
  // Match any selected value in a facet, and require a match in every active facet.
  const required=Object.entries(filters).map(([k,values])=>[k,new Set(values.map(fold))])
  const list=items.filter(p=>{
    if(state==='收藏'?!p.star:state&&p.state!==state)return false
    for(const [k,values] of required){
      if(!facetValues(p,k).some(t=>values.has(fold(t))))return false
    }
    if(!q.length)return true
    const text=fold([...p.f.filter((_,i)=>i!==10),...p.groups,...p.models,...p.categories,...p.tags,...[...p.groups,...p.models,...p.categories,...p.tags].map(labelEnglish),p.abstract,p.sources?.title,p.sources?.authors,p.sources?.arxiv,p.sources?.doi,p.note,...p.presentations.map(t=>markVenue(p,t))].join(' '))
    return q.every(x=>presentationTerms.has(x)?p.presentations.includes(presentationTerms.get(x)):
      ['llm','vlm'].includes(x)?p.models.some(m=>fold(m)===x):text.includes(x))
  })
  const order={
    original:(a,b)=>Number(!!a.f[0])-Number(!!b.f[0])||(!a.f[0]?recent(a,b):0),
    recent,date:(a,b)=>shortDate(b.f[3]).localeCompare(shortDate(a.f[3])),
    title:(a,b)=>a.f[1].localeCompare(b.f[1]),
    citations:(a,b)=>(b.citations??-1)-(a.citations??-1)||shortDate(b.f[3]).localeCompare(shortDate(a.f[3]))
  }
  return list.sort(order[$('#sort').value])
}
function recent(a,b){
  return (b.modified||'').localeCompare(a.modified||'')||shortDate(b.f[12]).localeCompare(shortDate(a.f[12]))
}
function go(next,id='',opts={}){
  closeFilterPicker()
  if(next!=='list'||page!=='list'||opts.reset){
    relationsOnly=false
    filters={};state='';query.value='';$('#sort').value=settings.sort;$('#filter-panel').hidden=true
  }
  if(opts.group)filters.groups=[opts.group]
  if(opts.highlights){
    filters.presentations=[...presentationTypes]
    $('#filter-panel').hidden=false
  }
  if(opts.state)state=opts.state
  if(opts.sort)$('#sort').value=opts.sort
  if(opts.query)query.value=opts.query
  chosen.clear();lastCheck=''
  if(next==='graph'&&id)graphChoices.clear()
  if(next!=='graph'&&location.hash.startsWith('#graph?'))history.replaceState(null,'',location.pathname+location.search)
  graphPair=opts.compare||''
  graphMode=opts.similarity||'general'
  page=next;active=id;graphFocus=next==='graph'?id:''
  $('#library').classList.toggle('focus',!!id)
  $('#home').scrollTop=$('#papers').scrollTop=$('#detail').scrollTop=0
  render()
  if(id&&next==='list')reveal()
}
function reveal(){
  $('#papers .current')?.scrollIntoView({block:'nearest'})
}
function render(){
  cleanupGraph?.();cleanupGraph=null
  $('#home').hidden=page!=='home'
  $('#library').hidden=page!=='list'
  $('#graph-page').hidden=page!=='graph'
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.action===(page==='list'?'all':page)))
  query.placeholder=filters.groups?tr('在所选方向内搜索…','Search selected topics…'):tr('搜索论文、作者、关键词…','Search papers, authors, keywords…')
  if(page==='home')return renderHome()
  visible=matching()
  if(page==='graph'){
    graphScope=visible.filter(p=>[...graphChoices].every(k=>graphIndex.get(k)?.ids.has(p.id)))
    graphToolbar()
    if(!graphScope.length){$('#network').innerHTML='<div class="empty">'+tr('未找到满足这些条件的文献。请移除关键词或清空搜索。','No matching papers. Remove a keyword or clear search.')+'</div>';return}
    const scope=query.value.trim()||graphChoices.size?graphScope:items
    cleanupGraph=window.renderGraph($('#network'),scope,graphFocus,id=>go('list',id),graphPair,
      scope===items?libraryNetwork(graphMode):window.paperNetwork(scope,graphMode))
    return
  }
  if(!visible.some(p=>p.id===active))active=visible[0]?.id||''
  chosen=new Set(visible.filter(p=>chosen.has(p.id)).map(p=>p.id))
  renderList()
  renderDetail()
}
const star=p=>btn('star',icon('star'),p.id,'icon star'+(p.star?' starred':''),p.star?tr('取消收藏','Unstar'):tr('收藏','Star'))
const status=p=>`<span class="status s${states.indexOf(p.state)}">${uiLabel(p.state)}</span>`
function renderHome(){
  if(!items.length){
    $('#home').innerHTML=`<div class="wrap"><section class="welcome">
      <div class="welcome-copy"><span class="welcome-label">${icon('books')} ${esc(settings.name||tr('我的文献库','My library'))}</span>
      <h1>${tr('收录第一篇论文','Add your first paper')}</h1>
      <p>${tr('粘贴 arXiv 链接，自动分类并提取关键词和数据集。支持批量收录，也可以离线手动录入。','Paste one or more arXiv links to classify papers and extract keywords and datasets. You can also enter papers offline.')}</p>
      <div>${btn('add',icon('plus')+tr('添加论文','Add papers'),'','primary')}${btn('import-file',icon('file')+tr('导入文件','Import file'),'','secondary')}${btn('settings',icon('settings')+tr('设置文献库','Library settings'),'','plain')}</div>
      <button type="button" class="welcome-example" data-action="example">
        ${icon('file')}<span><b>Attention Is All You Need</b>
        <small>${tr('填入示例链接，确认后才联网收录','Preview an example. Only Import contacts arXiv.')}</small></span>${icon('right')}
      </button>
      <small class="welcome-storage">${icon('local')}${tr('默认保存在本机，可开启 Google Drive 同步。','Stored locally by default. Google Drive sync is optional.')}</small>
      </div></section></div>`
    return
  }
  const shelf=groupList().filter(g=>items.some(p=>p.groups.includes(g)))
  const reading=items.filter(p=>p.state==='在读').sort(recent)
  const n=items.filter(p=>p.state==='已读').length
  const rows=reading.length?reading:[...items].sort(recent)
  const highlights=items.filter(p=>p.presentations.length).length
  $('#home').innerHTML=`<div class="wrap">
  <div class="home-title"><h1>${esc((demoMode?uiText(settings.name):settings.name)||tr('研究方向','Topics'))}</h1><span>${paperCount(items.length)} · ${n} ${tr('篇已读','read')}</span>
  ${highlights?btn('highlights','<span aria-hidden="true">◆</span> Oral / Spotlight · '+highlights,'','secondary featured',tr('查看所有 Oral 和 Spotlight','View oral and spotlight papers')) : ''}
  ${shelf.includes("其他")?btn("shelf",uiLabel('其他')+' · '+items.filter(p=>p.groups.includes("其他")).length,"其他","plain extra"):""}${btn('favorites',icon('star')+tr('我的收藏','Starred'),'','secondary')}${btn('all',tr('全部论文','All papers')+icon('right'),'','plain')}</div>
  <div class="grid">${shelf.filter(g=>g!=="其他").map(g=>{
    const a=items.filter(p=>p.groups.includes(g)),i=colorIndex(g)
    return btn('shelf',`<img src="/covers/${i+1}.webp" alt=""><span class="caption"><strong>${esc(uiLabel(g))}</strong><small>${paperCount(a.length)}</small></span><span class="arrow">${icon('next')}</span>`,g,'cover')
  }).join('')}</div>
  <div class="home-title section"><h2>${reading.length?tr('继续阅读','Continue reading'):tr('最近更新','Recently updated')}</h2>${btn(reading.length?'reading':'recent',tr('查看全部','View all')+icon('right'),'','plain')}</div>
  <div class="recent">${rows.slice(0,10).map(p=>`<div class="recent-row">
  <button data-action="open" data-val="${p.id}"><span class="doc" style="--t:${p.color}">${icon('file')}</span>
  <span class="rtitle"><span class="paper-title">${presentationBadges(p)}<b>${esc(p.f[1])}</b></span><small>${esc([p.venue,citationText(p),p.f[2],shortDate(p.f[3])].filter(Boolean).join(' · ')||uiLabel(p.group))}</small></span>
  <span class="group" style="color:${p.color}">${esc(uiLabel(p.group))}</span>${status(p)}</button>${star(p)}</div>`).join('')}</div>
  </div>`
}


const modelList=()=>unique(['LLM','VLM','视频理解','视频生成','图像','语音','多模态',...items.flatMap(p=>p.models)])
const fieldLabels={groups:'研究方向',models:'模型 / 模态',categories:'方法',datasets:'数据集',tags:'关键词',presentations:'报告形式'}
const filterSources={groups:groupList,models:modelList,categories:methods,datasets:()=>labelList('datasets'),tags:()=>labelList('tags'),presentations:()=>presentationTypes}
const filterPicker=$('#filter-picker')
const filterButton=k=>$('#filter-buttons [data-filter="'+k+'"]')
const isSelected=(k,v)=>filters[k]?.some(t=>fold(t)===fold(v))??false
function setListFilter(kind,values){
  if(values.length)filters[kind]=values
  else delete filters[kind]
  chosen.clear();lastCheck=''
  $('#papers').scrollTop=0
  render()
}
function toggleListFilter(k,v){
  const values=filters[k]||[]
  setListFilter(k,isSelected(k,v)?without(values,[v]):[...values,v])
}
function closeFilterPicker(restore=false){
  if(filterPicker.hidden)return
  const trigger=filterButton(filterPicker.dataset.kind)
  filterPicker.hidden=true
  filterPicker.replaceChildren()
  trigger?.setAttribute('aria-expanded','false')
  if(restore)trigger?.focus({preventScroll:true})
}
function updateFilterPicker(){
  const k=filterPicker.dataset.kind
  const n=filters[k]?.length||0
  $('#filter-picker [data-action=filter-clear]').disabled=!n
  $('#filter-summary').textContent=n?tr('已选 '+n+' 项 · 匹配任一',n+' selected · match any'):tr('可多选','Select multiple')
  $('#filter-picker [data-action=filter-done]').textContent=tr('查看 '+visible.length+' 篇','View '+paperCount(visible.length))
}
function focusFilterOptions(){
  const search=filterPicker.querySelector('input[type=search]')
  const first=filterPicker.querySelector('label:not([hidden]) input,[data-action=filter-done]')
  const focus=search&&matchMedia('(pointer:fine)').matches?search:first
  focus.focus({preventScroll:true})
}
function openFilterPicker(trigger){
  const k=trigger.dataset.filter
  const wasOpen=!filterPicker.hidden&&filterPicker.dataset.kind===k
  closeFilterPicker()
  if(wasOpen)return
  // Selected labels stay accessible even if their last paper was edited.
  const choices=merge(filters[k]||[],filterSources[k]())
  const label=uiText(fieldLabels[k])
  filterPicker.dataset.kind=k
  filterPicker.setAttribute('aria-label',label+tr('多选',' · Multi-select'))
  filterPicker.style.setProperty('--anchor',trigger.offsetLeft+'px')
  trigger.setAttribute('aria-expanded','true')
  const searchable=choices.length>7||['tags','datasets'].includes(k)
  filterPicker.innerHTML=`<div class="block-title"><h3>${label}</h3>${btn('filter-clear',tr('清空本类','Clear group'),'','link')}</div>
    ${searchable?`<input type="search" placeholder="${tr('搜索','Search ')}${label}" aria-label="${tr('搜索','Search ')}${label}" autocomplete="off">`:''}
    <div class="filter-options">${choices.map(v=>`<label><input type="checkbox" value="${esc(v)}" ${isSelected(k,v)?'checked':''}>${esc(uiLabel(v))}</label>`).join('')}
      <p class="muted" ${choices.length?'hidden':''}>${tr('暂无匹配选项','No matches')}</p>
    </div>
    <div class="block-title"><small id="filter-summary" aria-live="polite"></small>${btn('filter-done','','','primary')}</div>`
  filterPicker.hidden=false
  updateFilterPicker()
  const search=filterPicker.querySelector('input[type=search]')
  if(search)search.oninput=()=>{
    const terms=fold(search.value).split(/\s+/)
    const options=filterPicker.querySelectorAll('label')
    for(const option of options)option.hidden=!terms.every(t=>fold(option.textContent+' '+option.querySelector('input').value).includes(t))
    $('.filter-options p').hidden=!!$('.filter-options label:not([hidden])')
    $('.filter-options').scrollTop=0
  }
  focusFilterOptions()
}
function renderFilters(){
  const expanded=!$('#filter-panel').hidden
  const n=Object.values(filters).flat().length
  $('#filters').setAttribute('aria-expanded',expanded)
  $('#filters').classList.toggle('on',n>0||expanded)
  $('#filters').innerHTML=icon('filter')+tr('筛选','Filters')+(n?' '+n:'')
  $('#filter-buttons').innerHTML=Object.entries(fieldLabels).map(([k,label])=>{
    const selected=filters[k]||[]
    const description=esc([uiText(label),...selected.map(uiLabel)].join(' · '))
    const open=!filterPicker.hidden&&filterPicker.dataset.kind===k
    const caption=({groups:'方向',models:'模型'})[k]||label
    return `<button data-action="filter-open" data-filter="${k}" data-count="${selected.length}" aria-expanded="${open}" aria-controls="filter-picker" aria-label="${description}" title="${description}">
      <span>${uiText(caption)}</span>${selected.length?`<b>${selected.length}</b>`:icon('down')}</button>`
  }).join('')+btn('reset',tr('重置','Reset'))
  $('#filter-values').innerHTML=Object.entries(filters).map(([k,values])=>values.map(v=>
    `<button data-action="filter-off" data-kind="${k}" data-val="${esc(v)}" aria-label="${tr('取消筛选','Clear ')}${uiText(fieldLabels[k])}${tr('「',': ')}${esc(uiLabel(v))}${tr('」','')}" title="${tr('取消筛选','Clear ')}${uiText(fieldLabels[k])}${tr('「',': ')}${esc(uiLabel(v))}${tr('」','')}"><span>${esc(uiLabel(v))}</span>${icon('close')}</button>`
  ).join('')).join('')
  if(!filterPicker.hidden)updateFilterPicker()
}
function renderList(){
  $('#heading').textContent=filters.groups?.length>1?tr('已选 '+filters.groups.length+' 个方向',filters.groups.length+' topics selected'):uiLabel(filters.groups?.[0])||tr('全部论文','All papers')
  $('#count').textContent=visible.length
  const count=chosen.size,all=$('#select-all')
  all.checked=!!count&&count===visible.length
  all.indeterminate=count>0&&!all.checked
  all.disabled=!visible.length
  $('#select-caption').textContent=count?tr(`已选 ${count} 篇`,count+' selected'):tr('全选','Select all')
  $('#clear-selection').hidden=!count
  $('#states').innerHTML=count?btn('manage',tr('批量分类','Classify'),'','primary')+btn('deep-read',tr('GPT 精读','GPT Deep Read'),'','mobileBack')+(count>1?btn('batch-compare',tr('对比','Compare'),'','mobileBack'):''):['','未读','在读','已读','收藏'].map(x=>btn('stateFilter',uiLabel(x||'全部'),x,state===x?'on':'')).join('')
  renderFilters()
  $('#papers').innerHTML=visible.map(p=>`<article class="${p.id===active&&!count?'current':''} ${chosen.has(p.id)?'checked':''}" data-id="${p.id}">
  <input type="checkbox" data-check="${p.id}" aria-label="${tr('选择 ','Select ')}${esc(p.f[1])}" ${chosen.has(p.id)?'checked':''}>
  <button data-action="select" data-val="${p.id}" class="row-content" title="${esc(p.f[1])}">
    <span class="paper-title">${presentationBadges(p)}<b>${esc(p.f[1])}</b></span>
    <div class="meta">${status(p)}${p.venue?`<span class="venue">${esc(p.venue)}</span>`:''}${p.citations!=null?`<span class="cites" title="${tr('Semantic Scholar 被引次数','Citations on Semantic Scholar')}">${esc(citationText(p))}</span>`:''}<small>${esc([shortDate(p.f[3]),p.f[2]].filter(Boolean).join('  ·  '))}</small>${p.models.slice(0,2).map(m=>`<span>${esc(uiLabel(m))}</span>`).join('')}${p.categories.slice(0,2).map(m=>`<span>${esc(uiLabel(m))}</span>`).join('')}</div>
  </button>${star(p)}</article>`).join('')||`<div class="empty">${tr('没有找到匹配的文献','No matching papers')}<br>${btn('reset',tr('清除筛选和搜索','Reset filters and search'),'','secondary')}</div>`
}
const chips=(p,k)=>facetValues(p,k).map(v=>{
  const selected=isSelected(k,v)
  const label=esc(uiLabel(v))
  const removeLabel=tr(`从本篇论文移除${fieldLabels[k]}「${label}」`,`Remove ${label} from this paper`)
  return `<span class="chip${selected?' selected':''}${k==='datasets'?' dataset':''}">
    <button type="button" data-action="filter-facet" data-kind="${k}" data-val="${esc(v)}" aria-pressed="${selected}" title="${tr(`${selected?'取消筛选':'筛选'}${fieldLabels[k]}「${label}」`,`${selected?'Clear':'Filter by'} ${uiText(fieldLabels[k])}: ${label}`)}">${label}</button>
    <button type="button" data-action="remove" data-kind="${k}" value="${esc(v)}" aria-label="${removeLabel}" title="${removeLabel}">${icon('close')}</button>
  </span>`
}).join('')
const pills=(p,k)=>`<div class="facet"><small>${uiText(fieldLabels[k])}</small><div>${chips(p,k)}${btn('classify',icon('plus'),k,'mini',tr('调整','Edit · ')+uiText(fieldLabels[k]))}</div></div>`
function libraryNetwork(mode){
  if(!fullNetworks.has(mode))fullNetworks.set(mode,window.paperNetwork(items,mode))
  return fullNetworks.get(mode)
}
// Local reading preferences never enter the shared Drive edit log.
function readPreference(key, fallback) {
  try { return JSON.parse(localStorage.getItem(storagePrefix+key)) ?? fallback } catch { return fallback }
}
function preference(key, value) {
  try { localStorage.setItem(storagePrefix+key,JSON.stringify(value)) } catch { /* private browsing */ }
}
let reference={}
function chooseReference(ref){
  reference=ref
  preference('reference',ref)
  if(modal.open)modal.close()
  refreshRelations()
}
function refreshRelations(){
  const old=$('.relations')
  if(old){
    const y=old.getBoundingClientRect().top
    old.outerHTML=relatedSection(byId(active))
    if(y<$('#detail').getBoundingClientRect().top)$('.relations').scrollIntoView({block:'start'})
  }
}
function pickReference(){
  const current=byId(active)
  rowDialog(tr('选择对照对象','Choose a reference'),`
    <p class="muted">${tr('选择后会固定参照，切换论文时可以连续对比。偏好只保存在当前浏览器。','Pin a reference to compare it across papers. This preference stays in this browser.')}</p>
    <div class="action-row ref-mode">${btn('ref-reset',tr('跟随当前论文','Follow selection'),'','secondary')}${btn('ref-paper',tr('固定当前论文','Pin current paper'),current.id,'secondary')}</div>
    <label class="field">${tr('搜索库内论文或输入研究主题','Search your library or enter a topic')}
      <input id="ref-query" class="text" type="search" placeholder="${tr('如 AnchorKV、量化、VLM','e.g. AnchorKV, quantization, VLM')}" autocomplete="off" maxlength="150" value="${esc(reference.topic||'')}">
    </label>
    <div id="ref-topics" class="choices"></div>
    <details class="record"><summary>${tr('为自定义项目指定匹配词','Set keywords for a custom topic')}</summary>
      <input class="text" id="ref-terms" maxlength="200" placeholder="${tr('可选，用逗号分隔，如 低秩、量化','Optional, comma-separated, e.g. low rank, quantization')}" value="${esc(reference.terms||'')}">
      <small>${tr('在上方输入项目名称，填好匹配词后点击「用作主题」。','Enter a name and keywords, then click Use topic.')}</small></details>
    <h3>${tr('库内论文','Papers in your library')}</h3><div id="ref-results"></div>`,'')
  const input=$('#ref-query')
  function searchRef(){
    const name=input.value.trim(),terms=fold(name).split(/\s+/)
    const options=items.filter(p=>{
      const text=fold([p.f[1],p.f[2],p.f[11],p.abstract,...p.tags,...p.categories,...p.groups,...p.models].join(' '))
      return terms.every(term=>text.includes(term))
    })
    $('#ref-topics').innerHTML=name?btn('ref-topic',tr('用作主题 · ','Use topic · ')+esc(name),name,'primary'):
      ['KV Cache 压缩','量化','VLM','RULER','蒸馏'].map(t=>btn('ref-topic',esc(uiLabel(t)),t,'chip')).join('')
    $('#ref-results').innerHTML=options.map(p=>btn('ref-paper',`<b>${presentationBadges(p)}${esc(p.f[1])}</b><small>${esc([shortDate(p.f[3]),p.f[2]].filter(Boolean).join(' · '))}</small>`,p.id,'ref-option'+(p.id===reference.id?' on':''))).join('')||'<p class="muted">'+tr('未找到论文。可以使用上方的自定义主题。','No matches. Try a custom topic above.')+'</p>'
    $('#ref-results').scrollTop=0
  }
  input.oninput=searchRef
  submitHandler(()=>{if(input.value.trim())chooseReference({topic:input.value.trim(),terms:$('#ref-terms').value.trim()})})
  searchRef()
  input.focus();input.select()
}
function topicMatch(p,topic){
  const fields=[
    ['标题',p.f[1],5],['分类',[...p.groups,...p.models,...p.categories].join(' '),4],
    ['关键词',facetValues(p,'tags').join(' '),3],['数据集',p.datasets.join(' '),3],['方法',p.f[6],3],
    ['基准',p.f[9],2],['模态',p.f[5],1],['训练要求',p.f[7],1],['摘要',p.abstract||'',1]
  ]
  const clean=s=>fold(s).replace(/[‐‑–—_-]+/g,' ')
  const terms=unique(clean(topic).split(/[，,、;；]+/).map(s=>s.trim()).filter(Boolean))
  const includesTerm=(text,term)=>term.split(/\s+/).every(t=>text.includes(t))
  const matched=new Set(),parts=[]
  let weight=0
  for(const [label,value,w] of fields){
    const text=clean(value)
    const hits=terms.filter(t=>['llm','vlm'].includes(t)?label==='分类'&&p.models.some(m=>fold(m)===t):includesTerm(text,t))
    if(!hits.length)continue
    for(const t of hits)matched.add(t)
    weight+=w*hits.length
    parts.push(uiText(label))
  }
  return {paper:p,score:matched.size*100+weight,description:matched.size?
    tr('匹配「','Matched “')+[...matched].join(tr('、',', '))+tr('」 · ','” · ')+parts.join(tr('、',', ')):tr('调研字段中没有匹配的词','No matching terms in the metadata')}
}
function comparison(p){
  if(reference.topic){
    const topic=reference.topic
    const all=items.map(q=>topicMatch(q,reference.terms||topic))
    return {name:topic,topic,focus:all.find(x=>x.paper===p),
      rows:all.filter(x=>x.paper!==p&&x.score>0).sort((a,b)=>b.score-a.score).slice(0,10)}
  }
  const ref=byId(reference.id)||p
  const i=items.indexOf(ref)
  const model=libraryNetwork(similarity)
  const focus=ref===p?null:model.pair(i,items.indexOf(p))
  const rows=model.related(i,10).filter(x=>x.paper!==p)
  const profile=model.profiles?.[i]
  if(profile){
    // Show what each paper does within the same problem, even when methods differ.
    for(const row of rows){
      const other=model.profiles[items.indexOf(row.paper)]
      const shared=other.datasets.find(t=>profile.datasets.some(d=>fold(d)===fold(t)))
      row.detail=[other.subtype||other.name,other.cues[0],row.paper.categories[0],shared].filter(Boolean).map(window.graphLabel).join(' · ')
    }
  }
  return {name:reference.id&&byId(reference.id)?ref.f[1]:tr('领域文献','the library'),ref,focus,rows,profile}
}
function relatedSection(p){
  const {name,ref,topic,focus,rows,profile}=comparison(p)
  const pinned=!!(topic||byId(reference.id))
  const task=profile&&[profile.name,profile.subtype].filter(Boolean).map(window.graphLabel).join(' · ')
  const prompt=topic?tr('按主题词匹配','Matching topic terms'):profile?task||tr('研究问题未识别','Unknown research problem'):tr('按方法匹配，可跨领域','Similar methods across fields')
  const modes=topic?'':`<div class="toggle similarity" role="group" aria-label="${ref===p?tr('本文','This paper'):tr('参照论文','Reference')}${tr('相似度',' similarity')}">
    ${[['method',tr('方法相似度','By method'),tr('按技术路线查找，可跨任务和模态','Match techniques across tasks and modalities')],['problem',tr('研究问题相似度','By problem'),tr('先匹配任务和模态，再优先显示场景相近的论文','Match task and modality first, then prefer similar settings')]].map(([key,label,title])=>
      `<button type="button" data-action="similarity" data-val="${key}" aria-pressed="${similarity===key}" title="${title}">${label}</button>`).join('')}
  </div>`
  const empty=topic?tr('没有匹配的论文，试试缩短主题词。','No matches. Try a shorter topic.'):profile?
    profile.name?tr('暂无其他同一研究问题的论文，可切换到方法相似度。','No other papers address this problem. Try matching by method.'):tr('元数据不足以识别研究问题，可补充标题、模态或关键词。','Add a title, modality or keywords to identify the problem.'):
    tr('暂无方法相近的论文，可切换到研究问题相似度。','No similar methods found. Try matching by problem.')
  const head=`<div class="block-title">
    <h3 class="ref-heading">${tr('与 ','Related to ')}${btn('pick-ref','<span>'+esc(name)+'</span>'+icon('down'),'','ref-name',tr('选择对照对象 · ','Choose reference · ')+name)}${tr(' 的关系','')}</h3>
    ${pinned?btn('ref-reset',tr('取消固定','Unpin'),'','link'):btn('pick-ref',tr('更换参照','Change'),'','link')}</div>`
  const pair=focus&&ref?`<div class="pair-info">
    <div class="block-title"><b>${tr('本文与参照','Paper and reference')}</b><span>${btn('compare-pair',tr('并排对比','Compare'),ref.id,'link')}${btn('focus-edge',icon('graph'),ref.id,'link',tr('图上对比','Compare in graph'))}</span></div>
    <div class="common">${esc(focus.description)}</div>
    ${focus.diff.label?`<p><b>${tr('参照','Reference · ')}${focus.diff.label}</b>${esc(focus.diff.values[0])}</p><p><b>${tr('本文','This paper · ')}${focus.diff.label}</b>${esc(focus.diff.values[1])}</p>`:'<p>'+tr('现有资料不足以说明具体差异。','Not enough evidence to explain the difference.')+'</p>'}
  </div>`:topic?`<div class="pair-info">${reference.terms?`<p><b>${tr('匹配词','Matched terms')}</b>${esc(reference.terms)}</p>`:''}<p><b>${tr('本文','This paper')}</b>${esc(focus.description)}</p></div>`:''
  return `<section class="relations">
    ${head}${modes}${pair}
    <div class="block-title rel-sub"><small>${esc(prompt)} · ${tr(rows.length+' 篇',paperCount(rows.length))}</small>
       ${rows.length||focus?btn('compare-chat',tr('用 GPT 深入比较','Compare with GPT'),'','link'):''}</div>
    ${!rows.length?`<p class="muted">${empty}</p>`:''}
    ${rows.map(({paper:q,description,detail,score},i)=>`<div class="relation">
      <div class="relation-head"><small>${String(i+1).padStart(2,'0')}</small>
        ${presentationBadges(q)}${btn('rel-open',esc(q.f[1]),q.id,'rel-title',q.f[1])}
        ${btn('compare-pair',tr('对比','Compare'),q.id,'link',tr('并排查看方法和结果','Compare methods and results'))}
        ${btn('compare-edge',icon('graph'),q.id,'link',tr('图上对比','Compare in graph'))}
      </div>
      <div class="common" title="${esc(description)}">${topic||profile?'':Math.round(score*100)+'% · '}${esc(detail||description)}</div>
    </div>`).join('')}
  </section>`
}
function compareLocal(ps,mode='general'){
  if(ps.length<2)return toast(tr('请先勾选至少两篇论文','Select at least two papers.'))
  const columns=ps.map(p=>`<th scope="col">${presentationBadges(p)}${btn('rel-open',esc(p.f[1]),p.id,'rel-title',p.f[1])}</th>`).join('')
  const rows=[
    [tr('研究方向','Topics'),p=>p.groups.map(uiLabel).join(tr('、',', '))],[tr('模型 / 模态','Model / modality'),p=>p.models.map(uiLabel).join(tr('、',', '))],
    [tr('方法','Method'),p=>p.f[6]],[tr('训练要求','Training'),p=>p.f[7]],[tr('主要基准','Benchmarks'),p=>p.f[9]],
    [tr('效率（自报）','Reported efficiency'),p=>p.f[8]],[tr('数据集','Datasets'),p=>p.datasets.map(uiLabel).join(tr('、',', '))],[tr('关键词','Keywords'),p=>facetValues(p,'tags').map(uiLabel).join(tr('、',', '))],
    [tr('发表时间','Published'),p=>p.f[3]]
  ]
  const relation=ps.length===2?libraryNetwork(mode).pair(...ps.map(p=>items.indexOf(p))):null
  rowDialog(tr('并排对比 · '+ps.length+' 篇','Compare · '+paperCount(ps.length)),`
    ${relation?`<p class="common">${esc(relation.description)}</p>`:''}
    <div class="comparison-wrap"><table><thead><tr><th>${tr('对比项','Field')}</th>${columns}</tr></thead>
      <tbody>${rows.map(([label,value])=>{
        const cells=ps.map(value)
        const same=cells[0]&&cells.every(x=>x===cells[0])
        return `<tr class="${same?'same':''}"><th scope="row">${label}</th>${cells.map(v=>`<td>${esc(v||tr('未记录','Not recorded'))}</td>`).join('')}</tr>`
      }).join('')}</tbody>
    </table></div><small>${tr('取自本地调研记录。不同模型、预算和基准下的结果不宜直接排名。','From local records. Results across different models, budgets and benchmarks may not be comparable.')}</small>
    ${ps.length<=12?btn('follow-chat',tr('用 GPT 追问','Ask GPT'),'','link'):''}`,'')
  if($('#modal [data-action=follow-chat]'))$('#modal [data-action=follow-chat]').onclick=()=>chat(ps,tr('比较这些论文的关键差异，哪些实验结论可以直接比较？','Compare these papers. Which experimental findings can be compared directly?'))
}
const mobileBack=()=>btn('back',icon('back')+tr('列表','List'),'','mobileBack')
function researchSources(p){
  const s=p.sources||{}
  const link=(url,label)=>/^https:\/\//i.test(url)?`<a class="link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}${icon('out')}</a>`:''
  const details=p.abstract?`<details class="record abstract"><summary>${tr('论文摘要','Abstract')}</summary>
    ${s.title?`<p><b>${tr('来源标题','Source title')}</b> ${esc(s.title)}</p>`:''}
    ${s.authors?`<p class="muted">${esc(s.authors)}</p>`:''}
    <p>${esc(p.abstract)}</p>${link(s.abstract,tr('查看摘要来源','Abstract source'))}
  </details>`:''
  const evidence=s.datasets?`<details class="record evidence"><summary>${tr('数据集依据','Dataset evidence')}</summary>
    ${s.note?`<p>${esc(s.note)}</p>`:''}
    ${link(s.datasets,s.pages?tr('原文 PDF 第 '+s.pages+' 页','PDF p. '+s.pages):tr('查看来源','Source'))}
  </details>`:''
  return details+evidence
}
function renderDetail(){
  const d=$('#detail')
  const p=byId(active)
  if(!p){$('#library').classList.remove('focus');d.innerHTML='<div class="empty">'+tr('选择一篇论文查看详情','Select a paper to see details.')+'</div>';return}
  if(chosen.size){
    d.innerHTML=`${mobileBack()}<h2>${tr(`批量整理 · ${chosen.size} 篇`,'Manage · '+paperCount(chosen.size))}</h2>
    <p class="muted">${tr('为每篇追加分类、数据集和关键词，保留已有内容。','Add labels, datasets and keywords to all selected papers without removing existing ones.')}</p>
    <div class="action-row">${btn('classify',icon('plus')+tr('批量分类','Classify'),'groups','primary')}${deepButton()}${btn('batch-compare', tr('并排对比','Compare'),'','secondary')}</div>
    <h3>${tr('阅读状态','Reading status')}</h3><div class="action-row">${states.map(s=>btn('state',uiLabel(s),s,'secondary')).join('')}</div>
    <div class="action-row">${btn('delete',tr('删除所选论文','Delete selected'),'','link danger')}</div>
    <h3>${tr('已选论文','Selected papers')}</h3>${targets().map(x=>btn('uncheck',icon('close')+presentationBadges(x)+esc(x.f[1]),x.id,'selectedTitle')).join('')}`
    return
  }
  const f=p.f
  const fields=['','','',tr('日期','Date'),tr('会议 / 状态','Venue / status'),tr('原始模态','Original modality'),tr('方法概述','Method summary'),tr('训练要求','Training requirements'),tr('压缩与效率（论文自报）','Reported compression and efficiency'),tr('主要基准','Benchmarks'),'','',tr('收录批次','Import batch')]
  d.innerHTML=`<div class="topline">${mobileBack()}<span style="color:${p.color}">${esc(uiLabel(p.group))}</span><span>${esc(shortDate(f[3]))}</span>${p.venue?`<span class="venue">${esc(p.venue)}</span>`:''}${p.citations!=null?`<span class="cites" title="${tr('Semantic Scholar 被引次数，每天更新','Citations on Semantic Scholar, updated daily')}">${esc(citationText(p))}</span>`:''}
    ${btn('edit',icon('edit'),p.id,'icon',tr('编辑论文信息','Edit paper'))}${star(p)}</div>
  ${presentationInfo(p)}<h2>${esc(f[1])}</h2>
  <p class="muted authors">${esc(f[2])}</p>
  <div class="action-row">
    ${/^https?:\/\//i.test(f[11])?`<a class="primary" href="${esc(f[11])}" target="_blank" rel="noopener noreferrer">${tr('打开原文','Open paper')}${icon('out')}</a>`:''}
    ${pdfButtons(p)}
    ${deepButton(p)}
    ${btn('relations-view',relationsOnly?tr('返回详情','Details'):tr('关联论文','Related'),'',relationsOnly?'on secondary':'secondary')}
    ${btn('related',icon('graph')+tr('图谱','Graph'),p.id,'secondary')}</div>
  <div class="paper-data" ${relationsOnly?'hidden':''}>
  <div class="reading"><div class="toggle">${states.map(s=>btn('state',uiLabel(s),s,s===p.state?'on':'')).join('')}</div></div>
  ${pdfLinks(p)}
  <div class="block"><div class="block-title"><h3>${tr('分类与关键词','Labels & keywords')}</h3>${btn('classify',icon('edit')+tr('快速分类','Quick edit'),'groups','link')}</div>
    ${pills(p,'groups')}${pills(p,'models')}${pills(p,'categories')}${pills(p,'datasets')}${pills(p,'tags')}
  </div>
  ${f[6]?`<p class="current-method"><b>${tr('本文方法','Method')}</b>${esc(f[6])}</p>`:''}
  ${researchSources(p)}
  <details class="record"><summary>${tr('基准、效率与论文信息','Benchmarks, efficiency and details')}</summary>
  <div class="facts">${p.sources?.doi?`<h3>DOI</h3><p>${esc(p.sources.doi)}</p>`:''}${[8,9,7,5,4,3,12].map(i=>f[i]?`<h3>${fields[i]}</h3><p>${esc([4,12].includes(i)?uiText(f[i]):f[i])}</p>`:'').join('')}</div>
  ${btn('chat',icon('chat')+tr('用 GPT 追问本文','Ask GPT about this paper'),'','link')}</details>
  <div class="block-title"><h3>${tr('阅读笔记','Reading notes')}</h3>${btn('note',icon('edit')+(p.note?tr('编辑','Edit'):tr('写笔记','Add note')),'','link')}</div>
  ${p.note?`<button data-action="note" class="note">${esc(p.note)}</button>`:''}
  </div>
  ${relatedSection(p)}`
}
function changeTags(p,tags){
  return {tags:merge(p.tags,tags),dismissed:without(p.dismissed,tags)}
}
function changes(rows,fn){
  return rows.map(p=>({id:p.id,rev:p.rev,changes:fn(p)}))
}
async function commit(batch,msg,close=false,allowUndo=true){
  if(saving||!batch.length)return
  saving=true
  try{
    const before=batch.map(e=>{
      const p=byId(e.id)
      const values={...p,abstract:p.abstract||'',groups:p.manualGroups,models:p.manualModels}
      const keys=new Set(Object.keys(e.changes))
      if(['tags','datasets','f','abstract'].some(k=>keys.has(k))){
        for(const k of ['tags','datasets','dismissed'])keys.add(k)
      }
      return {id:p.id,changes:Object.fromEntries([...keys].map(k=>[k,values[k]]))}
    })
    await api('/batch',{items:batch})
    if(close)modal.close()
    await load(true)
    undo=allowUndo?before.map(e=>({...e,rev:byId(e.id)?.rev})):null
    toast(msg,allowUndo)
  }finally{saving=false}
}
function deletePapers(ps){
  const count=ps.length
  const pdfs=ps.filter(p=>p.hasPdf).length
  rowDialog(count>1?tr(`删除 ${count} 篇论文`,'Delete '+paperCount(count)):tr('删除论文','Delete paper'),
    `<p>${count>1?tr(`从文献库删除所选的 ${count} 篇论文？`,`Delete ${count} papers from your library?`):esc(ps[0].f[1])}</p>
    <p class="muted">${count>1?tr('所有同步的电脑都会删除这些论文。','They are deleted on every computer that syncs this library.'):tr('所有同步的电脑都会删除这篇论文。','It is deleted on every computer that syncs this library.')}
    ${pdfs?tr(`本机 PDF（${pdfs} 份，含高亮）会移到废纸篓，Google Drive 上的副本会移到 Drive 的回收站。`,`Local PDFs (${pdfs}, with highlights) go to the Trash, and the Google Drive copies go to the Drive trash.`):''}</p>`,
    tr('删除','Delete'))
  modal.querySelector('[type=submit]').classList.add('danger-fill')
  submitHandler(async()=>{
    saving=true
    try{
      await api('/batch',{items:ps.map(p=>({id:p.id,rev:p.rev,changes:{deleted:true}}))})
      modal.close()
      chosen.clear()
      if(ps.some(p=>p.id===active))active=''
      await load(true)
      undo=ps.map(p=>({id:p.id,changes:{deleted:false},restore:true,pdf:!!p.hasPdf}))
      toast(count>1?tr(`已删除 ${count} 篇论文`,`Deleted ${count} papers`):tr('论文已删除','Paper deleted'),true)
    }finally{saving=false}
  })
}
async function restorePapers(rows){
  undo=null
  await api('/batch',{items:rows.map(({id,changes})=>({id,changes}))})
  await load(true)
  toast(rows.some(r=>r.pdf)?tr('已恢复。PDF 会重新从 arXiv 下载，带高亮的旧副本在废纸篓里。','Restored. The PDF is downloaded again from arXiv; the copy with highlights is in the Trash.'):tr('已恢复','Restored'))
}
function markRead(s){
  return commit(changes(targets(),()=>({state:s})),tr('已标为','Marked as ')+uiLabel(s))
}
const rowDialog=(title,body,submit=tr('保存','Save'))=>{
  modal.innerHTML=`<form id="dialog-form"><div class="modal-title"><h2>${esc(title)}</h2>${btn('close',icon('close'),'','icon',tr('关闭','Close'))}</div><div class="dialog-body">${body}</div><p id="error" role="alert"></p>${submit?`<div class="buttons">${btn('close',tr('取消','Cancel'),'','secondary')}<button class="primary" type="submit">${submit}</button></div>`:''}</form>`
  if(!modal.open)modal.showModal()
  modal.scrollTop=0
}
function failure(e){
  const msg=e.message==='Failed to fetch'?tr('本地服务无法连接，请重新打开 ArxTerrace。','Reconnect to the local ArxTerrace server.'):translateError(e.message)
  if(modal.open)$('#error').textContent=msg
  else toast(msg)
}
function submitHandler(fn){
  $('#dialog-form').onsubmit=async e=>{
    e.preventDefault()
    if(saving)return
    const b=e.submitter
    if(b)b.disabled=true
    try{await fn(new FormData(e.target))}catch(err){failure(err)}finally{if(b)b.disabled=false}
  }
}
function classify(kind){
  const ps=targets(),p=ps[0],multi=chosen.size>0
  const lists={groups:groupList(),models:modelList(),categories:methods(),datasets:[],tags:[]}
  const datalist=k=>`<datalist id="options-${k}">${labelList(k).map(t=>`<option value="${esc(t)}"></option>`).join('')}</datalist>`
  rowDialog(multi?tr(`批量分类 · ${ps.length} 篇`,'Classify · '+paperCount(ps.length)):tr('快速分类','Quick edit'),`<p class="muted">${multi?tr('选择要追加的内容，保留各篇原有分类、数据集与关键词。','Choose labels to add. Existing labels will be kept.'):esc(p.f[1])}</p>`+
    Object.keys(lists).map(k=>`<fieldset><legend>${uiText(fieldLabels[k])}</legend>
     <div class="choices">${unique([...(multi?[]:facetValues(p,k)),...lists[k]]).map(x=>`<label><input type="checkbox" name="${k}" value="${esc(x)}" ${!multi&&p[k].includes(x)?'checked':''}><span>${esc(uiLabel(x))}</span></label>`).join('')}</div>
     <input class="text" name="extra-${k}" ${!lists[k].length?'list="options-'+k+'"':''} placeholder="${tr('添加','Add ')}${uiText(fieldLabels[k])}${tr('，用逗号分隔',' (comma-separated)')}" autocomplete="off">${!lists[k].length?datalist(k):''}</fieldset>`).join('')+
    (multi?'':btn('auto',tr('恢复自动方向、模态和方法','Restore automatic topics, modalities and methods'),'','link')),multi?tr('批量追加','Add to selection'):tr('保存分类','Save labels'))
  if(['datasets','tags'].includes(kind)){
    const input=modal.querySelector('[name="extra-'+kind+'"]')
    input.focus({preventScroll:true})
    input.scrollIntoView({block:'center'})
  }
  submitHandler(async form=>{
    const edits=changes(ps,x=>{
      const out={}
      for(const k of Object.keys(lists)){
        const values=merge(form.getAll(k),words(form.get('extra-'+k)))
        const current=facetValues(x,k)
        const next=multi?merge(current,values):values
        if(JSON.stringify(current)===JSON.stringify(next))continue
        out[k]=k==='tags'?merge(next,out.datasets??x.datasets):next
      }
      return out
    }).filter(e=>Object.keys(e.changes).length)
    if(!edits.length){modal.close();return}
    await commit(edits,tr(`已更新 ${edits.length} 篇论文`,'Updated '+paperCount(edits.length)),true)
  })
}


// Pasted and example links are prefilled without fetching or importing anything.
function citationText(p){
  if(p.citations==null)return ''
  const n=p.citations.toLocaleString(tr('zh-CN','en'))
  return tr(`被引 ${n}`,p.citations===1?'1 citation':`${n} citations`)
}
function isArxiv(text){
  return /^(?:(?:https?:\/\/)?(?:(?:www|export)\.)?arxiv\.org\/(?:abs|pdf|html)\/\S+|(?:arxiv:\s*)?(?:\d{4}\.\d{4,5}|[a-z.-]+\/\d{7})(?:v\d+)?)$/i.test(text.trim())
}
function articleUrl(text){
  const link=text.trim()
  if(!/^https?:\/\/\S+$/i.test(link)||isArxiv(link))return ''
  try{return new URL(link).hostname?link:''}catch{return ''}
}
function importSources(text){
  if(articleUrl(text)&&!text.trim().match(/[,，、;；]https?:\/\//i))return [text.trim()]
  return text.trim().replace(/\barxiv:[ \t]+/gi,'arXiv:').split(/[\s,，、;；]+/).filter(Boolean)
}

// The queue belongs to the page, not to the dialog. Closing the dialog never cancels a write.
let importBatch
const batchStatus=document.createElement('button')
batchStatus.id='batch-status'
batchStatus.dataset.action='batch-status'
batchStatus.hidden=true
$('#add').before(batchStatus)
const batchLabels={waiting:'等待',running:'收录中',created:'新增',existing:'已存在',failed:'失败',skipped:'未处理'}
// Restore an interrupted queue in this tab. A reload never submits a request.
let batchKey
function checkpointBatch(){
  try{
    const pending=importBatch.rows.filter(r=>['waiting','running','skipped','failed'].includes(r.state))
    if(!pending.length)sessionStorage.removeItem(batchKey)
    else sessionStorage.setItem(batchKey,JSON.stringify(pending.map(r=>[r.source,r.state==='failed'?r.error:''])))
  }catch{ /* Storage can be disabled in private browsing. */ }
}
function restoreBatch(){
  batchKey=storagePrefix+'pendingImports'
  try{
    const pending=JSON.parse(sessionStorage.getItem(batchKey))
    if(!Array.isArray(pending)||!pending.length||!pending.every(r=>Array.isArray(r)&&r.length===2&&r.every(x=>typeof x==='string')))return
    importBatch={running:false,rows:pending.map(([source,error],index)=>({source,error,index,state:error?'failed':'skipped'}))}
    batchProgress()
  }catch{ /* No saved queue in this tab. */ }
}
function batchRow(row){
  const content=row.id?btn('batch-open',esc(row.title)+icon('out'),row.id,'batch-title',tr('打开论文','Open paper')):
    `<span>${esc(row.source)}</span>`
  return `<span class="batch-state">${uiText(batchLabels[row.state])}</span><div>${content}
    ${row.id?`<small>${esc(row.source)}</small>`:''}
    ${row.state==='failed'?`<small class="batch-error">${esc(translateError(row.error))}</small>`:''}</div>`
}
function batchProgress(changed){
  const {rows,running,stopping}=importBatch
  const count={created:0,existing:0,failed:0,skipped:0,waiting:0,running:0}
  for(const row of rows)count[row.state]++
  const done=count.created+count.existing+count.failed
  checkpointBatch()
  const status=running?(stopping?tr('正在停止','Stopping'):tr('收录中','Importing')):count.skipped?tr('已停止','Stopped'):tr('收录结束','Import complete')
  const summary=`${tr('新增','Added')} ${count.created} · ${tr('已存在','Existing')} ${count.existing} · ${tr('失败','Failed')} ${count.failed}`+
    (count.skipped?` · ${tr('未处理','Skipped')} ${count.skipped}`:'')
  batchStatus.hidden=false
  batchStatus.textContent=running?`${tr('收录','Import')} ${done}/${rows.length}`:count.failed?`${tr('失败','Failed')} ${count.failed}`:count.skipped?tr('已停止','Stopped'):tr('收录结果','Results')
  batchStatus.title=summary
  batchStatus.dataset.warning=String(!running&&!!(count.failed||count.skipped))
  if(!running&&modal.open&&$('#arxiv-source'))$('#arxiv-source').oninput()
  if(!modal.open||!$('#batch-list'))return
  $('#batch-summary').textContent=`${status} · ${done}/${rows.length}`
  $('#batch-counts').textContent=summary
  $('#batch-progress').value=done
  $('#batch-note').textContent=running?
    (stopping?tr('等当前论文处理完就停止。','Stopping after the current paper.'):tr('可以关闭弹窗继续浏览。刷新后可在此标签页继续未处理项。','Keep browsing while the import runs. After a reload, resume pending papers in this tab.')):
    (count.skipped?tr('当前请求已结束。可以继续收录未处理的条目。','Import stopped. You can resume the remaining papers.'):tr('点击论文标题即可打开记录。','Click a title to open the record.'))
  if(changed){
    const el=$('#batch-list').children[changed.index]
    el.dataset.state=changed.state
    el.innerHTML=batchRow(changed)
  }
  $('#batch-stop').hidden=!running
  $('#batch-stop').disabled=stopping||!count.waiting
  $('#batch-resume').hidden=running||!count.skipped
  $('#batch-retry').hidden=running||!count.failed
  $('#batch-dismiss').textContent=running?(stopping?tr('后台等待','Hide'):tr('后台继续','Run in background')):tr('完成','Done')
}
function showBatch(){
  rowDialog(tr('批量收录','Batch import'),`
    <div class="batch-stats" role="status"><strong id="batch-summary"></strong><span id="batch-counts"></span></div>
    <progress id="batch-progress" max="${importBatch.rows.length}" aria-label="${tr('批量收录进度','Batch import progress')}"></progress>
    <p id="batch-note" class="muted"></p>
    <ol id="batch-list">${importBatch.rows.map(row=>`<li data-state="${row.state}">${batchRow(row)}</li>`).join('')}</ol>
    <div class="batch-controls">
      <button type="button" class="secondary" id="batch-stop">${tr('停止后续收录','Stop after this paper')}</button>
      <button type="button" class="secondary" id="batch-resume">${tr('继续未处理项','Resume pending')}</button>
      <button type="button" class="secondary" id="batch-retry">${tr('仅重试失败项','Retry failed')}</button>
      <button type="button" class="primary" id="batch-dismiss"></button>
    </div>`,'')
  $('#batch-stop').onclick=()=>{importBatch.stopping=true;batchProgress()}
  $('#batch-retry').onclick=()=>runBatch('failed')
  $('#batch-resume').onclick=()=>runBatch('skipped')
  $('#batch-dismiss').onclick=()=>{
    if(!importBatch.running){
      batchStatus.hidden=true
      try{sessionStorage.removeItem(batchKey)}catch{}
    }
    modal.close()
  }
  $('#dialog-form').onsubmit=e=>e.preventDefault()
  batchProgress()
}
function queueImports(sources){
  if(!importBatch?.running)importBatch={rows:[]}
  if(importBatch.stopping)throw Error(tr('正在停止上一批收录，请稍后再试。','Stopping the previous import. Try again shortly.'))
  const {rows,running}=importBatch
  for(const source of sources)rows.push({source,state:'waiting',index:rows.length})
  if(running)showBatch()
  else runBatch('waiting')
}
async function runBatch(state){
  const job=importBatch
  if(job.running)return
  job.running=true
  job.stopping=false
  for(const row of job.rows)if(row.state===state)row.state='waiting'
  showBatch()
  for(const row of job.rows){
    if(job.stopping)break
    if(row.state!=='waiting')continue
    row.state='running'
    batchProgress(row)
    try{
      const result=await api('/import',{source:row.source})
      row.id=result.id
      row.title=result.title
      row.state=result.created?'created':'existing'
    }catch(e){
      row.state='failed'
      row.error=e.message==='Failed to fetch'?tr('无法连接本地服务，请稍后重试。','Local server unavailable. Try again later.'):e.message
    }
    batchProgress(row)
  }
  for(const row of job.rows)if(row.state==='waiting')row.state='skipped'
  job.running=job.stopping=false
  if(modal.open&&$('#batch-list')){
    $('#batch-list').querySelectorAll('[data-state=waiting]').forEach(el=>{
      el.dataset.state='skipped'
      el.querySelector('.batch-state').textContent=batchLabels.skipped
    })
  }
  batchProgress()
  if(!modal.open)refresh()
}
modal.addEventListener('close',()=>{
  if($('#batch-list')&&!modal.open)refresh()
})
async function openBatchPaper(id){
  const list=$('#batch-list')
  const current=()=>modal.open&&list===$('#batch-list')
  try{
    if(!byId(id))await load(true)
  }catch(e){
    if(current())failure(e)
    return
  }
  if(!current())return
  if(!byId(id))throw Error(tr('未能读取这篇论文，请稍后重试。','Could not load the paper. Try again later.'))
  modal.close()
  go('list',id,{reset:true})
}
function addPaper(source=''){
  if(saving)return toast(tr('正在保存，请稍后再试','Saving. Try again shortly.'))
  rowDialog(tr('添加论文','Add papers'),`
    <label class="field" for="arxiv-source">${tr('文章链接或 arXiv 编号','Article URL or arXiv ID')}</label>
    <textarea class="text" id="arxiv-source" name="source" required rows="3"
      placeholder="${tr('https://arxiv.org/abs/1706.03762 或 1706.03762&#10;多篇可用换行、空格或逗号分隔','https://arxiv.org/abs/1706.03762 or 1706.03762&#10;Separate multiple entries with spaces, commas or newlines')}" autocomplete="off" autocapitalize="off" spellcheck="false">${esc(source)}</textarea>
    <p class="muted import-info">${tr('arXiv 支持批量收录，自动读取元数据并分类。其他网页可粘贴单条链接后填写标题。','Import multiple arXiv papers with automatic metadata and labels. For other sites, paste one URL and enter a title.')}</p>
    ${importBatch?btn('batch-status',importBatch.running?tr('查看当前进度','View progress'):tr('查看上一批结果','Previous results'),'','link'):''}
    ${btn('import-file',icon('file')+`<span>${tr('导入文献文件','Import a bibliography')}<small>BibTeX · RIS · CSV</small></span>`+icon('right'),'','citation-entry')}
    <div class="import-actions">
      ${btn('manual',icon('edit')+tr('手动填写','Enter manually'),'','link')}
      <button class="primary" type="submit">${icon('plus')}${tr('一键收录','Import')}</button>
    </div>`,'')
  const input=$('#arxiv-source'),form=$('#dialog-form'),submit=form.querySelector('[type=submit]')
  const current=()=>modal.open&&form===$('#dialog-form')
  input.oninput=()=>{
    const sources=importSources(input.value),count=sources.length
    const link=count===1&&articleUrl(sources[0])
    submit.innerHTML=link?icon('edit')+(items.some(p=>p.f[11]===link)?tr('打开已有记录','Open existing paper'):tr('填写标题','Enter title')):
      icon('plus')+(importBatch?.running&&count?tr(`加入队列 · ${count} 条`,'Add to queue · '+count):count>1?tr(`批量收录 · ${count} 条`,'Import · '+count):tr('一键收录','Import'))
    $('#error').textContent=''
  }
  input.onkeydown=e=>{
    if(e.key!=='Enter'||e.isComposing||e.shiftKey||input.readOnly)return
    if(!e.ctrlKey&&!e.metaKey&&importSources(input.value).length>1)return
    e.preventDefault()
    form.requestSubmit(submit)
  }
  input.oninput()
  input.focus()
  if(source)input.select()
  submitHandler(async data=>{
    const sources=importSources(data.get('source'))
    if(!sources.length)throw Error(tr('请粘贴 arXiv 链接或编号','Paste an arXiv URL or ID.'))
    if(sources.length===1&&articleUrl(sources[0])){
      const match=items.find(p=>p.f[11]===sources[0])
      if(!match)return edit(null,sources[0])
      modal.close()
      go('list',match.id,{reset:true})
      return toast(tr('库中已有这篇文章，已打开原记录','Opened existing article.'))
    }
    if(sources.length>1||importBatch?.running)return queueImports(sources)
    const [source]=sources
    const manual=form.querySelector('[data-action=manual]')
    $('#error').textContent=''
    input.readOnly=manual.disabled=saving=true
    submit.innerHTML=icon('sync')+tr('正在收录…','Importing…')
    submit.setAttribute('aria-busy','true')
    try{
      const result=await api('/import',{source})
      await load(true)
      if(current()){
        modal.close()
        go('list',result.id,{reset:true})
        toast(result.created?tr('已收录并自动分类','Imported and classified.'):tr('库中已有这篇论文，已打开原记录','Opened existing paper.'))
      }else toast((result.created?tr('已收录 · ','Added · '):tr('库中已有 · ','Already in library · '))+result.title)
    }catch(e){
      if(!current())return toast(e.message)
      input.focus()
      throw e
    }finally{
      input.readOnly=manual.disabled=saving=false
      submit.removeAttribute('aria-busy')
      submit.innerHTML=icon('plus')+tr('一键收录','Import')
    }
  })
}

function edit(p,source=''){
  const f=p?.f||Array(13).fill('')
  if(!p&&/^https?:\/\//i.test(source))f[11]=source
  const fields=['',tr('论文标题','Title'),tr('作者 / 机构','Authors / affiliations'),tr('发表日期','Publication date'),tr('会议 / 状态','Venue / status'),tr('模态','Modality'),tr('方法概述','Method summary'),tr('训练要求','Training requirements'),tr('压缩与效率','Compression and efficiency'),tr('主要基准','Benchmarks'),'',tr('原文链接','Paper URL'),tr('收录批次','Import batch')]
  const presentationField=`<label class="field">${tr('报告形式','Presentation')}<select class="text" name="presentation">
    <option value="auto">${tr('自动识别','Automatic')}</option><option value="oral">◆ Oral</option>
    <option value="spotlight">▲ Spotlight</option><option value="both">Oral + Spotlight</option>
    <option value="none">${tr('不显示标记','Hide badge')}</option></select></label>`
  rowDialog(p?tr('编辑论文信息','Edit paper'):tr('手动添加论文','Add manually'), [1,11,2,5,6,9,3,4,7,8,12].map(i=>`<label class="field">${fields[i]}${i===1?' *':''}<input class="text" name="${i}" value="${esc(f[i])}" ${i===1?'required':''} ${i===11?'type="url" placeholder="https://…"':''} ${i===11&&p?'readonly title="'+tr('链接用于唯一标识论文','This URL identifies the paper.')+'"':''}></label>${i===4?presentationField:''}`).join('')+
  `<label class="field">${tr('论文摘要','Abstract')}<textarea class="text" name="abstract" rows="4" maxlength="32000">${esc(p?.abstract)}</textarea></label>`+
  '<p class="muted">'+tr('链接用于识别论文，保存后固定。修改保存在文献库中，原表保持不变。','Links are permanent after saving. Edits are stored in your library. The source workbook stays unchanged.')+'</p>')
  modal.querySelector('[name=presentation]').value=p?.presentation||'auto'
  if(p)modal.querySelector('.buttons').insertAdjacentHTML('afterbegin',btn('delete',tr('删除论文','Delete paper'),p.id,'link danger'))
  if(!p)modal.querySelector('[name="1"]').focus()
  submitHandler(async data=>{
    const next=f.map((v,i)=>data.has(String(i))?data.get(String(i)).trim():v)
    if(!next[1])throw Error(tr('请输入标题','Enter a title.'))
    const abstract=data.get('abstract').trim()
    const fields={f:next,...(abstract!==(p?.abstract||'')?{abstract}:{})}
    const presentation=data.get('presentation')
    if(presentation!==(p?.presentation||'auto'))fields.presentation=presentation
    if(p)return commit(changes([p],()=>fields),tr('信息已保存','Paper saved.'),true)
    saving=true
    try{
      next[12]=next[12]||'本地添加'
      const id=await api('/save',{new:[next[1],next[11]],changes:fields})
      modal.close()
      await load(true)
      go('list',id,{reset:true})
      toast(tr('论文已收录并自动分类','Paper added and classified.'))
    }finally{saving=false}
  })
}
function editNote(){
  const p=byId(active)
  rowDialog(tr('阅读笔记','Reading notes'),`<p class="muted">${esc(p.f[1])}</p><textarea class="text" name="note" rows="10" placeholder="${tr('输入阅读笔记，可用 #关键词 直接添加标签。','Write notes. Use #keyword to add a tag.')}">${esc(p.note)}</textarea>
    <label class="confirm"><input name="done" type="checkbox" ${p.state==='已读'?'checked':''}>${tr('同时标为已读','Also mark as read')}</label>`)
  modal.querySelector('textarea').focus()
  submitHandler(async data=>{
    const note=data.get('note')
    const tags=[...note.matchAll(/(?:^|\s)#([\p{L}\d_+-]+)/gu)].map(x=>x[1])
    const done=data.has('done')
    await commit(changes([p],()=>({note,...(done?{state:'已读'}:{}),...changeTags(p,without(tags,p.dismissed))})),tr('笔记已保存','Note saved.'),true)
  })
}
const replies=new Map()
function chat(ps=targets(),question=''){
  if(demoMode)return toast(tr('离线演示库不调用 GPT。使用自己的文献库请运行 python3 app.py','GPT is disabled in the demo. Run python3 app.py for your own library.'))
  if(ps.length>12)return toast(tr('一次最多比较 12 篇论文','Compare up to 12 papers at a time.'))
  const history=[]
  rowDialog(tr('问 GPT','Ask GPT'),`<details><summary>${tr('本次选择','Selection')} · ${paperCount(ps.length)}</summary>${ps.map((p,i)=>`<p>[${i+1}] ${esc(p.f[1])}</p>`).join('')}</details>
  <p class="muted">${tr('通过本机 Codex 使用 ChatGPT 订阅。发送选中条目的调研字段、摘要、分类、数据集、关键词和本轮对话，不发送笔记和原文全文。','Uses your ChatGPT subscription through Codex. Sends selected metadata, abstracts, labels, datasets, keywords and this conversation. Excludes notes and full text.')}</p>
  <div id="thread"></div><textarea class="text" name="message" rows="3" required maxlength="6000">${esc(question||(ps.length>1?tr('对比这些论文的方法和基准，哪些差异最值得关注？','Compare the methods and benchmarks in these papers. Which differences matter most?'):tr('这篇论文解决了什么问题？它的主要方法和局限是什么？','What problem does this paper address? What are its main methods and limitations?')))}</textarea>`,
  tr('发送','Send'))
  const input=modal.querySelector('textarea')
  if(!chatEnabled){
    $('#error').textContent=tr('本机未安装 Codex，请先安装并使用 ChatGPT 登录。','Install Codex and sign in using ChatGPT.')
    modal.querySelector('[type=submit]').disabled=true
  }
  const thread=$('#thread'),form=$('#dialog-form')
  input.select()
  submitHandler(async()=>{
    const question=input.value.trim()
    if(!question)return
    const messages=[...history.slice(-10),{role:'user',content:question}]
    $('#error').textContent=''
    input.disabled=true
    const busy=document.createElement('p')
    busy.textContent=tr('GPT 正在阅读所选资料…','GPT is reviewing your selection…')
    thread.appendChild(busy)
    try{
      const key=JSON.stringify([ps.map(p=>[p.id,p.rev]),messages])
      const previous=replies.get(key)
      const cached=previous&&Date.now()-previous.time<180000
      const res=cached?previous.response:await api('/chat',{ids:ps.map(p=>p.id),messages})
      if(!cached){
        const time=Date.now()
        setTimeout(()=>{if(replies.get(key)?.time===time)replies.delete(key)},180001)
        if(replies.size>=8)replies.delete(replies.keys().next().value)
        replies.set(key,{response:res,time})
      }
      if(!modal.open||form!==$('#dialog-form'))return
      history.push(messages[messages.length-1],{role:'assistant',content:res.answer})
      const reply=document.createElement('div')
      reply.className='reply'
      reply.innerHTML=`${cached?'<small>'+tr('复用本页最近的答复','Reused a recent answer on this page')+'</small><br>':''}<b>${esc(question)}</b><p>${esc(res.answer)}</p>`
      const edits=ps.map((p,i)=>{
        const more=without(merge(...res.suggestions.filter(s=>s.id===p.id).map(s=>s.tags)),[...p.tags,...p.dismissed])
        if(!more.length)return null
        reply.innerHTML+=`<p class="muted">[${i+1}] ${esc(more.join(' · '))}</p>`
        return {id:p.id,rev:p.rev,changes:changeTags(p,more)}
      }).filter(Boolean)
      if(edits.length){
        const accept=document.createElement('button')
        accept.type='button';accept.className='secondary';accept.textContent=tr('采纳这些关键词','Accept keywords')
        accept.onclick=()=>commit(edits,tr('已加入 GPT 建议的关键词','GPT keywords added.'),true).catch(failure)
        reply.append(accept)
      }
      thread.append(reply)
      input.value='';input.placeholder=tr('继续提问…','Ask a follow-up…')
      reply.scrollIntoView({block:'nearest'})
    }catch(err){if(form===$('#dialog-form')&&modal.open)throw err}
    finally{busy.remove();input.disabled=false}
  })
}
async function openSettings(){
  const info=await api('/settings')
  const sync=info.syncEnabled?(info.workbook?tr('已开启同步 · 只读原表及文献记录','Sync on · Read-only workbook and edits'):tr('已开启同步 · 仅文献记录','Sync on · Library edits only')):
    info.configured?tr('已配置远端 · 当前暂停同步','Remote configured · Sync paused'):tr('仅保存在本机','Local only')
  rowDialog(tr('文献库设置','Library settings'),`
    <label class="field">${tr('文献库名称','Library name')}
      <input class="text" name="name" maxlength="48" autocomplete="off" placeholder="${tr('我的文献库','My library')}" value="${esc(settings.name)}">
    </label>
    <div class="settings-view">
      <label>${tr('启动页面','Start page')}<select class="text" name="startPage">
        <option value="home">${tr('浏览','Browse')}</option><option value="list">${tr('文献库','Library')}</option><option value="graph">${tr('关系图','Graph')}</option>
      </select></label>
      <label>${tr('默认排序','Default sort')}<select class="text" name="sort">${$('#sort').innerHTML}</select></label>
      <label>${tr('分类与关键词','Topics & keywords')}<select class="text" name="labelLanguage">
        <option value="en">English</option><option value="auto">${tr('跟随界面语言','Match interface')}</option><option value="zh">中文</option>
      </select></label>
    </div>
    <label class="field">${tr('自定义研究方向','Custom topics')}
      <textarea class="text" name="rules" rows="4" placeholder="${tr('信息检索 = retrieval, RAG, 检索&#10;图学习 = graph neural network, GNN','Retrieval = retrieval, RAG&#10;Graph learning = graph neural network, GNN')}" maxlength="4096" spellcheck="false">${esc(settings.rules)}</textarea>
    </label>
    <p class="muted">${tr('每行一个方向，等号后用逗号分隔。标题、摘要、模态、方法、基准或标签命中任一词就会归入该方向。规则对已有和新增论文生效，保留手动分类。','One topic per line. List comma-separated terms after =. Any match in the title, abstract, modality, method, benchmarks or tags adds the topic. Applies to existing and new papers. Manual topics take precedence.')}</p>
    ${demoMode?'<p class="muted">'+tr('演示库使用虚构论文，退出服务后会清空。运行 python3 app.py 可使用自己的文献库。','Demo papers are fictional. Changes are discarded on exit. Run python3 app.py for your own library.')+'</p>':`<details class="settings-location"><summary>${icon(info.syncEnabled?'cloud':'local')}${sync}</summary>
      <p>${tr('个人设置保存在本库的 settings.json，不参与同步。备份时请复制整个目录。','Settings are stored locally in settings.json. Copy this entire folder for backups.')}</p>
      <code>${esc(info.directory)}</code>
      <p>${info.configured?tr('同步目录由 drive.json 指定，记录包含笔记和历史版本。请确认云端目录的共享范围。','drive.json defines the remote folder. Check who can access it. Synced records include notes and edit history.'):
        tr('需要多设备同步时，先配置自己的 rclone 远端，在上方目录创建 drive.json 并重启服务。示例中的文件夹需已存在。','For sync, configure rclone, create drive.json in this directory and restart. The remote folder must already exist.')}</p>
      ${info.configured?'':'<code>{"root":"gdrive:Research/Papers"}</code>'}
    </details>`}`,tr('保存设置','Save settings'))
  modal.querySelector('[name="startPage"]').value=settings.startPage
  modal.querySelector('[name="sort"]').value=settings.sort
  modal.querySelector('[name="labelLanguage"]').value=labelLanguage
  $('#error').textContent=translateError(settingsError)
  submitHandler(async form=>{
    saving=true
    try{
      const values=Object.fromEntries(form)
      // A display preference for this browser. settings.json keeps library settings only.
      setLabelLanguage(values.labelLanguage)
      delete values.labelLanguage
      const saved=await api('/settings',values)
      modal.close()
      $('#sort').value=saved.sort
      await load(true)
      toast(tr('已保存到本机，启动页面下次打开时生效','Saved locally. The start page applies next time.'))
    }finally{saving=false}
  })
}
function help(){
  rowDialog(tr('使用 ArxTerrace','Using ArxTerrace'),`<h3>${tr('按方向浏览，交叉筛选','Browse and filter')}</h3>
  <p>${tr('点「筛选」可以在每个分类内多选。同类选项匹配任一即可，不同分类需要同时满足。例如模型选 LLM 和 VLM，方向选 KV Cache 压缩，即可查看这两类模型的压缩论文。点选列表上方的已选条件可以逐个取消。搜索用空格分隔多个词，点击文献库回到全库。','Select multiple values in Filters. Within each group any value can match. Across groups all conditions apply. For example, select LLM and VLM under Model, then KV cache compression under Topic. Click Library to reset.')}</p>
  <h3>${tr('关联论文','Related papers')}</h3><p>${tr('「方法相似度」可跨领域找相似技术。「研究问题相似度」先匹配任务与模态，例如视频 KV Cache 压缩、LLM KV Cache 压缩和图像分类会分别查找。固定参照论文后，两个选项都以参照论文为准。','By method finds similar techniques across fields. By problem separates tasks and modalities such as video and text KV compression. Pin a reference to use it for both modes.')}</p>
  <h3>${tr('报告形式','Presentations')}</h3><p>${presentationBadges({presentations:presentationTypes})}${tr(' 来自会议记录、明确的标签或手动设置。WS 表示 Workshop。点击「编辑论文信息」可修正，星形按钮单独控制收藏。',' mark conference presentations from metadata, tags or manual edits. WS means workshop. Correct these under Edit paper. Stars are separate.')}</p>
  <h3>${tr('快速分类','Labels and keywords')}</h3><p>${tr('点标签文字筛选论文，再点一次取消筛选。点右侧 × 才会从这篇论文移除标签。收录时自动添加关键词和数据集，移除的词不会再次自动添加。可通过「快速分类」批量追加，或在笔记中用 #关键词 补词。','Click a label to filter, click again to clear. Only × removes a label. Removed keywords are excluded from automatic additions. Use Quick edit or a #keyword in a note to add labels.')}</p>
  <h3>${tr('导入文献文件','Import a bibliography')}</h3><p>${tr('在「添加论文」中选择「导入文献文件」，选择或拖入 BibTeX、RIS 或 CSV 文件。核对查重结果，勾选需要的论文再确认。','Choose Add papers → Import a bibliography. Drop a BibTeX, RIS or CSV file, review duplicates, select new papers and confirm.')}</p>
  <h3>${tr('收录论文','Import papers')}</h3><p>${tr('在页面空白处或「添加论文」中粘贴 arXiv 链接或编号。单篇按回车收录，Shift + 回车换行。多篇用换行、空格或逗号分隔，点「批量收录」或按 Ctrl / ⌘ + 回车提交。相同编号的不同版本只收录一次。收录时可关闭弹窗继续浏览，点顶部进度查看结果、停止后续收录或仅重试失败项。刷新或关闭标签页将中断队列。','Paste arXiv URLs or IDs anywhere outside an input. Press Enter to submit or Shift + Enter for a new line. Separate entries with spaces, commas or newlines. Ctrl / ⌘ + Enter imports the batch. Versions share a record. The progress button lets you pause or retry.')}</p>
  <h3>${tr('GPT 精读','GPT Deep Read')}</h3><p>${tr('点「GPT 精读」会通过本机 Codex 将题名、已有关键词和 PDF 提取文字发送给 ChatGPT，使用订阅额度逐篇总结，最多可选 12 篇。缺少 arXiv 原文时可以选择本地 PDF。长文会标明节选，报告仅保存在本机。新关键词会自动加入文献库并按设置同步，可在当次报告中核对原文依据和撤销。关闭弹窗后会继续处理，刷新网页会中断尚未开始的任务。','Sends titles, existing keywords and extracted PDF text through Codex using your ChatGPT subscription. Select up to 12 papers or choose a PDF. Long papers may be excerpted. Reports stay local. New keywords follow sync settings. Inspect citations and undo additions in the report. Keep the tab open for queued items.')}</p>
  <h3>${tr('快捷键','Shortcuts')}</h3><p>${tr('A 添加　/ 搜索　↑ ↓ 切换论文　C 分类　F 收藏　R 已读　N 笔记　Esc 退出选择','A Add · / Search · ↑ ↓ Select · C Classify · F Star · R Mark read · N Notes · Esc Clear selection')}</p>
  <h3>${tr('本地与同步','Storage and sync')}</h3><p>${tr('原表只读。记录先存本机，开启同步后会自动上传到指定的 Google Drive 文件夹，可能继承父目录的共享权限。服务运行时每三分钟检查一次。','Changes are stored locally. Optional Drive sync checks every three minutes. Files can inherit sharing permissions from the parent folder. Source workbooks stay read-only.')}</p>
  <h3>${tr('对比论文','Compare papers')}</h3><p>${tr('拖动中间分隔线调整详情宽度，双击复原。点「更换参照」选择论文或主题，切换条目时保持固定。勾选多篇可在本地并排查看。参照和布局偏好只在本浏览器生效。','Drag the divider to resize details or double-click to reset. Pin a reference paper or topic for ongoing comparisons. Select several papers to compare them locally. Layout and reference preferences stay in this browser.')}</p>
  <h3>${tr('关系图与问答','Graph and Q&A')}</h3><p>${tr('点击「关键词」组合选择方向、模型、方法、数据集或关键词。多个选项取交集。点连线查看方法或基准差异。线代表本地计算的内容相似度。「问 GPT」在点发送后根据调研字段回答。相同提问在本页内可复用 3 分钟，刷新即清空。','Select keywords to filter graph nodes. All selected terms must match. Click an edge to compare methods and benchmarks. Edges indicate content similarity. Ask GPT sends selected metadata when you click Send. Matching answers are reused for three minutes.')}</p>`,'')
}
function selectPaper(id){
  active=id
  $('#library').classList.add('focus')
  $('#detail').scrollTop=0
  renderList();renderDetail()
}
function check(id,value,shift){
  const ids=visible.map(p=>p.id)
  const a=ids.indexOf(lastCheck),b=ids.indexOf(id)
  const range=a!==-1&&shift?ids.slice(Math.min(a,b),Math.max(a,b)+1):[id]
  for(const key of range)value?chosen.add(key):chosen.delete(key)
  lastCheck=id
  renderList();renderDetail()
}
async function act(action,v,b,e){
  const p=byId(active)
  switch(action){
    case 'language':
      toggleLanguage()
      closeFilterPicker()
      fullNetworks.clear()
      if(lastSyncInfo)showStatus(lastSyncInfo)
      if(importBatch)batchProgress()
      if(readingJob&&!$('#deep-status').hidden)updateReading()
      document.title='ArxTerrace · '+(demoMode?uiText(settings.name):settings.name||uiText('文献库'))
      if(initialized)render()
      return
    case 'home':return go('home')
    case 'all':case 'reset':return go('list','',{reset:true})
    case 'shelf':go('list','',{group:v,reset:true});$('#filter-panel').hidden=false;return renderList()
    case 'reading':return go('list','',{state:'在读'})
    case 'recent':return go('list','',{sort:'recent'})
    case 'favorites':return go('list','',{state:'收藏'})
    case 'highlights':return go('list','',{reset:true,highlights:true})
    case 'open':return go('list',v,{reset:true})
    case 'graph':return go('graph')
    case 'graph-picker':return graphPicker()
    case 'graph-choice':return toggleGraphFacet(graphPrefix(b.dataset.kind)+v)
    case 'graph-clear':return toggleGraphFacet('')
    case 'similarity':
      if(similarity===v)return
      similarity=v
      preference('similarity',v)
      refreshRelations()
      if(e.detail===0)$('#detail [data-action=similarity][aria-pressed=true]').focus({preventScroll:true})
      return
    case 'relations-view':
      relationsOnly=!relationsOnly
      $('#detail').scrollTop=0
      return renderDetail()
    case 'related':return go('graph',v)
    case 'pick-ref':return pickReference()
    case 'ref-paper':return chooseReference({id:v})
    case 'ref-topic':return chooseReference({topic:v,terms:$('#ref-terms').value.trim()})
    case 'ref-reset':return chooseReference({})
    case 'rel-open':
      if(modal.open)modal.close()
      if(visible.some(x=>x.id===v)){selectPaper(v);reveal();return}
      return go('list',v,{reset:true})
    case 'batch-compare':
      if(chosen.size<2)return toast(tr('请再勾选一篇论文进行对比','Select another paper to compare.'))
      return compareLocal(targets())
    case 'compare-pair':return compareLocal([v===reference.id?p:byId(reference.id)||p,byId(v)],reference.topic?'general':similarity)
    case 'focus-edge':return go('graph',p.id,{compare:v,similarity})
    case 'compare-edge':return go('graph',byId(reference.id)?.id||p.id,{compare:v,similarity:reference.topic?'general':similarity})
    case 'compare-chat':{
      const {ref,topic,rows}=comparison(p)
      const ps=ref&&ref!==p?[p,ref]:[p,...rows.slice(0,3).map(r=>r.paper)]
      return chat(ps,topic?tr(`围绕「${topic}」${reference.terms?'（匹配词 · '+reference.terms+'）':''}说明 [1] 和其他工作的联系、差异和证据局限。`,`Using the topic “${topic}” ${reference.terms?'('+reference.terms+') ':''}compare [1] with the other papers. Identify differences and evidence gaps.`):
        similarity==='problem'?tr('以 [1] 为主，比较各篇论文的研究问题、输入模态和任务设定，再说明各自的解决方法和评测差异。','Using [1] as the reference, compare problems, input modalities and task settings, then compare methods and evaluation.'):
        tr('以 [1] 为主，比较关键的技术差异。哪些实验结论可直接比较，哪些证据还不足？','Compare the techniques to [1]. Which results are comparable? Where is evidence missing?'))
    }
    case 'back':$('#library').classList.remove('focus');return
    case 'settings':return openSettings()
    case 'sync':
      if($('#sync').dataset.state==='offline')return openSettings()
      showStatus(await api('/sync',{}));setTimeout(()=>load().catch(failure),1500);return
    case 'filters':$('#filter-panel').hidden=!$('#filter-panel').hidden;return renderList()
    case 'filter-open':return openFilterPicker(b)
    case 'filter-done':return closeFilterPicker(true)
    case 'filter-clear':
      filterPicker.querySelectorAll('input:checked').forEach(input=>input.checked=false)
      setListFilter(filterPicker.dataset.kind,[])
      return focusFilterOptions()
    case 'filter-off':
      toggleListFilter(b.dataset.kind,v)
      if(e.detail===0)filterButton(b.dataset.kind).focus({preventScroll:true})
      return
    case 'stateFilter':state=v;chosen.clear();$('#papers').scrollTop=0;return render()
    case 'select':return chosen.size?check(v,!chosen.has(v),e.shiftKey):selectPaper(v)
    case 'uncheck':check(v,false);if(!chosen.size)$('#library').classList.remove('focus');return
    case 'clear':chosen.clear();lastCheck='';return render()
    case 'manage':return classify('groups')
    case 'classify':return classify(v)
    case 'close':modal.close();return
    case 'auto':return commit(changes([p],()=>({groups:[],models:[],categories:p.suggestedCategories})),tr('已恢复自动分类','Automatic classification restored.'),true)
    case 'filter-facet':{
      const k=b.dataset.kind
      $('#filter-panel').hidden=false
      $('#library').classList.remove('focus')
      toggleListFilter(k,v)
      if(e.detail===0){
        const chip=[...document.querySelectorAll('#detail [data-action=filter-facet]')].find(el=>el.dataset.kind===k&&el.dataset.val===v)
        const target=chip?.offsetWidth?chip:filterButton(k)
        target.focus({preventScroll:true})
      }
      return
    }
    case 'remove':{
      const k=b.dataset.kind
      const next=without(p[k],[b.value])
      if(!next.length&&(k==='groups'||k==='models'))return classify(k)
      return commit(changes([p],()=>({[k]:next})),tr('已移除 ','Removed ')+b.value)
    }
    case 'star':return commit(changes([byId(v)],x=>({star:!x.star})),byId(v).star?tr('已取消收藏','Unstarred'):tr('已收藏','Starred'))
    case 'state':return markRead(v)
    case 'edit':return edit(p)
    case 'example':return addPaper('https://arxiv.org/abs/1706.03762')
    case 'add':return addPaper(isArxiv(query.value)||articleUrl(query.value)?query.value.trim():'')
    case 'import-file':return importFile()
    case 'manual':{
      const sources=importSources($('#arxiv-source').value)
      return edit(null,sources.length===1?sources[0]:'')
    }
    case 'batch-status':return showBatch()
    case 'batch-open':return openBatchPaper(v)
    case 'note':return editNote()
    case 'chat':return chat()
    case 'deep-read':return startReading()
    case 'deep-status':return showReading()
    case 'deep-stop':return stopReading()
    case 'deep-refresh':return retryReading()
    case 'deep-undo':return undoReading()
    case 'deep-copy':return copyReading(b)
    case 'pdf-open':return openPdf(p,'open')
    case 'pdf-reveal':return openPdf(p,'reveal')
    case 'pdf-save':return savePdf(p)
    case 'pdf-replace':return choosePdf(p,true)
    case 'help':return help()
    case 'undo':
      if(undo?.[0]?.restore)return restorePapers(undo)
      if(undo)return commit(undo,tr('已撤销','Undone'),false,false)
      return
    case 'delete':return deletePapers(chosen.size&&!modal.open?targets():[byId(v)].filter(Boolean))
  }
}
function dismissPickerOutside(e){
  if(!filterPicker.hidden&&!e.target.closest('#filter-picker,[data-filter]'))closeFilterPicker()
}
document.addEventListener('focusin',dismissPickerOutside)
document.addEventListener('click',e=>{
  dismissPickerOutside(e)
  const b=e.target.closest('[data-action]')
  if(b)act(b.dataset.action,b.dataset.val,b,e).catch(failure)
  if(e.target.dataset.check)check(e.target.dataset.check,e.target.checked,e.shiftKey)
})
$('#select-all').onchange=e=>{
  chosen=new Set(e.target.checked?visible.map(p=>p.id):[])
  renderList();renderDetail()
}
filterPicker.onchange=e=>{
  if(e.target.type==='checkbox')toggleListFilter(filterPicker.dataset.kind,e.target.value)
}
$('#sort').onchange=()=>{$('#papers').scrollTop=0;active='';render()}
query.oninput=()=>{
  chosen.clear()
  $('#library').classList.remove('focus')
  if(page==='home'){page='list';render()}
  else{$('#papers').scrollTop=0;active='';graphFocus='';graphPair='';render()}
}
document.addEventListener('paste',e=>{
  if(modal.open||saving||e.target.matches('input,textarea,select')||e.target.isContentEditable)return
  const text=e.clipboardData?.getData('text/plain')?.trim()
  if(text&&(articleUrl(text)||importSources(text).some(isArxiv))){e.preventDefault();addPaper(text)}
})
document.addEventListener('keydown',e=>{
  if(modal.open||e.ctrlKey||e.altKey||e.metaKey||e.isComposing)return
  if(!filterPicker.hidden){
    if(e.key==='Escape'){e.preventDefault();closeFilterPicker(true)}
    if(e.key==='Enter'&&e.target.type==='search'){e.preventDefault();closeFilterPicker(true)}
    return
  }
  if(e.target.matches('input:not([type=checkbox]),select,textarea')){
    if(e.key==='Escape')e.target.blur()
    if(e.target===query&&e.key==='Enter'&&page==='list'&&active){e.target.blur();selectPaper(active);reveal()}
    return
  }
  if(e.key==='/'){e.preventDefault();query.focus();query.select();return}
  if(e.key.toLowerCase()==='a'){e.preventDefault();addPaper();return}
  if(page!=='list')return
  if(e.key==='Escape'){chosen.clear();$('#library').classList.remove('focus');render();return}
  if(!active)return
  if(!chosen.size&&['ArrowDown','ArrowUp'].includes(e.key)){
    e.preventDefault()
    const index=visible.findIndex(p=>p.id===active)+(e.key==='ArrowDown'?1:-1)
    if(visible[index]){selectPaper(visible[index].id);reveal()}
  }
  switch(e.key.toLowerCase()){
    case 'c':classify('groups');break
    case 'f':if(!chosen.size)act('star',active).catch(failure);break
    case 'r':if(!chosen.size)markRead('已读').catch(failure);break
    case 'n':if(!chosen.size)editNote();break
  }
})
const divider=$('#divider'),library=$('#library')
function resizeLibrary(value,remember){
  const width=Math.max(29,Math.min(56,Number(value)||38))
  library.style.setProperty('--detail-width',width+'%')
  divider.setAttribute('aria-valuenow',Math.round(width))
  if(remember)preference('detailWidth',width)
}
divider.onpointerdown=e=>{
  if(e.button!==0)return
  divider.setPointerCapture(e.pointerId)
  library.classList.add('resizing')
}
divider.onpointermove=e=>{
  if(!divider.hasPointerCapture(e.pointerId))return
  const rect=library.getBoundingClientRect()
  resizeLibrary((rect.right-e.clientX)*100/rect.width,false)
}
divider.onlostpointercapture=()=>{
  library.classList.remove('resizing')
  resizeLibrary(divider.getAttribute('aria-valuenow'),true)
}
divider.ondblclick=()=>resizeLibrary(38,true)
divider.onkeydown=e=>{
  if(!['ArrowLeft','ArrowRight','Home','End','Enter'].includes(e.key))return
  e.preventDefault()
  const w=Number(divider.getAttribute('aria-valuenow'))
  resizeLibrary(({ArrowLeft:w+2,ArrowRight:w-2,Home:29,End:56,Enter:38})[e.key],true)
}

function refresh(){
  if(document.hidden||saving)return
  load().catch(()=>showStatus({status:'连接中断',syncState:'error'}))
}
function openPageLink(){
  if(location.hash==='#highlights'){
    history.replaceState(null,'',location.pathname+location.search)
    return go('list','',{reset:true,highlights:true})
  }
  if(location.hash==='#import'&&!modal.open){
    history.replaceState(null,'',location.pathname+location.search)
    importFile()
    return
  }
  if(location.hash==='#add'&&!modal.open){
    history.replaceState(null,'',location.pathname+location.search)
    addPaper()
    return
  }
  if(!location.hash.startsWith('#graph?'))return
  const params=new URLSearchParams(location.hash.slice(7))
  const keys=params.getAll('kw').map(fold).map(k=>graphIndex.has(k)?k:'dataset:'+k)
  keys.push(...params.getAll('dataset').map(v=>'dataset:'+fold(v)))
  keys.push(...params.getAll('presentation').map(v=>'presentation:'+fold(v)))
  graphChoices=new Set(keys.filter(k=>graphIndex.has(k)))
  go('graph')
  if(keys.some(k=>!graphIndex.has(k)))toast(tr('部分关键词未在文献库中找到','Some keywords were not found in this library.'))
}
window.addEventListener('hashchange',openPageLink)
load(true).then(openPageLink).catch(e=>{$('#home').textContent=tr('打开文献库失败，请检查本地服务。','Cannot open the library. Check the local service.');failure(e)})
setInterval(refresh,10000)
document.addEventListener('visibilitychange',refresh)
