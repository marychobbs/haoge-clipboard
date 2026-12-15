"""程序图标（纯代码绘制，不依赖外部图片资源）。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap


def _paint(size: int) -> QPixmap:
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

    # 文件纸张
    paper = QRectF(size * 0.26, size * 0.24, size * 0.48, size * 0.56)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(paper, size * 0.06, size * 0.06)

    # 折角
    p.setBrush(QColor("#D8E3FF"))
    fold = QRectF(paper.right() - size * 0.16, paper.top(), size * 0.16, size * 0.16)
    p.drawPolygon(
        [
            fold.topLeft(),
            fold.topRight(),
            fold.bottomRight(),
        ]
    )

    # 文本线
    p.setPen(QPen(QColor("#9DB6F5"), max(1.0, size * 0.035)))
    for i in range(3):
        y = paper.top() + size * (0.24 + i * 0.11)
        p.drawLine(int(paper.left() + size * 0.08), int(y), int(paper.right() - size * 0.1 - (size * 0.06 if i == 2 else 0)), int(y))

    # 底部箭头（粘贴）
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


def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(_paint(s))
    return ic


def ensure_ico(path: Path) -> bool:
    """用 Pillow 生成多尺寸 .ico，供打包/快捷方式使用。"""
    try:
        from PIL import Image

        png = _paint(256).toImage()
        png.save(str(path.with_suffix(".png")), "PNG")
        img = Image.open(str(path.with_suffix(".png")))
        img.save(str(path), format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        return True
    except Exception:
        return False
