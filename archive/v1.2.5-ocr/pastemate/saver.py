"""落盘逻辑：图片格式选择、质量、透明处理、命名冲突、去重。"""
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

from .clipboard import ClipItem
from . import detector

IMAGE_EXTS = {"png", "jpg", "jpeg", "webp", "bmp", "gif", "ico", "tif", "tiff"}
TEXT_EXTS = {"txt", "md", "json", "xml", "csv", "tsv", "html", "htm", "url", "log", "yaml", "yml", "ini", "toml"}


def ext_for(item: ClipItem, cfg) -> tuple[str, str]:
    """返回 (扩展名, 类型标签)。"""
    if item.kind == "image":
        fmt = str(cfg.get("image_format", "auto")).lower()
        if fmt in ("png", "jpg", "webp"):
            return fmt, {"png": "PNG 图片", "jpg": "JPEG 图片", "webp": "WebP 图片"}[fmt]
        if item.image is not None and item.image.hasAlphaChannel():
            return "png", "PNG 图片（含透明）"
        if item.image is not None and item.image.width() * item.image.height() <= 400 * 400:
            return "png", "PNG 图片"
        return "jpg", "JPEG 图片"
    if item.kind == "html":
        return "html", "HTML 网页"
    if item.kind == "rtf":
        return "rtf", "RTF 富文本"
    if item.kind == "files":
        if len(item.files) == 1:
            p = Path(item.files[0])
            return (p.suffix.lstrip(".").lower() or "bin"), f"文件 · {p.name}"
        return "zip", "多个文件"  # 占位，实际走复制分支
    return detector.detect_text(
        item.text, bool(cfg.get("text_auto_ext", True)), cfg.get("user_rules", [])
    )


def menu_ext_for(item: ClipItem, cfg) -> tuple[str, str]:
    """右键菜单两个入口的落盘扩展名：文本类一律 .txt，Markdown 保留 .md。"""
    ext, label = ext_for(item, cfg)
    if item.kind in ("text", "html", "rtf"):
        if (ext or "").lower() in ("md", "markdown"):
            return "md", "Markdown 文本"
        return "txt", "纯文本"
    return ext, label


def source_file(item: ClipItem) -> Path | None:
    """剪贴板里带"磁盘上的原文件"时返回它（单个文件才算）。

    资源管理器复制的图片、看图软件复制的图、QQ/微信拖出来的文件都属于这一类。
    """
    files = [f for f in (getattr(item, "files", None) or []) if f]
    if len(files) != 1:
        return None
    try:
        p = Path(files[0])
    except Exception:
        return None
    return p if p.is_file() else None


def source_image(item: ClipItem) -> Path | None:
    """原文件恰好是图片时返回它。"""
    p = source_file(item)
    if p is not None and p.suffix.lstrip(".").lower() in IMAGE_EXTS:
        return p
    return None


def _copy_original(src: Path, out_dir: Path, basename: str = "") -> Path | None:
    """原样复制原文件：字节不变、格式不变；basename 为空时沿用原文件名。"""
    try:
        b = (basename or "").strip()
        if b:
            name = b if "." in b else f"{b}{src.suffix}"
        else:
            name = src.name
        target = unique_path(out_dir / name)
        shutil.copy2(src, target)
        return target
    except Exception:
        return None


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    for i in range(1, 1000):
        cand = path.with_name(f"{stem} ({i}){suffix}")
        if not cand.exists():
            return cand
    from datetime import datetime

    return path.with_name(f"{stem}_{datetime.now().strftime('%H%M%S')}{suffix}")


def _flatten(img: QImage) -> QImage:
    out = QImage(img.size(), QImage.Format_RGB32)
    out.fill(QColor("white"))
    p = QPainter(out)
    p.drawImage(0, 0, img)
    p.end()
    return out


def save_image(img: QImage, path: Path, quality: int = 92) -> bool:
    ext = path.suffix.lower().lstrip(".")
    if ext in ("jpg", "jpeg"):
        return img.save(str(path), "JPEG", int(quality))
    if ext == "webp":
        return img.save(str(path), "WEBP", int(quality))
    fmt = {"png": "PNG", "bmp": "BMP", "gif": "GIF", "ico": "ICO", "tif": "TIFF", "tiff": "TIFF"}.get(ext, "PNG")
    if ext in ("jpg", "jpeg") and img.hasAlphaChannel():
        img = _flatten(img)
    return img.save(str(path), fmt, int(quality))


def save_item(item: ClipItem, out_dir: Path, basename: str, ext: str, cfg) -> Path | None:
    """保存到目录，返回实际路径；失败返回 None。"""
    out_dir = Path(out_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None

    ext = (ext or "txt").lstrip(".").lower()
    quality = int(cfg.get("jpg_quality", 92))

    # 剪贴板里带原文件（图上带路径的图片、任意文件）→ 原样复制，不重新编码
    src_one = source_file(item)
    if src_one is not None:
        copied = _copy_original(src_one, out_dir, basename)
        if copied is not None:
            return copied

    # 文件：直接复制
    if item.kind == "files":
        if not item.files:
            return None
        if len(item.files) == 1:
            src = Path(item.files[0])
            if src.is_file():
                target = unique_path(out_dir / (basename if "." in basename else f"{basename}{src.suffix}"))
                try:
                    shutil.copy2(src, target)
                    return target
                except Exception:
                    return None
        first = None
        for src_str in item.files:
            src = Path(src_str)
            if not src.is_file():
                continue
            target = unique_path(out_dir / src.name)
            try:
                shutil.copy2(src, target)
                first = first or target
            except Exception:
                continue
        return first

    # 图片
    if item.kind == "image" and item.image is not None:
        if ext in ("jpg", "jpeg"):
            img = _flatten(item.image) if item.image.hasAlphaChannel() else item.image
            target = unique_path(out_dir / f"{basename}.{'jpg' if ext == 'jpeg' else ext}")
            ok = img.save(str(target), "JPEG", quality)
            return target if ok else None
        target = unique_path(out_dir / f"{basename}.{ext}")
        ok = save_image(item.image, target, quality)
        return target if ok else None

    # 文本类
    payload = item.text
    if ext in ("html", "htm") and item.html:
        payload = item.html
    if ext == "rtf" and item.rtf:
        target = unique_path(out_dir / f"{basename}.rtf")
        try:
            target.write_bytes(item.rtf.encode("utf-8", "ignore"))
            return target
        except Exception:
            return None
    if ext == "url":
        payload = f"[InternetShortcut]\r\nURL={payload.strip()}\r\n"
    if ext in ("csv", "tsv"):
        encoding = "utf-8-sig"  # 让 Excel 正确识别中文
    else:
        encoding = "utf-8"

    target = unique_path(out_dir / f"{basename}.{ext}")
    try:
        with open(target, "w", encoding=encoding, newline="") as fh:
            fh.write(payload.replace("\r\n", "\n"))
        return target
    except Exception:
        return None
