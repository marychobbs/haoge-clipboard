"""验证 rapidocr 3.x：生成一张中文图片再识别，记录耗时。"""
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from rapidocr import RapidOCR

out = Path(__file__).resolve().parent / "_ocr_test.png"
img = Image.new("RGB", (760, 220), "white")
d = ImageDraw.Draw(img)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 34)
d.text((30, 30), "浩哥剪贴板 离线识别测试", font=font, fill="black")
d.text((30, 100), "Ctrl+Alt+O 一键取字 2026", font=font, fill="black")
img.save(out)

t = time.time()
engine = RapidOCR()
print(f"加载引擎 {time.time() - t:.2f}s")

t = time.time()
res = engine(str(out))
print(f"首次识别 {time.time() - t:.2f}s")

t = time.time()
res = engine(str(out))
print(f"二次识别 {time.time() - t:.2f}s")

print("返回类型:", type(res).__name__)
print("txts:", getattr(res, "txts", None))
print("scores:", getattr(res, "scores", None))
out.unlink(missing_ok=True)
