"""Local UI test backend with generated rows and deterministic arXiv and GPT responses."""
import json
import os
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def workbook(path):
    # A minimal inline-string sheet exercises the ordinary spreadsheet reader.
    # 11 text studies share one technique. Four video studies share the KV
    # topic, and an unrelated study shares a dataset but not the topic.
    sheet = ET.Element("worksheet")
    rows = ET.SubElement(sheet, "sheetData")

    def append(values):
        index = len(rows) + 1
        row = ET.SubElement(rows, "row")
        for key, value in values.items():
            cell = ET.SubElement(row, "c", r=f"{key}{index}", t="inlineStr")
            ET.SubElement(ET.SubElement(cell, "is"), "t").text = value

    append({"B": "论文", "L": "链接"})
    for i in range(1, 17):
        fields = {
            "A": str(i), "B": f"OrbitCase{i:02}: KV Cache Compression for LLMs",
            "C": f"Example Author {i}", "D": f"2024-01-{i:02}", "E": "Demo",
            "F": "纯文本", "G": f"学习式压缩：蒸馏和分层预算，设置 {i}",
            "J": "RULER-4K" if i <= 6 else "LongBench",
            "K": "fixture-private-column", "L": f"https://example.org/papers/{i}",
        }
        if 12 <= i <= 15:
            generate = i >= 14
            task = "Video Generation" if generate else "Video Understanding"
            fields.update(B=f"FrameCase{i}: KV Cache Compression for {task}",
                          F="视频生成" if generate else "视频理解",
                          G="合并视觉 token，保留关键帧", J="VBench" if generate else "VideoMME")
        elif i == 16:
            fields.update(B="Example Agent Memory", G="多智能体记忆", J="RULER")
        append(fields)
    with ZipFile(path, "x") as output:
        output.writestr("xl/worksheets/sheet1.xml", ET.tostring(sheet, encoding="utf-8"))


def sample(identifier):
    if identifier != "2403.01234":
        raise ValueError("测试网络失败")
    return dict(title="SampleKV: Adaptive Layers", authors="Alice A, Bob B", date="2024-03-15",
                abstract="We propose low-rank KV cache compression for LLMs. "
                         "We evaluate on LongBench v2 using custom MetricZ. <script>bad()</script>")


def batch_sample(identifier):
    if identifier == "2403.01002" and not batch_sample.failed:
        batch_sample.failed = True
        raise ValueError("测试失败 <img src=x>")
    return dict(title="Demo KV Cache " + identifier, authors="Sample", date="2024-03-15",
                abstract="KV cache compression for LLMs.")


def mock_reading(gpt):
    """Keep the real prompt, evidence validation, caching and library writes."""
    import paper_text

    calls = {}
    budgets = "Per-head token budgets control the merge rate."
    merging = "Adaptive token merging improves recall."
    result = "RULER accuracy reaches 87 percent at budget 512."

    def read_pages(url):
        assert url.startswith("https://arxiv.org/pdf/2403.")
        return [f"Method. {budgets} {merging}", f"Evaluation. {result}"]

    def run_chat(prompt, **kwargs):
        title = json.loads(prompt)["title"]
        assert "private-note" not in prompt and "private-column" not in prompt
        assert budgets in prompt and result in prompt
        calls[title] = calls.get(title, 0) + 1
        return json.dumps(dict(
            samePaper=True,
            summary=f"Summary of {title} (run {calls[title]}) [p.1]",
            problem="有限预算下的推理 [p.1]",
            method="按注意力头确定预算并合并 token [p.1]",
            training="未说明",
            experiments="在 RULER 上评估 [p.2]",
            results="预算 512 时准确率 87% [p.2]",
            limitations="未报告延迟",
            reproduction="以 512 为预算 [p.2]",
            keywords=[
                dict(tag="逐头预算", page=1, quote=budgets),
                dict(tag="自适应合并", page=1, quote=merging),
                dict(tag="逐头预算", page=1, quote=budgets),
                dict(tag="已移除词", page=1, quote=merging),
                dict(tag="ruler", page=2, quote=result),
            ]), ensure_ascii=False)

    paper_text.read_pages = read_pages
    gpt.run_chat = run_chat


def main(mode, parent):
    # Never inherit user data paths or merge with an existing library.
    data = Path(parent).resolve() / "test-library"
    data.mkdir()
    os.environ.update(ARXTERRACE_DATA_DIR=str(data), ARXTERRACE_NO_SYNC="1", ARXTERRACE_PORT="0")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import gpt
    gpt.chat_enabled = lambda: mode == "reading"
    if mode == "reading":
        mock_reading(gpt)
    import app

    if not app.OFFLINE or app.DATA != data:
        raise RuntimeError("UI tests require an isolated offline library")
    app.events.mkdir()
    if mode == "seeded":
        workbook(app.book)
        app.fetch_arxiv = sample
    elif mode in ("batch", "reading"):
        batch_sample.failed = False
        app.fetch_arxiv = batch_sample
    else:
        raise ValueError(mode)

    class QuietHandler(app.Handler):
        def log_request(self, *args):
            pass

    with app.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler) as server:
        print(server.server_port, flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main(*sys.argv[1:])
