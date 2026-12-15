"""验证 ocr.recognize(QImage) 这条正式路径。"""
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtGui import QImage

from pastemate import ocr

out = Path(__file__).resolve().parent / "_ocr_qimage.png"
im = Image.new("RGB", (760, 240), "white")
d = ImageDraw.Draw(im)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 32)
d.text((28, 26), "浩哥剪贴板 离线取字测试", font=font, fill="black")
d.text((28, 96), "复制截图后 按快捷键直接出字", font=font, fill="black")
d.text((28, 166), "PasteMate OCR v1.2.5", font=font, fill=(60, 60, 60))
im.save(out)

qimg = QImage(str(out))
print("图片:", qimg.width(), "x", qimg.height())
print("可用:", ocr.available())
print("状态:", ocr.status_text())

t = time.time()
text, err = ocr.recognize(qimg)
print(f"首次 {time.time() - t:.2f}s  错误={err!r}")
print("--- 文本 ---")
print(text)

t = time.time()
text2, err2 = ocr.recognize(qimg)
print(f"二次 {time.time() - t:.2f}s  错误={err2!r}")
print("一致:", text == text2)
out.unlink(missing_ok=True)
