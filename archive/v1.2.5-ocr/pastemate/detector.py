"""内容类型识别：比 PasteEx 的“首行正则”更聪明一些。"""
from __future__ import annotations

import json
import re

# 顺序敏感：靠前优先
CODE_RULES: list[tuple[str, str, str]] = [
    ("py", "Python", r"^(#!.*python|from\s+\w+[\w.]*\s+import\s+|import\s+\w+[\w.]*\s*$|def\s+\w+\s*\(|class\s+\w+\s*[\(:])"),
    ("ps1", "PowerShell", r"^(\$[\w:]+\s*=|Get-\w+|Set-\w+|param\s*\(|Write-Host|foreach\s*\(|function\s+[\w-]+\s*\{)"),
    ("cs", "C#", r"^(using\s+System|namespace\s+\w+|public\s+(class|interface|void|static)\s)"),
    ("java", "Java", r"^(package\s+\w+[\w.]*;|public\s+(class|interface)\s+\w+|import\s+java\.)"),
    ("js", "JavaScript", r"^(const\s+\w+\s*=|let\s+\w+\s*=|function\s*\w*\(|import\s+.*\sfrom\s+['\"]|export\s+(default|const|function)|=>\s*\{|console\.log\()"),
    ("ts", "TypeScript", r"^(interface\s+\w+\s*\{|type\s+\w+\s*=|export\s+interface|:\s*(string|number|boolean)\b)"),
    ("go", "Go", r"^(package\s+main|func\s+\w+\s*\(|import\s+\(|\s*\"fmt\")"),
    ("rs", "Rust", r"^(fn\s+\w+\s*\(|use\s+std::|let\s+mut\s+|pub\s+(fn|struct|enum)\s)"),
    ("cpp", "C/C++", r"^(#include\s*[<\"]|int\s+main\s*\(|using\s+namespace\s+std)"),
    ("sql", "SQL", r"^\s*(SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+(TABLE|DATABASE|INDEX)|ALTER\s+TABLE)\b"),
    ("css", "CSS", r"^([.#@][\w-]+[^{]*\{|[\w-]+\s*:\s*[^;]+;\s*$)"),
    ("sh", "Shell", r"^(#!\/bin\/(ba)?sh|sudo\s+|apt(-get)?\s+install|chmod\s+\+x|cd\s+\/|echo\s+\")"),
    ("bat", "批处理", r"^(@echo\s+off|echo\s+off|setlocal|call\s+\w+\.bat|rem\s)"),
    ("yaml", "YAML", r"^([\w-]+:\s*$|[\w-]+:\s+[\w\"'\[{])"),
    ("ini", "INI", r"^\[[\w .-]+\]\s*$"),
    ("toml", "TOML", r"^\[[\w.-]+\]\s*$|^\w+\s*=\s*(\"|'|\[|\{)"),
    ("dockerfile", "Dockerfile", r"^(FROM\s+\w|RUN\s+|COPY\s+\S+\s+\S+|WORKDIR\s+\/)"),
    ("tex", "LaTeX", r"^(\\documentclass|\\begin\{|\\usepackage)"),
    ("lua", "Lua", r"^(local\s+\w+\s*=|function\s+\w+\s*\(|require\s*\()"),
    ("php", "PHP", r"^(<\?php|<\?=)"),
    ("kt", "Kotlin", r"^(fun\s+\w+\s*\(|val\s+\w+\s*=|var\s+\w+\s*:.*=|package\s+\w+)"),
    ("swift", "Swift", r"^(import\s+(UIKit|Foundation|SwiftUI)|func\s+\w+\s*\(|let\s+\w+\s*=\s*|var\s+\w+\s*:)"),
    ("rb", "Ruby", r"^(def\s+\w+|require\s+['\"]|puts\s+|class\s+\w+\s*<)"),
    ("r", "R", r"^(library\(\w+\)|\w+\s*<-\s*|#\s*R\s+script)"),
    ("vb", "VB", r"^(Imports\s+System|Module\s+\w+|Dim\s+\w+\s+As\s+|Sub\s+\w+\s*\()"),
    ("html", "HTML", r"^<(!doctype|html|head|body|div|p|span|table|a\b)", re.IGNORECASE),
]

URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)


def _looks_like_yaml_block(text: str) -> bool:
    lines = [l for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
    if len(lines) < 1:
        return False
    hits = sum(1 for l in lines if re.match(r"^[\w.\-/]+\s*:\s*(\S*)$", l))
    return hits >= 2 and hits / len(lines) > 0.5


def detect_text(text: str, auto: bool = True, user_rules: list[dict] | None = None) -> tuple[str, str]:
    """返回 (扩展名, 类型标签)。"""
    raw = text or ""
    t = raw.strip()
    if not t:
        return "txt", "纯文本"

    first = next((l for l in t.splitlines() if l.strip()), "")

    # 用户自定义规则优先（匹配首行）
    for rule in user_rules or []:
        pattern = (rule or {}).get("pattern") or ""
        ext = (rule or {}).get("ext") or ""
        if not pattern or not ext:
            continue
        try:
            if re.search(pattern, first, re.MULTILINE | re.IGNORECASE):
                return ext.lstrip("."), rule.get("label") or "自定义规则"
        except re.error:
            continue

    if not auto:
        return "txt", "纯文本"

    if "\n" not in t and URL_RE.match(t):
        return "url", "网址"
    if t.startswith(("{", "[")):
        try:
            json.loads(t)
            return "json", "JSON"
        except Exception:
            pass
    if re.match(r"^<\?xml", t, re.IGNORECASE):
        return "xml", "XML"
    if re.match(r"^<(!doctype|html)", t, re.IGNORECASE):
        return "html", "HTML"
    if re.match(r"^---\s*$", first) and _looks_like_yaml_block(t):
        return "yaml", "YAML"

    md_hits = sum(
        bool(re.search(p, t, re.MULTILINE))
        for p in (r"^#{1,6}\s+\S", r"```", r"^\s*[-*+]\s+\S", r"\[[^\]]+\]\([^)]+\)", r"^\s*\d+\.\s+\S")
    )
    if md_hits >= 2:
        return "md", "Markdown"

    lines = [l for l in t.splitlines() if l.strip()]
    if len(lines) >= 3 and lines[0].count(",") >= 1:
        commas = {l.count(",") for l in lines[:12]}
        if len(commas) == 1:
            return "csv", "CSV 表格"
    if len(lines) >= 3 and lines[0].count("\t") >= 1:
        tabs = {l.count("\t") for l in lines[:12]}
        if len(tabs) == 1:
            return "tsv", "TSV 表格"

    for ext, label, pattern, *flags in CODE_RULES:
        flag = flags[0] if flags else 0
        if re.search(pattern, t, re.MULTILINE | flag):
            if ext == "yaml" and not _looks_like_yaml_block(t):
                continue
            return ext, label

    if re.search(r"^\s*[\w-]+\s*=\s*\S", t, re.MULTILINE) and re.search(
        r"^\s*\[[\w.-]+\]\s*$", t, re.MULTILINE
    ):
        return "ini", "INI 配置"

    if len(t) > 20 and re.match(r"^[A-Za-z\u4e00-\u9fa5]", t):
        return "txt", "纯文本"
    return "txt", "纯文本"


def guess_from_filename(name: str) -> str:
    if "." in name:
        return name.rsplit(".", 1)[-1].lower()
    return "txt"
