"""离屏自检：卡片宽度随容器拖宽/拖窄同步收回。"""
import os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="pm_cardw_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication
from pastemate.config import Config
from pastemate import theme as theme_mod, saver
from pastemate.clipboard import ClipItem, make_digest
from pastemate.history import History
from pastemate.ui.main_window import MainWindow

app = QApplication(sys.argv)
cfg = Config()
cfg.update({"theme": "light"})
hist = History(limit=20)
it = ClipItem(kind="text", text="1" * 449)
it.digest = make_digest("text", it.text, it.image, it.files)
it.ext, it.label = saver.ext_for(it, cfg)
hist.add(it)

theme_mod.apply(app, "light")
win = MainWindow(cfg, hist)
win.resize(384, 600)
win.show()
app.processEvents()

def card_w():
    cs = win.list.cards()
    return cs[0].width() if cs else -1

w0 = card_w()
print(f"初始容器宽={win.width()} 卡片宽={w0}")
win.resize(600, win.height()); app.processEvents()
w1 = card_w(); print(f"拖宽到 600 -> 容器={win.width()} 卡片={w1}")
win.resize(384, win.height()); app.processEvents()
w2 = card_w(); print(f"拖窄回 384 -> 容器={win.width()} 卡片={w2}")
for c in win.list.cards():
    print("  children:", [(ch.objectName() or type(ch).__name__, ch.width(), ch.sizePolicy().horizontalPolicy().name) for ch in c.findChildren(type(c._body_lbl) if c._body_lbl else __import__('PySide6.QtWidgets', fromlist=['QLabel']).QLabel)])

assert w1 > w0, "拖宽后卡片未变宽"
assert abs(w2 - w0) <= 2, f"拖窄后卡片未收回: 初始 {w0} 收回 {w2}"
print("\nOK: 卡片宽度随容器拖宽拖窄同步")
