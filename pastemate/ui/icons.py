"""程序图标。

优先用 assets/logo.png（品牌图），找不到时退回代码绘制的图标，
这样源码跑和打包跑都不会出现空白图标。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)

_LOGO: QPixmap | None = None
_LOGO_SMALL: QPixmap | None = None
# 32 及以下用去掉文字的版本：完整 logo 底部的字缩到这么小会糊成一团
_SMALL_MAX = 40


def _root_dir() -> Path:
    """打包后是解包临时目录，源码运行时是项目根。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base)
    return Path(__file__).resolve().parents[2]


def _load(name: str) -> QPixmap | None:
    for p in (_root_dir() / "assets" / name, _root_dir() / name):
        if p.is_file():
            pm = QPixmap(str(p))
            if not pm.isNull():
                return pm
    return None


def _logo() -> QPixmap | None:
    """读入品牌 LOGO（只读一次）。"""
    global _LOGO
    if _LOGO is None:
        _LOGO = _load("logo.png") or _load("app.png") or QPixmap()
    return _LOGO if not _LOGO.isNull() else None


def _logo_small() -> QPixmap | None:
    """小尺寸专用版（无文字），没有就用完整版。"""
    global _LOGO_SMALL
    if _LOGO_SMALL is None:
        _LOGO_SMALL = _load("logo_small.png") or QPixmap()
    if _LOGO_SMALL.isNull():
        return _logo()
    return _LOGO_SMALL


def _paint_drawn(size: int) -> QPixmap:
    """兜底：没有 logo.png 时用代码画一个。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    r = QRectF(size * 0.06, size * 0.06, size * 0.88, size * 0.88)
    grad = QLinearGradient(r.topLeft(), r.bottomRight())
    grad.setColorAt(0.0, QColor("#4C86FF"))
    grad.setColorAt(1.0, QColor("#2F4FD8"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(r, size * 0.24, size * 0.24)

    paper = QRectF(size * 0.26, size * 0.24, size * 0.48, size * 0.56)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(paper, size * 0.06, size * 0.06)

    p.setBrush(QColor("#D8E3FF"))
    fold = QRectF(paper.right() - size * 0.16, paper.top(), size * 0.16, size * 0.16)
    p.drawPolygon([fold.topLeft(), fold.topRight(), fold.bottomRight()])

    p.setPen(QPen(QColor("#9DB6F5"), max(1.0, size * 0.035)))
    for i in range(3):
        y = paper.top() + size * (0.24 + i * 0.11)
        p.drawLine(
            int(paper.left() + size * 0.08),
            int(y),
            int(paper.right() - size * 0.1 - (size * 0.06 if i == 2 else 0)),
            int(y),
        )

    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FFD166"))
    cx, cy = size * 0.5, size * 0.83
    p.drawEllipse(QRectF(cx - size * 0.13, cy - size * 0.13, size * 0.26, size * 0.26))
    p.setPen(QPen(QColor("#6B4A00"), max(1.0, size * 0.045)))
    p.drawLine(int(cx - size * 0.07), int(cy), int(cx + size * 0.07), int(cy))
    p.drawLine(int(cx + size * 0.01), int(cy - size * 0.07), int(cx + size * 0.07), int(cy))
    p.drawLine(int(cx + size * 0.01), int(cy + size * 0.07), int(cx + size * 0.07), int(cy))
    p.end()
    return pm


def _paint(size: int) -> QPixmap:
    src = _logo_small() if size <= _SMALL_MAX else _logo()
    if src is None:
        return _paint_drawn(size)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.drawPixmap(QRectF(0, 0, size, size), src, QRectF(src.rect()))
    p.end()
    return pm


def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(_paint(s))
    return ic


def ensure_ico(path: Path) -> bool:
    """逐尺寸渲染后手写 ICO 容器。

    不能用 Pillow 从一张大图缩放出所有尺寸：16/24/32 要用去文字的小图版本，
    大图缩小后文字会糊成一团。按 Windows Vista+ 支持的 PNG-in-ICO 格式拼装。
    """
    try:
        import struct

        from PySide6.QtCore import QBuffer, QIODevice

        sizes = [16, 24, 32, 48, 64, 128, 256]
        blobs = []
        for s in sizes:
            pm = _paint(s)
            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            pm.save(buf, "PNG")
            blobs.append(bytes(buf.data()))
            buf.close()

        n = len(sizes)
        header = struct.pack("<HHH", 0, 1, n)
        offset = 6 + 16 * n
        entries = b""
        for s, blob in zip(sizes, blobs):
            dim = 0 if s >= 256 else s
            entries += struct.pack(
                "<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset
            )
            offset += len(blob)

        path.write_bytes(header + entries + b"".join(blobs))
        return True
    except Exception:
        return False
