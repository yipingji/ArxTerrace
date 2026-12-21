#!/usr/bin/env python3
"""通过标准输入输出为本地 Agent 提供文献检索与可选的追加操作。"""
import argparse
from collections import Counter, deque
import json
import re
import sys
import time

from arxterrace import dataset_names, display_tags, effective_facets, matches, request

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
ID = {"type": "string", "pattern": "^[a-f0-9]{64}$", "description": "检索返回的完整论文 ID"}
REV = {"type": "string", "description": "最近一次读取的 revision，原样传入"}
WORDS = {"type": "array", "minItems": 1, "maxItems": 20,
         "items": {"type": "string", "minLength": 1, "maxLength": 100}}
WRITES = {"append_tags": "tags", "append_categories": "categories"}


def tool(name, description, props, required=()):
    schema = dict(type="object", properties=props, required=list(required), additionalProperties=False)
    return dict(name=name, description=description, inputSchema=schema,
                annotations=dict(readOnlyHint=name not in WRITES, destructiveHint=False,
                                 idempotentHint=True, openWorldHint=False))


def catalog(allow_write):
    tools = [
        tool("search_papers", "按标题、摘要、链接、调研内容、关键词、方向、模型或数据集检索。可叠加筛选。", {
            "query": {"type": "string", "description": "空格分隔的所有词都需命中", "maxLength": 500},
            "group": {"type": "string", "description": "精确匹配研究方向，如 KV Cache 压缩"},
            "model": {"type": "string", "description": "精确匹配模型或模态，如 VLM"},
            "dataset": {"type": "string", "description": "精确匹配数据集全名，如 LongBench v2，忽略大小写"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            "offset": {"type": "integer", "minimum": 0, "default": 0},
        }),
        tool("get_paper", "按完整 ID 查看单篇论文调研记录及已收录的摘要，不含个人笔记或论文全文。", {"id": ID}, ("id",)),
        tool("list_categories", "列出方法分类、研究方向、模型、数据集及各自的论文数。同一维度内可重叠。", {}),
    ]
    if allow_write:
        for name, key in WRITES.items():
            label = "关键词" if key == "tags" else "分类"
            tools.append(tool(name, f"仅追加单篇论文的{label}。先核对论文和版本，保存后可能同步到 Drive。",
                              {"id": ID, "revision": REV, key: WORDS}, ("id", "revision", key)))
    return {t["name"]: t for t in tools}


def categories(p):
    return p.get("categories", p.get("suggestedCategories", []))


def summary(p):
    fields = p["f"]
    groups, models = effective_facets(p)
    tags, datasets = display_tags(p)
    return dict(id=p["id"], revision=p.get("rev", "0"), title=fields[1], authors=fields[2],
                groups=groups, models=models, presentations=p.get("presentations", []),
                date=fields[3], venue=fields[4], url=fields[11], categories=categories(p),
                tags=tags, datasets=datasets, modality=p.get("modality", ""))


def search(items, query="", limit=10, offset=0, group="", model="", dataset=""):
    if not isinstance(query, str) or len(query) > 500:
        raise ValueError("query 需为不超过 500 字的字符串")
    if not all(isinstance(value, str) for value in (group, model, dataset)):
        raise ValueError("group、model 和 dataset 需为字符串")
    if type(limit) is not int or not 1 <= limit <= 50 or type(offset) is not int or offset < 0:
        raise ValueError("limit 需为 1 到 50 的整数，offset 需为非负整数")
    terms = query.casefold().split()
    results = []
    for p in items:
        if matches(p, terms, categories(p), group, model, dataset):
            results.append(p)
    return dict(total=len(results), offset=offset, papers=[summary(p) for p in results[offset:offset + limit]])


def append(p, key, args):
    if args["revision"] != p.get("rev", "0"):
        raise ValueError("记录有更新，请重新读取并核对")
    words = args[key]
    if not isinstance(words, list) or not 1 <= len(words) <= 20:
        raise ValueError("每次需提交 1 至 20 个词")
    existing = categories(p) if key == "categories" else p.get("tags", [])
    seen = {word.casefold() for word in existing}
    blocked = {word.casefold() for word in p.get("dismissed", [])} if key == "tags" else set()
    added = []
    for word in words:
        if not isinstance(word, str) or len(word) > 100 or not word.strip() or not word.isprintable():
            raise ValueError("每个词需为 1 至 100 字的单行可打印文本")
        word = word.strip()
        if word.casefold() in blocked:
            raise ValueError("包含用户已屏蔽的关键词，本次未保存")
        if word.casefold() not in seen:
            added.append(word)
            seen.add(word.casefold())
    if added:
        # Check the revision again atomically inside /save to catch races after /api.
        saved = request("/save", dict(id=p["id"], rev=p.get("rev"), changes={key: existing + added}))
        if saved != p["id"]:
            raise ValueError("无法确认保存结果，请重新读取并核对")
    return dict(id=p["id"], added=added, field=key)


def execute(tool_spec, args):
    schema = tool_spec["inputSchema"]
    if args.keys() - schema["properties"].keys() or set(schema["required"]) - args.keys():
        raise ValueError("缺少必填参数或含不支持的参数，请核对工具定义")
    if "id" in args and (not isinstance(args["id"], str) or not re.fullmatch(ID["pattern"], args["id"])):
        raise ValueError("请使用检索结果的完整论文 ID")
    name = tool_spec["name"]
    items = request("/api")["items"]
    if name == "search_papers":
        return search(items, **args)
    if name == "list_categories":
        def counts(values):
            return [dict(name=c, count=n) for c, n in Counter(values).most_common()]
        names = {}
        datasets = counts(names.setdefault(d.casefold(), d) for p in items for d in dataset_names(p))
        return dict(categories=counts(c for p in items for c in categories(p)),
                    groups=counts(c for p in items for c in effective_facets(p)[0]),
                    models=counts(c for p in items for c in effective_facets(p)[1]),
                    datasets=datasets,
                    uncategorized=sum(not categories(p) for p in items))
    paper = next((p for p in items if p["id"] == args["id"]), None)
    if paper is None:
        raise ValueError("找不到这篇论文，请重新检索")
    if name == "get_paper":
        f = paper["f"]
        return dict(summary(paper), abstract=paper.get("abstract") or "", sources=paper.get("sources", {}),
                    modalityDetail=f[5], method=f[6], training=f[7],
                    reportedEfficiency=f[8], benchmarks=f[9], batch=f[12])
    return append(paper, WRITES[name], args)


def error(code, message):
    return {"error": {"code": code, "message": message}}


class Session:
    def __init__(self, allow_write):
        self.tools = catalog(allow_write)
        self.version = None
        self.ready = False
        self.calls = deque()

    def handle(self, msg):
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            return error(-32600, "请求无效")
        method, params = msg["method"], msg.get("params", {})
        if "id" not in msg:
            if method == "notifications/initialized" and self.version:
                self.ready = True
            return None  # Notifications never perform work or receive a reply.
        if type(msg["id"]) not in (str, int):
            return error(-32600, "请求 ID 无效")
        if not isinstance(params, dict):
            return error(-32602, "params 需为对象")
        if method == "ping":
            return {"result": {}}
        if method == "initialize" and not self.version:
            version = params.get("protocolVersion")
            if not isinstance(version, str):
                return error(-32602, "缺少协议版本")
            self.version = version if version in VERSIONS else VERSIONS[0]
            return {"result": dict(protocolVersion=self.version, capabilities={"tools": {}},
                                   serverInfo=dict(name="arxterrace", title="ArxTerrace", version="1.0.0"))}
        if not self.ready:
            return error(-32002, "请先完成初始化")
        if method == "tools/list":
            specs = list(self.tools.values())
            if self.version == "2024-11-05":
                specs = [{k: v for k, v in t.items() if k != "annotations"} for t in specs]
            return {"result": {"tools": specs}}
        if method != "tools/call":
            return error(-32601, "不支持此方法")
        name, args = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or name not in self.tools or not isinstance(args, dict):
            return error(-32602, "工具不可用或参数格式有误")
        try:
            now = time.monotonic()
            while self.calls and self.calls[0] <= now - 1:
                self.calls.popleft()
            if len(self.calls) >= 20:
                raise ValueError("调用过快，请稍后再试")
            self.calls.append(now)
            data = execute(self.tools[name], args)
            result = dict(content=[dict(type="text", text=json.dumps(data, ensure_ascii=False))])
            if self.version >= "2025-06-18":
                result["structuredContent"] = data
        except ValueError as exc:
            result = dict(isError=True, content=[dict(type="text", text=str(exc))])
        return {"result": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--allow-write", action="store_true", help="允许追加分类和关键词，默认只读")
    session = Session(parser.parse_args().allow_write)
    for raw in sys.stdin.buffer:
        rid = None
        try:
            msg = json.loads(raw.decode("utf-8"))
            if isinstance(msg, dict) and type(msg.get("id")) in (str, int):
                rid = msg["id"]
            body = session.handle(msg)
        except (ValueError, RecursionError):
            body = error(-32700, "JSON 解析失败")
        except Exception:
            body = error(-32603, "服务异常，请核对本地文献库")
        if body is not None:
            response = dict(jsonrpc="2.0", id=rid, **body)
            print(json.dumps(response, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
