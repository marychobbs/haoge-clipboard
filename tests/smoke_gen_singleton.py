"""生成器面板单例冒烟：重复呼出不叠加，再按一次收起。

注：offscreen 平台下窗口 isVisible/isHidden 不可靠，断言以主窗口维护的
_gen_shown 切换标记和实例同一性为准。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="pm_gen_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication

from pastemate.config import Config
from pastemate.history import History
from pastemate import theme as theme_mod
from pastemate.ui.main_window import MainWindow

app = QApplication(sys.argv)
theme_mod.apply(app, "light")
cfg = Config()
win = MainWindow(cfg, History(limit=20))
win.show()
app.processEvents()

# 第一次呼出
win.open_generator()
app.processEvents()
p1 = win._gen_panel
assert p1 is not None and win._gen_shown, "第一次应弹出并标记为已显示"

# 第二次呼出：复用同一实例，不叠加
win.open_generator()
app.processEvents()
assert win._gen_panel is p1, "重复呼出必须复用同一个面板"
assert not win._gen_shown, "第二次应切换为收起"

# 第三次呼出：重新显示，仍复用原实例
win.open_generator()
app.processEvents()
assert win._gen_panel is p1 and win._gen_shown, "第三次应重新显示并复用原实例"

# 点 ✕ 关闭后再呼出：QWidget 关闭即隐藏，实例仍复用
p1.close()
app.processEvents()
win.open_generator()
app.processEvents()
assert win._gen_panel is p1 and win._gen_shown, "关闭后再呼出应复用原实例"

print("生成器单例逻辑通过 ✔")
