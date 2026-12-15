"""测 1920x1080 满屏截图的识别耗时。"""
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtGui import QImage

from pastemate import ocr

out = Path(__file__).resolve().parent / "_ocr_big.png"
im = Image.new("RGB", (1920, 1080), "white")
d = ImageDraw.Draw(im)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 26)
for i in range(24):
    d.text((60, 40 + i * 40), f"第 {i + 1} 行测试文本：离线取字速度测试 abc 12345", font=font, fill="black")
im.save(out)

qimg = QImage(str(out))
ocr.warmup()
t = time.time()
text, err = ocr.recognize(qimg)
print(f"1920x1080 识别 {time.time() - t:.2f}s  错误={err!r}  行数={len(text.splitlines())}")
print(text.splitlines()[:3])
out.unlink(missing_ok=True)
