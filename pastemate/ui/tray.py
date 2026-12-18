"""托盘图标与菜单。"""
from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ..config import APP_NAME, APP_TITLE
from .icons import app_icon


class Tray(QSystemTrayIcon):
    def __init__(self, window) -> None:
        super().__init__(app_icon(), window)
        self.window = window
        self.setToolTip(f"{APP_TITLE} · 复制即存")

        menu = QMenu()
        self.act_open = QAction("打开主窗口", menu)
        self.act_open.triggered.connect(self._open)
        menu.addAction(self.act_open)

        self.act_paste = QAction("粘贴为文件…（可改名）", menu)
        self.act_paste.triggered.connect(lambda: self.window.paste_now())
        menu.addAction(self.act_paste)

        self.act_quick = QAction("快速粘贴为文件（不弹窗）", menu)
        self.act_quick.triggered.connect(lambda: self.window.quick_save_to(None, notify=True))
        menu.addAction(self.act_quick)

        self.act_gen = QAction("生成器（UUID / 密码）", menu)
        self.act_gen.triggered.connect(self.window.open_generator)
        menu.addAction(self.act_gen)

        menu.addSeparator()

        self.act_monitor = QAction("监听模式（自动保存）", menu)
        self.act_monitor.setCheckable(True)
        self.act_monitor.setChecked(bool(window.cfg.get("monitor_enabled")))
        self.act_monitor.toggled.connect(self._toggle_monitor)
        menu.addAction(self.act_monitor)

        self.act_setting = QAction("设置…", menu)
        self.act_setting.triggered.connect(self._settings)
        menu.addAction(self.act_setting)

        menu.addSeparator()
        act_quit = QAction(f"退出 {APP_NAME}", menu)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_quit)

        self.setContextMenu(menu)
        self.activated.connect(self._on_activated)

    def _open(self) -> None:
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def _settings(self) -> None:
        self._open()
        self.window.open_settings()

    def _toggle_monitor(self, on: bool) -> None:
        self.window._toggle_monitor(on)

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self._open()

    def _quit(self) -> None:
        self.window.quit_app()
