"""“粘贴为文件”对话框：可编辑文件名/扩展名/目标目录，带内容预览。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import naming, saver
from ..clipboard import ClipItem

COMMON_EXTS = [
    "txt", "md", "json", "csv", "html", "url", "py", "js", "ts", "sql", "xml",
    "yaml", "ini", "log", "png", "jpg", "webp", "bmp", "gif", "rtf", "zip",
]


class SaveDialog(QDialog):
    def __init__(self, item: ClipItem, cfg, out_dir: Path, parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self.cfg = cfg
        self.setWindowTitle("粘贴为文件 · PasteMate")
        self.setMinimumWidth(620)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.result_path: Path | None = None

        ext, label = saver.menu_ext_for(item, cfg)
        self.item.ext, self.item.label = ext, label
        src_orig = saver.source_file(item)
        if src_orig is not None:
            # 剪贴板里是磁盘上的原文件：默认沿用原文件名
            base = src_orig.stem
        else:
            base = naming.build_basename(
                str(cfg.get("filename_pattern", "Clip_{datetime}")),
                counter=0,
                width=item.image.width() if item.image else 0,
                height=item.image.height() if item.image else 0,
                kind=item.kind,
            )

        root = QWidget(self)
        root.setObjectName("Root")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)

        lay = QVBoxLayout(root)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)

        # 标题行
        head = QHBoxLayout()
        title = QLabel("粘贴为文件")
        title.setObjectName("HeaderTitle")
        chip = QLabel(f"{item.kind_label} · {label}")
        chip.setObjectName("Chip")
        head.addWidget(title)
        head.addWidget(chip)
        head.addStretch(1)
        lay.addLayout(head)

        # 预览
        preview_card = QWidget()
        preview_card.setObjectName("Card")
        preview_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        pv = QVBoxLayout(preview_card)
        pv.setContentsMargins(12, 12, 12, 12)
        if item.image is not None and item.kind == "image":
            lbl = QLabel()
            pm = QPixmap.fromImage(item.image)
            lbl.setPixmap(
                pm.scaled(560, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            lbl.setAlignment(Qt.AlignCenter)
            pv.addWidget(lbl)
        else:
            box = QPlainTextEdit()
            box.setReadOnly(True)
            box.setPlainText(self._text_preview(item))
            box.setFixedHeight(130)
            f = QFont("Consolas")
            f.setPointSize(9)
            box.setFont(f)
            pv.addWidget(box)
        lay.addWidget(preview_card)

        # 文件名 + 扩展名
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("文件名"))
        self.ed_name = QLineEdit(base)
        self.ed_name.selectAll()
        self.cbo_ext = QComboBox()
        self.cbo_ext.setEditable(True)
        self.cbo_ext.addItems(COMMON_EXTS)
        self.cbo_ext.setCurrentText(ext)
        self.cbo_ext.setFixedWidth(110)
        if src_orig is not None:
            # 原文件直接复制，格式跟随原文件，这里改为只读展示原后缀
            self.cbo_ext.setEnabled(False)
            self.cbo_ext.setCurrentText(src_orig.suffix.lstrip(".").lower() or "自动")
        name_row.addWidget(self.ed_name, 1)
        name_row.addWidget(self.cbo_ext)
        lay.addLayout(name_row)

        # 目录
        dir_row = QHBoxLayout()
        dir_row.addWidget(QLabel("保存到"))
        self.ed_dir = QLineEdit(str(out_dir))
        btn_browse = QPushButton("选择…")
        btn_browse.clicked.connect(self._browse)
        dir_row.addWidget(self.ed_dir, 1)
        dir_row.addWidget(btn_browse)
        lay.addLayout(dir_row)

        self.chk_remember = QCheckBox("记住这个位置作为默认保存目录")
        self.chk_remember.setChecked(True)
        lay.addWidget(self.chk_remember)
        lay.addStretch(1)

        # 按钮
        btns = QHBoxLayout()
        self.lbl_hint = QLabel("回车保存 · Esc 取消 · Ctrl+Enter 保存并打开目录")
        self.lbl_hint.setObjectName("Muted")
        btns.addWidget(self.lbl_hint, 1)
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("保存")
        btn_save.setObjectName("Primary")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        lay.addLayout(btns)

        self.ed_name.setFocus()

    @staticmethod
    def _text_preview(item: ClipItem) -> str:
        body = item.text or item.html or item.rtf
        if item.kind == "files":
            return "\n".join(item.files)
        return body[:1500]

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择保存目录", self.ed_dir.text())
        if d:
            self.ed_dir.setText(d)

    def _save(self) -> None:
        out_dir = Path(self.ed_dir.text().strip() or ".").expanduser()
        base = self.ed_name.text().strip() or naming.build_basename("Clip_{datetime}")
        if self.item.kind == "files":
            path = saver.save_item(self.item, out_dir, base, "", self.cfg)
            if path is None:
                self.lbl_hint.setText("保存失败，请检查目录权限或磁盘空间")
                return
            if self.chk_remember.isChecked():
                self.cfg.set("last_dir", str(out_dir))
            self.result_path = path
            self.accept()
            return
        base = naming.with_ext(base, self.cbo_ext.currentText().strip().lstrip("."))
        ext = "jpg" if base.lower().endswith((".jpg", ".jpeg")) else (
            base.rsplit(".", 1)[-1] if "." in base else "txt"
        )
        self.item.ext = ext
        stem = base.rsplit(".", 1)[0] if "." in base else base
        path = saver.save_item(self.item, out_dir, stem, ext, self.cfg)
        if path is None:
            self.lbl_hint.setText("保存失败，请检查目录权限或磁盘空间")
            return
        if self.chk_remember.isChecked():
            self.cfg.set("last_dir", str(out_dir))
        self.result_path = path
        self.accept()
