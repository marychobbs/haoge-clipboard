"""设置窗口：左侧分类导航 + 右侧分页内容。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import naming, winshell, shortcut
from .. import config as config_mod
from ..config import APP_NAME, APP_VERSION

MOD_KEYS = {Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta}


class HotkeyEdit(QLineEdit):
    """按下组合键自动填入。"""

    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self.setPlaceholderText("按下组合键，例如 Ctrl+Alt+X")
        self.setReadOnly(True)

    def keyPressEvent(self, e: QKeyEvent) -> None:  # noqa: N802
        key = e.key()
        if key in MOD_KEYS:
            mods = []
            m = e.modifiers()
            if m & Qt.ControlModifier:
                mods.append("Ctrl")
            if m & Qt.AltModifier:
                mods.append("Alt")
            if m & Qt.ShiftModifier:
                mods.append("Shift")
            if m & Qt.MetaModifier:
                mods.append("Win")
            self.setText("+".join(mods) + "+...")
            return
        mods = []
        m = e.modifiers()
        if m & Qt.ControlModifier:
            mods.append("Ctrl")
        if m & Qt.AltModifier:
            mods.append("Alt")
        if m & Qt.ShiftModifier:
            mods.append("Shift")
        if m & Qt.MetaModifier:
            mods.append("Win")
        name = e.text().upper() if e.text().isalnum() else ""
        if not name and Qt.Key_F1 <= key <= Qt.Key_F24:
            name = f"F{key - Qt.Key_F1 + 1}"
        if not name:
            name = {
                Qt.Key_Space: "Space",
                Qt.Key_Insert: "Insert",
                Qt.Key_Home: "Home",
                Qt.Key_End: "End",
                Qt.Key_PageUp: "PageUp",
                Qt.Key_PageDown: "PageDown",
                Qt.Key_Print: "PrintScreen",
            }.get(key, "")
        if name and mods:
            self.setText("+".join(mods + [name]))
        else:
            super().keyPressEvent(e)


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.need_restart = False
        self._orig_datadir = str(config_mod.data_dir())
        self.setWindowTitle(f"{APP_NAME} 设置")
        self.setMinimumSize(720, 540)
        self.resize(760, 620)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        root = QWidget()
        root.setObjectName("Root")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)
        root_lay = QVBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # ---- 主体：左导航 + 右分页 ----
        body = QWidget()
        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(14, 14, 14, 6)
        body_lay.setSpacing(12)

        self.nav = QListWidget()
        self.nav.setObjectName("Nav")
        self.nav.setFixedWidth(132)
        self.nav.setFrameShape(QFrame.NoFrame)

        self.stack = QStackedWidget()
        self.stack.setObjectName("PageStack")

        body_lay.addWidget(self.nav)
        body_lay.addWidget(self.stack, 1)
        root_lay.addWidget(body, 1)

        # ---- 底部固定条 ----
        footer = QWidget()
        footer_lay = QHBoxLayout(footer)
        footer_lay.setContentsMargins(18, 4, 18, 12)
        root_lay.addWidget(footer)

        self._build_pages(cfg)

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        ver = QLabel(f"{APP_NAME} v{APP_VERSION}")
        ver.setObjectName("Muted")
        footer_lay.addWidget(ver, 1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存")
        ok.setObjectName("Primary")
        ok.setDefault(True)
        ok.clicked.connect(self._save)
        footer_lay.addWidget(cancel)
        footer_lay.addWidget(ok)

    # ---------- 页面骨架 ----------
    def _add_page(self, title: str, hint: str = "") -> tuple[QVBoxLayout, QFormLayout]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        inner = QWidget()
        inner.setObjectName("Root")
        v = QVBoxLayout(inner)
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(8)

        t = QLabel(title)
        t.setObjectName("PageTitle")
        v.addWidget(t)
        if hint:
            h = QLabel(hint)
            h.setObjectName("Muted")
            h.setWordWrap(True)
            v.addWidget(h)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight)
        v.addLayout(form)
        # 不在这里加拉伸：交给各页在内容末尾自己加，页面内容才不会跑到中间去

        scroll.setWidget(inner)
        self.stack.addWidget(scroll)
        self.nav.addItem(title)
        return v, form

    # ---------- 各分类内容 ----------
    def _build_pages(self, cfg) -> None:
        # ==== 1. 常规 ====
        v1, form = self._add_page("常规", "界面外观、托盘与后台行为。")

        self.cbo_theme = QComboBox()
        self.cbo_theme.addItems(["跟随系统", "浅色", "深色"])
        self.cbo_theme.setCurrentIndex({"auto": 0, "light": 1, "dark": 2}.get(str(cfg.get("theme")), 0))
        form.addRow("界面主题", self.cbo_theme)

        self.chk_hide_tray = QCheckBox("隐藏托盘图标（窗口关闭后继续在后台运行）")
        self.chk_hide_tray.setChecked(bool(cfg.get("hide_tray_icon")))
        form.addRow("系统托盘", self.chk_hide_tray)

        self.spin_hist = QSpinBox()
        self.spin_hist.setRange(10, 500)
        self.spin_hist.setValue(int(cfg.get("history_limit")))
        self.spin_hist.setSuffix(" 条")
        form.addRow("历史数量上限", self.spin_hist)

        self.btn_start = QPushButton()
        self.btn_start.clicked.connect(self._toggle_autostart)
        start_row = QHBoxLayout()
        start_row.addWidget(self.btn_start)
        start_row.addStretch(1)
        start_wrap = QWidget()
        start_wrap.setLayout(start_row)
        form.addRow("开机自动启动", start_wrap)

        sc_row = QHBoxLayout()
        sc_row.setSpacing(8)
        self.btn_shortcut = QPushButton("在桌面创建快捷方式")
        self.btn_shortcut.clicked.connect(self._create_shortcut)
        sc_row.addWidget(self.btn_shortcut)
        sc_row.addStretch(1)
        sc_wrap = QWidget()
        sc_wrap.setLayout(sc_row)
        form.addRow("桌面快捷方式", sc_wrap)

        v1.addSpacing(16)
        exit_row = QHBoxLayout()
        exit_row.setSpacing(10)
        self.btn_exit = QPushButton("退出程序")
        self.btn_exit.setObjectName("DangerSolid")
        self.btn_exit.setMinimumHeight(34)
        self.btn_exit.clicked.connect(self._confirm_quit)
        exit_row.addWidget(self.btn_exit)
        exit_hint = QLabel("退出后快捷键、托盘与后台监听一并关闭；要再使用需重新启动。")
        exit_hint.setObjectName("Muted")
        exit_hint.setWordWrap(True)
        exit_row.addWidget(exit_hint, 1)
        exit_wrap = QWidget()
        exit_wrap.setLayout(exit_row)
        v1.addWidget(exit_wrap)
        v1.addStretch(1)

        # ==== 2. 保存与命名 ====
        v2, form2 = self._add_page("保存与命名", "决定文件存下来以后叫什么名字、是什么格式。")

        self.ed_pattern = QLineEdit(str(cfg.get("filename_pattern")))
        self.ed_pattern.textChanged.connect(self._update_pattern_preview)
        self.lbl_pattern = QLabel()
        self.lbl_pattern.setObjectName("Muted")
        pat_box = QVBoxLayout()
        pat_box.setSpacing(4)
        pat_box.addWidget(self.ed_pattern)
        pat_hint = QLabel("可用变量：{date} {time} {datetime} {timestamp} {counter} {w} {h} {kind}")
        pat_hint.setObjectName("Muted")
        pat_box.addWidget(pat_hint)
        pat_box.addWidget(self.lbl_pattern)
        pat_wrap = QWidget()
        pat_wrap.setLayout(pat_box)
        form2.addRow("文件名模板", pat_wrap)

        self.chk_auto_ext = QCheckBox("根据内容自动判断扩展名（代码 / JSON / CSV / Markdown…）")
        self.chk_auto_ext.setChecked(bool(cfg.get("text_auto_ext")))
        form2.addRow("文本扩展名", self.chk_auto_ext)

        self.cbo_img = QComboBox()
        self.cbo_img.addItem("智能选择（截图 PNG / 照片 JPG）", "auto")
        self.cbo_img.addItem("始终 PNG（保留透明）", "png")
        self.cbo_img.addItem("始终 JPG（体积小）", "jpg")
        self.cbo_img.addItem("始终 WebP", "webp")
        self.cbo_img.setCurrentIndex(max(0, self.cbo_img.findData(str(cfg.get("image_format")))))
        form2.addRow("图片格式", self.cbo_img)

        self.spin_quality = QSpinBox()
        self.spin_quality.setRange(50, 100)
        self.spin_quality.setValue(int(cfg.get("jpg_quality")))
        self.spin_quality.setSuffix(" %")
        form2.addRow("JPEG 质量", self.spin_quality)

        v2.addSpacing(6)
        rules_title = QLabel("自定义扩展名规则")
        rules_title.setObjectName("AppTitle")
        v2.addWidget(rules_title)
        rules_hint = QLabel("每行一条：正则 | 扩展名 | 说明。匹配文本的第一个非空行，匹配上就用这个扩展名。")
        rules_hint.setObjectName("Muted")
        rules_hint.setWordWrap(True)
        v2.addWidget(rules_hint)
        self.txt_rules = QPlainTextEdit()
        self.txt_rules.setFixedHeight(84)
        mono = QFont("Consolas")
        mono.setPointSize(9)
        self.txt_rules.setFont(mono)
        self.txt_rules.setPlainText(self._rules_to_text(cfg.get("user_rules") or []))
        v2.addWidget(self.txt_rules)
        v2.addStretch(1)

        # ==== 3. 快捷键 ====
        v3, form3 = self._add_page("快捷键", "全局生效，任何程序里按下都能用。")

        hk_row = QHBoxLayout()
        hk_row.setSpacing(8)
        self.ed_hotkey = HotkeyEdit(str(cfg.get("hotkey")))
        self.ed_hotkey.setFixedWidth(190)
        self.chk_hotkey = QCheckBox("启用")
        self.chk_hotkey.setChecked(bool(cfg.get("hotkey_enabled")))
        hk_row.addWidget(self.ed_hotkey)
        hk_row.addWidget(self.chk_hotkey)
        hk_row.addStretch(1)
        hk_wrap = QWidget()
        hk_wrap.setLayout(hk_row)
        form3.addRow("保存对话框", hk_wrap)

        show_row = QHBoxLayout()
        show_row.setSpacing(8)
        self.ed_show_hotkey = HotkeyEdit(str(cfg.get("show_hotkey")))
        self.ed_show_hotkey.setFixedWidth(190)
        self.ed_show_hotkey.setPlaceholderText("按下组合键，例如 Ctrl+Alt+V")
        self.chk_show_hotkey = QCheckBox("启用")
        self.chk_show_hotkey.setChecked(bool(cfg.get("show_hotkey_enabled", True)))
        show_row.addWidget(self.ed_show_hotkey)
        show_row.addWidget(self.chk_show_hotkey)
        show_row.addStretch(1)
        show_wrap = QWidget()
        show_wrap.setLayout(show_row)
        form3.addRow("呼出面板", show_wrap)

        gen_row = QHBoxLayout()
        gen_row.setSpacing(8)
        self.ed_gen_hotkey = HotkeyEdit(str(cfg.get("gen_hotkey")))
        self.ed_gen_hotkey.setFixedWidth(190)
        self.ed_gen_hotkey.setPlaceholderText("按下组合键，例如 Ctrl+Alt+G")
        self.chk_gen_hotkey = QCheckBox("启用")
        self.chk_gen_hotkey.setChecked(bool(cfg.get("gen_hotkey_enabled", True)))
        gen_row.addWidget(self.ed_gen_hotkey)
        gen_row.addWidget(self.chk_gen_hotkey)
        gen_row.addStretch(1)
        gen_wrap = QWidget()
        gen_wrap.setLayout(gen_row)
        form3.addRow("生成器", gen_wrap)

        hk_hint = QLabel(
            "「保存对话框」按下后弹窗，让你选目录和文件名。\n"
            "「呼出面板」按下后唤出/收起剪贴板面板，再按一次收起。\n"
            "「生成器」按下后直接打开 UUID / 密码生成器面板。"
        )
        hk_hint.setObjectName("Muted")
        hk_hint.setWordWrap(True)
        form3.addRow("", hk_hint)
        v3.addStretch(1)

        # ==== 4. 右键菜单 ====
        v4, form4 = self._add_page(
            "右键菜单", "在文件夹空白处或文件夹图标上点右键时出现的两项。"
        )

        self.chk_menu_paste = QCheckBox("显示")
        self.chk_menu_paste.setChecked(bool(cfg.get("menu_show_paste", True)))
        self.ed_menu_paste = QLineEdit(str(cfg.get("menu_text_paste") or ""))
        self.ed_menu_paste.setPlaceholderText("粘贴为文件")
        row_paste = QHBoxLayout()
        row_paste.setSpacing(8)
        row_paste.addWidget(self.chk_menu_paste)
        row_paste.addWidget(self.ed_menu_paste, 1)
        wrap_paste = QWidget()
        wrap_paste.setLayout(row_paste)
        form4.addRow("① 弹窗版", wrap_paste)

        self.chk_menu_quick = QCheckBox("显示")
        self.chk_menu_quick.setChecked(bool(cfg.get("menu_show_quick", True)))
        self.ed_menu_quick = QLineEdit(str(cfg.get("menu_text_quick") or ""))
        self.ed_menu_quick.setPlaceholderText("快速粘贴为文件")
        row_quick = QHBoxLayout()
        row_quick.setSpacing(8)
        row_quick.addWidget(self.chk_menu_quick)
        row_quick.addWidget(self.ed_menu_quick, 1)
        wrap_quick = QWidget()
        wrap_quick.setLayout(row_quick)
        form4.addRow("② 快速版", wrap_quick)

        menu_hint = QLabel("两项的文字可以自己改；不想显示某项就把左边的勾去掉。改完点「保存」自动生效。")
        menu_hint.setObjectName("Muted")
        menu_hint.setWordWrap(True)
        form4.addRow("", menu_hint)

        v4.addSpacing(8)
        self.btn_menu = QPushButton()
        self.btn_menu.clicked.connect(self._toggle_menu)
        self.lbl_menu_state = QLabel()
        self.lbl_menu_state.setObjectName("Muted")
        self.lbl_menu_state.setWordWrap(True)
        menu_btn_row = QHBoxLayout()
        menu_btn_row.addWidget(self.btn_menu)
        menu_btn_row.addStretch(1)
        menu_btn_wrap = QWidget()
        menu_btn_wrap.setLayout(menu_btn_row)
        v4.addWidget(menu_btn_wrap)
        v4.addWidget(self.lbl_menu_state)
        v4.addStretch(1)
        self._refresh_integration_buttons()

        # ==== 5. 监听模式 ====
        v5, form5 = self._add_page(
            "监听模式", "提前定好一个文件夹，之后每复制一次内容就自动存一份进去，全程不打扰。"
        )

        self.chk_monitor = QCheckBox("开启（每次复制自动存一份）")
        self.chk_monitor.setChecked(bool(cfg.get("monitor_enabled")))
        form5.addRow("监听开关", self.chk_monitor)

        mon_row = QHBoxLayout()
        mon_row.setSpacing(8)
        self.ed_monitor_dir = QLineEdit(str(cfg.get("monitor_dir")))
        btn_dir = QPushButton("选择…")
        btn_dir.clicked.connect(self._pick_monitor_dir)
        mon_row.addWidget(self.ed_monitor_dir, 1)
        mon_row.addWidget(btn_dir)
        mon_wrap = QWidget()
        mon_wrap.setLayout(mon_row)
        form5.addRow("保存到", mon_wrap)

        self.chk_only_img = QCheckBox("只保存图片，文本不存")
        self.chk_only_img.setChecked(bool(cfg.get("monitor_only_images")))
        form5.addRow("过滤", self.chk_only_img)

        self.spin_min = QSpinBox()
        self.spin_min.setRange(0, 100000)
        self.spin_min.setSingleStep(100)
        self.spin_min.setSuffix(" 字节")
        self.spin_min.setValue(int(cfg.get("monitor_min_bytes")))
        form5.addRow("忽略小于", self.spin_min)

        mon_hint = QLabel(
            "主面板「⋯ → 监听模式」和这里的开关是同一个，两边改一边另一边跟着变。设成 0 字节表示不过滤。"
        )
        mon_hint.setObjectName("Muted")
        mon_hint.setWordWrap(True)
        form5.addRow("", mon_hint)
        v5.addStretch(1)

        # ==== 6. 生成器 ====
        vgen, formgen = self._add_page(
            "生成器", "UUID / 密码生成的默认参数，面板里随时可以再改。"
        )

        self.cbo_gen_tab = QComboBox()
        self.cbo_gen_tab.addItem("UUID", "uuid")
        self.cbo_gen_tab.addItem("密码", "pwd")
        self.cbo_gen_tab.setCurrentIndex(1 if str(cfg.get("gen_tab")) == "pwd" else 0)
        formgen.addRow("默认打开", self.cbo_gen_tab)

        self.cbo_uuid_ver = QComboBox()
        for vk, vn in (("v4", "v4 随机"), ("v1", "v1 时间+MAC"), ("v3", "v3 名称哈希"), ("v5", "v5 名称哈希")):
            self.cbo_uuid_ver.addItem(vn, vk)
        self.cbo_uuid_ver.setCurrentIndex(max(0, self.cbo_uuid_ver.findData(str(cfg.get("uuid_version", "v4")))))
        formgen.addRow("UUID 版本", self.cbo_uuid_ver)

        self.spin_uuid_count = QSpinBox()
        self.spin_uuid_count.setRange(1, 100)
        self.spin_uuid_count.setValue(int(cfg.get("uuid_count", 1)))
        formgen.addRow("UUID 数量", self.spin_uuid_count)

        self.spin_pwd_len = QSpinBox()
        self.spin_pwd_len.setRange(4, 64)
        self.spin_pwd_len.setValue(int(cfg.get("pwd_length", 16)))
        formgen.addRow("密码长度", self.spin_pwd_len)

        self.spin_pwd_count = QSpinBox()
        self.spin_pwd_count.setRange(1, 20)
        self.spin_pwd_count.setValue(int(cfg.get("pwd_count", 1)))
        formgen.addRow("密码数量", self.spin_pwd_count)

        pwd_char_row = QHBoxLayout()
        self.chk_pwd_upper = QCheckBox("大写")
        self.chk_pwd_lower = QCheckBox("小写")
        self.chk_pwd_digits = QCheckBox("数字")
        self.chk_pwd_symbols = QCheckBox("符号")
        self.chk_pwd_upper.setChecked(bool(cfg.get("pwd_upper", True)))
        self.chk_pwd_lower.setChecked(bool(cfg.get("pwd_lower", True)))
        self.chk_pwd_digits.setChecked(bool(cfg.get("pwd_digits", True)))
        self.chk_pwd_symbols.setChecked(bool(cfg.get("pwd_symbols", True)))
        for c in (self.chk_pwd_upper, self.chk_pwd_lower, self.chk_pwd_digits, self.chk_pwd_symbols):
            pwd_char_row.addWidget(c)
        pwd_char_row.addStretch(1)
        pwd_char_wrap = QWidget()
        pwd_char_wrap.setLayout(pwd_char_row)
        formgen.addRow("密码字符集", pwd_char_wrap)

        self.chk_pwd_similar = QCheckBox("排除易混字符 0O1lI")
        self.chk_pwd_similar.setChecked(bool(cfg.get("pwd_exclude_similar", False)))
        formgen.addRow("易混字符", self.chk_pwd_similar)

        gen_hint = QLabel("生成结果默认加入剪贴板历史；密码条目在历史里默认打码显示。")
        gen_hint.setObjectName("Muted")
        gen_hint.setWordWrap(True)
        formgen.addRow("", gen_hint)
        vgen.addStretch(1)

        # ==== 7. 数据目录 ====
        v6, form6 = self._add_page(
            "数据目录", "设置、剪贴板历史和收藏都放在这里，换台机器时把整个文件夹拷走就行。"
        )

        dd_row = QHBoxLayout()
        dd_row.setSpacing(8)
        self.ed_datadir = QLineEdit(self._orig_datadir)
        self.ed_datadir.setReadOnly(True)
        self.ed_datadir.setCursorPosition(0)
        btn_dd = QPushButton("选择…")
        btn_dd.clicked.connect(self._pick_data_dir)
        btn_dd_reset = QPushButton("恢复默认")
        btn_dd_reset.clicked.connect(self._reset_data_dir)
        dd_row.addWidget(self.ed_datadir, 1)
        dd_row.addWidget(btn_dd)
        dd_row.addWidget(btn_dd_reset)
        dd_wrap = QWidget()
        dd_wrap.setLayout(dd_row)
        form6.addRow("当前位置", dd_wrap)

        dd_hint = QLabel(
            "改成别的硬盘或同步盘后，现有数据会一起复制过去，旧数据不会删除。"
            "保存后程序会自动重启一次，重启完成才生效。"
        )
        dd_hint.setObjectName("Muted")
        dd_hint.setWordWrap(True)
        form6.addRow("", dd_hint)
        v6.addStretch(1)

        self._update_pattern_preview()

    # ---------- 辅助 ----------
    @staticmethod
    def _rules_to_text(rules: list[dict]) -> str:
        lines = []
        for r in rules:
            if not isinstance(r, dict):
                continue
            lines.append(f"{r.get('pattern','')} | {r.get('ext','')} | {r.get('label','')}")
        return "\n".join(lines)

    def _text_to_rules(self) -> list[dict]:
        rules = []
        for line in self.txt_rules.toPlainText().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 2 and parts[0] and parts[1]:
                rules.append(
                    {"pattern": parts[0], "ext": parts[1].lstrip("."), "label": parts[2] if len(parts) > 2 else "自定义"}
                )
        return rules

    def _update_pattern_preview(self) -> None:
        name = naming.build_basename(
            self.ed_pattern.text(), counter=1, width=1920, height=1080, kind="image"
        )
        self.lbl_pattern.setText(f"预览：{name}.txt / {name}.png")

    def _pick_monitor_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择监听目录", self.ed_monitor_dir.text())
        if d:
            self.ed_monitor_dir.setText(d)

    def _pick_data_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择数据目录", self.ed_datadir.text())
        if d:
            self.ed_datadir.setText(d)
            self.ed_datadir.setCursorPosition(0)

    def _reset_data_dir(self) -> None:
        self.ed_datadir.setText(str(config_mod.DEFAULT_CONFIG_DIR))
        self.ed_datadir.setCursorPosition(0)

    def _sync_menu_cfg(self) -> None:
        self.cfg.update(
            {
                "menu_text_paste": self.ed_menu_paste.text().strip(),
                "menu_text_quick": self.ed_menu_quick.text().strip(),
                "menu_show_paste": self.chk_menu_paste.isChecked(),
                "menu_show_quick": self.chk_menu_quick.isChecked(),
            }
        )

    def _menu_summary(self) -> str:
        parts = []
        if self.chk_menu_paste.isChecked():
            parts.append("弹窗版")
        if self.chk_menu_quick.isChecked():
            parts.append("快速版")
        return "、".join(parts) if parts else "两项都已关闭"

    def _refresh_integration_buttons(self) -> None:
        registered = winshell.is_registered()
        self.btn_menu.setText(
            "更新右键菜单（应用上面的文案与开关）" if registered else "添加到右键菜单（不需要管理员权限）"
        )
        self.btn_start.setText("关闭开机自启" if winshell.is_autostart() else "开启开机自启")
        fast = "" if winshell.helper_path() else "\n提示：缺少 PasteMateQuick.exe，右键菜单点击后会慢几秒"
        state = f"当前状态：已添加 · {self._menu_summary()}" if registered else "当前状态：还没有添加"
        self.lbl_menu_state.setText(state + fast)

    def _toggle_menu(self) -> None:
        self._sync_menu_cfg()
        show_any = self.chk_menu_paste.isChecked() or self.chk_menu_quick.isChecked()
        if not show_any:
            winshell.unregister()
            self.cfg.set("menu_registered", False)
            QMessageBox.information(self, "已移除", "两项都关闭了，右键菜单已移除。")
        elif winshell.apply_menu(self.cfg):
            self.cfg.set("menu_registered", True)
            self.lbl_menu_state.setText(f"当前状态：已添加 · {self._menu_summary()}")
        else:
            QMessageBox.warning(self, "失败", "写入右键菜单失败，请检查系统权限。")
        self._refresh_integration_buttons()

    def _create_shortcut(self) -> None:
        ok, msg = shortcut.create_desktop_shortcut(self.cfg)
        if ok:
            QMessageBox.information(self, "桌面快捷方式", msg)
        else:
            QMessageBox.warning(self, "桌面快捷方式", msg)

    def _toggle_autostart(self) -> None:
        if winshell.is_autostart():
            winshell.set_autostart(False)
            self.cfg.set("autostart", False)
        else:
            if not winshell.set_autostart(True):
                QMessageBox.warning(self, "失败", "写入开机启动项失败。")
            else:
                self.cfg.set("autostart", True)
        self._refresh_integration_buttons()

    def _confirm_quit(self) -> None:
        ans = QMessageBox.question(
            self,
            "退出程序",
            "确定要退出程序吗？\n退出后快捷键、托盘图标与后台监听都会停止。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return
        # 先关掉设置窗，再交给主窗口走统一的退出清理（热键 / 托盘 / 面板 / 历史）
        self.close()
        parent = self.parent()
        if parent is not None and hasattr(parent, "quit_app"):
            parent.quit_app()
        else:
            from PySide6.QtWidgets import QApplication

            QApplication.quit()

    def _save(self) -> None:
        theme_map = {0: "auto", 1: "light", 2: "dark"}
        show_hk = self.ed_show_hotkey.text().strip()
        gen_hk = self.ed_gen_hotkey.text().strip()
        if show_hk.endswith("+..."):
            QMessageBox.information(self, "快捷键不完整", "呼出快捷键需要包含一个普通按键，例如 Ctrl+Alt+V。")
            return
        if gen_hk.endswith("+..."):
            QMessageBox.information(self, "快捷键不完整", "生成器快捷键需要包含一个普通按键，例如 Ctrl+Alt+G。")
            return
        saved_hk = self.ed_hotkey.text().strip()
        if show_hk and self.chk_show_hotkey.isChecked() and show_hk == saved_hk:
            QMessageBox.information(
                self, "快捷键重复", "呼出快捷键和保存对话框快捷键不能相同，请换一个组合。"
            )
            return
        if gen_hk and self.chk_gen_hotkey.isChecked() and gen_hk in (saved_hk, show_hk):
            QMessageBox.information(
                self, "快捷键重复", "生成器快捷键和其它快捷键不能相同，请换一个组合。"
            )
            return
        self.cfg.update(
            {
                "filename_pattern": self.ed_pattern.text().strip() or "Clip_{datetime}",
                "text_auto_ext": self.chk_auto_ext.isChecked(),
                "image_format": self.cbo_img.currentData(),
                "jpg_quality": self.spin_quality.value(),
                "theme": theme_map[self.cbo_theme.currentIndex()],
                "hotkey": self.ed_hotkey.text().strip(),
                "hotkey_enabled": self.chk_hotkey.isChecked(),
                "show_hotkey": show_hk or "Ctrl+Alt+V",
                "show_hotkey_enabled": self.chk_show_hotkey.isChecked(),
                "monitor_enabled": self.chk_monitor.isChecked(),
                "monitor_dir": self.ed_monitor_dir.text().strip(),
                "monitor_only_images": self.chk_only_img.isChecked(),
                "monitor_min_bytes": self.spin_min.value(),
                "history_limit": self.spin_hist.value(),
                "hide_tray_icon": self.chk_hide_tray.isChecked(),
                "user_rules": self._text_to_rules(),
                "gen_hotkey": gen_hk or "Ctrl+Alt+G",
                "gen_hotkey_enabled": self.chk_gen_hotkey.isChecked(),
                "gen_tab": self.cbo_gen_tab.currentData(),
                "uuid_version": self.cbo_uuid_ver.currentData(),
                "uuid_count": self.spin_uuid_count.value(),
                "pwd_length": self.spin_pwd_len.value(),
                "pwd_count": self.spin_pwd_count.value(),
                "pwd_upper": self.chk_pwd_upper.isChecked(),
                "pwd_lower": self.chk_pwd_lower.isChecked(),
                "pwd_digits": self.chk_pwd_digits.isChecked(),
                "pwd_symbols": self.chk_pwd_symbols.isChecked(),
                "pwd_exclude_similar": self.chk_pwd_similar.isChecked(),
            }
        )
        self._sync_menu_cfg()
        # 已加过菜单的，改完文案/开关保存后立即刷新，不用再点按钮
        if winshell.is_registered() or self.cfg.get("menu_registered"):
            show_any = self.chk_menu_paste.isChecked() or self.chk_menu_quick.isChecked()
            if show_any and winshell.apply_menu(self.cfg):
                self.cfg.set("menu_registered", True)
            elif not show_any:
                winshell.unregister()
                self.cfg.set("menu_registered", False)

        # 数据目录：变更则迁移现有数据，保存后自动重启生效
        want = self.ed_datadir.text().strip()
        if want and not self._same_dir(want, self._orig_datadir):
            ok, msg = config_mod.set_data_dir(want)
            if not ok:
                QMessageBox.warning(self, "切换数据目录失败", msg)
                return
            self.need_restart = True
        self.accept()

    @staticmethod
    def _same_dir(a: str, b: str) -> bool:
        try:
            return Path(a).resolve() == Path(b).resolve()
        except Exception:
            return str(a).strip().lower() == str(b).strip().lower()
