"""剪贴板内容抓取（Qt 原生 mimeData，不依赖 pywin32）。"""
from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import datetime

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage

KINDS = {
    "image": "图片",
    "text": "文本",
    "html": "HTML",
    "rtf": "富文本",
    "files": "文件",
}


@dataclass
class ClipItem:
    kind: str
    created: datetime = field(default_factory=datetime.now)
    text: str = ""
    html: str = ""
    rtf: str = ""
    image: QImage | None = None
    files: list[str] = field(default_factory=list)
    formats: list[str] = field(default_factory=list)
    digest: str = ""
    ext: str = "txt"
    label: str = ""
    starred: bool = False
    _image_key: str = ""

    def image_key(self) -> str:
        """只按图像像素算的指纹：同一张图不管带不带文件路径，指纹都一样。"""
        if self.image is None:
            return ""
        if not self._image_key:
            self._image_key = _image_digest(self.image)
        return self._image_key

    # ---- 便于展示的信息 ----
    @property
    def kind_label(self) -> str:
        return KINDS.get(self.kind, self.kind)

    @property
    def size_text(self) -> str:
        if self.kind == "image" and self.image is not None:
            return f"{self.image.width()}×{self.image.height()}"
        if self.kind == "files":
            return f"{len(self.files)} 个文件"
        n = len(self.text or self.html or self.rtf)
        return f"{n} 字符"

    @property
    def preview(self) -> str:
        if self.kind == "image" and self.image is not None:
            return f"图片 {self.image.width()}×{self.image.height()}"
        if self.kind == "files":
            return "、".join(p.rsplit("\\", 1)[-1] for p in self.files[:3])
        body = (self.text or self.html or self.rtf).strip().replace("\r", "")
        first = " ".join(line for line in body.split("\n") if line.strip())[:60]
        return first or "（空白内容）"

    @property
    def title(self) -> str:
        return f"{self.kind_label} · {self.label or self.ext.upper()}"

    @property
    def time_text(self) -> str:
        return self.created.strftime("%H:%M:%S")


def _image_digest(img: QImage) -> str:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    small = img
    if img.width() > 400 or img.height() > 400:
        small = img.scaled(400, 400, Qt.KeepAspectRatio, Qt.FastTransformation)
    small.save(buf, "PNG")
    return hashlib.sha1(bytes(buf.data())).hexdigest()


def make_digest(kind: str, text: str = "", image: QImage | None = None, files=None) -> str:
    h = hashlib.sha1()
    h.update(kind.encode("utf-8", "ignore"))
    if image is not None:
        h.update(_image_digest(image).encode())
    h.update((text or "").encode("utf-8", "ignore"))
    if files:
        h.update("\x00".join(files).encode("utf-8", "ignore"))
    return h.hexdigest()


def read_clipboard(prefer_image: bool = True) -> ClipItem | None:
    """读取当前剪贴板，返回 ClipItem；空剪贴板返回 None。"""
    cb = QGuiApplication.clipboard()
    md = cb.mimeData()
    if md is None:
        return None

    formats = list(md.formats())
    text = md.text() if md.hasText() else ""
    html = md.html() if md.hasHtml() else ""
    rtf = ""
    for f in formats:
        if "rtf" in f.lower():
            try:
                data = md.data(f)
                rtf = bytes(data).decode("utf-8", "ignore")
            except Exception:
                rtf = ""
            break

    files: list[str] = []
    if md.hasUrls():
        files = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]

    image: QImage | None = None
    if md.hasImage():
        img = cb.image()
        if not img.isNull():
            image = img

    # 选择“主要类型”
    # 有些来源会把文件路径、“图片 800×600”这类说明文字和图片一起放进剪贴板，
    # 这些都不算真正的文本内容，仍按图片处理。
    t_strip = text.strip()
    placeholder = bool(re.fullmatch(r"图片\s*\d+\s*[×x]\s*\d+", t_strip))
    path_like = bool(t_strip) and bool(
        re.fullmatch(
            r"(?:file:///)?[A-Za-z]:[\\/][^\r\n]*(\r?\n(?:file:///)?[A-Za-z]:[\\/][^\r\n]*)*",
            t_strip,
        )
    )
    not_really_text = not t_strip or placeholder or path_like or bool(html)

    kind = ""
    if files and image is None:
        kind = "files"
    elif image is not None and (prefer_image and not_really_text):
        kind = "image"
    elif html and text:
        kind = "html"
    elif text:
        kind = "text"
    elif image is not None:
        kind = "image"
    elif rtf:
        kind = "rtf"
    elif files:
        kind = "files"

    if not kind:
        return None
    if kind == "text" and not text.strip():
        return None

    return ClipItem(
        kind=kind,
        text=text,
        html=html,
        rtf=rtf,
        image=image,
        files=files,
        formats=formats,
        digest=make_digest(kind, text, image, files),
    )


def image_to_png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())
