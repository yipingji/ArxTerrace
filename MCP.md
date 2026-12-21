# 让本地 Agent 使用 ArxTerrace

`mcp_server.py` 默认只读，用 Python 3 标准库运行。先启动文献库，再让支持 MCP stdio 的客户端拉起脚本。它复用 `arxterrace.py` 的本地 HTTP 接口，默认连接 `127.0.0.1:18744`。自定义端口时，在客户端给这个脚本设置相同的 `ARXTERRACE_PORT`。

## 接入 Codex

下面的配置仅作示例。用 [Codex 的 MCP 设置](https://developers.openai.com/codex/mcp/) 注册本地命令，或者在受信任项目的 `.codex/config.toml` 中加入以下配置，再重启客户端。移动项目后需调整脚本路径。

```toml
[mcp_servers.arxterrace]
command = "/usr/bin/python3"
args = ["/absolute/path/to/ArxTerrace/mcp_server.py"]
```

若明确允许 Agent 追加关键词和分类，将上面的 `args` 一行改为下方内容，重启客户端。删除该参数并重启即可恢复只读。

```toml
args = ["/absolute/path/to/ArxTerrace/mcp_server.py", "--allow-write"]
```

建议在客户端保留对写入的审批。启动参数只控制此 MCP 进程能提供哪些工具，无法限制有终端或本地 HTTP 访问权的其他进程。文献库开启同步时，追加内容会随本机记录同步到 Google Drive。

## 工作流程

可以对 Agent 说「找出与 RULER 和量化都相关的论文，比较它们自报的效率，附上原文链接」。Agent 能访问调研表信息，无法通过这些工具下载或阅读 PDF 全文。查询结果会交给所选 Agent，使用在线模型前请确认可向其提供这些资料。

| 工具 | 参数示例或说明 | 用途 |
|---|---|---|
| `search_papers` | `{"query":"量化","model":"LLM","dataset":"RULER","limit":10,"offset":0}` | 可叠加 `group`、`model` 和 `dataset` 精确筛选。所有检索词都需匹配，留空可列全部，每页最多 50 篇。 |
| `get_paper` | `{"id":"完整论文ID"}` | 返回单篇调研信息、摘要、关键词、数据集及版本。已核实的出处和 PDF 页码在可选的 `sources` 字段中。缺少摘要时 `abstract` 为空字符串。 |
| `list_categories` | `{}` | 统计研究方向、模型、方法分类、数据集和未分类篇数。每个数据集按论文去重计数。 |
| `append_tags` | `{"id":"完整论文ID","revision":"读取时的版本","tags":["蒸馏","注意力校准"]}` | 需允许写入。仅追加关键词，遇到已屏蔽词时整次拒绝。 |
| `append_categories` | `{"id":"完整论文ID","revision":"读取时的版本","categories":["量化"]}` | 需允许写入。保留现有分类，包括界面正在使用的自动分类。 |

本地文献库将数据集作为标签的子集。MCP 返回结果中的 `datasets` 列出数据集，`tags` 只列其余关键词。同名标签只在数据集里显示一次。追加时仍按全部标签去重，关键词和数据集共用屏蔽列表。

普通检索 `{"query":"LongBench"}` 可匹配调研表内容、摘要、关键词和数据集中的片段。用 `{"dataset":"LongBench"}` 只查数据集全名，忽略大小写，排除仅使用 LongBench v2 的论文。可先查看 `list_categories` 返回的 `datasets` 及对应的 `name` 和 `count`。

在本机命令行也可用 `python3 arxterrace.py search --dataset "LongBench v2" --model LLM`，结果分列显示关键词和数据集。

MCP 读取和检索均排除个人笔记、收藏和阅读状态。已保存的关键词、分类和数据集会出现在查询结果中。MCP 写入只能追加单篇的关键词或分类，保留原有词，忽略大小写去重。每次 1 至 20 个词，每词最多 100 个字符。

追加时须将检索或详情返回的完整 `id`、`revision` 原样传入。版本号是不透明字符串，不能根据时间、论文版本或操作次数自行推算。同一篇连续追加时，每次成功写入后先用 `get_paper` 获取新版本。如遇冲突，应重新读取、核对变化后再提交。手动或其他设备的编辑可能改变版本。

## 从命令行收录 arXiv 论文

先启动本地文献库，在项目目录执行 `python3 arxterrace.py add 1706.03762` 或 `python3 arxterrace.py add https://arxiv.org/abs/1706.03762`。这两条命令指向同一篇论文。收录时会查重，显示「已收录」或「已存在」，并列出标题及完整 ID。若请求超时，请先用 `python3 arxterrace.py search 1706.03762` 核对收录状态。

命令行和 MCP 都能检索已保存的摘要。Agent 先调用 `search_papers` 定位论文，再把完整 ID 传给 `get_paper` 阅读摘要。MCP 不提供收录工具，启用 `--allow-write` 也只允许追加关键词和分类。

## 只读自检

在项目目录运行以下命令。服务按 [MCP 初始化流程](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) 握手，用 [stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) 接收每行一条的 JSON-RPC 消息。该命令会请求[工具列表](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)并查询第一篇论文，关闭输入后进程自动退出。

```sh
python3 mcp_server.py <<'JSON'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"smoke-test","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"search_papers","arguments":{"limit":1}}}
JSON
```

要验证读写及冲突处理，运行 `python3 -m unittest discover -s tests -p test_mcp.py -v`。测试使用临时目录、随机本机端口和隔离服务，关闭 Drive 同步。
