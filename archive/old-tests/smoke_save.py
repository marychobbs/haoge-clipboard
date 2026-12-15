"""落盘链路自检：文本编码、图片透明、冲突改名、文件复制。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="pastemate_save_"))
os.environ["APPDATA"] = str(TMP / "r")
os.environ["LOCALAPPDATA"] = str(TMP / "l")
(TMP / "r").mkdir()
(TMP / "l").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from pastemate.config import Config
from pastemate.clipboard import ClipItem, make_digest
from pastemate import saver, naming, detector

app = QApplication(sys.argv)
cfg = Config()
out = TMP / "out"

ok = 0
fail = []


def check(name, cond, extra=""):
    global ok
    if cond:
        ok += 1
        print(f"  PASS {name} {extra}")
    else:
        fail.append(name)
        print(f"  FAIL {name} {extra}")


print("[1] 文本 + 智能扩展名")
item = ClipItem(kind="text", text='{"a": 1}')
item.ext, item.label = detector.detect_text(item.text)
item.digest = make_digest("text", item.text)
p = saver.save_item(item, out, "demo", "json", cfg)
check("json 落盘", p is not None and p.suffix == ".json" and p.read_text("utf-8") == '{"a": 1}', str(p))

print("[2] CSV 带 BOM（Excel 中文友好）")
item = ClipItem(kind="text", text="姓名,年龄\n张三,30\n李四,28", digest="x1")
p = saver.save_item(item, out, "表格", "csv", cfg)
raw = p.read_bytes() if p else b""
check("csv BOM", raw.startswith(b"\xef\xbb\xbf"), str(p))

print("[3] 透明 PNG 保留 alpha")
img = QImage(120, 80, QImage.Format_ARGB32)
img.fill(Qt.transparent)
pt = QPainter(img)
pt.fillRect(20, 20, 40, 40, QColor("#FF0000"))
pt.end()
item = ClipItem(kind="image", image=img, digest="img1")
p = saver.save_item(item, out, "透明图", "png", cfg)
saved = QImage(str(p)) if p else QImage()
check("png alpha", saved.hasAlphaChannel() and saved.pixelColor(5, 5).alpha() == 0, str(p))

print("[4] JPG 质量 + 透明压白")
p = saver.save_item(item, out, "转jpg", "jpg", cfg)
saved = QImage(str(p)) if p else QImage()
check("jpg 落盘", p is not None and p.exists() and not saved.hasAlphaChannel(), str(p))
check("jpg 白底", saved.pixelColor(5, 5).lightness() > 240)

print("[5] 冲突自动改名")
p1 = saver.save_item(ClipItem(kind="text", text="a", digest="d1"), out, "同名", "txt", cfg)
p2 = saver.save_item(ClipItem(kind="text", text="b", digest="d2"), out, "同名", "txt", cfg)
check("冲突改名", p1.name == "同名.txt" and p2.name == "同名 (1).txt", f"{p1.name} / {p2.name}")

print("[6] 网址存成 .url")
item = ClipItem(kind="text", text="https://www.example.com/a?b=1", digest="u1")
item.ext, item.label = detector.detect_text(item.text)
p = saver.save_item(item, out, "链接", "url", cfg)
check("url 内容", p is not None and "URL=https://www.example.com/a?b=1" in p.read_text("utf-8"), str(p))

print("[7] 文件条目复制")
src = TMP / "源文件.txt"
src.write_text("hello", "utf-8")
item = ClipItem(kind="files", files=[str(src)], digest="f1")
p = saver.save_item(item, out, "源文件", "", cfg)
check("文件复制", p is not None and p.read_text("utf-8") == "hello", str(p))

print("[8] 命名模板变量")
n = naming.build_basename("截图_{date}_{time}_{w}x{h}_{counter}", counter=3, width=1920, height=1080)
check("模板", n.startswith("截图_") and "1920x1080" in n and n.endswith("_003"), n)

print("[9] 扩展名补全")
check("with_ext", naming.with_ext("Clip_1", "png") == "Clip_1.png")
check("with_ext 已带", naming.with_ext("Clip_1.png", "png") == "Clip_1.png")

print()
print(f"结果：{ok} 通过，{len(fail)} 失败", ("失败项：" + ", ".join(fail)) if fail else "")
sys.exit(1 if fail else 0)
