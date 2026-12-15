"""验证：面板里"复制"图片条目后，剪贴板里只有图片，不再混入说明文字。"""
import os
import sys
import tempfile
import types
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(tempfile.mkdtemp(prefix="pastemate_imgcopy_"))
os.environ["APPDATA"] = str(ROOT / "r")
os.environ["LOCALAPPDATA"] = str(ROOT / "l")
(ROOT / "r").mkdir()
(ROOT / "l").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtWidgets import QApplication

from pastemate.clipboard import ClipItem, read_clipboard
from pastemate.config import Config
from pastemate.ui.main_window import MainWindow
from pastemate import saver

app = QApplication(sys.argv)
cfg = Config()

img = QImage(64, 32, QImage.Format_ARGB32)
img.fill(QColor("green"))


def make_stub():
    s = types.SimpleNamespace()
    s._suppress = False
    s._current = None
    s.status = types.SimpleNamespace(showMessage=lambda *a, **k: None)
    s._flash_copied = lambda item: None
    return s


print("[1] 纯图片条目复制回剪贴板")
it = ClipItem(kind="image", image=img, digest="i1")
s = make_stub()
MainWindow._copy_item(s, it)
back = read_clipboard(True)
print("   剪贴板 kind =", back.kind if back else None, "| text =", repr((back.text or "")[:30]) if back else "")
print("   menu_ext =", saver.menu_ext_for(back, cfg) if back else None)

print("[2] 带 html 的图片条目（网页复制的图）")
it2 = ClipItem(kind="image", image=img, html="<img src='x'>", digest="i2")
MainWindow._copy_item(make_stub(), it2)
back2 = read_clipboard(True)
print("   剪贴板 kind =", back2.kind if back2 else None, "| menu_ext =", saver.menu_ext_for(back2, cfg) if back2 else None)

print("[3] 文本条目仍然正常")
it3 = ClipItem(kind="text", text="hello world", digest="t1")
MainWindow._copy_item(make_stub(), it3)
back3 = read_clipboard(True)
print("   剪贴板 kind =", back3.kind if back3 else None, "| text =", repr((back3.text or "")[:30]) if back3 else "")

print("[4] 外部来源带占位文字（“图片 800×600”）时也按图片处理")
from PySide6.QtCore import QMimeData
from PySide6.QtGui import QGuiApplication as GA
md = QMimeData()
md.setImageData(img)
md.setText("图片 800×600")
GA.clipboard().setMimeData(md)
back4 = read_clipboard(True)
print("   剪贴板 kind =", back4.kind if back4 else None, "| menu_ext =", saver.menu_ext_for(back4, cfg) if back4 else None)
