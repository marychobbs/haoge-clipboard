"""剪贴板历史列表：EcoPaste 风格的窄卡片流。"""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QMimeData, QPoint, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QDrag,
    QFont,
    QFontMetricsF,
    QPixmap,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import theme as theme_mod
from ..clipboard import ClipItem
from ..dragout import materialize
from .line_icons import line_icon

THUMB_H = 92
MAX_PREVIEW_LINES = 3


def rel_time(dt: datetime) -> str:
    now = datetime.now()
    delta = now - dt
    sec = delta.total_seconds()
    if sec < 60:
        return "刚刚"
    if sec < 3600:
        return f"{int(sec // 60)} 分钟前"
    if dt.date() == now.date():
        return f"今天 {dt:%H:%M}"
    days = (now.date() - dt.date()).days
    if days == 1:
        return f"昨天 {dt:%H:%M}"
    if dt.year == now.year:
        return f"{dt:%m月%d日 %H:%M}"
    return f"{dt:%Y-%m-%d}"


def _kind_name(item: ClipItem) -> str:
    return {
        "image": "图片",
        "text": "文本",
        "html": "HTML",
        "rtf": "富文本",
        "files": "文件",
    }.get(item.kind, item.kind)


def _size_name(item: ClipItem) -> str:
    if item.kind == "files":
        return f"{len(item.files)} 项"
    if item.kind == "image" and item.image is not None:
        return f"{item.image.width()}×{item.image.height()}"
    n = len(item.text or item.html or item.rtf)
    return f"{n} 个字符"


def fit_lines(text: str, font: QFont, width: float, max_lines: int) -> tuple[list[str], bool]:
    """按像素宽度断行（保留原有换行），最多取 max_lines 行；返回 (行列表, 是否被截断)。"""
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    lines: list[str] = []
    truncated = False
    for para in text.splitlines():
        if len(lines) >= max_lines:
            truncated = True
            break
        if not para.strip():
            continue
        layout = QTextLayout(para, font)
        layout.setTextOption(opt)
        layout.beginLayout()
        while len(lines) < max_lines:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(max(40.0, width))
            start, length = line.textStart(), line.textLength()
            lines.append(para[start:start + length].rstrip())
        if len(lines) >= max_lines and layout.createLine().isValid():
            truncated = True
        layout.endLayout()
    if len(lines) >= max_lines and not truncated:
        truncated = sum(len(para) for para in text.splitlines()) > sum(len(x) for x in lines)
    if lines and truncated:
        lines[-1] = lines[-1].rstrip() + "…"
    return lines, truncated


class ClipCard(QFrame):
    """单条记录卡片：类型/大小/时间 + 内容预览 + 右侧操作按钮。"""

    selected = Signal(object)
    copy_clicked = Signal(object)
    star_clicked = Signal(object)
    delete_clicked = Signal(object)
    save_clicked = Signal(object)
    activated = Signal(object)

    def __init__(self, item: ClipItem, parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self._press_pos: QPoint | None = None
        self._body_range: tuple[int, int] | None = None
        self.setObjectName("ClipCard")
        # 水平 Expanding 跟随容器宽度：拖宽拖窄都同步，不按内容撑大；垂直固定高度
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        c = theme_mod.palette()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(11, 8, 8, 10)
        lay.setSpacing(6)

        # ---- 头部：类型 · 大小 · 时间 + 按钮 ----
        head = QHBoxLayout()
        head.setSpacing(3)
        meta = QLabel(f"{_kind_name(item)} · {_size_name(item)} · {rel_time(item.created)}")
        meta.setObjectName("CardMeta")
        meta.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        head.addWidget(meta)
        head.addStretch(1)

        self.btn_copy = self._icon_button("copy", "复制回剪贴板", c["muted"], self._on_copy)
        self.btn_save = self._icon_button("save", "保存为文件…", c["muted"], self._on_save)
        starred = bool(getattr(item, "starred", False))
        self.btn_star = self._icon_button(
            "star",
            "取消收藏" if starred else "收藏",
            c["accent"] if starred else c["muted"],
            self._on_star,
            filled=starred,
        )
        self.btn_del = self._icon_button("trash", "删除", c["muted"], self._on_delete)
        for b in (self.btn_copy, self.btn_save, self.btn_star, self.btn_del):
            head.addWidget(b)
        lay.addLayout(head)

        # ---- 内容 ----
        if item.kind == "image" and item.image is not None:
            pm = QPixmap.fromImage(item.image).scaledToHeight(THUMB_H, Qt.SmoothTransformation)
            if pm.width() > 330:
                pm = pm.copy(0, 0, 330, pm.height())
            holder = QLabel()
            holder.setPixmap(pm)
            holder.setFixedHeight(THUMB_H)
            holder.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            lay.addWidget(holder)
            self._body_lbl = None
        else:
            self._body_lbl = QLabel()
            self._body_lbl.setObjectName("CardBody")
            self._body_lbl.setWordWrap(False)
            # Ignored：标签不参与宽度分配，宽度纯跟随卡片，避免单行长文本把卡片撑大后拖窄收不回
            self._body_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            f = QFont("Microsoft YaHei UI")
            f.setPointSize(9)
            self._body_lbl.setFont(f)
            lay.addWidget(self._body_lbl)
            self._refit_body()

        self.set_selected(False)

    # ---- 正文按可用宽度断行 ----
    def _refit_body(self) -> None:
        lbl = self._body_lbl
        if lbl is None:
            return
        item = self.item
        if item.kind == "files":
            body = "\n".join(p.rsplit("\\", 1)[-1] for p in item.files[:MAX_PREVIEW_LINES + 1])
        else:
            body = (item.text or item.html or item.rtf).strip()
        if not body:
            body = "（空白内容）"
        fm = QFontMetricsF(lbl.font())
        width = max(120.0, (self.width() - 26) if self.width() > 80 else 316.0)
        lines, _ = fit_lines(body, lbl.font(), width, MAX_PREVIEW_LINES)
        lbl.setText("\n".join(lines) if lines else "（空白内容）")
        lbl.setFixedHeight(int(fm.lineSpacing() * max(1, len(lines)) + 2))

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        if self._body_lbl is not None:
            self._refit_body()

    def _on_copy(self) -> None:
        self.copy_clicked.emit(self.item)

    # ---- 复制成功的视觉反馈 ----
    @staticmethod
    def _toggle_state(w, name: str, on: bool) -> None:
        w.setProperty(name, "true" if on else "false")
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()

    def flash_copied(self) -> None:
        """按钮变成打勾并高亮，卡片描边同时闪一下，1.3 秒后复原。"""
        self.btn_copy.setIcon(line_icon("check", "#ffffff", size=16))
        self.btn_copy.setToolTip("已复制回剪贴板")
        self._toggle_state(self.btn_copy, "copied", True)
        self._toggle_state(self, "copied", True)
        if getattr(self, "_copy_timer", None) is None:
            self._copy_timer = QTimer(self)
            self._copy_timer.setSingleShot(True)
            self._copy_timer.timeout.connect(self._clear_copied)
        self._copy_timer.start(1300)

    def _clear_copied(self) -> None:
        c = theme_mod.palette()
        self.btn_copy.setIcon(line_icon("copy", c["muted"], size=16))
        self.btn_copy.setToolTip("复制回剪贴板")
        self._toggle_state(self.btn_copy, "copied", False)
        self._toggle_state(self, "copied", False)

    def _on_save(self) -> None:
        self.save_clicked.emit(self.item)

    def _on_star(self) -> None:
        self.star_clicked.emit(self.item)

    def _on_delete(self) -> None:
        self.delete_clicked.emit(self.item)

    def _icon_button(self, name: str, tip: str, color: str, slot, filled: bool = False) -> QToolButton:
        b = QToolButton(self)
        b.setObjectName("CardBtn")
        b.setIcon(line_icon(name, color, filled=filled, size=16))
        b.setIconSize(QSize(16, 16))
        b.setFixedSize(24, 24)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        return b

    def set_selected(self, on: bool) -> None:
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    # ---- 交互：单击选中 / 双击复制 / 拖拽导出 ----
    def mousePressEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton:
            self._press_pos = e.pos()
            self.selected.emit(self.item)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._press_pos is None or not (e.buttons() & Qt.LeftButton):
            return
        if (e.pos() - self._press_pos).manhattanLength() < 12:
            return
        self._press_pos = None
        path = materialize(self.item)
        if not path:
            return
        drag = QDrag(self)
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(str(path))])
        drag.setMimeData(md)
        drag.exec(Qt.CopyAction)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        self._press_pos = None
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton:
            self.activated.emit(self.item)
        super().mouseDoubleClickEvent(e)


class ClipList(QScrollArea):
    """纵向卡片流，内部用 QVBoxLayout 排布。"""

    selected = Signal(object)
    copy_clicked = Signal(object)
    star_clicked = Signal(object)
    delete_clicked = Signal(object)
    save_clicked = Signal(object)
    activated = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ClipScroll")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._holder = QWidget()
        self._holder.setObjectName("ClipHolder")
        self._lay = QVBoxLayout(self._holder)
        self._lay.setContentsMargins(0, 0, 8, 0)
        self._lay.setSpacing(6)
        self._lay.addStretch(1)
        self.setWidget(self._holder)

        self._cards: list[ClipCard] = []
        self._selected_item: ClipItem | None = None

    def set_items(self, items: list[ClipItem]) -> None:
        while self._lay.count() > 1:
            it = self._lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._cards = []

        for item in items:
            card = ClipCard(item, self._holder)
            for sig, target in (
                (card.selected, self.selected),
                (card.copy_clicked, self.copy_clicked),
                (card.star_clicked, self.star_clicked),
                (card.delete_clicked, self.delete_clicked),
                (card.save_clicked, self.save_clicked),
                (card.activated, self.activated),
            ):
                sig.connect(target)
            self._lay.insertWidget(self._lay.count() - 1, card)
            self._cards.append(card)

        if self._cards:
            self.select(items[0])
        else:
            self._selected_item = None

    def select(self, item: ClipItem | None) -> None:
        self._selected_item = item
        for card in self._cards:
            card.set_selected(card.item is item)

    def selected_item(self) -> ClipItem | None:
        return self._selected_item

    def cards(self) -> list[ClipCard]:
        return list(self._cards)

    def card_for(self, item: ClipItem) -> ClipCard | None:
        for card in self._cards:
            if card.item is item:
                return card
        return None
