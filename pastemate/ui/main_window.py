"""主窗口：窄卡片流（EcoPaste 风格）+ 搜索 + 分类筛选。"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtCore import QMimeData, QPoint, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import naming, ocr, saver
from .. import config as config_mod
from .. import theme as theme_mod
from ..clipboard import ClipItem, make_digest, read_clipboard
from ..config import APP_NAME, APP_TITLE, APP_VERSION
from ..dragout import materialize  # noqa: F401  （保留旧导出路径，供外部脚本使用）
from ..history import History
from .clip_list import ClipList
from .generator_panel import GeneratorPanel
from .icons import app_icon
from .line_icons import line_icon
from .save_dialog import SaveDialog
from .settings_dialog import SettingsDialog
from .toast import show_toast

FILTERS = [
    ("all", "全部"),
    ("text", "文本"),
    ("image", "图片"),
    ("files", "文件"),
    ("star", "收藏"),
]

TEXT_KINDS = ("text", "html", "rtf")


class MainWindow(QMainWindow):
    def __init__(self, cfg, history: History, hotkey=None) -> None:
        super().__init__()
        self.cfg = cfg
        self.history = history
        self.hotkey = hotkey
        self._suppress = False
        self._current: ClipItem | None = None
        self._filter = "all"
        self._pinned = False
        # 窗口隐藏期间捕获到新记录时置 True，等下次显示再刷新列表（见 showEvent）
        self._pending_refresh = False

        self.setWindowTitle(f"{APP_TITLE} v{APP_VERSION}")
        self.setWindowIcon(app_icon())
        _w = int(self.cfg.get("win_w") or 384)
        _h = int(self.cfg.get("win_h") or 648)
        self.resize(_w, _h)
        # 宽度锁死，禁止鼠标左右拖拽；高度仍可上下调整
        self.setMinimumWidth(_w)
        self.setMaximumWidth(_w)
        self.setMinimumHeight(440)
        self._build_ui()
        self._refresh_list()
        self._update_hotkey_label()

        cb = QGuiApplication.clipboard()
        cb.dataChanged.connect(self._on_clipboard_changed)
        # 剪贴板写入常常分几步完成（先文件路径、后图像），合并成一次读取，
        # 否则同一份内容会被记成两条
        self._clip_timer = QTimer(self)
        self._clip_timer.setSingleShot(True)
        self._clip_timer.setInterval(220)
        self._clip_timer.timeout.connect(self._capture_clipboard)

    # ---------------- UI ----------------
    def _build_ui(self) -> None:
        c = theme_mod.palette()
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(10, 8, 10, 6)
        lay.setSpacing(7)

        # ---- 搜索框 + 右侧图标按钮（不再单独占一行标题） ----
        top = QHBoxLayout()
        top.setSpacing(4)
        self.search = QLineEdit()
        self.search.setObjectName("Search")
        self.search.setPlaceholderText("搜索剪贴板历史…")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(line_icon("search", c["muted"], size=14), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(lambda _t: self._refresh_list())
        top.addWidget(self.search, 1)

        self.btn_pin = self._tool(self, "pin", "窗口置顶", c["muted"], self._toggle_pin)
        self.btn_pin.setCheckable(True)
        self.btn_gen = self._tool(self, "wand", "生成器（UUID / 密码）", c["muted"], self.open_generator)
        self.btn_more = self._tool(self, "more", "更多操作", c["muted"], self._show_more_menu)
        self.btn_gear = self._tool(self, "gear", "设置", c["muted"], self.open_settings)
        for b in (self.btn_pin, self.btn_gen, self.btn_more, self.btn_gear):
            top.addWidget(b)
        lay.addLayout(top)

        # ---- 分类标签 ----
        tabs = QHBoxLayout()
        tabs.setSpacing(2)
        self._tab_buttons: list[QPushButton] = []
        for key, name in FILTERS:
            b = QPushButton(name)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setChecked(key == "all")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            tabs.addWidget(b)
            self._tab_buttons.append(b)
        tabs.addStretch(1)
        lay.addLayout(tabs)

        # ---- 卡片列表 ----
        self.list = ClipList()
        self.list.selected.connect(self._on_select)
        self.list.copy_clicked.connect(self._copy_item)
        self.list.save_clicked.connect(self._save_item)
        self.list.star_clicked.connect(self._star_item)
        self.list.delete_clicked.connect(self._delete_item)
        self.list.activated.connect(self._activate_item)
        lay.addWidget(self.list, 1)

        self.lbl_empty = QLabel("还没有记录\n复制点什么，这里就会出现")
        self.lbl_empty.setObjectName("Muted")
        self.lbl_empty.setAlignment(Qt.AlignCenter)
        self.lbl_empty.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.lbl_empty.hide()
        lay.addWidget(self.lbl_empty, 1)

        self.status = self.statusBar()
        self.status.setSizeGripEnabled(False)
        self.status.showMessage("就绪 · 右键菜单可在「设置」里添加")
        self._enable_actions(False)

    def _tool(self, parent, name: str, tip: str, color: str, slot, filled: bool = False) -> QToolButton:
        b = QToolButton(parent)
        b.setObjectName("ToolBtn")
        b.setIcon(line_icon(name, color, filled=filled, size=17))
        b.setIconSize(QSize(17, 17))
        b.setFixedSize(26, 26)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        return b

    def _tool_style(self) -> None:
        """主题切换后重刷顶部按钮图标颜色。"""
        c = theme_mod.palette()
        self.btn_pin.setIcon(line_icon("pin", c["accent"] if self._pinned else c["muted"], size=17))
        self.btn_gen.setIcon(line_icon("wand", c["muted"], size=17))
        self.btn_more.setIcon(line_icon("more", c["muted"], size=17))
        self.btn_gear.setIcon(line_icon("gear", c["muted"], size=17))

    # ---------------- 列表 ----------------
    def _visible_items(self) -> list[ClipItem]:
        items = self.history.items()
        kind = self._filter
        if kind == "star":
            items = [i for i in items if getattr(i, "starred", False)]
        elif kind == "text":
            items = [i for i in items if i.kind in TEXT_KINDS]
        elif kind != "all":
            items = [i for i in items if i.kind == kind]

        q = self.search.text().strip().lower()
        if q:
            def hit(i: ClipItem) -> bool:
                blob = " ".join(
                    [i.text or "", i.html or "", i.rtf or "", " ".join(i.files)]
                ).lower()
                return q in blob
            items = [i for i in items if hit(i)]
        return items

    def _refresh_list(self) -> None:
        items = self._visible_items()
        self.list.set_items(items)
        has_items = bool(items)
        self.list.setVisible(has_items)
        self.lbl_empty.setVisible(not has_items)
        if not has_items:
            self.lbl_empty.setText(
                "没有匹配的记录" if (self.search.text().strip() or self._filter != "all")
                else "还没有记录\n复制点什么，这里就会出现"
            )
        self._current = self.list.selected_item()

    def _on_select(self, item: ClipItem) -> None:
        self._current = item
        self.list.select(item)
        self._enable_actions(item is not None)

    def _enable_actions(self, on: bool) -> None:
        pass

    def _set_filter(self, key: str) -> None:
        self._filter = key
        for (k, _n), b in zip(FILTERS, self._tab_buttons):
            b.setChecked(k == key)
        self._refresh_list()

    # ---------------- 剪贴板 ----------------
    def _on_clipboard_changed(self) -> None:
        """剪贴板有变化：不立刻读，等它写稳了再读一次。"""
        if self._suppress:
            return
        self._clip_timer.start()

    def _capture_clipboard(self) -> None:
        if self._suppress:
            return
        item = read_clipboard(bool(self.cfg.get("prefer_image", True)))
        if item is None:
            return
        item.ext, item.label = saver.ext_for(item, self.cfg)
        added = self.history.add(item)
        if added and self.cfg.get("monitor_enabled"):
            self._monitor_save(item)
        if added:
            if self.isVisible():
                self._refresh_list()
            else:
                # 隐藏在后台时不重建卡片，只记个标记；下次呼出面板时再刷新
                self._pending_refresh = True
            self.status.showMessage(f"已捕获：{item.kind_label} · {item.preview[:40]}", 4000)

    def paste_now(self, out_dir: str | None = None) -> None:
        item = read_clipboard(bool(self.cfg.get("prefer_image", True)))
        if item is None:
            QMessageBox.information(self, "剪贴板是空的", "先复制点什么，再来粘贴为文件。")
            return
        item.ext, item.label = saver.menu_ext_for(item, self.cfg)
        self.history.add(item)
        target_dir = Path(out_dir or self.cfg.get("last_dir") or Path.home())
        dlg = SaveDialog(item, self.cfg, target_dir, self)
        if dlg.exec() and dlg.result_path:
            self.status.showMessage(f"已保存：{dlg.result_path}", 6000)
            self.cfg.set("last_dir", str(dlg.result_path.parent))
            self._refresh_list()

    def quick_paste(self) -> None:
        """热键/托盘触发：不弹窗，直接存到上次目录。"""
        self.quick_save_to(None, notify=True)

    def quick_save_to(self, out_dir: str | None = None, notify: bool = True) -> Path | None:
        """快速粘贴为文件：不弹窗，按模板命名直接落到目录。"""
        item = read_clipboard(bool(self.cfg.get("prefer_image", True)))
        if item is None:
            if notify:
                self._notify("剪贴板是空的，没有可保存的内容")
            return None
        item.ext, item.label = saver.menu_ext_for(item, self.cfg)
        self.history.add(item)
        target = Path(out_dir) if out_dir else Path(self.cfg.get("last_dir") or Path.home())
        # 带原文件（如图片文件）时沿用原文件名，不再套模板命名
        base = ""
        if saver.source_file(item) is None:
            base = naming.build_basename(
                str(self.cfg.get("filename_pattern")),
                width=item.image.width() if item.image else 0,
                height=item.image.height() if item.image else 0,
                counter=len(self.history.items()),
            )
        path = saver.save_item(item, target, base, item.ext, self.cfg)
        if path:
            self.cfg.set("last_dir", str(target))
            if self.isVisible():
                self._refresh_list()
            if notify:
                self._notify(f"已保存：{path.name}")
            return path
        if notify:
            self._notify("保存失败：请检查目录权限或磁盘空间")
        return None

    def _notify(self, text: str, ms: int = 5000) -> None:
        self.status.showMessage(text, ms)
        tray = getattr(self, "tray", None)
        if tray is not None and tray.isVisible():
            tray.showMessage(APP_NAME, text, QSystemTrayIcon.Information, 2600)
        elif not self.isVisible():
            try:
                show_toast(text)
            except Exception:
                pass

    def _monitor_save(self, item: ClipItem) -> None:
        if self.cfg.get("monitor_only_images") and item.kind != "image":
            return
        min_bytes = int(self.cfg.get("monitor_min_bytes") or 0)
        if min_bytes and item.kind != "image":
            if len((item.text or "").encode("utf-8")) < min_bytes:
                return
        out = Path(self.cfg.get("monitor_dir") or (Path.home() / "Pictures" / APP_NAME))
        base = ""
        if saver.source_file(item) is None:
            base = naming.build_basename(
                str(self.cfg.get("filename_pattern")),
                width=item.image.width() if item.image else 0,
                height=item.image.height() if item.image else 0,
                counter=len(self.history.items()),
            )
        path = saver.save_item(item, out, base, item.ext, self.cfg)
        if path:
            self.status.showMessage(f"监听模式已自动保存：{path}", 5000)

    # ---------------- 卡片动作 ----------------
    def _copy_item(self, item: ClipItem | None = None) -> None:
        item = item or self._current
        if not item:
            return
        md = QMimeData()
        pure_image = item.kind == "image" and item.image is not None
        if pure_image:
            # 纯图片只放图片，别塞"图片 W×H"这类说明文字，
            # 否则再粘贴时会被判成文本，落盘就变成 .txt
            md.setImageData(item.image)
            if item.text.strip():
                md.setText(item.text)
        else:
            if item.html:
                md.setHtml(item.html)
            md.setText(item.text or item.preview)
        if item.files:
            md.setUrls([QUrl.fromLocalFile(f) for f in item.files])
        self._suppress = True
        QGuiApplication.clipboard().setMimeData(md)
        QTimer.singleShot(400, lambda: setattr(self, "_suppress", False))
        self.status.showMessage("已复制回剪贴板", 3000)
        self._flash_copied(item)

    def _flash_copied(self, item: ClipItem) -> None:
        """卡片上的复制按钮变成打勾并高亮，作为复制成功的反馈。"""
        try:
            card = self.list.card_for(item)
            if card is not None:
                card.flash_copied()
        except Exception:
            pass

    def _activate_item(self, item: ClipItem) -> None:
        """双击卡片：复制回剪贴板。"""
        self._copy_item(item)

    def _save_item(self, item: ClipItem | None = None) -> None:
        item = item or self._current
        if not item:
            return
        dlg = SaveDialog(item, self.cfg, Path(self.cfg.get("last_dir") or Path.home()), self)
        if dlg.exec() and dlg.result_path:
            self.status.showMessage(f"已保存：{dlg.result_path}", 6000)
            self.cfg.set("last_dir", str(dlg.result_path.parent))

    def _star_item(self, item: ClipItem) -> None:
        self.history.toggle_star(item)
        self._refresh_list()

    def _delete_item(self, item: ClipItem) -> None:
        if QMessageBox.question(self, "删除记录", "删除这条剪贴板记录？") != QMessageBox.Yes:
            return
        self.history.remove(item)
        self._refresh_list()

    # ---------------- 生成器 ----------------
    def open_generator(self) -> None:
        """打开生成器面板：单例，已开则切前台，再按一次收起（不重复弹窗）。"""
        panel = getattr(self, "_gen_panel", None)
        if panel is not None:
            try:
                _ = panel.isVisible()  # 探测是否已被销毁
            except RuntimeError:
                panel = None
        if panel is None:
            # 不传 parent：面板作为独立顶层窗口浮动，不依附主窗口叠放
            panel = GeneratorPanel(self.cfg, self._add_generated, None)
            self._gen_panel = panel
            self._gen_shown = True
            panel.on_closed = self._on_gen_closed
            panel.destroyed.connect(self._on_gen_destroyed)
            panel.show()
            panel.raise_()
            panel.activateWindow()
            return
        # 复用已有实例：按标记切换显示 / 收起
        if getattr(self, "_gen_shown", False):
            self._gen_shown = False
            panel.hide()
        else:
            self._gen_shown = True
            panel.show()
            panel.raise_()
            panel.activateWindow()

    def _on_gen_closed(self) -> None:
        self._gen_shown = False

    def _on_gen_destroyed(self) -> None:
        self._gen_panel = None
        self._gen_shown = False

    def _add_generated(self, text: str, label: str) -> None:
        """把生成结果作为一条文本记录加入历史。"""
        text = (text or "").strip()
        if not text:
            return
        item = ClipItem(kind="text", text=text, digest=make_digest("text", text))
        item.ext, item.label = "txt", label
        self.history.add(item)
        if self.isVisible():
            self._refresh_list()

    def _ocr_current(self) -> None:
        item = self._current
        if not item or item.image is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        text, err = ocr.recognize(item.image)
        QApplication.restoreOverrideCursor()
        if err and not text:
            QMessageBox.information(self, "OCR", err)
            return
        new_item = ClipItem(kind="text", text=text, digest="ocr-" + item.digest)
        new_item.ext, new_item.label = "txt", "OCR 识别结果"
        self.history.add(new_item)
        self._refresh_list()
        self.status.showMessage("OCR 完成，已作为新条目加入历史", 4000)

    def _clear_history(self) -> None:
        if not self.history.items():
            return
        if (
            QMessageBox.question(self, "清空历史", "确定清空全部剪贴板历史？（缓存文件也会删除）")
            == QMessageBox.Yes
        ):
            self.history.clear()
            self._refresh_list()

    def _open_last_dir(self) -> None:
        d = Path(self.cfg.get("last_dir") or Path.home())
        if not d.exists():
            d = Path.home()
        try:
            os.startfile(str(d))  # noqa: S606
        except Exception:
            subprocess.Popen(["explorer", str(d)])

    # ---------------- 更多菜单 / 置顶 ----------------
    def _show_more_menu(self) -> None:
        menu = QMenu(self)
        hk_text = str(self.cfg.get("show_hotkey") or "Ctrl+Alt+V")
        act_hk = menu.addAction(f"快捷键呼出面板（{hk_text}）")
        act_hk.setCheckable(True)
        act_hk.setChecked(bool(self.cfg.get("show_hotkey_enabled", True)))
        act_hk.toggled.connect(self._toggle_show_hotkey)
        act_hk_set = menu.addAction("修改呼出快捷键…")
        act_hk_set.triggered.connect(self.open_settings)
        menu.addSeparator()

        act_monitor = menu.addAction("监听模式（复制即存文件）")
        act_monitor.setCheckable(True)
        act_monitor.setChecked(bool(self.cfg.get("monitor_enabled")))
        act_monitor.toggled.connect(self._toggle_monitor)

        act_open = menu.addAction("打开保存目录")
        act_open.triggered.connect(self._open_last_dir)

        act_gen = menu.addAction("生成器（UUID / 密码）")
        act_gen.triggered.connect(self.open_generator)

        ocr_act = menu.addAction("识别选中图片的文字")
        ocr_act.triggered.connect(self._ocr_current)
        ocr_act.setEnabled(self._current is not None and self._current.kind == "image")

        menu.addSeparator()
        theme_menu = menu.addMenu("主题")
        cur_theme = str(self.cfg.get("theme", "auto"))
        for key, name in (("auto", "跟随系统"), ("light", "浅色"), ("dark", "深色")):
            a = theme_menu.addAction(name)
            a.setCheckable(True)
            a.setChecked(cur_theme == key)
            a.triggered.connect(lambda _=False, k=key: self._set_theme(k))

        menu.addSeparator()
        act_clear = menu.addAction("清空历史")
        act_clear.triggered.connect(self._clear_history)
        act_about = menu.addAction(f"关于 {APP_NAME} v{APP_VERSION}")
        act_about.triggered.connect(self._show_about)
        act_quit = menu.addAction("完全退出")
        act_quit.triggered.connect(self.quit_app)

        menu.exec(self.btn_more.mapToGlobal(QPoint(0, self.btn_more.height() + 2)))

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            f"关于 {APP_NAME}",
            f"{APP_NAME}\n版本 v{APP_VERSION}\n\n"
            f"配置与历史：{config_mod.data_dir()}\n"
            f"剪贴板历史上限：{self.cfg.get('history_limit')} 条",
        )

    def _toggle_show_hotkey(self, on: bool) -> None:
        self.cfg.set("show_hotkey_enabled", bool(on))
        if hasattr(self, "apply_hotkeys"):
            self.apply_hotkeys()
        self._update_hotkey_label()
        if on:
            hk = str(self.cfg.get("show_hotkey") or "")
            self.status.showMessage(f"呼出快捷键已开启：{hk}", 4000)
        else:
            self.status.showMessage("呼出快捷键已关闭", 3000)

    def _toggle_pin(self) -> None:
        self._pinned = bool(self.btn_pin.isChecked())
        flags = self.windowFlags()
        if self._pinned:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        else:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, False)
        self.show()
        self._tool_style()

    def _toggle_monitor(self, on: bool) -> None:
        self.cfg.set("monitor_enabled", bool(on))
        tray = getattr(self, "tray", None)
        if tray is not None:
            tray.act_monitor.blockSignals(True)
            tray.act_monitor.setChecked(bool(on))
            tray.act_monitor.blockSignals(False)
        if on:
            d = Path(self.cfg.get("monitor_dir") or (Path.home() / "Pictures" / APP_NAME))
            d.mkdir(parents=True, exist_ok=True)
            self.status.showMessage(f"监听模式已开启，自动保存到：{d}", 6000)
        else:
            self.status.showMessage("监听模式已关闭", 3000)

    def _cycle_theme(self) -> None:
        order = ["auto", "light", "dark"]
        cur = str(self.cfg.get("theme", "auto"))
        nxt = order[(order.index(cur) + 1) % 3] if cur in order else "auto"
        self._set_theme(nxt)

    def _set_theme(self, mode: str) -> None:
        self.cfg.set("theme", mode)
        theme_mod.apply(QApplication.instance(), mode)
        self._tool_style()
        self._refresh_list()
        label = {"auto": "跟随系统", "light": "浅色", "dark": "深色"}.get(mode, mode)
        self.status.showMessage(f"主题已切换为 {label}", 3000)

    def open_settings(self) -> None:
        mon_before = bool(self.cfg.get("monitor_enabled"))
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec():
            theme_mod.apply(QApplication.instance(), str(self.cfg.get("theme", "auto")))
            self._tool_style()
            self.apply_tray_visibility()
            if hasattr(self, "apply_hotkeys"):
                self.apply_hotkeys()
            self._update_hotkey_label()
            self._refresh_list()
            # 设置里改了监听开关，同步托盘勾选与保存目录
            mon_now = bool(self.cfg.get("monitor_enabled"))
            if mon_now != mon_before:
                self._toggle_monitor(mon_now)
            self.status.showMessage("设置已保存", 3000)
            if getattr(dlg, "need_restart", False):
                self._restart_app()

    def _restart_app(self) -> None:
        """数据目录变了，重启自身让新路径生效。"""
        import subprocess
        import sys

        exe = sys.executable
        try:
            if getattr(sys, "frozen", False):
                cmd = f'timeout /t 2 /nobreak >nul & start "" "{exe}"'
            else:
                script = str(Path(sys.argv[0]).resolve())
                cmd = f'timeout /t 2 /nobreak >nul & start "" "{exe}" "{script}"'
            subprocess.Popen(cmd, shell=True, creationflags=0x08000000)
        except Exception:
            show_toast("数据目录已切换，请手动重新打开程序")
            return
        self.status.showMessage("数据目录已切换，正在重启…", 3000)
        self.quit_app()

    # ---------------- 托盘 / 退出 ----------------
    def apply_tray_visibility(self) -> None:
        tray = getattr(self, "tray", None)
        if tray is None:
            return
        if self.cfg.get("hide_tray_icon"):
            tray.hide()
            self.status.showMessage(
                "托盘图标已隐藏：复制、右键菜单、快捷键照常工作，关闭窗口不退出", 8000
            )
        else:
            tray.show()

    def quit_app(self) -> None:
        self._remember_size()
        self._really_quit = True
        try:
            self.list.set_items([])  # 先清空卡片，避免退出时残留控件回收崩溃
        except Exception:
            pass
        try:
            if self.hotkey:
                self.hotkey.close()
        except Exception:
            pass
        try:
            if getattr(self, "hotkey_show", None):
                self.hotkey_show.close()
        except Exception:
            pass
        try:
            if getattr(self, "hotkey_gen", None):
                self.hotkey_gen.close()
        except Exception:
            pass
        try:
            panel = getattr(self, "_gen_panel", None)
            if panel is not None:
                panel.close()
        except Exception:
            pass
        tray = getattr(self, "tray", None)
        if tray is not None:
            tray.hide()
        QApplication.quit()

    def toggle_window(self) -> None:
        """快捷键呼出/收起面板：可见且有焦点就收起，否则唤到前台并聚焦搜索框。"""
        tray = getattr(self, "tray", None)
        if self.isVisible() and self.isActiveWindow():
            self.hide()
            return
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        QTimer.singleShot(60, self.search.setFocus)
        if tray is not None and not tray.isVisible():
            pass

    def showEvent(self, event) -> None:  # noqa: N802
        """每次面板显示时，把后台期间攒下的新记录补进列表。"""
        super().showEvent(event)
        if self._pending_refresh:
            self._pending_refresh = False
            self._refresh_list()

    def _update_hotkey_label(self) -> None:
        """快捷键不再显示在界面里，只更新相关提示。"""
        hk = str(self.cfg.get("show_hotkey") or "") if self.cfg.get("show_hotkey_enabled") else ""
        self.btn_more.setToolTip(
            f"更多操作（呼出快捷键 {hk}）" if hk else "更多操作（呼出快捷键已关闭）"
        )

    def _remember_size(self) -> None:
        try:
            if self.isVisible() and not self.isMinimized():
                self.cfg.update({"win_w": self.width(), "win_h": self.height()})
        except Exception:
            pass

    def closeEvent(self, event) -> None:  # noqa: N802
        self._remember_size()
        if getattr(self, "_really_quit", False):
            super().closeEvent(event)
            return
        # 关闭窗口一律只是收起来，程序继续在后台跑（复制、快捷键、右键菜单照常）
        event.ignore()
        self.hide()
        tray = getattr(self, "tray", None)
        if tray is not None and tray.isVisible():
            tray.showMessage(
                f"{APP_NAME} 还在运行", "快捷键和右键菜单依然可用；要完全退出请用托盘菜单里的「退出」。"
            )
        else:
            show_toast(f"{APP_NAME} 仍在后台运行，{self.cfg.get('show_hotkey') or '快捷键'} 可唤出面板")
