"""Per-library, local settings. These never become Drive paper events."""
import json
import os
from pathlib import Path
import re
import tempfile
from unicodedata import normalize

DEFAULTS = dict(name="", startPage="home", sort="original", rules="")


def library_path(base):
    explicit = os.environ.get("ARXTERRACE_DATA_DIR")
    if explicit:
        return Path(explicit).expanduser().resolve()
    # Older installations keep their spreadsheet, journal and Drive binding together.
    legacy = base / "data"
    if legacy.is_dir() and legacy.stat().st_uid == os.getuid() and (
            (legacy / "drive.json").is_file() or (legacy / "settings.json").is_file()
            or any(legacy.glob("*.xlsx")) or any((legacy / "events").glob("*.json"))):
        return legacy
    root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share").expanduser()
    if not root.is_absolute():
        root = Path.home() / ".local/share"
    return (root / "arxterrace").resolve()


def folded(value):
    return normalize("NFKC", value).casefold()


def parse_rules(text):
    """One line per research direction. Accept literal search terms only."""
    rules = {}
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        name, _, raw = line.partition("=")
        name = name.strip()
        terms = [folded(t.strip()) for t in re.split("[,，、]", raw) if t.strip()]
        if (not name or not name.isprintable() or name == "其他" or len(name) > 50
                or not 1 <= len(terms) <= 20 or any(len(t) > 100 for t in terms)):
            raise ValueError(f"请检查第 {i} 行，格式为「方向 = 匹配词, 匹配词」，每行最多 20 个词")
        if folded(name) in {folded(n) for n in rules}:
            raise ValueError(f"第 {i} 行方向重复，请合并到同一行")
        if len(rules) >= 30:
            raise ValueError("最多设置 30 个研究方向")
        # Prevent a term like RAG matching 'storage'. Chinese text has no word spaces.
        parts = []
        for term in terms:
            left = r"(?<![a-z0-9])" if re.match("[a-z0-9]", term) else ""
            right = r"(?![a-z0-9])" if re.search("[a-z0-9]$", term) else ""
            parts.append(left + re.escape(term) + right)
        rules[name] = re.compile("|".join(parts))
    return rules


def apply_rules(paper, rules):
    if not rules:
        return
    fields = paper["f"]
    text = folded("\n".join([fields[1], fields[5], fields[6], fields[9],
                             paper.get("abstract", ""), *paper.get("tags", [])]))
    matches = [name for name, pattern in rules.items() if pattern.search(text)]
    if matches:
        inferred = [name for name in paper["autoGroups"] if name != "其他"]
        paper["autoGroups"] = list(dict.fromkeys(matches + inferred))


def validate_settings(data):
    if (not isinstance(data, dict) or set(data) != set(DEFAULTS) or
            not all(isinstance(v, str) for v in data.values())):
        raise ValueError("请检查文献库设置")
    values = {key: value.strip() for key, value in data.items()}
    if len(values["name"]) > 48 or not values["name"].isprintable():
        raise ValueError("文献库名称最多 48 个字符")
    if values["startPage"] not in ("home", "list", "graph") or values["sort"] not in (
            "original", "recent", "date", "title", "citations"):
        raise ValueError("请选择打开页面和排序方式")
    if len(values["rules"]) > 4096:
        raise ValueError("自动分类规则最多 4096 个字符")
    parse_rules(values["rules"])
    return values


def read_settings(directory):
    try:
        return validate_settings(json.loads((directory / "settings.json").read_text(encoding="utf-8")))
    except FileNotFoundError:
        return DEFAULTS.copy()


def save_settings(directory, data):
    values = validate_settings(data)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=directory, encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(values, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
            tmp.replace(directory / "settings.json")
        finally:
            tmp.unlink(missing_ok=True)
    return values
