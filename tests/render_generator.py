"""离屏渲染生成器面板，检查构建与生成逻辑，并产出界面截图。"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="pm_gen_render_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from pastemate import theme as theme_mod
from pastemate.config import Config
from pastemate.ui.generator_panel import GeneratorPanel

OUT = ROOT / "docs" / "ui"
OUT.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
for _f in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
    QFontDatabase().addApplicationFont(_f)
app.setFont(QFont("Microsoft YaHei UI", 9))

cfg = Config()
theme_mod.apply(app, "light")

panel = GeneratorPanel(cfg, lambda text, label: None)

# UUID 页：生成 5 条
panel.tabs.setCurrentIndex(0)
panel.spin_uuid_count.setValue(5)
panel._gen_uuid()
panel.show()
app.processEvents()
panel.grab().save(str(OUT / "generator_uuid.png"))

# 密码页：生成 4 条
panel.tabs.setCurrentIndex(1)
panel.spin_pwd_count.setValue(4)
panel._gen_pwd()
app.processEvents()
panel.grab().save(str(OUT / "generator_pwd.png"))

print("saved to", OUT)
for f in sorted(OUT.glob("generator_*.png")):
    print(f.name, f.stat().st_size)
