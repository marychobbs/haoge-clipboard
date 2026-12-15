"""SaveDialog 初始值检查：带原文件时应预填原文件名、扩展名只读。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(tempfile.mkdtemp(prefix="pastemate_dlg_"))
os.environ["APPDATA"] = str(ROOT / "r")
os.environ["LOCALAPPDATA"] = str(ROOT / "l")
(ROOT / "r").mkdir()
(ROOT / "l").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from pastemate.clipboard import ClipItem
from pastemate.config import Config
from pastemate.ui.save_dialog import SaveDialog

app = QApplication(sys.argv)
cfg = Config()

src = ROOT / "产品主图.png"
img = QImage(4, 4, QImage.Format_ARGB32)
img.fill(QColor("blue"))
img.save(str(src), "PNG")

print("[1] 文件条目")
it = ClipItem(kind="files", files=[str(src)], digest="a")
d = SaveDialog(it, cfg, ROOT / "out")
print("  文件名框 =", d.ed_name.text(), "| 扩展名 =", d.cbo_ext.currentText(), "| 可编辑 =", d.cbo_ext.isEnabled())

print("[2] 图片条目（带原文件）")
it2 = ClipItem(kind="image", image=img, files=[str(src)], digest="b")
d2 = SaveDialog(it2, cfg, ROOT / "out")
print("  文件名框 =", d2.ed_name.text(), "| 扩展名 =", d2.cbo_ext.currentText(), "| 可编辑 =", d2.cbo_ext.isEnabled())

print("[3] 纯图片（无原文件）")
it3 = ClipItem(kind="image", image=img, digest="c")
d3 = SaveDialog(it3, cfg, ROOT / "out")
print("  文件名框 =", d3.ed_name.text(), "| 扩展名 =", d3.cbo_ext.currentText(), "| 可编辑 =", d3.cbo_ext.isEnabled())

print("[4] 文本")
it4 = ClipItem(kind="text", text='{"a":1}', digest="d")
d4 = SaveDialog(it4, cfg, ROOT / "out")
print("  文件名框 =", d4.ed_name.text(), "| 扩展名 =", d4.cbo_ext.currentText(), "| 可编辑 =", d4.cbo_ext.isEnabled())
