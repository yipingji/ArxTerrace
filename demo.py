"""Start an offline, disposable ArxTerrace library with fictional records."""
import os
from pathlib import Path
import tempfile


# Title, topic, modality, method, benchmark. The examples share both methods
# and tasks so both similarity modes and the graph have something to compare.
STUDIES = [
    ("Mosaic: Visual Token Merging for Long Video Understanding",
     "多模态", "视频理解 VLM", "KV Cache 压缩，合并相似帧的视觉 token", "VideoMME"),
    ("Prism: Frame Budgets for Video KV Cache Compression",
     "KV Cache 压缩", "视频理解 VLM", "KV Cache 压缩，逐层分配关键帧预算", "VideoMME"),
    ("Relay: Learning When to Share Multi-Agent Context",
     "智能体", "LLM", "多智能体通信，合并相似消息的 token", "LongBench"),
    ("Compact States: Low-Rank Updates for Agent Memory",
     "记忆与状态", "LLM", "智能体长期记忆，低秩分解", "LongBench"),
    ("Context Atlas: Evaluating Memory in Long-Context Language Models",
     "训练与分析", "LLM", "长上下文评测，逐层分配检索预算", "RULER"),
    ("Ripple: Low-Rank Projection for Language Model KV Caches",
     "量化与低秩", "LLM", "KV Cache 压缩，低秩投影", "RULER"),
    ("Lantern: Adaptive Token Merging for LLM KV Cache Compression",
     "KV Cache 压缩", "LLM", "KV Cache 压缩，合并相似的 token", "LongBench"),
    ("Tile: Low-Rank Video KV Cache Compression",
     "量化与低秩", "视频理解 VLM", "KV Cache 压缩，低秩投影", "VideoMME"),
    ("Canopy: Shared Memory for Collaborative Agents",
     "智能体", "LLM", "多智能体通信，共享长期记忆", "RULER"),
    ("Sketch: Visual Token Merging for Image Understanding",
     "多模态", "图像 VLM", "合并相似区域的视觉 token", "MMBench"),
]


def examples():
    for i, (title, topic, modality, method, benchmark) in enumerate(STUDIES):
        venue = {0: "Demo Oral", 1: "Demo Spotlight"}.get(i, "Demo")
        fields = ["", title, "", "", venue, modality, method, "", "", benchmark, "", "", "演示"]
        changes = dict(f=fields, groups=[topic], datasets=[benchmark], star=i in (0, 3),
                       state="在读" if i < 4 else "已读" if i < 6 else "未读")
        if i == 0:
            changes["note"] = "对比 Prism，看看固定预算下合并相似帧和保留关键帧有什么区别。"
        yield {"new": [title, ""], "changes": changes}


def main():
    # Select the disposable profile before importing app, even on an existing installation.
    with tempfile.TemporaryDirectory(prefix="arxterrace-demo-") as directory:
        os.environ.update(ARXTERRACE_DATA_DIR=directory, ARXTERRACE_NO_SYNC="1", ARXTERRACE_PORT="0")
        import app

        if not app.OFFLINE or app.DATA != Path(directory).resolve() or app.PORT != 0:
            raise RuntimeError("Could not isolate the demo library.")
        app.sync_info.update(demo=True, status="演示库 · 退出清空")
        app.save_settings(app.DATA, dict(app.DEFAULTS, name="演示库 · 虚构论文"))
        app.save_batch(list(examples()))
        print("Offline demo · Fictional papers · Ctrl+C to stop and discard changes")
        app.serve()


if __name__ == "__main__":
    main()
