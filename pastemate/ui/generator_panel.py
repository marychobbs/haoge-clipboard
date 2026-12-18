"""生成器弹窗：UUID / 密码双标签面板。

结果通过回调交给主窗口复制或入库；面板按需创建、关闭销毁。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QDialog,
    QWidget,
)

from .. import theme as theme_mod
from ..generators import password_gen, uuid_gen
from .toast import show_toast


class GeneratorPanel(QDialog):
    def __init__(self, cfg, on_add_history: Callable[[str, str], None], parent=None) -> None:
        """on_add_history(text, label)：把一条结果加入历史（label 如 UUID / 密码）。"""
        super().__init__(parent)
        self.cfg = cfg
        self._on_add = on_add_history
        self._results: list[str] = []
        self._pwd_visible = False

        self.setWindowTitle("生成器")
        # 宽度固定、不可左右拖拽；高度只允许向下加高（最小高度 600，可继续拉高）
        self.setMinimumSize(560, 600)
        self.setMaximumWidth(560)
        self.resize(560, 640)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        root = QWidget(self)
        root.setObjectName("Root")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(10)

        # 标题
        head = QHBoxLayout()
        title = QLabel("✨ 生成器")
        title.setObjectName("HeaderTitle")
        head.addWidget(title)
        head.addStretch(1)
        lay.addLayout(head)

        # 分段按钮式标签：UUID / 密码 一眼可点
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.addTab("UUID")
        self.tabs.addTab("密码")
        lay.addWidget(self.tabs)
        self._style_segmented_tabs()

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)

        self._build_uuid_page()
        self._build_pwd_page()

        self.tabs.currentChanged.connect(self._on_tab_changed)
        start_tab = str(cfg.get("gen_tab", "uuid"))
        self.tabs.setCurrentIndex(1 if start_tab == "pwd" else 0)

        # 底部：复制选中 / 复制全部 / 加入历史 / 导出
        bottom = QHBoxLayout()
        self.btn_copy_sel = QPushButton("复制选中")
        self.btn_copy_all = QPushButton("复制全部")
        self.btn_add_all = QPushButton("全部加入历史")
        self.btn_export = QPushButton("导出 txt")
        self.btn_copy_sel.clicked.connect(self._copy_selected)
        self.btn_copy_all.clicked.connect(self._copy_all)
        self.btn_add_all.clicked.connect(self._add_all_to_history)
        self.btn_export.clicked.connect(self._export_txt)
        bottom.addWidget(self.btn_copy_sel)
        bottom.addWidget(self.btn_copy_all)
        bottom.addWidget(self.btn_add_all)
        bottom.addStretch(1)
        bottom.addWidget(self.btn_export)
        lay.addLayout(bottom)

        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("Muted")
        lay.addWidget(self.lbl_status)

        self._apply_controls_font()

    def _style_segmented_tabs(self) -> None:
        """把标签页渲染成分段按钮组：浅底圆角槽 + 选中实心主题色块，一眼可点。"""
        c = theme_mod.palette(theme_mod.current())
        self.tabs.setStyleSheet(f"""
            QTabBar {{
                background: {c['surface2']};
                border: 1px solid {c['border']};
                border-radius: 10px;
                padding: 4px;
            }}
            QTabBar::tab {{
                min-width: 84px;
                min-height: 30px;
                padding: 6px 18px;
                border: none;
                border-radius: 7px;
                background: transparent;
                color: {c['muted']};
                font-size: 13px;
                font-weight: 600;
            }}
            QTabBar::tab:hover {{
                background: {c['surface']};
                color: {c['text']};
            }}
            QTabBar::tab:selected {{
                background: {c['accent']};
                color: {c['accent_text']};
            }}
            QTabBar::tab:selected:hover {{
                background: {c['accent_hover']};
            }}
        """)

    def _apply_controls_font(self) -> None:
        """统一面板内所有控件的字体与高度，避免大小不协调 / 裁切。

        QStackedWidget 层级下部分控件不继承 app 默认字体、也会被压到
        默认高度以下，导致中文回退或文字只显示上半截。这里统一套用全局
        中文字体 9pt（与主窗口卡片正文一致），可输入类控件兜底 32px 高度。
        """
        f = QFont("Microsoft YaHei UI")
        f.setPointSize(9)
        spinboxes = set(self.findChildren(QSpinBox))
        for w in self.findChildren(QWidget):
            if w not in spinboxes:
                w.setFont(f)
        for w in self.findChildren(QComboBox):
            w.view().setFont(f)
            w.setMinimumHeight(32)
            w.setEditable(False)
        # QSpinBox 与设置页保持一致：显式给到与设置页相同的高度（33px），
        # 并用专属样式把上下内边距压到与高度匹配，避免全局 padding:6px 在矮框里
        # 把数字基线挤到下边；垂直居中由 AlignVCenter 保证。
        for w in self.findChildren(QSpinBox):
            w.setMinimumHeight(33)
            w.setAlignment(Qt.AlignVCenter)
            w.setStyleSheet(
                "QSpinBox { padding: 0px 10px; }"
                "QSpinBox::up-button, QSpinBox::down-button { width: 18px; }"
            )
        for w in self.findChildren(QLineEdit):
            w.setMinimumHeight(32)
        for w in self.findChildren(QPushButton):
            w.setMinimumHeight(32)
            w.setStyleSheet("QPushButton { padding: 6px 14px; }")
        for lst in self.findChildren(QListWidget):
            # 结果列表行距收紧：压缩项内边距与外边距，贴近图5 的紧凑样式
            lst.setStyleSheet(
                "QListWidget::item { padding: 5px 10px; margin: 2px 4px; }"
            )

    # ---------------- UUID 页 ----------------
    def _build_uuid_page(self) -> None:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setSpacing(8)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.cbo_uuid_ver = QComboBox()
        for vk, vn in (("v4", "v4 随机"), ("v1", "v1 时间+MAC"), ("v3", "v3 名称哈希"), ("v5", "v5 名称哈希")):
            self.cbo_uuid_ver.addItem(vn, vk)
        self.cbo_uuid_ver.currentIndexChanged.connect(self._sync_uuid_name_state)
        form.addRow("版本", self.cbo_uuid_ver)

        self.spin_uuid_count = QSpinBox()
        self.spin_uuid_count.setRange(1, 100)
        self.spin_uuid_count.setValue(int(self.cfg.get("uuid_count", 1)))
        form.addRow("数量", self.spin_uuid_count)

        self.cbo_uuid_ns = QComboBox()
        self.cbo_uuid_ns.addItem("DNS", "dns")
        self.cbo_uuid_ns.addItem("URL", "url")
        self.cbo_uuid_ns.addItem("OID", "oid")
        self.cbo_uuid_ns.addItem("X.500", "x500")
        form.addRow("命名空间", self.cbo_uuid_ns)

        self.ed_uuid_name = QLineEdit()
        self.ed_uuid_name.setPlaceholderText("v3/v5 名称，同名出同码")
        form.addRow("名称", self.ed_uuid_name)

        # 格式行
        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(16)
        self.cbo_uuid_case = QComboBox()
        self.cbo_uuid_case.addItem("小写", "lower")
        self.cbo_uuid_case.addItem("大写", "upper")
        self.chk_uuid_dashes = QCheckBox("带横线")
        self.chk_uuid_dashes.setChecked(True)
        self.cbo_uuid_wrap = QComboBox()
        self.cbo_uuid_wrap.addItem("无包裹", "none")
        self.cbo_uuid_wrap.addItem("{}", "braces")
        self.cbo_uuid_wrap.addItem("()", "parens")
        self.cbo_uuid_extra = QComboBox()
        self.cbo_uuid_extra.addItem("普通", "plain")
        self.cbo_uuid_extra.addItem("C# Guid", "csharp")
        self.cbo_uuid_extra.addItem("字节数组", "bytes")
        self.cbo_uuid_extra.addItem("十六进制", "hex")
        fmt_row.addWidget(self.cbo_uuid_case)
        fmt_row.addWidget(self.chk_uuid_dashes)
        fmt_row.addWidget(self.cbo_uuid_wrap)
        fmt_row.addWidget(self.cbo_uuid_extra)
        fmt_row.addStretch(1)
        form.addRow("格式", fmt_row)
        v.addLayout(form)

        self._sync_uuid_name_state()

        gen_row = QHBoxLayout()
        self.btn_uuid_gen = QPushButton("生成 UUID")
        self.btn_uuid_gen.setObjectName("Primary")
        self.btn_uuid_gen.clicked.connect(self._gen_uuid)
        gen_row.addWidget(self.btn_uuid_gen)
        gen_row.addStretch(1)
        v.addLayout(gen_row)

        self.uuid_list = QListWidget()
        self.uuid_list.setSelectionMode(QListWidget.ExtendedSelection)
        self.uuid_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.uuid_list.customContextMenuRequested.connect(self._show_list_menu)
        self.uuid_list.itemDoubleClicked.connect(self._copy_one)
        v.addWidget(self.uuid_list, 1)

        # 解析校验 / 互转
        parse_card = QWidget()
        parse_card.setObjectName("Card")
        pv = QVBoxLayout(parse_card)
        pv.setContentsMargins(12, 10, 12, 10)
        pv.addWidget(QLabel("解析校验 / 格式互转"))
        self.ed_uuid_parse = QLineEdit()
        self.ed_uuid_parse.setPlaceholderText("粘贴一个 UUID，查看版本/格式，或在上方选格式后互转")
        pv.addWidget(self.ed_uuid_parse)
        parse_row = QHBoxLayout()
        self.btn_uuid_parse = QPushButton("校验")
        self.btn_uuid_parse.clicked.connect(self._parse_uuid)
        self.btn_uuid_convert = QPushButton("按上方格式转换")
        self.btn_uuid_convert.clicked.connect(self._convert_uuid)
        parse_row.addWidget(self.btn_uuid_parse)
        parse_row.addWidget(self.btn_uuid_convert)
        parse_row.addStretch(1)
        pv.addLayout(parse_row)
        self.lbl_uuid_parse = QLabel("")
        self.lbl_uuid_parse.setObjectName("Muted")
        pv.addWidget(self.lbl_uuid_parse)
        v.addWidget(parse_card)

        self.stack.addWidget(page)

    def _sync_uuid_name_state(self) -> None:
        ver = self.cbo_uuid_ver.currentData()
        need = ver in ("v3", "v5")
        self.cbo_uuid_ns.setEnabled(need)
        self.ed_uuid_name.setEnabled(need)

    def _gen_uuid(self) -> None:
        ver = self.cbo_uuid_ver.currentData()
        ns = self.cbo_uuid_ns.currentData()
        name = self.ed_uuid_name.text().strip()
        count = self.spin_uuid_count.value()
        case = self.cbo_uuid_case.currentData()
        dashes = self.chk_uuid_dashes.isChecked()
        wrap = self.cbo_uuid_wrap.currentData()
        extra = self.cbo_uuid_extra.currentData()

        uuids = uuid_gen.generate(ver, count=count, namespace=ns, name=name)
        self._results = [
            uuid_gen.format_uuid(u, case=case, dashes=dashes, wrap=wrap, extra=extra)
            for u in uuids
        ]
        self._fill_list(self.uuid_list, self._results, masked=False)
        self._status(f"已生成 {len(self._results)} 个 UUID")

    def _parse_uuid(self) -> None:
        info = uuid_gen.inspect(self.ed_uuid_parse.text())
        if not info["valid"]:
            self.lbl_uuid_parse.setText(info["error"] or "无法识别")
            return
        parts = [info["version"], info["variant"], f"{'带横线' if info['dashes'] else '去横线'}", info["case"]]
        if info["wrapped"] != "none":
            parts.append(info["wrapped"])
        if info["time"]:
            parts.append(f"生成时间 {info['time']}")
        self.lbl_uuid_parse.setText(" · ".join(parts))

    def _convert_uuid(self) -> None:
        case = self.cbo_uuid_case.currentData()
        dashes = self.chk_uuid_dashes.isChecked()
        wrap = self.cbo_uuid_wrap.currentData()
        extra = self.cbo_uuid_extra.currentData()
        out = uuid_gen.convert(self.ed_uuid_parse.text(), case=case, dashes=dashes, wrap=wrap, extra=extra)
        if out is None:
            self.lbl_uuid_parse.setText("不是合法的 UUID，无法转换")
            return
        self.ed_uuid_parse.setText(out)
        self.lbl_uuid_parse.setText("已转换")

    # ---------------- 密码页 ----------------
    def _build_pwd_page(self) -> None:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setSpacing(8)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.spin_pwd_len = QSpinBox()
        self.spin_pwd_len.setRange(4, 64)
        self.spin_pwd_len.setValue(int(self.cfg.get("pwd_length", 16)))
        form.addRow("长度", self.spin_pwd_len)

        self.spin_pwd_count = QSpinBox()
        self.spin_pwd_count.setRange(1, 20)
        self.spin_pwd_count.setValue(int(self.cfg.get("pwd_count", 1)))
        form.addRow("数量", self.spin_pwd_count)

        char_row = QHBoxLayout()
        char_row.setSpacing(16)
        self.chk_pwd_upper = QCheckBox("大写")
        self.chk_pwd_lower = QCheckBox("小写")
        self.chk_pwd_digits = QCheckBox("数字")
        self.chk_pwd_symbols = QCheckBox("符号")
        self.chk_pwd_upper.setChecked(bool(self.cfg.get("pwd_upper", True)))
        self.chk_pwd_lower.setChecked(bool(self.cfg.get("pwd_lower", True)))
        self.chk_pwd_digits.setChecked(bool(self.cfg.get("pwd_digits", True)))
        self.chk_pwd_symbols.setChecked(bool(self.cfg.get("pwd_symbols", True)))
        for c in (self.chk_pwd_upper, self.chk_pwd_lower, self.chk_pwd_digits, self.chk_pwd_symbols):
            char_row.addWidget(c)
        char_row.addStretch(1)
        form.addRow("字符集", char_row)

        opt_row = QHBoxLayout()
        opt_row.setSpacing(16)
        self.chk_pwd_similar = QCheckBox("排除易混字符 0O1lI")
        self.chk_pwd_need_digit = QCheckBox("必含数字")
        self.chk_pwd_need_symbol = QCheckBox("必含符号")
        self.chk_pwd_similar.setChecked(bool(self.cfg.get("pwd_exclude_similar", False)))
        opt_row.addWidget(self.chk_pwd_similar)
        opt_row.addWidget(self.chk_pwd_need_digit)
        opt_row.addWidget(self.chk_pwd_need_symbol)
        opt_row.addStretch(1)
        form.addRow("选项", opt_row)

        self.cbo_pwd_mode = QComboBox()
        self.cbo_pwd_mode.addItem("密码", "pwd")
        self.cbo_pwd_mode.addItem("可读密码", "readable")
        self.cbo_pwd_mode.addItem("PIN 码（纯数字）", "pin")
        form.addRow("类型", self.cbo_pwd_mode)
        v.addLayout(form)

        gen_row = QHBoxLayout()
        self.btn_pwd_gen = QPushButton("生成密码")
        self.btn_pwd_gen.setObjectName("Primary")
        self.btn_pwd_gen.clicked.connect(self._gen_pwd)
        self.btn_pwd_toggle = QPushButton("显示/隐藏")
        self.btn_pwd_toggle.clicked.connect(self._toggle_pwd_visible)
        gen_row.addWidget(self.btn_pwd_gen)
        gen_row.addWidget(self.btn_pwd_toggle)
        gen_row.addStretch(1)
        v.addLayout(gen_row)

        self.pwd_list = QListWidget()
        self.pwd_list.setSelectionMode(QListWidget.ExtendedSelection)
        self.pwd_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pwd_list.customContextMenuRequested.connect(self._show_list_menu)
        self.pwd_list.itemDoubleClicked.connect(self._copy_one)
        v.addWidget(self.pwd_list, 1)

        self.stack.addWidget(page)

    def _pwd_options(self) -> password_gen.PasswordOptions:
        return password_gen.PasswordOptions(
            length=self.spin_pwd_len.value(),
            upper=self.chk_pwd_upper.isChecked(),
            lower=self.chk_pwd_lower.isChecked(),
            digits=self.chk_pwd_digits.isChecked(),
            symbols=self.chk_pwd_symbols.isChecked(),
            exclude_similar=self.chk_pwd_similar.isChecked(),
            need_digit=self.chk_pwd_need_digit.isChecked(),
            need_symbol=self.chk_pwd_need_symbol.isChecked(),
            count=self.spin_pwd_count.value(),
        )

    def _gen_pwd(self) -> None:
        mode = self.cbo_pwd_mode.currentData()
        if mode == "pin":
            self._results = [password_gen.generate_pin(self.spin_pwd_len.value()) for _ in range(self.spin_pwd_count.value())]
        elif mode == "readable":
            self._results = [password_gen.generate_readable(self.spin_pwd_len.value()) for _ in range(self.spin_pwd_count.value())]
        else:
            self._results = password_gen.generate(self._pwd_options())
        self._fill_list(self.pwd_list, self._results, masked=not self._pwd_visible)
        self._status(f"已生成 {len(self._results)} 个密码")

    def _toggle_pwd_visible(self) -> None:
        self._pwd_visible = not self._pwd_visible
        self._fill_list(self.pwd_list, self._results, masked=not self._pwd_visible)

    # ---------------- 列表 / 通用动作 ----------------
    def _fill_list(self, lst: QListWidget, items: list[str], masked: bool) -> None:
        lst.clear()
        for idx, it in enumerate(items, start=1):
            text = it
            if masked:
                text = "•" * min(len(it), 16)
            # 编号只用于界面展示；复制 / 入库 / 导出仍取原始值
            display = f"{idx}.  {text}"
            item = QListWidgetItem(display)
            item.setData(Qt.UserRole, it)
            if not masked:
                item.setFont(self._mono())
            lst.addItem(item)

    @staticmethod
    def _mono():
        f = QFont("Consolas")
        f.setPointSize(10)
        return f

    def _current_list(self) -> QListWidget:
        return self.uuid_list if self.tabs.currentIndex() == 0 else self.pwd_list

    def _selected_texts(self) -> list[str]:
        """当前列表里被选中的条目（取原始值）；未选中返回空列表。"""
        lst = self._current_list()
        texts = [item.data(Qt.UserRole) or item.text() for item in lst.selectedItems()]
        return [t for t in texts if t]

    def _copy_one(self, item: QListWidgetItem) -> None:
        text = item.data(Qt.UserRole) or item.text()
        QGuiApplication.clipboard().setText(text)
        self._status("已复制单行")
        show_toast("✔ 已复制到剪贴板")

    def _copy_selected(self) -> None:
        picked = self._selected_texts()
        if not picked:
            self._status("没有选中的条目")
            return
        QGuiApplication.clipboard().setText("\n".join(picked))
        self._status(f"已复制选中 {len(picked)} 条到剪贴板")
        show_toast(f"✔ 已复制选中 {len(picked)} 条")

    def _copy_all(self) -> None:
        if not self._results:
            self._status("还没有可复制的结果")
            return
        QGuiApplication.clipboard().setText("\n".join(self._results))
        self._status(f"已复制全部 {len(self._results)} 条到剪贴板")
        show_toast(f"✔ 已复制全部 {len(self._results)} 条")

    def _show_list_menu(self, pos) -> None:
        lst = self._current_list()
        item = lst.itemAt(pos)
        if item is not None and not item.isSelected():
            lst.clearSelection()
            item.setSelected(True)

        menu = QMenu(self)
        act_copy_one = menu.addAction("复制当前条")
        act_copy_sel = menu.addAction(f"复制选中（{len(lst.selectedItems())} 条）")
        act_copy_sel.setEnabled(bool(lst.selectedItems()))
        menu.addSeparator()
        act_copy_all = menu.addAction("复制全部")
        act_copy_all.setEnabled(bool(self._results))

        chosen = menu.exec(lst.mapToGlobal(pos))
        if chosen == act_copy_one:
            if item is not None:
                self._copy_one(item)
        elif chosen == act_copy_sel:
            self._copy_selected()
        elif chosen == act_copy_all:
            self._copy_all()

    def _add_all_to_history(self) -> None:
        picked = self._selected_texts()
        target = picked if picked else self._results
        if not target:
            self._status("还没有可加入的结果")
            return
        label = "UUID" if self.tabs.currentIndex() == 0 else "密码"
        for text in target:
            self._on_add(text, label)
        scope = "选中" if picked else "全部"
        self._status(f"已加入历史 {len(target)} 条（{scope}）")

    def _export_txt(self) -> None:
        picked = self._selected_texts()
        target = picked if picked else self._results
        if not target:
            self._status("还没有可导出的结果")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出为 txt", "generator.txt", "文本文件 (*.txt)")
        if not path:
            return
        Path(path).write_text("\n".join(target), encoding="utf-8")
        self._status(f"已导出 {len(target)} 条：{path}")

    def _on_tab_changed(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        self.cfg.set("gen_tab", "uuid" if idx == 0 else "pwd")

    def _status(self, text: str) -> None:
        self.lbl_status.setText(text)
        QTimer.singleShot(4000, lambda: self.lbl_status.setText(""))

    def closeEvent(self, event) -> None:  # noqa: N802
        # 非模态关闭（点 ✕ / 快捷键收起）时也把参数写回配置
        self._persist_settings()
        if hasattr(self, "on_closed") and callable(self.on_closed):
            self.on_closed()
        super().closeEvent(event)

    def _persist_settings(self) -> None:
        """把面板参数写回配置，下次打开保持。"""
        self.cfg.set("uuid_count", self.spin_uuid_count.value())
        self.cfg.set("uuid_version", self.cbo_uuid_ver.currentData())
        self.cfg.set("uuid_case", self.cbo_uuid_case.currentData())
        self.cfg.set("uuid_dashes", self.chk_uuid_dashes.isChecked())
        self.cfg.set("uuid_wrap", self.cbo_uuid_wrap.currentData())
        self.cfg.set("pwd_length", self.spin_pwd_len.value())
        self.cfg.set("pwd_count", self.spin_pwd_count.value())
        self.cfg.set("pwd_upper", self.chk_pwd_upper.isChecked())
        self.cfg.set("pwd_lower", self.chk_pwd_lower.isChecked())
        self.cfg.set("pwd_digits", self.chk_pwd_digits.isChecked())
        self.cfg.set("pwd_symbols", self.chk_pwd_symbols.isChecked())
        self.cfg.set("pwd_exclude_similar", self.chk_pwd_similar.isChecked())
        self.cfg.set("pwd_need_digit", self.chk_pwd_need_digit.isChecked())
        self.cfg.set("pwd_need_symbol", self.chk_pwd_need_symbol.isChecked())
