"""设置窗口。"""
from __future__ import annotations

import json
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
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import naming, ocr as ocr_mod, winshell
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
        self.setMinimumWidth(620)
        self.setMinimumSize(660, 560)
        self.resize(680, 800)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        root = QWidget()
        root.setObjectName("Root")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)
        root_lay = QVBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("Root")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(20, 18, 20, 8)
        lay.setSpacing(9)
        scroll.setWidget(content)
        root_lay.addWidget(scroll, 1)

        footer = QWidget()
        footer_lay = QHBoxLayout(footer)
        footer_lay.setContentsMargins(20, 6, 20, 14)
        root_lay.addWidget(footer)

        title = QLabel("设置")
        title.setObjectName("HeaderTitle")
        lay.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight)

        # 命名
        self.ed_pattern = QLineEdit(str(cfg.get("filename_pattern")))
        self.ed_pattern.textChanged.connect(self._update_pattern_preview)
        self.lbl_pattern = QLabel()
        self.lbl_pattern.setObjectName("Muted")
        pat_box = QVBoxLayout()
        pat_box.addWidget(self.ed_pattern)
        hint = QLabel("可用变量：{date} {time} {datetime} {timestamp} {counter} {w} {h} {kind}")
        hint.setObjectName("Muted")
        pat_box.addWidget(hint)
        pat_box.addWidget(self.lbl_pattern)
        wrap = QWidget()
        wrap.setLayout(pat_box)
        form.addRow("文件名模板", wrap)

        # 文本识别
        self.chk_auto_ext = QCheckBox("自动识别内容类型（代码 / JSON / CSV / Markdown…）")
        self.chk_auto_ext.setChecked(bool(cfg.get("text_auto_ext")))
        form.addRow("文本扩展名", self.chk_auto_ext)

        # 图片
        self.cbo_img = QComboBox()
        self.cbo_img.addItem("智能选择（截图 PNG / 照片 JPG）", "auto")
        self.cbo_img.addItem("始终 PNG（保留透明）", "png")
        self.cbo_img.addItem("始终 JPG（体积小）", "jpg")
        self.cbo_img.addItem("始终 WebP", "webp")
        idx = max(0, self.cbo_img.findData(str(cfg.get("image_format"))))
        self.cbo_img.setCurrentIndex(idx)
        form.addRow("图片格式", self.cbo_img)

        self.spin_quality = QSpinBox()
        self.spin_quality.setRange(50, 100)
        self.spin_quality.setValue(int(cfg.get("jpg_quality")))
        self.spin_quality.setSuffix(" %")
        form.addRow("JPEG 质量", self.spin_quality)

        # 主题
        self.cbo_theme = QComboBox()
        self.cbo_theme.addItems(["跟随系统", "浅色", "深色"])
        self.cbo_theme.setCurrentIndex({"auto": 0, "light": 1, "dark": 2}.get(str(cfg.get("theme")), 0))
        form.addRow("界面主题", self.cbo_theme)

        # 快捷键
        hk_row = QHBoxLayout()
        self.ed_hotkey = HotkeyEdit(str(cfg.get("hotkey")))
        self.ed_hotkey.setFixedWidth(200)
        self.chk_hotkey = QCheckBox("启用全局快捷键")
        self.chk_hotkey.setChecked(bool(cfg.get("hotkey_enabled")))
        hk_row.addWidget(self.ed_hotkey)
        hk_row.addWidget(self.chk_hotkey)
        hk_row.addStretch(1)
        hk_wrap = QWidget()
        hk_wrap.setLayout(hk_row)
        form.addRow("保存对话框快捷键", hk_wrap)

        show_row = QHBoxLayout()
        self.ed_show_hotkey = HotkeyEdit(str(cfg.get("show_hotkey")))
        self.ed_show_hotkey.setFixedWidth(200)
        self.ed_show_hotkey.setPlaceholderText("按下组合键，例如 Ctrl+Alt+V")
        self.chk_show_hotkey = QCheckBox("启用呼出快捷键")
        self.chk_show_hotkey.setChecked(bool(cfg.get("show_hotkey_enabled", True)))
        show_row.addWidget(self.ed_show_hotkey)
        show_row.addWidget(self.chk_show_hotkey)
        show_row.addStretch(1)
        show_wrap = QWidget()
        show_wrap.setLayout(show_row)
        form.addRow("呼出面板快捷键", show_wrap)

        ocr_row = QHBoxLayout()
        self.ed_ocr_hotkey = HotkeyEdit(str(cfg.get("ocr_hotkey") or "Ctrl+Alt+O"))
        self.ed_ocr_hotkey.setFixedWidth(200)
        self.ed_ocr_hotkey.setPlaceholderText("按下组合键，例如 Ctrl+Alt+O")
        self.chk_ocr_hotkey = QCheckBox("启用取字快捷键")
        self.chk_ocr_hotkey.setChecked(bool(cfg.get("ocr_hotkey_enabled", True)))
        ocr_row.addWidget(self.ed_ocr_hotkey)
        ocr_row.addWidget(self.chk_ocr_hotkey)
        ocr_row.addStretch(1)
        ocr_wrap = QWidget()
        ocr_wrap.setLayout(ocr_row)
        form.addRow("图片取字快捷键", ocr_wrap)

        hk_hint = QLabel(
            "呼出快捷键：在任何程序里按下即可唤出/收起面板（例如 Ctrl+Alt+V）。\n"
            "取字快捷键：截图或复制图片后直接按下，识别结果自动写进剪贴板，回原处 Ctrl+V 即可粘贴（例如 Ctrl+Alt+O）。\n"
            "离线 OCR 引擎：" + ocr_mod.status_text()
        )
        hk_hint.setObjectName("Muted")
        hk_hint.setWordWrap(True)
        form.addRow("", hk_hint)

        # 监听模式
        mon_row = QHBoxLayout()
        self.ed_monitor_dir = QLineEdit(str(cfg.get("monitor_dir")))
        btn_dir = QPushButton("选择…")
        btn_dir.clicked.connect(self._pick_monitor_dir)
        mon_row.addWidget(self.ed_monitor_dir, 1)
        mon_row.addWidget(btn_dir)
        mon_wrap = QWidget()
        mon_wrap.setLayout(mon_row)
        form.addRow("监听目录", mon_wrap)

        self.chk_only_img = QCheckBox("监听模式只保存图片")
        self.chk_only_img.setChecked(bool(cfg.get("monitor_only_images")))
        form.addRow("", self.chk_only_img)

        self.spin_min = QSpinBox()
        self.spin_min.setRange(0, 100000)
        self.spin_min.setSingleStep(100)
        self.spin_min.setSuffix(" 字节")
        self.spin_min.setValue(int(cfg.get("monitor_min_bytes")))
        form.addRow("忽略小于", self.spin_min)

        # 历史
        self.spin_hist = QSpinBox()
        self.spin_hist.setRange(10, 500)
        self.spin_hist.setValue(int(cfg.get("history_limit")))
        form.addRow("历史条数上限", self.spin_hist)

        # 托盘
        self.chk_hide_tray = QCheckBox("隐藏托盘图标（窗口关闭后继续在后台运行）")
        self.chk_hide_tray.setChecked(bool(cfg.get("hide_tray_icon")))
        form.addRow("系统托盘", self.chk_hide_tray)

        # 数据目录
        dd_row = QHBoxLayout()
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
        form.addRow("数据目录", dd_wrap)

        dd_hint = QLabel(
            "设置、历史与收藏都存放在这里；改成别的硬盘或同步盘后，数据会一起复制过去。"
            "改动保存后程序会自动重启一次。"
        )
        dd_hint.setObjectName("Muted")
        dd_hint.setWordWrap(True)
        form.addRow("", dd_hint)

        lay.addLayout(form)

        # ---- 右键菜单自定义 ----
        lay.addSpacing(10)
        lay.addWidget(QLabel("右键菜单（两项都可改文字、可单独关闭；改完点下方按钮生效）"))
        menu_form = QFormLayout()
        menu_form.setSpacing(8)
        menu_form.setLabelAlignment(Qt.AlignRight)

        self.chk_menu_paste = QCheckBox("显示")
        self.chk_menu_paste.setChecked(bool(cfg.get("menu_show_paste", True)))
        self.ed_menu_paste = QLineEdit(str(cfg.get("menu_text_paste") or ""))
        self.ed_menu_paste.setPlaceholderText("粘贴为文件")
        row_paste = QHBoxLayout()
        row_paste.addWidget(self.chk_menu_paste)
        row_paste.addWidget(self.ed_menu_paste, 1)
        wrap_paste = QWidget()
        wrap_paste.setLayout(row_paste)
        menu_form.addRow("① 弹窗版", wrap_paste)

        self.chk_menu_quick = QCheckBox("显示")
        self.chk_menu_quick.setChecked(bool(cfg.get("menu_show_quick", True)))
        self.ed_menu_quick = QLineEdit(str(cfg.get("menu_text_quick") or ""))
        self.ed_menu_quick.setPlaceholderText("快速粘贴为文件")
        row_quick = QHBoxLayout()
        row_quick.addWidget(self.chk_menu_quick)
        row_quick.addWidget(self.ed_menu_quick, 1)
        wrap_quick = QWidget()
        wrap_quick.setLayout(row_quick)
        menu_form.addRow("② 快速版", wrap_quick)

        lay.addLayout(menu_form)

        # 集成
        int_row = QHBoxLayout()
        self.btn_menu = QPushButton()
        self.btn_menu.clicked.connect(self._toggle_menu)
        self.btn_start = QPushButton()
        self.btn_start.clicked.connect(self._toggle_autostart)
        self.lbl_menu_state = QLabel()
        self.lbl_menu_state.setObjectName("Muted")
        int_row.addWidget(self.btn_menu)
        int_row.addWidget(self.btn_start)
        int_row.addWidget(self.lbl_menu_state, 1)
        lay.addLayout(int_row)
        self._refresh_integration_buttons()

        # 自定义规则
        lay.addWidget(QLabel("自定义扩展名规则（每行：正则 | 扩展名 | 说明；匹配文本首个非空行）"))
        self.txt_rules = QPlainTextEdit()
        self.txt_rules.setFixedHeight(68)
        f = QFont("Consolas")
        f.setPointSize(9)
        self.txt_rules.setFont(f)
        self.txt_rules.setPlainText(self._rules_to_text(cfg.get("user_rules") or []))
        lay.addWidget(self.txt_rules)

        # 底部
        btns = QHBoxLayout()
        ver = QLabel(f"{APP_NAME} v{APP_VERSION}")
        ver.setObjectName("Muted")
        btns.addWidget(ver, 1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存")
        ok.setObjectName("Primary")
        ok.setDefault(True)
        ok.clicked.connect(self._save)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        footer_lay.addLayout(btns)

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
            "更新右键菜单（应用文案/开关）" if registered else "添加到右键菜单（无需管理员）"
        )
        self.btn_start.setText("关闭开机自启" if winshell.is_autostart() else "开启开机自启")
        fast = "" if winshell.helper_path() else " · 缺少 PasteMateQuick.exe，右键菜单响应会慢几秒"
        self.lbl_menu_state.setText(
            (f"当前状态：已添加 · {self._menu_summary()}" if registered else "当前状态：未添加") + fast
        )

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

    def _save(self) -> None:
        theme_map = {0: "auto", 1: "light", 2: "dark"}
        show_hk = self.ed_show_hotkey.text().strip()
        ocr_hk = self.ed_ocr_hotkey.text().strip()
        if show_hk.endswith("+..."):
            QMessageBox.information(self, "快捷键不完整", "呼出快捷键需要包含一个普通按键，例如 Ctrl+Alt+V。")
            return
        if ocr_hk.endswith("+..."):
            QMessageBox.information(self, "快捷键不完整", "取字快捷键需要包含一个普通按键，例如 Ctrl+Alt+O。")
            return
        save_hk = self.ed_hotkey.text().strip()
        combos = [
            (save_hk, self.chk_hotkey.isChecked(), "保存对话框快捷键"),
            (show_hk, self.chk_show_hotkey.isChecked(), "呼出面板快捷键"),
            (ocr_hk, self.chk_ocr_hotkey.isChecked(), "图片取字快捷键"),
        ]
        used: dict[str, str] = {}
        for combo, enabled, name in combos:
            if not enabled or not combo:
                continue
            key = combo.lower()
            if key in used:
                QMessageBox.information(
                    self, "快捷键重复", f"「{name}」和「{used[key]}」用了同一个组合，请换一个。"
                )
                return
            used[key] = name
        self.cfg.update(
            {
                "filename_pattern": self.ed_pattern.text().strip() or "Clip_{datetime}",
                "text_auto_ext": self.chk_auto_ext.isChecked(),
                "image_format": self.cbo_img.currentData(),
                "jpg_quality": self.spin_quality.value(),
                "theme": theme_map[self.cbo_theme.currentIndex()],
                "hotkey": save_hk,
                "hotkey_enabled": self.chk_hotkey.isChecked(),
                "show_hotkey": show_hk or "Ctrl+Alt+V",
                "show_hotkey_enabled": self.chk_show_hotkey.isChecked(),
                "ocr_hotkey": ocr_hk or "Ctrl+Alt+O",
                "ocr_hotkey_enabled": self.chk_ocr_hotkey.isChecked(),
                "monitor_dir": self.ed_monitor_dir.text().strip(),
                "monitor_only_images": self.chk_only_img.isChecked(),
                "monitor_min_bytes": self.spin_min.value(),
                "history_limit": self.spin_hist.value(),
                "hide_tray_icon": self.chk_hide_tray.isChecked(),
                "user_rules": self._text_to_rules(),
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

