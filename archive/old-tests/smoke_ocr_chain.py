"""验证「后台线程 OCR → 加入历史 → 写回剪贴板」这条链路（offscreen）。

注意：这里把 APPDATA/LOCALAPPDATA 指到临时目录，绝不能碰用户真实的配置和历史
（History.add() 会按条数上限清理磁盘上“不认识的”记录，指错目录会把历史删光）。
"""
import os
import sys
import tempfile
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="pm_ocr_chain_"))
os.environ["APPDATA"] = str(_TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(_TMP / "local")
(_TMP / "roaming").mkdir(parents=True, exist_ok=True)
(_TMP / "local").mkdir(parents=True, exist_ok=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from pastemate.config import Config
from pastemate.history import History
from pastemate.ui.main_window import MainWindow

tmp = Path(__file__).resolve().parent / "_ocr_chain.png"
im = Image.new("RGB", (700, 200), "white")
d = ImageDraw.Draw(im)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 34)
d.text((26, 30), "链路测试：快捷键取字", font=font, fill="black")
d.text((26, 100), "结果应该出现在剪贴板里", font=font, fill="black")
im.save(tmp)

app = QApplication(sys.argv)
cfg = Config()
cfg.set("history_limit", 10)
history = History(limit=10)
win = MainWindow(cfg, history)

qimg = QImage(str(tmp))
before = len(history.items())
t0 = time.time()
win._start_ocr(qimg, to_clipboard=True)

state = {"done": False}


def check() -> None:
    items = history.items()
    state["done"] = True
    print(f"耗时 {time.time() - t0:.2f}s")
    print("历史条数:", before, "->", len(items))
    if len(items) > before:
        top = items[0]
        print("最新条目:", top.kind, "|", top.label, "|", repr(top.text[:40]))
    print("剪贴板文本:", repr(app.clipboard().text()[:40]))
    app.quit()


QTimer.singleShot(12000, check)
QTimer.singleShot(25000, app.quit)
app.exec()
tmp.unlink(missing_ok=True)
