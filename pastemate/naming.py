"""文件名模板。"""
from __future__ import annotations

import re
from datetime import datetime

_TOKEN = re.compile(r"\{(date|time|datetime|timestamp|counter|w|h|ext|kind|source)\}", re.IGNORECASE)
_ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')


def build_basename(
    pattern: str,
    now: datetime | None = None,
    counter: int = 0,
    width: int = 0,
    height: int = 0,
    kind: str = "",
) -> str:
    now = now or datetime.now()
    values = {
        "date": now.strftime("%Y%m%d"),
        "time": now.strftime("%H%M%S"),
        "datetime": now.strftime("%Y%m%d_%H%M%S"),
        "timestamp": str(int(now.timestamp())),
        "counter": f"{counter:03d}" if counter else "",
        "w": str(width),
        "h": str(height),
        "kind": kind,
        "source": "",
    }
    name = _TOKEN.sub(lambda m: values.get(m.group(1).lower(), ""), pattern or "Clip_{datetime}")
    name = _ILLEGAL.sub("_", name).strip().strip(".")
    return name or now.strftime("Clip_%Y%m%d_%H%M%S")


def with_ext(basename: str, ext: str) -> str:
    ext = (ext or "txt").lstrip(".")
    if basename.lower().endswith("." + ext.lower()):
        return basename
    if "." in basename and len(basename.rsplit(".", 1)[-1]) <= 5:
        # 模板里已经写了扩展名，尊重用户
        return basename
    return f"{basename}.{ext}"
