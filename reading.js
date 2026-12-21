// Each request owns just one paper and its revision. Switching selection while
// the dialog is closed must never redirect a report or keyword to another paper.
'use strict'
const readingSections={
  problem:['研究问题与贡献','Research question and contributions'],
  method:['核心方法与执行步骤','Method and implementation steps'],
  training:['模型与训练要求','Models and training requirements'],
  experiments:['数据集与实验设计','Datasets and experimental design'],
  results:['结果与消融','Results and ablations'],
  limitations:['局限与适用条件','Limitations and applicability'],
  reproduction:['复现要点','Reproduction notes']
}
const readingStates={
  pending:['等待','Queued'],running:['精读中','Reading'],done:['完成','Done'],
  failed:['失败','Failed'],stopped:['已停止','Stopped']
}
let readingJob

function deepButton(p){
  const label=p?.hasReading?tr('精读报告','Reading report'):tr('GPT 精读','GPT Deep Read')
  return btn('deep-read',icon('sparkle')+label,'','read-action',p?.hasReading?
    tr('打开本机保存的 GPT 精读报告','Open the report saved on this computer'):
    tr('用 ChatGPT 阅读 PDF 文字、总结方法并自动补充关键词','Use ChatGPT to analyze the PDF text, summarize the method and add keywords'))
}

// A local copy is highlighted in the reader's own PDF app, which writes annotations
// into the file. Replacing it is always an explicit choice.
const isMac=/Mac/i.test(navigator.platform||navigator.userAgent)
function pdfButtons(p){
  return p.hasPdf?btn('pdf-open',icon('file')+tr('打开 PDF 高亮','Open PDF to highlight'),'','secondary',
      tr('用本机的 PDF 阅读器打开，高亮和批注直接保存在文件里','Opens in your PDF app. Highlights and notes are saved in the file.')):
    btn('pdf-save',icon('file')+tr('保存 PDF 到本机','Save PDF locally'),'','secondary',
      tr('保存原文副本，之后可以在 PDF 阅读器里高亮','Keep a copy of the paper to highlight in your PDF app'))
}

function pdfLinks(p){
  if(!p.hasPdf)return ''
  return `<p class="pdf-links muted">${tr('本机 PDF','Local PDF')} · ${btn('pdf-reveal',isMac?tr('在 Finder 中显示','Show in Finder'):tr('打开所在文件夹','Show in folder'),'','link')}
    · ${btn('pdf-replace',tr('替换','Replace'),'','link',tr('换成另一份 PDF，会丢失现有高亮','Use another PDF. Existing highlights are lost.'))}</p>`
}

async function openPdf(p,action){
  await api('/pdf',{id:p.id,action})
  if(action==='open')toast(tr('已在 PDF 阅读器中打开。高亮后在阅读器里保存即可。','Opened in your PDF app. Save there after highlighting.'))
}

async function savePdf(p){
  if(!isArxiv(p.f[11]||'')&&!p.sources?.arxiv)return choosePdf(p)
  if(demoMode)return choosePdf(p)
  toast(tr('正在从 arXiv 下载 PDF…','Downloading the PDF from arXiv…'))
  try{
    await api('/pdf',{id:p.id,action:'save'})
  }catch(err){
    if(err.message===translateError('没有可下载的 arXiv 原文，请选择这篇论文的 PDF。'))return choosePdf(p)
    throw err
  }
  await load(true)
  await openPdf(p,'open')
}

function choosePdf(p,replace=false){
  rowDialog(replace?tr('替换本机 PDF','Replace local PDF'):tr('保存 PDF 到本机','Save PDF locally'),
    `<h3 class="deep-title">${esc(p.f[1])}</h3>
    <p>${tr('选择这篇论文的 PDF 文件。保存后可在 PDF 阅读器里高亮，副本只保存在本机。','Choose this paper’s PDF. The copy stays on this computer and opens in your PDF app for highlighting.')}</p>
    ${replace?`<p class="deep-warning">${tr('替换会丢失原文件里的高亮和批注。','Replacing it discards the highlights and notes in the current file.')}</p>`:''}
    <label class="deep-file">${tr('选择 PDF','Choose PDF')}<input type="file" accept=".pdf,application/pdf"></label>`,'')
  $('#dialog-form input[type=file]').onchange=async e=>{
    const file=e.target.files[0]
    if(!file)return
    try{
      await api('/pdf',{id:p.id,action:'save',pdf:await pdfUpload(file),replace})
      modal.close()
      await load(true)
      await openPdf(p,'open')
    }catch(err){failure(err)}
  }
}

function startReading(){
  if(demoMode)return toast(tr('离线演示库不调用 GPT。使用自己的文献库请运行 python3 app.py','GPT is disabled in the offline demo. Run python3 app.py to open your own library.'))
  const papers=targets()
  if(!papers.length)return
  if(papers.length>12)return toast(tr('一次最多精读 12 篇，请减少勾选数量。','Select up to 12 papers at a time.'))
  if(readingJob?.running){
    if(papers.some(p=>!readingJob.rows.some(r=>r.id===p.id)))return toast(tr('上一批精读仍在进行，请稍后再添加。','Wait for the current batch to finish before adding more papers.'))
    readingJob.index=readingJob.rows.findIndex(r=>r.id===papers[0].id)
    return showReading()
  }
  const rows=papers.map(p=>({id:p.id,title:p.f[1],rev:p.rev,state:'pending',cachedOnly:!!p.hasReading}))
  readingJob={rows,index:0,running:true,language:currentLanguage()}
  showReading()
  return runReading(readingJob)
}

function showReading(){
  if(!readingJob)return
  rowDialog(tr('GPT 精读','GPT Deep Read'),'<div id="deep-controls"></div><div id="deep-content"></div>','')
  $('#deep-status').hidden=true
  updateReading()
}

function stopReading(){
  for(const row of readingJob.rows)if(row.state==='pending')row.state='stopped'
  updateReading()
}

function retryReading(file){
  const job=readingJob,row=job.rows[job.index]
  if(job.running)return
  const p=byId(row.id)
  if(!p)return failure(Error(translateError('文献已变更，请重新选择。')))
  Object.assign(row,{title:p.f[1],rev:p.rev,state:'pending',error:'',result:null,cachedOnly:false})
  job.running=true
  job.language=currentLanguage()
  $('#error').textContent=''
  return runReading(job,file,true)
}

function pdfUpload(file){
  if(file.size>32*1024*1024)throw Error('请上传不超过 32 MiB 的 PDF。')
  return new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onload=()=>resolve(reader.result.split(',')[1])
    reader.onerror=()=>reject(Error('读取 PDF 失败，请重新选择。'))
    reader.readAsDataURL(file)
  })
}

async function runReading(job,file,refresh=false){
  for(const row of job.rows){
    if(row.state!=='pending')continue
    row.state='running'
    updateReading()
    try{
      const body={id:row.id,rev:row.rev,refresh,cachedOnly:row.cachedOnly,language:job.language}
      if(file)body.pdf=await pdfUpload(file)
      const report=await api('/deep-read',body)
      if(report.id!==row.id)throw Error('返回的报告与所选论文不一致。')
      row.result=report
      row.state='done'
      if(!report.cached){
        try{
          await load(true)
          row.savedRev=byId(row.id)?.rev
        }catch{report.warning='已生成报告，文献列表未刷新。请稍后刷新页面。'}
      }
    }catch(err){
      row.state='failed'
      row.error=err.message==='Failed to fetch'?'本地服务连接中断，请重新打开文献库。':err.message
    }
    updateReading()
  }
  job.running=false
  updateReading()
}

function readingError(message){
  const http=message.match(/^arXiv PDF 下载失败（HTTP (\d+)）。$/)
  return http?tr(message,`arXiv PDF download failed (HTTP ${http[1]}).`):translateError(message)
}

function updateReading(){
  const {rows,index,running}=readingJob
  const row=rows[index]
  const pending=rows.some(r=>r.state==='pending')
  const completed=rows.filter(r=>r.state==='done').length
  const status=$('#deep-status')
  const count=`${completed}/${rows.length}`
  status.textContent=running?`${tr('精读中','Reading')} · ${count}`:
    completed===rows.length?tr('查看精读报告','View report'):tr(`精读完成 ${count} · 查看详情`,`${count} complete · View details`)
  if(!modal.open||!$('#deep-content')){
    status.hidden=false
    return
  }
  const choices=rows.map((r,i)=>`<option value="${i}" ${i===index?'selected':''}>${i+1} · ${tr(...readingStates[r.state])} · ${esc(r.title)}</option>`).join('')
  $('#deep-controls').innerHTML=rows.length===1?'':`<div class="deep-nav">
    <select aria-label="${tr('切换精读论文','Switch papers')}" class="text">${choices}</select>
    ${pending?btn('deep-stop',tr('停止排队','Stop queue'),'','link',tr('当前论文会继续精读','The current paper will finish processing')):''}</div>`
  const selector=$('#deep-controls select')
  if(selector)selector.onchange=()=>{
    readingJob.index=Number(selector.value)
    modal.scrollTop=0
    updateReading()
  }
  const content=$('#deep-content')
  const key=currentLanguage()+'-'+index+'-'+row.state+'-'+running+'-'+row.result?.added.length
  if(content.dataset.key===key)return
  content.dataset.key=key
  const title=`<h3 class="deep-title">${esc(row.title)}</h3>`
  if(row.result){
    content.innerHTML=title+readingResult(row.result,running)
  }else if(row.error||row.state==='stopped'){
    content.innerHTML=title+`<p class="deep-warning">${esc(row.error?readingError(row.error):tr('已停止排队。','Queue stopped.'))}</p>
      <p class="muted">${tr('本次没有新增关键词。','No keywords were added.')}${running?tr('本批完成后可以单独重试。',' You can retry this paper when the batch finishes.'):''}</p>`
  }else if(row.cachedOnly){
    content.innerHTML=title+`<p role="status">${tr('正在打开本机报告…','Opening the saved report…')}</p>`
  }else{
    content.innerHTML=title+`<div role="status" class="deep-busy">${icon('sync')}${row.state==='pending'?tr('等待前一篇完成','Waiting for the previous paper'):tr('正在读取 PDF 并生成精读报告…','Reading the PDF and preparing your report…')}</div>
      <p class="muted">${tr('通过本机 Codex 使用 ChatGPT 订阅，发送所选论文的标题、已有关键词和提取的正文。报告仅保存在本机，带原文证据的新词会自动加入文献库。','Codex uses your ChatGPT subscription to send the title, existing keywords and extracted text for each selected paper. Reports stay on this computer. Keywords with supporting quotes are added to the library automatically.')}</p>
      <p>${tr('可关闭此窗口继续浏览，保持页面打开即可。','You can close this dialog and keep browsing. Leave the tab open.')}</p>`
  }
  if(!running){
    const regenerate=row.result||row.cachedOnly
    const upload=row.result?.manual?tr('重新选择 PDF 生成中文报告','Choose PDF again for an English report'):tr('选择本文 PDF 精读','Choose this paper’s PDF')
    content.insertAdjacentHTML('beforeend',`<div class="action-row deep-tools">
      ${row.result?.manual?'':btn('deep-refresh',regenerate?tr('重新精读（中文）','Regenerate in English'):tr('重试','Retry'),'','secondary',tr('再次调用 ChatGPT','Run ChatGPT again'))}
      <label class="deep-file">${upload}<input type="file" accept=".pdf,application/pdf"></label>
      </div><small>${tr('请核对文件与标题一致。只提取文字，不保存 PDF。','Check that the PDF matches the title. Only the text is extracted. The PDF is not saved.')}</small>`)
    $('#deep-content input[type=file]').onchange=e=>{
      const file=e.target.files[0]
      if(file)retryReading(file).catch(failure)
    }
  }
}

function readingResult(r,running){
  const source=r.localCopy?tr('本机保存的 PDF','Saved local PDF'):r.manual?tr('本地 PDF','Local PDF'):'arXiv PDF'
  const language=r.language==='en'?'en':'zh'
  const reportLanguage=language==='en'?tr('英文报告','English report'):tr('中文报告','Chinese report')
  const coverage=tr(`已读 ${r.pagesRead}/${r.pageCount} 页文字`,`Text from ${r.pagesRead}/${r.pageCount} pages`)
  const date=new Date(r.created).toLocaleDateString(tr('zh-CN','en'))
  const pageLink=n=>{
    const label=tr(`第 ${n} 页`,`p. ${n}`)
    return r.manual?`<small>${label}</small>`:
      `<a class="read-page" target="_blank" rel="noopener noreferrer" href="${esc(r.source)}#page=${n}">${label}</a>`
  }
  const cited=text=>esc(text).replace(/\[p\.(\d+)\]/g,(_,n)=>pageLink(n))
  const evidence=r.keywords.map(k=>`<div><b>${esc(k.tag)}</b> ${pageLink(k.page)}<p>${esc(k.quote)}</p></div>`).join('')
  return `<p class="deep-meta">${source} · ${coverage} · ${reportLanguage} · ${r.cached?tr('本机报告','Saved report'):tr('已保存到本机','Saved locally')} · ${esc(date)}</p>
    ${r.partial?`<p class="deep-warning">${tr('长文已节选，报告仅依据所选页的部分文字。','This long paper was sampled. The report covers only excerpts from the selected pages.')}</p>`:''}
    ${r.warning?`<p class="deep-warning">${esc(readingError(r.warning))}</p>`:''}
    <div class="deep-summary" lang="${language}">${cited(r.sections.summary)}</div>
    ${r.added.length?`<div class="deep-added"><b>${tr('新增关键词','New keywords')}</b>${r.added.map(tag=>`<span>${esc(tag)}</span>`).join('')}
      ${btn('deep-undo',tr('撤销新增','Undo additions'),'','link')}</div>`:
      `<p class="muted">${r.cached?tr('复用已保存的报告，没有再次添加关键词。','Opened the saved report. Keywords are unchanged.'):tr('本次未新增关键词。','No new keywords were added.')}</p>`}
    ${evidence?`<details class="record deep-evidence"><summary>${tr(`关键词原文依据 · ${r.keywords.length} 条`,`Keyword evidence · ${r.keywords.length}`)}</summary>${evidence}</details>`:''}
    ${Object.entries(readingSections).map(([key,label])=>`<section class="deep-section"><h3>${tr(...label)}</h3><p lang="${language}">${cited(r.sections[key])}</p></section>`).join('')}
    <details class="record"><summary>${tr('查看精读提示词','View reading prompt')}</summary>
      ${btn('deep-copy',tr('复制提示词','Copy prompt'),'','link')}<p class="deep-instructions" lang="${language}">${esc(r.instructions)}</p></details>
    ${running&&readingJob.rows.length>1?`<small>${tr('其他论文正在处理，可在上方切换。','Other papers are being processed. Switch papers above.')}</small>`:''}`
}

async function undoReading(){
  const job=readingJob,row=job.rows[job.index],p=byId(row.id)
  if(saving||!row.result?.added.length)return
  if(!p||p.rev!==row.savedRev)throw Error(translateError('论文已变更，请在详情中核对并移除关键词。'))
  await commit(changes([p],()=>({tags:without(p.tags,row.result.added),dismissed:p.dismissed})),tr('已撤销精读新增的关键词','Removed the keywords added by GPT'),false,false)
  row.result.added=[]
  if(job===readingJob)updateReading()
}

async function copyReading(b){
  const row=readingJob.rows[readingJob.index]
  await navigator.clipboard.writeText([row.title,row.result.manual?'':row.result.source,row.result.instructions].filter(Boolean).join('\n\n'))
  b.textContent=tr('已复制','Copied')
}
document.addEventListener('DOMContentLoaded',()=>{
  $('#modal').addEventListener('close',()=>{
    if($('#deep-content')&&readingJob?.running)updateReading()
  })
})
