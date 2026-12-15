"""本轮改动自检：菜单输出统一 txt（md 除外）、关闭窗口不退出、版本号可见。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from pastemate import saver  # noqa: E402
from pastemate.clipboard import ClipItem, read_clipboard  # noqa: E402
from pastemate.config import APP_VERSION, Config  # noqa: E402
from pastemate.history import History  # noqa: E402
from pastemate.ui.main_window import MainWindow  # noqa: E402

app = QApplication([])
cfg = Config()

cases = [
    ("text", "import os\nprint(1)", "py"),
    ("text", '{"a": 1}', "json"),
    ("text", "SELECT 1", "sql"),
    ("text", "# 标题\n正文", "md"),
    ("html", "<b>x</b>", "html"),
    ("rtf", "{\\rtf1 x}", "rtf"),
]
print("== 菜单输出扩展名 ==")
for kind, text, want_note in cases:
    item = ClipItem(kind=kind, text=text, html="<b>x</b>" if kind == "html" else None,
                    rtf="{\\rtf1 x}" if kind == "rtf" else None)
    auto_ext, _ = saver.ext_for(item, cfg)
    menu_ext, label = saver.menu_ext_for(item, cfg)
    print(f"  {kind:5s} 自动识别={auto_ext:5s} → 菜单输出={menu_ext:4s} ({label})")

img = ClipItem(kind="image")
print("  图片 菜单输出:", saver.menu_ext_for(img, cfg)[0], "(应保持 png/jpg)")

print("\n== 关闭窗口行为 ==")
hist = History(limit=20)
win = MainWindow(cfg, hist)
win.show()
app.processEvents()
win.quit_app = lambda *a, **k: print("  ！调用了 quit_app（不应发生）")
win.close()
app.processEvents()
print("  关闭后窗口可见:", win.isVisible(), "(应为 False)")
print("  关闭后 _really_quit:", getattr(win, "_really_quit", None), "(应为 False)")

print("\n== 版本号 ==")
print("  config 版本:", APP_VERSION)
print("  窗口标题:", win.windowTitle())
print("完成")
