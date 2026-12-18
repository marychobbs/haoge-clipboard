"""线性小图标（纯 QPainter 绘制，随主题变色，不依赖图片资源）。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_BASE = 32  # 绘制基准尺寸，输出时再按需缩放


def _path(name: str) -> QPainterPath:
    p = QPainterPath()
    s = _BASE
    if name == "search":
        p.addEllipse(QRectF(s * 0.20, s * 0.20, s * 0.42, s * 0.42))
        p.moveTo(s * 0.60, s * 0.60)
        p.lineTo(s * 0.82, s * 0.82)
    elif name == "copy":
        p.addRoundedRect(QRectF(s * 0.18, s * 0.18, s * 0.46, s * 0.46), 4, 4)
        p.moveTo(s * 0.36, s * 0.70)
        p.lineTo(s * 0.36, s * 0.78)
        p.lineTo(s * 0.80, s * 0.78)
        p.lineTo(s * 0.80, s * 0.36)
        p.lineTo(s * 0.70, s * 0.36)
    elif name == "star":
        import math

        cx, cy, r1, r2 = s * 0.5, s * 0.52, s * 0.34, s * 0.14
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rr = r1 if i % 2 == 0 else r2
            x, y = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
            if i == 0:
                p.moveTo(x, y)
            else:
                p.lineTo(x, y)
        p.closeSubpath()
    elif name == "trash":
        p.moveTo(s * 0.22, s * 0.28)
        p.lineTo(s * 0.78, s * 0.28)
        p.moveTo(s * 0.40, s * 0.28)
        p.lineTo(s * 0.42, s * 0.18)
        p.lineTo(s * 0.58, s * 0.18)
        p.lineTo(s * 0.60, s * 0.28)
        p.moveTo(s * 0.30, s * 0.28)
        p.lineTo(s * 0.34, s * 0.82)
        p.lineTo(s * 0.66, s * 0.82)
        p.lineTo(s * 0.70, s * 0.28)
    elif name == "save":
        p.moveTo(s * 0.30, s * 0.20)
        p.lineTo(s * 0.70, s * 0.20)
        p.lineTo(s * 0.70, s * 0.82)
        p.lineTo(s * 0.50, s * 0.64)
        p.lineTo(s * 0.30, s * 0.82)
        p.closeSubpath()
    elif name == "pin":
        p.moveTo(s * 0.38, s * 0.18)
        p.lineTo(s * 0.62, s * 0.18)
        p.moveTo(s * 0.42, s * 0.18)
        p.lineTo(s * 0.42, s * 0.52)
        p.lineTo(s * 0.28, s * 0.64)
        p.lineTo(s * 0.72, s * 0.64)
        p.lineTo(s * 0.58, s * 0.52)
        p.lineTo(s * 0.58, s * 0.18)
        p.moveTo(s * 0.50, s * 0.64)
        p.lineTo(s * 0.50, s * 0.86)
    elif name == "more":
        for i in range(3):
            p.addEllipse(QRectF(s * 0.20 + i * s * 0.22, s * 0.46, s * 0.10, s * 0.10))
    elif name == "gear":
        p.addEllipse(QRectF(s * 0.38, s * 0.38, s * 0.24, s * 0.24))
        p.addEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))
    elif name == "close":
        p.moveTo(s * 0.28, s * 0.28)
        p.lineTo(s * 0.72, s * 0.72)
        p.moveTo(s * 0.72, s * 0.28)
        p.lineTo(s * 0.28, s * 0.72)
    elif name == "theme":
        p.addEllipse(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60))
        p.moveTo(s * 0.50, s * 0.20)
        p.lineTo(s * 0.50, s * 0.80)
    elif name == "check":
        p.moveTo(s * 0.24, s * 0.52)
        p.lineTo(s * 0.42, s * 0.70)
        p.lineTo(s * 0.78, s * 0.30)
    elif name == "folder":
        p.moveTo(s * 0.18, s * 0.30)
        p.lineTo(s * 0.42, s * 0.30)
        p.lineTo(s * 0.50, s * 0.40)
        p.lineTo(s * 0.82, s * 0.40)
        p.lineTo(s * 0.82, s * 0.76)
        p.lineTo(s * 0.18, s * 0.76)
        p.closeSubpath()
    elif name == "wand":
        # 魔法棒 + 星点
        p.moveTo(s * 0.24, s * 0.78)
        p.lineTo(s * 0.66, s * 0.36)
        p.moveTo(s * 0.70, s * 0.20)
        p.lineTo(s * 0.70, s * 0.32)
        p.moveTo(s * 0.64, s * 0.26)
        p.lineTo(s * 0.76, s * 0.26)
        p.moveTo(s * 0.30, s * 0.26)
        p.lineTo(s * 0.30, s * 0.36)
        p.moveTo(s * 0.25, s * 0.31)
        p.lineTo(s * 0.35, s * 0.31)
    return p


def line_icon(name: str, color: str, filled: bool = False, size: int = 18) -> QIcon:
    """返回指定颜色/尺寸的线性图标。filled=True 时填充（用于收藏的实心星）。"""
    dpr = 2
    pm = QPixmap(_BASE * dpr, _BASE * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color), _BASE * 0.085, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(QColor(color) if filled else Qt.NoBrush)
    p.drawPath(_path(name))
    p.end()
    pm = pm.scaled(size * dpr, size * dpr, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pm.setDevicePixelRatio(dpr)
    return QIcon(pm)
