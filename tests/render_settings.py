"""渲染新版设置窗口（真实字体），用于自检布局。

用临时 APPDATA/LOCALAPPDATA，绝不触碰用户真实配置和历史。
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="pm_settings_render_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from pastemate import theme as theme_mod
from pastemate.config import Config
from pastemate.ui.settings_dialog import SettingsDialog

OUT = ROOT / "docs" / "settings"
OUT.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
app.setFont(QFont("Microsoft YaHei UI", 9))

cfg = Config()
theme_mod.apply(app, "light")

dlg = SettingsDialog(cfg)
dlg.resize(760, 620)
dlg.show()
app.processEvents()

names = ["general", "save", "hotkey", "menu", "monitor", "data"]
for i, name in enumerate(names):
    dlg.nav.setCurrentRow(i)
    app.processEvents()
    dlg.grab().save(str(OUT / f"settings_{name}.png"))

theme_mod.apply(app, "dark")
dlg.nav.setCurrentRow(1)
app.processEvents()
dlg.grab().save(str(OUT / "settings_dark.png"))

print("pages:", dlg.nav.count())
print("size:", dlg.width(), "x", dlg.height())
for f in sorted(OUT.glob("settings_*.png")):
    print(f.name, f.stat().st_size)
dlg.close()
