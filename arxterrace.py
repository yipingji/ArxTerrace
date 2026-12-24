#!/usr/bin/env python3
"""ArxTerrace · 在本地文献库中收录 arXiv 论文、检索文献、追加关键词和补全发表会议。"""

import argparse
import json
import os
import re
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener


def request(path, payload=None):
    port = os.environ.get("ARXTERRACE_PORT", "18744")
    if not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError("ARXTERRACE_PORT 应为 1 到 65535 之间的端口号")
    origin = f"http://127.0.0.1:{int(port)}"
    req = Request(origin + path)
    if payload is not None:
        req.data = json.dumps(payload, ensure_ascii=False).encode()
        req.add_header("Origin", origin)
        req.add_header("Content-Type", "application/json")
    try:
        # 本地的笔记与标签不经过系统代理。
        timeout = {"/import": 35, "/venue": 60, "/citations": 900}.get(path, 10)
        with build_opener(ProxyHandler({})).open(req, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            detail = json.load(exc)
        except ValueError:
            detail = exc.reason
        raise ValueError(f"服务返回 {exc.code}，{detail}") from exc
    except OSError as exc:
        if path == "/import" and isinstance(getattr(exc, "reason", exc), TimeoutError):
            raise ValueError("收录请求超时，请先检索论文编号，确认是否已保存") from exc
        raise ValueError(f"无法连接本地文献库，请检查服务及端口 {port}") from exc
    except ValueError as exc:
        raise ValueError("本地服务响应异常，请确认端口是否正确") from exc


def add_paper(source):
    source = source.strip()
    if not source:
        raise ValueError("请提供 arXiv 链接或编号")
    result = request("/import", {"source": source})
    if (not isinstance(result, dict) or not isinstance(result.get("created"), bool)
            or not isinstance(result.get("id"), str) or not re.fullmatch(r"[a-f0-9]{64}", result["id"])
            or not isinstance(result.get("title"), str) or not result["title"].strip()):
        raise ValueError("无法确认收录结果，请检索论文编号核对")
    status = "已收录" if result["created"] else "已存在，未重复收录"
    print(status, result["title"], result["id"], sep="\t", flush=True)
    return result["created"]


def add_papers(sources):
    entries = [line.strip() for source in sources for line in source.splitlines() if line.strip()]
    if not entries:
        raise ValueError("请提供 arXiv 链接或编号")
    if len(entries) == 1:
        add_paper(entries[0])
        return 0

    created = duplicates = failed = 0
    for source in entries:
        try:
            if add_paper(source):
                created += 1
            else:
                duplicates += 1
        except ValueError as exc:
            failed += 1
            print("收录失败", source, exc, sep="\t", file=sys.stderr)
    print(f"批量收录完成，新增 {created} 篇，重复 {duplicates} 篇，失败 {failed} 篇。")
    return 1 if failed else 0


def effective_facets(p):
    groups = p.get("groups") or p.get("autoGroups", [])
    models = p.get("models") or p.get("autoModels", [])
    return groups, models


def dataset_names(p):
    names = {}
    for value in p.get("datasets", []):
        name = value.strip()
        if name:
            names.setdefault(name.casefold(), name)
    return list(names.values())


def display_tags(p):
    """Split the API's complete tag list only for display. Writers need the full list."""
    datasets = dataset_names(p)
    names = {name.casefold() for name in datasets}
    return [t for t in p.get("tags", []) if t.strip().casefold() not in names], datasets


def matches(p, terms, fields, group="", model="", dataset=""):
    groups, models = effective_facets(p)
    datasets = dataset_names(p)
    model_names = {name.casefold() for name in models}
    if group and group.casefold() not in {name.casefold() for name in groups}:
        return False
    if model and model.casefold() not in model_names:
        return False
    if dataset and dataset.strip().casefold() not in {name.casefold() for name in datasets}:
        return False
    # Column K is project-specific. Preserve matches in titles, tags and all other fields.
    source = p.get("sources", {})
    venues = [source.get(m.lower() + "Venue", "") for m in p.get("presentations", [])]
    text = "\n".join([p["id"], *p["f"][:10], *p["f"][11:], *fields, *groups, *models, *venues,
                      *p.get("tags", []), *datasets, p.get("abstract") or "",
                      source.get("title", ""), source.get("authors", ""), source.get("arxiv", ""),
                      source.get("doi", "")]).casefold()
    # Substring matching would count VLLM, vLLM and MLLM as LLM.
    marks = {m.casefold() for m in p.get("presentations", [])}
    def match(term):
        if term in ("llm", "vlm"):
            return term in model_names
        if term in ("oral", "spotlight", "口头报告", "聚光灯报告"):
            return {"口头报告": "oral", "聚光灯报告": "spotlight"}.get(term, term) in marks
        return term in text
    return all(match(term) for term in terms)


def search(items, terms, group="", model="", dataset=""):
    terms = [term.strip().casefold() for term in terms]
    if not all(terms) or not (terms or group or model or dataset):
        raise ValueError("请输入检索词或指定方向、模型、数据集")
    ids = [p["id"] for p in items]
    found = False
    for p in items:
        fields = [p.get("note", ""), p.get("state", "未读"),
                  *p.get("categories", p.get("suggestedCategories", []))]
        if not matches(p, terms, fields, group, model, dataset):
            continue
        found = True
        # 短 ID 需在整个库内唯一，避免筛选结果掩盖前缀碰撞。
        short = p["id"][:10]
        while len(short) < len(p["id"]) and sum(i.startswith(short) for i in ids) > 1:
            short = p["id"][:len(short) + 1]
        groups, models = effective_facets(p)
        tags, datasets = display_tags(p)
        marks = []
        for kind in p.get("presentations", []):
            venue = p.get("sources", {}).get(kind.lower() + "Venue", p["f"][4])
            marks.append("WS " + kind if re.search("workshop|研讨会", venue, re.I) else kind)
        title = "".join(f"[{m}] " for m in marks) + p["f"][1]
        print(short, title, p["f"][11], "关键词 " + ("、".join(tags) or "—"),
              "、".join(groups), "、".join(models), "数据集 " + ("、".join(datasets) or "—"), sep="\t")
    if not found:
        print("未找到匹配的论文")


def tag(items, prefix, words, dry_run):
    prefix = prefix.strip().lower()
    if not prefix:
        raise ValueError("请指定论文 ID")
    matches = [p for p in items if p["id"].startswith(prefix)]
    if not matches:
        raise ValueError("没有匹配此 ID 的论文，请用 search 重新检索")
    if len(matches) != 1:
        raise ValueError("此 ID 匹配多篇论文，请使用更长的 ID")
    paper = matches[0]
    tags = list(paper.get("tags", []))
    known = {t.strip().casefold() for t in tags}
    added = {}
    for word in words:
        word = word.strip()
        if not word:
            raise ValueError("关键词不能为空")
        if word.casefold() not in known:
            added.setdefault(word.casefold(), word)
    print(paper["f"][1])
    if not added:
        print("关键词均已存在，无需保存")
        return
    if dry_run:
        print("拟追加关键词（未保存） " + "、".join(added.values()))
        return
    changes = {"tags": tags + list(added.values())}
    dismissed = paper.get("dismissed", [])
    changes["dismissed"] = [t for t in dismissed if t.strip().casefold() not in added]
    result = request("/save", {"id": paper["id"], "rev": paper.get("rev"), "changes": changes})
    if result != paper["id"]:
        raise ValueError("未能确认保存结果，请重新检索核对")
    print("已追加关键词 " + "、".join(added.values()))


def fill_venues(items, force=False):
    """Look up the venue of every preprint, one paper at a time so arXiv and DBLP are not flooded."""
    pending = [p for p in items if force or p["f"][4].strip() in ("", "arXiv 预印本")]
    if not pending:
        print("所有论文都已有会议信息。")
        return 0
    found = missing = failed = 0
    print(f"正在查找 {len(pending)} 篇论文的发表会议，每篇需要几秒…", flush=True)
    for p in pending:
        try:
            result = request("/venue", {"id": p["id"], "rev": p["rev"], "force": force})
        except ValueError as exc:
            failed += 1
            print("查找失败", p["f"][1], exc, sep="\t", file=sys.stderr, flush=True)
            continue
        if result.get("changed"):
            found += 1
            print(result.get("venue", ""), p["f"][1], sep="\t", flush=True)
        else:
            missing += 1
            print("未找到", p["f"][1], sep="\t", flush=True)
    print(f"完成：补上 {found} 篇，未找到 {missing} 篇，失败 {failed} 篇。未找到的论文可能尚未发表，或可在详情中手动填写。")
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True, title="操作")
    add = commands.add_parser("add", help="从 arXiv 收录一篇或多篇论文，自动查重")
    add.add_argument("sources", metavar="来源", nargs="+", help="arXiv 编号或链接，支持多个参数或每行一篇")
    find = commands.add_parser("search", help="检索同时包含所有检索词的论文，显示短 ID")
    find.add_argument("terms", metavar="检索词", nargs="*", help="标题、摘要、链接、笔记、方向、模型、分类、关键词或数据集")
    find.add_argument("--group", default="", help="精确匹配研究方向，如「KV Cache 压缩」")
    find.add_argument("--model", default="", help="精确匹配模型或模态，如 VLM")
    find.add_argument("--dataset", default="", help="精确匹配数据集全名，如 LongBench 或「LongBench v2」")
    tagging = commands.add_parser("tag", help="按短 ID 追加关键词，保留原有关键词和阅读状态")
    tagging.add_argument("prefix", metavar="短ID", help="search 结果首列")
    tagging.add_argument("words", metavar="关键词", nargs="+", help="多个词用空格分开，短语用引号包住")
    tagging.add_argument("--dry-run", action="store_true", help="仅预览，不保存")
    venue = commands.add_parser("venue", help="为预印本查找发表的会议或期刊（arXiv 备注与 DBLP）")
    venue.add_argument("--force", action="store_true", help="重新查找所有论文，覆盖已有的会议信息")
    cites = commands.add_parser("citations", help="从 Semantic Scholar 更新被引次数（服务每天也会自动更新）")
    cites.add_argument("--force", action="store_true", help="忽略一天内的缓存，全部重新查询")
    commands.add_parser("pdfs", help="把还没有本机 PDF 的 arXiv 论文下载到本机（新加的论文会自动下载）")
    args = parser.parse_args(argv)
    try:
        if args.command == "add":
            return add_papers(args.sources)
        if args.command == "citations":
            print("正在从 Semantic Scholar 更新被引次数…", flush=True)
            result = request("/citations", {"force": args.force})
            print(f"完成：{result['counted']} / {result['papers']} 篇论文有被引次数。刷新浏览器即可看到。")
            if result["counted"] < result["papers"]:
                print("其余论文 Semantic Scholar 暂未收录，或因限流稍后会自动重试。")
            return 0
        if args.command == "pdfs":
            result = request("/pdfs", {})
            if not result["queued"]:
                print("所有可下载的 arXiv 论文都已保存在本机。")
            else:
                print(f"正在后台下载 {result['queued']} 篇论文的 PDF，每篇间隔几秒，"
                      f"约 {max(1, result['queued'] * 5 // 60)} 分钟完成。下载后会自动同步到其他电脑。")
            return 0
        result = request("/api")
        if not isinstance(result, dict) or not isinstance(result.get("items"), list):
            raise ValueError("找不到文献列表，请确认端口是否正确")
        items = result["items"]
        if args.command == "venue":
            return fill_venues(items, args.force)
        if args.command == "search":
            search(items, args.terms, args.group, args.model, args.dataset)
        else:
            tag(items, args.prefix, args.words, args.dry_run)
    except ValueError as exc:
        print(f"操作失败，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
