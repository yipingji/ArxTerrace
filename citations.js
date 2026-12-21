// Parse an export on the local server. Keep only this dialog's selection in memory.
'use strict'
function importFile(){
  if(saving)return toast(tr('正在保存，请稍后再试','Saving. Try again shortly.'))
  const submitText=tr('导入所选','Import selected')
  const template='Title,Author,Year,Venue,DOI,URL,arXiv,Abstract,Keywords\r\n'
  rowDialog(tr('导入文献文件','Import a bibliography'),`
    <div class="citation-drop">
      <input type="file" hidden id="citation-file" accept=".bib,.bibtex,.ris,.csv">
      <button type="button" id="citation-choose">
        ${icon('file')}<span><b>${tr('选择文件或拖放到这里','Choose a file or drop it here')}</b>
        <small>BibTeX · RIS · CSV &nbsp; / &nbsp; UTF-8 · 4 MiB · ${tr('最多 2,000 条','up to 2,000 records')}</small></span>
      </button>
    </div>
    <div class="citation-help">
      <span>${tr('支持 Zotero、EndNote 等工具导出的文献。','Use an export from Zotero, EndNote or another reference manager.')}</span>
      <a class="link" download="ArxTerrace.csv" href="data:text/csv;charset=utf-8,%EF%BB%BF${encodeURIComponent(template)}">${tr('下载 CSV 模板','CSV template')}</a>
    </div>
    <div id="citation-summary" role="status"></div>
    <section id="citation-preview" hidden>
      <label class="citation-selection"><input id="citation-all" type="checkbox"><span></span></label>
      <ol id="citation-list"></ol>
    </section>
    <p class="muted import-info">${tr('在本机预览，确认后仅新增勾选的论文。保留摘要和关键词，跳过笔记和附件。','Preview locally. Only selected new papers are saved, including abstracts and tags. Notes and attachments are skipped.')}</p>
    <small id="citation-storage"></small>`,submitText)
  const form=$('#dialog-form'),fileInput=$('#citation-file'),choose=$('#citation-choose')
  const list=$('#citation-list'),preview=$('#citation-preview'),summary=$('#citation-summary')
  const all=$('#citation-all'),submit=form.querySelector('[type=submit]'),storage=$('#citation-storage')
  const current=()=>modal.open&&form===$('#dialog-form')
  let payload,version=0
  const labels={
    new:tr('可导入','New'),existing:tr('库中已有','In library'),duplicate:tr('文件内重复','Duplicate'),
    invalid:tr('无效','Invalid')
  }
  const errors={
    title:tr('缺少标题','Missing title'),length:tr('字段过长','Field too long'),
    malformed:tr('格式异常或非文献条目','Malformed or non-paper record')
  }
  function renderRow(row,i){
    const selectable=row.state==='new'
    const title=row.title||tr('第 '+(i+1)+' 条','Record '+(i+1))
    const details=errors[row.error]||[row.authors,row.date,row.venue,row.doi||row.url].filter(Boolean).join(' · ')
    const tags=row.tags||[]
    return `<li data-state="${row.state}"><label>
        ${selectable?`<input name="citation" type="checkbox" value="${i}" checked>`:icon('file')}
        <span><b>${esc(title)}</b>${details?`<small>${esc(details)}</small>`:''}
          ${tags.length?`<small class="citation-tags">${esc(tags.join(' · '))}</small>`:''}
        </span><span class="batch-state">${labels[row.state]}</span>
      </label></li>`
  }
  function update(){
    const total=list.querySelectorAll('input').length
    const n=list.querySelectorAll('input:checked').length
    all.checked=total>0&&n===total
    all.indeterminate=n>0&&n<total
    all.parentElement.hidden=!total
    all.nextElementSibling.textContent=tr(`已选 ${n} / ${total} 篇新论文`,`${n} of ${total} new papers selected`)
    submit.disabled=!n||saving
    submit.textContent=submitText+(n?' · '+n:'')
  }
  async function pick(file){
    if(!file||saving)return
    const token=++version
    payload=null
    list.replaceChildren()
    preview.hidden=true
    update()
    storage.textContent=''
    $('#error').textContent=''
    summary.textContent=tr('正在读取并查重…','Checking for duplicates…')
    choose.querySelector('b').textContent=file.name
    try{
      const ext=/\.(bib(?:tex)?|ris|csv)$/i.exec(file.name)?.[1].toLowerCase()
      if(!ext)throw Error(tr('请选择 BibTeX、RIS 或 CSV 文件','Choose a BibTeX, RIS or CSV file.'))
      if(file.size>4*1024*1024)throw Error(tr('文件超过 4 MiB，请拆分后再导入','Split files larger than 4 MiB.'))
      let text
      try{text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())}
      catch{throw Error(tr('请使用 UTF-8 编码的文献文件','Export the file as UTF-8 and try again.'))}
      if(!current()||token!==version)return
      const body={format:ext==='bibtex'?'bib':ext,text}
      const {rows,syncEnabled}=await api('/import-file',body)
      if(!current()||token!==version)return
      payload=body
      const counts={new:0,existing:0,duplicate:0,invalid:0}
      for(const row of rows)counts[row.state]++
      summary.textContent=Object.entries(counts).filter(([,n])=>n).map(([k,n])=>labels[k]+' '+n).join('  ·  ')
      storage.textContent=demoMode?tr('演示库关闭后清空。','Changes are temporary in this demo.'):
        syncEnabled?tr('已开启 Google Drive 同步，确认导入后会同步新增记录。','Google Drive sync is on. New records will sync after import.'):''
      list.innerHTML=rows.map(renderRow).join('')
      list.scrollTop=0
      preview.hidden=false
      update()
    }catch(error){
      if(current()&&token===version){summary.textContent='';failure(error)}
    }
  }
  choose.onclick=()=>fileInput.click()
  fileInput.onchange=()=>{pick(fileInput.files[0]);fileInput.value=''}
  choose.ondragover=e=>{e.preventDefault();choose.classList.add('over')}
  choose.ondragleave=()=>choose.classList.remove('over')
  choose.ondrop=e=>{
    e.preventDefault()
    choose.classList.remove('over')
    if(e.dataTransfer.files.length!==1)return failure(Error(tr('每次请选择一个文件','Choose one file at a time.')))
    pick(e.dataTransfer.files[0])
  }
  all.onchange=()=>{for(const input of list.querySelectorAll('input'))input.checked=all.checked;update()}
  list.onchange=update
  update()
  choose.focus()
  form.onsubmit=async e=>{
    e.preventDefault()
    if(saving||!payload||submit.disabled)return
    const selected=new FormData(form).getAll('citation').map(Number)
    choose.disabled=submit.disabled=saving=true
    form.querySelectorAll('input').forEach(el=>el.disabled=true)
    submit.textContent=tr('正在导入…','Importing…')
    $('#error').textContent=''
    try{
      const {ids,skipped}=await api('/import-file',{...payload,selected})
      if(current())modal.close()
      const msg=tr(`已导入 ${ids.length} 篇论文`,`Imported ${paperCount(ids.length)}`)+
        (skipped?tr(` · 另有 ${skipped} 篇已存在`,` · ${skipped} already in library`):'')
      try{await load(true)}
      catch{return toast(msg+tr('，请刷新文献库',' · Reload your library'))}
      if(!modal.open&&ids.length)go('list',ids[0],{reset:true,sort:'recent'})
      toast(msg)
    }catch(error){
      if(current())failure(error)
      else toast(error.message)
    }finally{
      saving=choose.disabled=false
      form.querySelectorAll('input').forEach(el=>el.disabled=false)
      update()
    }
  }
}
