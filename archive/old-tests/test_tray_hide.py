"""托盘隐藏 + 关闭窗口即退出 + 浮层提示 的自检。"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="pastemate_tray_"))
os.environ["APPDATA"] = str(TMP / "r")
os.environ["LOCALAPPDATA"] = str(TMP / "l")
(TMP / "r").mkdir()
(TMP / "l").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from pastemate.config import Config
from pastemate import theme as theme_mod
from pastemate.history import History
from pastemate.ui.main_window import MainWindow
from pastemate.ui.tray import Tray
from pastemate.ui.toast import show_toast

app = QApplication(sys.argv)
app.setFont(QFont("Microsoft YaHei UI", 9))
app.setQuitOnLastWindowClosed(False)

cfg = Config()
cfg.update({"hide_tray_icon": True, "hotkey_enabled": False, "asked_menu": True})
theme_mod.apply(app, "light")

hist = History(limit=10)
win = MainWindow(cfg, hist)
win._really_quit = False
tray = Tray(win)
win.tray = tray
tray.hide()          # 模拟"隐藏托盘图标"
win.show()
app.processEvents()

print("tray visible:", tray.isVisible())

t = show_toast("已保存：测试文件.txt")
app.processEvents()
print("toast shown:", t.isVisible(), "size:", t.width(), t.height())

# 模拟用户点关闭：应直接退出进程
QTimer.singleShot(600, win.close)
QTimer.singleShot(4000, app.quit)   # 兜底
win.show()
rc = app.exec()
print("exec returned:", rc)
print("OK")
