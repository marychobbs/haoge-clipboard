"""两个全局快捷键 + 呼出/收起逻辑自检。"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="pm_hk_"))
os.environ["APPDATA"] = str(TMP / "r")
os.environ["LOCALAPPDATA"] = str(TMP / "l")
(TMP / "r").mkdir(parents=True, exist_ok=True)
(TMP / "l").mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from pastemate import theme as theme_mod
from pastemate.config import Config
from pastemate.history import History
from pastemate.hotkey import Hotkey
from pastemate.ui.main_window import MainWindow

app = QApplication(sys.argv)
theme_mod.apply(app, "light")
cfg = Config()
cfg.update({"hotkey": "Ctrl+Alt+X", "show_hotkey": "Ctrl+Alt+V", "hotkey_enabled": True,
            "show_hotkey_enabled": True})
hist = History(limit=10)
win = MainWindow(cfg, hist)

hk_save = Hotkey(app, lambda: win.paste_now(), hotkey_id=0xBEED)
hk_show = Hotkey(app, lambda: win.toggle_window(), hotkey_id=0xBFEE)
print("保存快捷键注册:", hk_save.register(cfg.get("hotkey")), hk_save.current)
print("呼出快捷键注册:", hk_show.register(cfg.get("show_hotkey")), hk_show.current)

win.show()
app.processEvents()
win.hide()
app.processEvents()
print("隐藏后可见:", win.isVisible())
win.toggle_window()          # 不可见 → 应该显示
app.processEvents()
print("呼出后可见:", win.isVisible())
win.hide()
app.processEvents()

# 顶部不再显示快捷键，只保留提示
win.hotkey = hk_save
win._update_hotkey_label()
print("更多按钮提示:", repr(win.btn_more.toolTip()))

# 关闭开关后应注销
win._toggle_show_hotkey(False)
print("关闭后仍注册:", hk_show._registered, "配置:", cfg.get("show_hotkey_enabled"))
win._toggle_show_hotkey(True)
print("再开启后注册:", hk_show.register(cfg.get("show_hotkey")))

hk_save.close()
hk_show.close()
print("两个快捷键均已注销")
