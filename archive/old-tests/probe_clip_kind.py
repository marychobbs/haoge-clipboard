"""真实剪贴板验证：复制一个图片文件后，判断识别成 files 还是 image。"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QGuiApplication

from pastemate.clipboard import read_clipboard

app = QGuiApplication(sys.argv)
item = read_clipboard(True)
if item is None:
    print("剪贴板为空")
    sys.exit(0)
print("kind =", item.kind)
print("files =", item.files)
print("has image =", item.image is not None,
      (item.image.width(), item.image.height()) if item.image is not None else "")
from pastemate import saver
print("ext/label =", saver.menu_ext_for(item, __import__("pastemate.config", fromlist=["Config"]).Config()))
print("source_file =", saver.source_file(item))
