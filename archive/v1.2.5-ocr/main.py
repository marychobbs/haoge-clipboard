"""PasteMate 入口。

用法：
  python main.py                 # 打开主窗口（已运行则唤出）
  python main.py --tray          # 静默启动到托盘（开机自启用）
  python main.py --paste "D:\\某目录"   # 右键菜单调用：对该目录弹出保存对话框
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from pastemate import theme as theme_mod
from pastemate import winshell
from pastemate.config import APP_NAME, APP_TITLE, APP_VERSION, Config
from pastemate.history import History
from pastemate.hotkey import Hotkey
from pastemate.ui.icons import app_icon, ensure_ico
from pastemate.ui.main_window import MainWindow
from pastemate.ui.tray import Tray

SERVER_NAME = "PasteMate.single.instance.v1"


def parse_args(argv: list[str]) -> tuple[str | None, str | None, bool]:
    """返回 (模式, 目标目录, 是否静默启动)。"""
    mode: str | None = None
    target: str | None = None
    silent = False
    for i, a in enumerate(argv):
        if a in ("--paste", "--quick") and i + 1 < len(argv):
            mode = "paste" if a == "--paste" else "quick"
            target = argv[i + 1]
        elif a.startswith("--paste="):
            mode, target = "paste", a.split("=", 1)[1]
        elif a.startswith("--quick="):
            mode, target = "quick", a.split("=", 1)[1]
        elif a == "--tray":
            silent = True
    return mode, target, silent


def send_to_running(payload: str) -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if not sock.waitForConnected(400):
        return False
    sock.write(payload.encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(400)
    sock.disconnectFromServer()
    return True


def main() -> int:
    mode, target_dir, silent = parse_args(sys.argv)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    # 不设 applicationDisplayName：Windows 会把它拼到标题后面，导致程序名重复
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)

    font = QFont("Microsoft YaHei UI")
    font.setPointSize(9)
    app.setFont(font)

    if mode is not None:
        if send_to_running(f"{mode}|{target_dir or ''}"):
            return 0
    elif not silent:
        if send_to_running("show|"):
            return 0

    if mode == "quick":
        silent = True  # 快速粘贴不弹主窗口，只在托盘提示

    # 释放内置的轻量启动器（右键菜单靠它几十毫秒完成）
    winshell.ensure_helper()

    cfg = Config()
    # 升级前注册的旧菜单（直接启动主程序，慢几秒）自动换成加速写法
    try:
        winshell.refresh_if_stale(cfg)
    except Exception:
        pass
    theme_mod.apply(app, str(cfg.get("theme", "auto")))

    history = History(limit=int(cfg.get("history_limit", 80)))
    history.load_from_disk()

    win = MainWindow(cfg, history)
    win._really_quit = False

    hotkey = Hotkey(app, lambda: win.paste_now())
    win.hotkey = hotkey
    hotkey_show = Hotkey(app, lambda: win.toggle_window(), hotkey_id=0xBFEE)
    win.hotkey_show = hotkey_show
    hotkey_ocr = Hotkey(app, lambda: win.ocr_clipboard_image(), hotkey_id=0xBFEF)
    win.hotkey_ocr = hotkey_ocr

    def apply_hotkeys() -> None:
        """按配置注册/更新三个快捷键：①保存对话框 ②呼出面板 ③图片取字。"""
        if cfg.get("hotkey_enabled"):
            if not hotkey.register(str(cfg.get("hotkey"))):
                win.status.showMessage(
                    f"快捷键 {cfg.get('hotkey')} 注册失败（可能被其他程序占用），可在设置里换一个", 8000
                )
        else:
            hotkey.unregister()
        if cfg.get("show_hotkey_enabled"):
            if not hotkey_show.register(str(cfg.get("show_hotkey"))):
                win.status.showMessage(
                    f"呼出快捷键 {cfg.get('show_hotkey')} 注册失败（可能被其他程序占用），可在设置里换一个", 8000
                )
        else:
            hotkey_show.unregister()
        if cfg.get("ocr_hotkey_enabled", True):
            if not hotkey_ocr.register(str(cfg.get("ocr_hotkey") or "Ctrl+Alt+O")):
                win.status.showMessage(
                    f"取字快捷键 {cfg.get('ocr_hotkey')} 注册失败（可能被其他程序占用），可在设置里换一个", 8000
                )
        else:
            hotkey_ocr.unregister()
        win._update_hotkey_label()

    win.apply_hotkeys = apply_hotkeys
    apply_hotkeys()

    tray = Tray(win)
    win.tray = tray
    if cfg.get("hide_tray_icon"):
        tray.hide()
    else:
        tray.show()
    win._update_hotkey_label()

    # 单实例服务端
    server = QLocalServer()
    QLocalServer.removeServer(SERVER_NAME)
    server.listen(SERVER_NAME)

    def on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is None:
            return

        def read() -> None:
            payload = bytes(conn.readAll()).decode("utf-8", "ignore")
            cmd, _, arg = payload.partition("|")
            target = arg.strip() or None
            if cmd == "paste":
                win.showNormal()
                win.raise_()
                win.paste_now(target)
            elif cmd == "quick":
                win.quick_save_to(target, notify=True)
            elif cmd == "show":
                win.showNormal()
                win.raise_()
                win.activateWindow()
            conn.disconnectFromServer()

        conn.readyRead.connect(read)
        QTimer.singleShot(800, lambda: conn.state() and conn.disconnectFromServer())

    server.newConnection.connect(on_new_connection)

    if silent:
        win.hide()
    else:
        win.show()

    # 本次是由「快速粘贴为文件」唤起：初始化完直接存盘
    if mode == "quick":

        def do_quick() -> None:
            try:
                win.quick_save_to(target_dir, notify=False)
            finally:
                # 一次性任务：存完就退出，不留常驻进程；常驻实例由 --tray 负责
                QTimer.singleShot(120, app.quit)

        QTimer.singleShot(300, do_quick)

    # 首次运行：询问是否加右键菜单
    if not cfg.get("menu_registered") and not cfg.get("asked_menu"):
        cfg.set("asked_menu", True)

        def ask() -> None:
            ret = QMessageBox.question(
                win,
                "添加到右键菜单？",
                "把「粘贴为文件 / 快速粘贴为文件」加到资源管理器右键菜单吗？\n\n"
                "只写入当前用户注册表，不需要管理员权限，随时可以在设置里移除。",
            )
            if ret == QMessageBox.Yes:
                if winshell.apply_menu(cfg):
                    cfg.set("menu_registered", True)
                    win.status.showMessage(
                        "右键菜单已添加：「粘贴为文件」弹窗确认，「快速粘贴为文件」直接存到当前目录", 9000
                    )
                else:
                    QMessageBox.warning(win, "失败", "写入右键菜单失败，可稍后在设置里重试。")

        QTimer.singleShot(600, ask)

    ensure_ico(Path(__file__).resolve().parent / "app.ico")

    # 闲置几秒后把 OCR 模型读进内存，第一次按取字快捷键就不用再等加载
    def _warm_ocr() -> None:
        import threading

        from pastemate import ocr as ocr_mod

        threading.Thread(target=ocr_mod.warmup, daemon=True).start()

    QTimer.singleShot(6000, _warm_ocr)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
