"""验证：同一张图因剪贴板分步写入（带/不带文件路径）只记一条。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(tempfile.mkdtemp(prefix="pastemate_dedupe_"))
os.environ["APPDATA"] = str(ROOT / "r")
os.environ["LOCALAPPDATA"] = str(ROOT / "l")
(ROOT / "r").mkdir()
(ROOT / "l").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from pastemate.clipboard import ClipItem
from pastemate.history import History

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


def make_img(color):
    img = QImage(64, 48, QImage.Format_ARGB32)
    img.fill(QColor(color))
    return img


h = History(limit=80)
img = make_img("green")

print("[1] 同一张图，先带路径后不带路径")
a = ClipItem(kind="image", image=img, files=[str(ROOT / "a.png")], digest="d-path")
b = ClipItem(kind="image", image=img, digest="d-nopath")
check("第一条加入", h.add(a) is True)
check("第二条被拦下", h.add(b) is False, f"当前条数={len(h.items())}")
check("只剩一条", len(h.items()) == 1)

print("[2] 反过来：先不带路径，后带路径")
h2 = History(limit=80)
c = ClipItem(kind="image", image=img, digest="d-nopath2")
d = ClipItem(kind="image", image=img, files=[str(ROOT / "b.png")], digest="d-path2")
check("第一条加入", h2.add(c) is True)
check("第二条被拦下", h2.add(d) is False)

print("[3] 不同的图仍然都能加入")
h3 = History(limit=80)
e = ClipItem(kind="image", image=make_img("red"), digest="r1")
f = ClipItem(kind="image", image=make_img("blue"), digest="b1")
check("红图加入", h3.add(e) is True)
check("蓝图加入", h3.add(f) is True)
check("共两条", len(h3.items()) == 2)

print("[4] 文本条目去重照旧")
h4 = History(limit=80)
t1 = ClipItem(kind="text", text="hello", digest="t-1")
t2 = ClipItem(kind="text", text="hello", digest="t-1")
check("首条加入", h4.add(t1) is True)
check("重复被拦", h4.add(t2) is False)

print()
print(f"结果：{ok} 通过，{fail} 失败")
sys.exit(1 if fail else 0)
