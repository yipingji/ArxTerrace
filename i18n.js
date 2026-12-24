// Locale affects presentation only. Keep stored values, CSS hooks and filter IDs stable.
'use strict'
let locale = 'zh'
try { if(localStorage.getItem('arxterrace.language')==='en')locale='en' } catch {}
const currentLanguage=()=>locale
const tr=(zh,en)=>locale==='en'?en:zh
// Topics and keywords can be shown in English while the interface stays in Chinese.
// Reading states always follow the interface. Stored values never change.
const labelLanguages=['en','auto','zh']
let labelLanguage='en'
try { const saved=localStorage.getItem('arxterrace.labelLanguage'); if(labelLanguages.includes(saved))labelLanguage=saved } catch {}
const readingStateLabels=new Set(['未读','在读','已读','收藏','全部'])
function setLabelLanguage(value){
  if(!labelLanguages.includes(value))return
  labelLanguage=value
  try{localStorage.setItem('arxterrace.labelLanguage',value)}catch{}
}
const uiLabel=value=>{
  const language=labelLanguage==='auto'||readingStateLabels.has(value)?locale:labelLanguage
  return language==='en'&&Object.hasOwn(labelTranslations,value)?labelTranslations[value]:value
}
const uiText=value=>locale==='en'&&Object.hasOwn(interfaceTranslations,value)?interfaceTranslations[value]:value
const paperCount=n=>tr(n+' 篇论文',n+(n===1?' paper':' papers'))
const labelTranslations={
  '未读':'Unread','在读':'Reading','已读':'Read','收藏':'Starred','全部':'All',
  'KV Cache 压缩':'KV cache compression','量化与低秩':'Quantization & low rank','多模态':'Multimodal',
  '记忆与状态':'Memory & state','智能体':'Agents','训练与分析':'Training & analysis','其他':'Other',
  '视频':'Video','视频理解':'Video understanding','视频生成':'Video generation','图像':'Image','语音':'Speech',
  '纯文本':'Text','视觉语言':'Vision-language','YOCO 相关工作':'Related to YOCO','跨层 KV 共享':'Cross-layer KV sharing',
  '驱逐与剪枝':'Eviction & pruning','合并与聚合':'Merging & aggregation','学习式压缩':'Learned compression',
  '量化与编码':'Quantization & coding','低秩分解':'Low-rank factorization','检索与稀疏注意力':'Retrieval & sparse attention',
  '校准与补偿':'Calibration & compensation','系统与架构':'Systems & architecture','分析与评测':'Analysis & evaluation',
  '训练与引导':'Training & steering','测试时训练':'Test-time training','蒸馏':'Distillation','锚点':'Anchors','残差':'Residuals',
  '密度估计':'Density estimation','多跳问答':'Multi-hop QA','信息回填':'Information recovery',
  '文档检索':'Document retrieval','稀疏检索':'Sparse retrieval','注意力稀释':'Attention dilution',
  '注意力头':'Attention heads','线性探针':'Linear probes','极小极大风险':'Minimax risk','稀疏近似':'Sparse approximation',
  '文档专属 KV':'Document-specific KV','重建':'Reconstruction','注意力匹配':'Attention matching','长推理':'Long reasoning',
  'KL 散度':'KL divergence','语义检索':'Semantic retrieval','分层预算':'Layer-wise budgets','低秩':'Low rank','向量量化':'Vector quantization',
  '稀疏注意力':'Sparse attention','变换编码':'Transform coding','比特分配':'Bit allocation','低比特':'Low bit',
  '推理解码':'Decoding','视觉 token':'Visual tokens','关键帧':'Keyframes','多粒度压缩':'Multi-scale compression',
  '流式视频':'Streaming video','自回归':'Autoregressive','扩散模型':'Diffusion models','冗余度':'Redundancy',
  '池化':'Pooling','查询无关':'Query-independent','查询感知':'Query-aware','分块压缩':'Block compression',
  '跨层复用':'Cross-layer reuse','证据链':'Evidence chain','代理查询':'Proxy queries','观察窗口':'Observation window',
  '聚类':'Clustering','门控':'Gating','动态检索':'Dynamic retrieval','超网络':'Hypernetworks','岭回归':'Ridge regression',
  '长期记忆':'Long-term memory','快权重':'Fast weights','线性注意力':'Linear attention','循环记忆':'Recurrent memory',
  '稀疏寻址':'Sparse addressing','强化学习':'Reinforcement learning','工具调用':'Tool use','多智能体':'Multi-agent',
  '泛化':'Generalization','可解释性':'Interpretability','安全性':'Safety','免训练':'Training-free',
  '量化':'Quantization','剪枝':'Pruning','驱逐':'Eviction','合并':'Merging','压缩':'Compression',
  '检索':'Retrieval','长上下文':'Long context','视频压缩':'Video compression','分类':'Classification',
  'KV 量化':'KV quantization','token 合并':'Token merging','滑动窗口':'Sliding window'
}
const interfaceTranslations={
  '浏览':'Browse','文献库':'Library','关系图':'Graph','搜索论文、作者、关键词…':'Search papers, authors, keywords…',
  '立即同步 Google Drive':'Sync Google Drive now','检查同步':'Checking sync',
  '添加论文 (A) · 可直接粘贴 arXiv 链接':'Add papers (A) · Paste arXiv links',
  '添加论文':'Add papers','文献库设置':'Library settings','使用说明与快捷键':'Help & shortcuts',
  '正在打开文献库…':'Opening library…','返回浏览':'Back to browse','筛选':'Filters','排序方式':'Sort by',
  '默认顺序':'Default order','最近修改':'Last edited','发表时间':'Published','标题 A–Z':'Title A–Z','被引次数':'Citations',
  '已选筛选条件':'Active filters','全选':'Select all','取消多选':'Clear selection','调整详情宽度':'Resize details',
  '拖动调整宽度 · 双击恢复默认':'Drag to resize · Double-click to reset','论文详情':'Paper details',
  '按关键词选择节点':'Filter nodes by keyword','研究方向':'Topics','模型与模态':'Models & modalities',
  '模型 / 模态':'Model / modality','方法':'Method','数据集':'Datasets','报告形式':'Presentation','关键词':'Keywords',
  '方向':'Topic','模型':'Model','等待':'Queued','收录中':'Importing','新增':'Added','已存在':'Existing','失败':'Failed',
  '未处理':'Skipped','仅保存在本机':'Local only','等待同步':'Sync pending','正在同步…':'Syncing…',
  '同步失败，将重试':'Sync failed, retrying','连接中断':'Disconnected','演示库 · 退出清空':'Demo · Temporary',
  '演示库 · 虚构论文':'Demo · Fictional papers','本地添加':'Added locally','演示':'Demo','arXiv 预印本':'arXiv preprint',
  '标题':'Title','分类':'Categories','基准':'Benchmarks','模态':'Modality','训练要求':'Training','摘要':'Abstract',
  'ArxTerrace 首页':'ArxTerrace home'
}

// Capture only the static chrome before library data is rendered. Never translate user text nodes.
const staticUI=[]
for(const el of document.body.querySelectorAll('*')){
  for(const attr of ['placeholder','title','aria-label']){
    const value=el.getAttribute(attr)
    if(value&&Object.hasOwn(interfaceTranslations,value))staticUI.push(()=>el.setAttribute(attr,uiText(value)))
  }
  for(const node of el.childNodes){
    if(node.nodeType!==Node.TEXT_NODE)continue
    const value=node.nodeValue
    if(Object.hasOwn(interfaceTranslations,value))staticUI.push(()=>{node.nodeValue=uiText(value)})
  }
}
function applyLanguage(language){
  locale=language
  document.documentElement.lang=tr('zh-CN','en')
  for(const render of staticUI)render()
  const button=document.getElementById('language')
  button.textContent=tr('EN','中')
  button.title=tr('Switch to English','切换到中文')
  button.setAttribute('aria-label',button.title)
}
function toggleLanguage(){
  applyLanguage(tr('en','zh'))
  try{localStorage.setItem('arxterrace.language',locale)}catch{}
}
applyLanguage(locale)


function labelEnglish(value){
  return Object.hasOwn(labelTranslations,value)?labelTranslations[value]:value
}
const errorTranslations={
  '请选择 BibTeX、RIS 或 CSV 文件':'Choose a BibTeX, RIS or CSV file.',
  '请使用 UTF-8 编码的文献文件':'Export the file as UTF-8 and try again.',
  '文件超过 4 MiB，请拆分后再导入':'Split files larger than 4 MiB.',
  '单个文件最多导入 2000 条，请拆分后再试':'Split the file into groups of up to 2,000 records.',
  'CSV 首行需要包含标题列，例如 Title 或 标题':'The CSV header needs a Title column.',
  '未找到文献，请检查文件格式和内容':'No records found. Check the file format and contents.',
  '请勾选要导入的论文':'Select papers to import.',
  '请检查 DOI':'Check the DOI.',
  '请检查文献库设置':'Check your library settings.',
  '文献库名称最多 48 个字符':'Use up to 48 printable characters for the library name.',
  '请选择打开页面和排序方式':'Select a start page and sort order.',
  '自动分类规则最多 4096 个字符':'Use at most 4,096 characters for topic rules.',
  '最多设置 30 个研究方向':'Use up to 30 custom topics.',
  '请检查标题和论文字段':'Check the paper title and fields.',
  '请填写有效的 http 或 https 链接':'Enter an HTTP or HTTPS URL.',
  '请检查分类和关键词':'Check categories and keywords.',
  '请检查论文摘要，最多 32000 个字符':'Abstracts can be up to 32,000 characters.',
  '无法修改用于识别论文的链接':'The identifying URL cannot be changed.',
  '请选择论文':'Select papers first.',
  '论文已存在':'Paper already exists.',
  '记录已更新，请保留当前编辑内容并刷新后重试':'Record changed. Copy your edits and reload before retrying.',
  '本机存在异常记录，请修复后再编辑':'Fix damaged local records before editing.',
  '批次内存在重复论文':'The batch contains duplicate papers.',
  '修改内容过长，请分批保存':'Too many changes. Save in smaller batches.',
  '上一条收录仍在处理中，请稍后重试':'Another import is running. Try again shortly.',
  '请输入有效的 arXiv 编号或 arxiv.org 上的 abs、pdf、html 链接。':'Enter a valid arXiv ID or abstract, PDF or HTML URL.',
  'arXiv 返回的元数据不完整，无法确认论文信息。':'arXiv returned incomplete metadata.',
  'arXiv 返回的论文编号与请求不符，未采用该条目。':'arXiv returned a different paper ID. Nothing was imported.',
  'arXiv 未找到这篇论文，请检查编号。':'Paper not found on arXiv. Check the ID.',
  'arXiv 请求过于频繁，请稍后重试。':'Too many requests to arXiv. Try again later.',
  'arXiv 摘要页过大，已停止读取。':'The arXiv abstract page is too large.',
  '无法连接 arXiv，请检查网络后重试。':'Cannot reach arXiv. Check your connection.',
  '请选择 1 到 12 篇论文。':'Select 1 to 12 papers.',
  '请开启新一轮提问。':'Start a new conversation.',
  '请检查问题长度和对话格式。':'Check the question length and conversation format.',
  '内容过长，请减少选中论文或开始新对话。':'Select fewer papers or start a new conversation.',
  '未收到完整答复，请缩小范围后重试。':'Incomplete answer. Narrow your request and retry.',
  '演示库不联网。请运行 python3 app.py 使用自己的文献库。':'Offline demo. Run python3 app.py to use your own library.',
  '文献库已切换，请刷新页面后重试':'Library changed. Reload and try again.',
  '无效的请求长度':'Invalid request size.',
  '无效的请求':'Invalid request.',
  '问答服务暂时不可用':'Q&A temporarily unavailable.',
  '收录论文失败，请重试或手动填写论文资料':'Import failed. Retry or enter the paper manually.',
  '无法读取 settings.json，暂时使用默认设置。保存将覆盖原文件。':'Cannot read settings.json. Using defaults. Saving overwrites the file.',
  '本地保存失败，请检查存储空间和权限':'Could not save. Check space and permissions.',
  '本地论文库读取失败':'Failed to read local library.',
  "请选择一篇有效的论文。":"Select a valid paper.",
  "请选择有效的精读语言。":"Choose a supported report language.",
  "已有论文正在精读，请稍后重试。":"Another paper is being analyzed. Please try again later.",
  "论文已更新，请刷新文献库后重试。":"The paper has changed. Refresh your library and try again.",
  "精读期间论文已更新，报告已保存在本机，关键词未写入。请核对后重新精读。":"The paper changed during the analysis. The report was saved locally, but no keywords were added. Check the paper before regenerating.",
  "报告已保存在本机，关键词写入失败，请检查文献库。":"The report was saved locally. Keywords could not be added. Please check your library.",
  "精读失败，请检查本地存储空间和 Codex 登录状态。":"Could not generate the report. Check available disk space and your Codex sign-in.",
  "PDF 未提取到正文，请换用有文字层的版本。":"No text was extracted. Choose a PDF with selectable text.",
  "GPT 没有返回完整的精读报告，请重试。":"GPT returned an incomplete report. Please try again.",
  "GPT 无法确认 PDF 与所选论文一致，请核对题名或重新选择 PDF。":"GPT could not match the PDF to this paper. Check the title or choose a different PDF.",
  "本地精读报告无法读取，请重新精读。":"The saved report could not be opened. Please regenerate it.",
  "本机报告已失效或题名、来源已变更，请核对后点「重新精读」。":"The saved report is unavailable or the title or source has changed. Check the paper before regenerating.",
  "未找到 Codex，请安装并用 ChatGPT 登录。":"Codex was not found. Install Codex and sign in with ChatGPT.",
  "没有可核对的 arXiv 原文，请选择这篇论文的 PDF。":"No verified arXiv source was found. Choose this paper’s PDF.",
  "请上传不超过 32 MiB 的 PDF。":"Choose a PDF of 32 MiB or less.",
  "本机已有这篇论文的 PDF，替换会丢失其中的高亮和批注。":"A local PDF already exists. Replacing it discards its highlights and notes.",
  "本机还没有这篇论文的 PDF。":"There is no local PDF for this paper yet.",
  "没有可下载的 arXiv 原文，请选择这篇论文的 PDF。":"No arXiv source to download. Choose this paper’s PDF.",
  "PDF 两台电脑都改过，另一台的版本已存到 pdfs/conflicts":"A PDF changed on two computers. The other version was kept in pdfs/conflicts.",
  "PDF 同步需要远端支持 MD5、SHA-1 或 SHA-256 校验。":"PDF sync needs a remote that supports MD5, SHA-1 or SHA-256 hashes.",
  "找不到打开 PDF 的程序。":"No app was found to open the PDF.",
  "删除论文时不能同时修改其他内容":"A deletion cannot be combined with other changes.",
  "无效的删除请求":"Invalid delete request.",
  "PDF 保存或打开失败，请检查存储空间和权限。":"Could not save or open the PDF. Check disk space and permissions.",
  "无法读取这个 PDF。":"Could not read this PDF.",
  "PDF 超过 32 MiB，未读取。":"The PDF exceeds the 32 MiB limit.",
  "无法解析 PDF，请检查文件是否完整、加密或损坏。":"Could not parse the PDF. Check if it is incomplete, encrypted or damaged.",
  "未找到可核对的 arXiv PDF 链接。":"No verified arXiv PDF link was found.",
  "arXiv 没有返回 PDF 文件。":"arXiv did not return a PDF.",
  "PDF 下载不完整，请重试。":"The PDF download was incomplete. Please try again.",
  "下载 arXiv PDF 超时，请稍后重试。":"The arXiv PDF download timed out. Please try again later.",
  "无法连接 arXiv 下载 PDF，请检查网络。":"Could not connect to arXiv to download the PDF. Check your connection.",
  "提取 PDF 文字需要 pdftotext。macOS 用 brew install poppler 安装，Debian / Ubuntu 安装 poppler-utils 和 util-linux。":"PDF extraction requires pdftotext. On macOS run brew install poppler; on Debian or Ubuntu install poppler-utils and util-linux.",
  "PDF 提取的文字超过 4 MiB，请选择较短的文件。":"Extracted text exceeds 4 MiB. Choose a shorter PDF.",
  "PDF 提取超时，请检查文件或稍后重试。":"PDF extraction timed out. Check the file or try again later.",
  "PDF 中没有可提取的正文，扫描件需先做文字识别。":"No text could be extracted. Scanned PDFs need OCR first.",
  "正在回答另一个问题，请稍后再试。":"Another request is in progress. Try again later.",
  "请先在本机 Codex 中使用 ChatGPT 账号登录。":"Sign in to Codex on this computer with your ChatGPT account.",
  "Codex 未能完成请求，请检查 ChatGPT 登录、使用额度和网络。":"Codex could not complete the request. Check your ChatGPT sign-in, usage limits and network connection.",
  "Codex 回答超时，请缩小范围后重试。":"Codex timed out. Narrow the request and try again.",
  "本机 Codex 调用失败，请检查安装和登录状态。":"Could not run Codex locally. Check the installation and sign-in.",
  "文献已变更，请重新选择。":"The paper has changed. Please select it again.",
  "返回的报告与所选论文不一致。":"The returned report does not match this paper.",
  "已生成报告，文献列表未刷新。请稍后刷新页面。":"The report was generated, but the library could not refresh. Reload the page later.",
  "读取 PDF 失败，请重新选择。":"Could not read the PDF. Please choose it again.",
  "本地服务连接中断，请重新打开文献库。":"Lost connection to the local server. Reopen the library.",
  "论文已变更，请在详情中核对并移除关键词。":"The paper has changed. Review and remove any unwanted keywords in the paper details."
}
function translateError(message){
  if(locale!=='en'||!message)return message
  if(Object.hasOwn(errorTranslations,message))return errorTranslations[message]
  return uiText(message)
    .replace(/^已同步 (\d\d:\d\d)$/,'Synced $1')
    .replace(/^(\d+) 个记录文件异常$/,'$1 invalid records')
    .replace(/^请检查第 (\d+) 行，格式.*$/,'Check line $1. Use Topic = term, term with up to 20 terms.')
    .replace(/^第 (\d+) 行方向重复，请合并到同一行$/,'Duplicate topic on line $1. Merge the terms.')
    .replace(/^arXiv 请求失败（HTTP (\d+)），请稍后重试。$/,'arXiv request failed (HTTP $1). Retry later.')
}
