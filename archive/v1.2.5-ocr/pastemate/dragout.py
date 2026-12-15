"""把条目写成临时文件，供拖拽到资源管理器等外部程序使用。"""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import naming, saver
from .clipboard import ClipItem


def materialize(item: ClipItem) -> Path | None:
    try:
        ext, _ = saver.ext_for(item, type("C", (), {"get": lambda s, k, d=None: d})())
    except Exception:
        ext = item.ext or "txt"
    ext = item.ext or ext
    tmp = Path(tempfile.gettempdir()) / "PasteMate"
    tmp.mkdir(parents=True, exist_ok=True)
    base = naming.build_basename("Clip_{datetime}")
    target = tmp / f"{base}.{ext}"
    try:
        if item.kind == "image" and item.image is not None:
            item.image.save(str(target), "PNG" if ext in ("png", "") else ext.upper())
            return target
        text = item.text or item.html or item.rtf
        target.write_text(text, "utf-8")
        return target
    except Exception:
        return None
