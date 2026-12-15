"""确定窗口标题的最佳写法：既不重复程序名，又能显示版本号。"""
import sys
import ctypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

APP_TITLE = "浩哥剪贴板"
VER = "1.2.0"


def native_title(w: QWidget) -> str:
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(int(w.winId()), buf, 512)
    return buf.value


for name, setup in (
    ("A 标题带版本 + displayName=程序名", ("浩哥剪贴板 v1.2.0", APP_TITLE)),
    ("B 标题空 + displayName=程序名 v版本", ("", f"{APP_TITLE} v{VER}")),
    ("C 标题带版本 + 不设 displayName", ("浩哥剪贴板 v1.2.0", None)),
):
    app = QApplication.instance() or QApplication([])
    title, display = setup
    app.setApplicationName("PasteMate")
    app.setApplicationDisplayName(display or "")
    w = QWidget()
    w.setWindowTitle(title)
    w.resize(200, 100)
    w.show()
    app.processEvents()
    print(f"{name}: 原生标题 = {native_title(w)!r}")
    w.close()
    w.deleteLater()
    app.processEvents()
