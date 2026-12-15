"""只测 OcrWorker 线程本体：能否在后台跑完并回传文本。"""
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from pastemate.ui.main_window import OcrWorker

tmp = Path(__file__).resolve().parent / "_ocr_worker.png"
im = Image.new("RGB", (700, 200), "white")
d = ImageDraw.Draw(im)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 34)
d.text((26, 30), "线程测试：后台取字", font=font, fill="black")
d.text((26, 100), "第二行文字内容", font=font, fill="black")
im.save(tmp)

app = QApplication(sys.argv)
qimg = QImage(str(tmp))

holder = {}
t0 = time.time()


def on_done(text: str, err: str) -> None:
    holder["text"], holder["err"] = text, err
    app.quit()


w = OcrWorker(qimg)
w.done.connect(on_done)
w.start()

QTimer.singleShot(30000, app.quit)
app.exec()

print(f"耗时 {time.time() - t0:.2f}s")
print("错误:", repr(holder.get("err")))
print("文本:", holder.get("text"))
w.wait(1000)
tmp.unlink(missing_ok=True)
