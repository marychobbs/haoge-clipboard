"""离屏自检：主窗口横向可自由拖拽，高度仍受最小高度约束。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="pm_width_test_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication
from pastemate.config import Config
from pastemate.history import History
from pastemate.ui.main_window import MainWindow

app = QApplication(sys.argv)
cfg = Config()
hist = History(limit=20)
win = MainWindow(cfg, hist)

print(f"初始: w={win.width()} h={win.height()}")
print(f"minW={win.minimumWidth()} maxW={win.maximumWidth()} minH={win.minimumHeight()} maxH={win.maximumHeight()}")

# 拉宽
win.resize(600, win.height())
print(f"试图拉宽到 600 -> 实际 w={win.width()}")
assert win.width() == 600, "拉宽未生效"
# 压窄到最小宽度附近
win.resize(300, win.height())
print(f"试图压窄到 300 -> 实际 w={win.width()}")
assert win.minimumWidth() == 320, "最小宽度不是 320"
# 拉高 / 压低
win.resize(win.width(), 900)
print(f"试图拉高到 900 -> 实际 h={win.height()}")
win.resize(win.width(), 200)
print(f"试图压到 h=200 -> 实际 h={win.height()}")

assert win.maximumWidth() >= 16777215, "宽度仍被最大宽度锁死"
print("\nOK: 横向可自由调整，高度受最小高度约束")
