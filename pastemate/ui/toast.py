"""轻量提示条：托盘隐藏时用它给出“已保存”反馈。"""
from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget

from .. import theme as theme_mod

_alive: list["Toast"] = []


class Toast(QWidget):
    def __init__(self, text: str, ms: int = 2600) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        c = theme_mod.palette()
        box = QWidget(self)
        box.setObjectName("ToastBox")
        box.setStyleSheet(
            f"""
            #ToastBox {{
                background: {c['surface']};
                border: 1px solid {c['border']};
                border-radius: 10px;
            }}
            QLabel {{ color: {c['text']}; font-size: 13px; }}
            """
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(18, 12, 18, 12)
        lbl = QLabel(text, box)
        lbl.setWordWrap(True)
        bl.addWidget(lbl)
        lay.addWidget(box)

        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._effect.setOpacity(1.0)

        self.adjustSize()
        self._place()
        QTimer.singleShot(ms, self._fade_out)

    def _place(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        g = screen.availableGeometry()
        self.adjustSize()
        x = g.right() - self.width() - 28
        y = g.bottom() - self.height() - 28
        self.move(int(x), int(y))

    def _fade_out(self) -> None:
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(320)
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self.close)
        self._anim.start()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self in _alive:
            _alive.remove(self)
        super().closeEvent(event)


def show_toast(text: str, ms: int = 2600) -> Toast:
    t = Toast(text, ms)
    _alive.append(t)
    t.show()
    return t
