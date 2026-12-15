"""验证：剪贴板里带原文件时，"粘贴为文件"直接复制原文件（原名、原字节）。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP_ROOT = Path(tempfile.mkdtemp(prefix="pastemate_origroot_"))
os.environ["APPDATA"] = str(TMP_ROOT / "r")
os.environ["LOCALAPPDATA"] = str(TMP_ROOT / "l")
(TMP_ROOT / "r").mkdir()
(TMP_ROOT / "l").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QImage, QColor
from PySide6.QtWidgets import QApplication

from pastemate.clipboard import ClipItem
from pastemate import saver
from pastemate.config import Config

app = QApplication(sys.argv)

ok = fail = 0


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print(f"  PASS {name} {extra}")
    else:
        fail += 1
        print(f"  FAIL {name} {extra}")


TMP = Path(tempfile.mkdtemp(prefix="pastemate_orig_"))
out = TMP / "out"
cfg = Config()

# 造一个"原图片文件"：真 PNG，4x4
src_png = TMP / "我的照片.PNG"
img = QImage(4, 4, QImage.Format_ARGB32)
img.fill(QColor("red"))
img.save(str(src_png), "PNG")
raw = src_png.read_bytes()

print("[1] 文件条目 + 原文件 → 保持原名")
o1 = out / "c1"
item = ClipItem(kind="files", files=[str(src_png)], digest="f1")
p = saver.save_item(item, o1, "", saver.menu_ext_for(item, cfg)[0], cfg)
check("原名输出", p is not None and p.name == "我的照片.PNG", str(p))
check("字节一致", p is not None and p.read_bytes() == raw)

print("[2] 图片条目同时带原文件 → 原样复制，不转格式")
o2 = out / "c2"
item2 = ClipItem(kind="image", image=img, files=[str(src_png)], digest="f2")
ext2, _ = saver.menu_ext_for(item2, cfg)
p2 = saver.save_item(item2, o2, "", ext2, cfg)
check("仍是 PNG 原名", p2 is not None and p2.suffix.lower() == ".png" and p2.name == "我的照片.PNG", str(p2))
check("字节一致（未重编码）", p2 is not None and p2.read_bytes() == raw)

print("[3] 用户在对话框里改了名字 → 用新名字，但仍是原文件")
o3 = out / "c3"
p3 = saver.save_item(item2, o3, "改过的名字", "png", cfg)
check("新名", p3 is not None and p3.stem == "改过的名字" and p3.suffix.lower() == ".png", str(p3))
check("字节一致", p3 is not None and p3.read_bytes() == raw)

print("[4] 纯剪贴板图片（无原文件）→ 仍按设置编码保存")
item4 = ClipItem(kind="image", image=img, digest="f4")
p4 = saver.save_item(item4, out / "c4", "截图", "png", cfg)
check("照旧编码", p4 is not None and p4.name == "截图.png" and p4.read_bytes() != raw)

print("[5] source_file 判定")
check("图片原文件识别", saver.source_image(item2) is not None)
check("无文件返回 None", saver.source_file(item4) is None)
check("多文件不还原名", saver.source_file(
    ClipItem(kind="files", files=[str(src_png), str(src_png)])) is None)

print()
print(f"结果：{ok} 通过，{fail} 失败")
sys.exit(1 if fail else 0)
