"""离屏渲染 UI，产出界面截图用于自检。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="pastemate_test_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QLinearGradient, QBrush
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from pastemate.config import Config
from pastemate import theme as theme_mod
from pastemate import saver
from pastemate.clipboard import ClipItem, make_digest
from pastemate.history import History
from pastemate.ui.main_window import MainWindow
from pastemate.ui.save_dialog import SaveDialog
from pastemate.ui.settings_dialog import SettingsDialog
from pastemate.ui.icons import app_icon
from pastemate import detector

OUT = ROOT / "docs" / "ui"
OUT.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
# 离屏环境默认不加载系统字体目录，手动注册中文字体，避免渲染成方框
for _f in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
    QFontDatabase().addApplicationFont(_f)
app.setFont(QFont("Microsoft YaHei UI", 9))


def demo_image(w=520, h=320) -> QImage:
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#4C86FF"))
    g.setColorAt(1, QColor("#7C4DFF"))
    p.fillRect(0, 0, w, h, QBrush(g))
    p.setPen(QColor("#FFFFFF"))
    f = QFont("Microsoft YaHei UI", 22, QFont.Bold)
    p.setFont(f)
    p.drawText(img.rect(), Qt.AlignCenter, "示例截图\nPasteMate")
    p.end()
    return img


cfg = Config()
cfg.update({"theme": "light", "last_dir": str(TMP / "out"), "filename_pattern": "Clip_{datetime}"})

hist = History(limit=20)


def add(kind, **kw):
    item = ClipItem(kind=kind, **kw)
    item.digest = make_digest(kind, item.text, item.image, item.files)
    item.ext, item.label = saver.ext_for(item, cfg)
    hist.add(item)
    return item


add("image", image=demo_image())
add("text", text='{\n  "name": "PasteMate",\n  "version": "1.0.0",\n  "features": ["history", "ocr", "monitor"]\n}')
add("text", text="# 会议纪要\n\n- 剪贴板历史面板\n- 智能扩展名识别\n- 离线 OCR\n")
add("text", text="SELECT id, name, created_at\nFROM users\nWHERE status = 'active'\nORDER BY created_at DESC;")
add("text", text="import os\n\ndef main():\n    print(os.getcwd())\n\nif __name__ == '__main__':\n    main()")
add("files", files=[str(TMP / "报告.docx"), str(TMP / "数据.xlsx")])

theme_mod.apply(app, "light")
win = MainWindow(cfg, hist)
win.resize(384, 648)
win.show()
app.processEvents()
win.grab().save(str(OUT / "ui_light.png"))

# 切到深色
theme_mod.apply(app, "dark")
win._tool_style()
win._refresh_list()
app.processEvents()
win.grab().save(str(OUT / "ui_dark.png"))

# 选中一条图片记录
for it in hist.items():
    if it.kind == "image":
        win.list.select(it)
        win._current = it
        break
app.processEvents()
win.grab().save(str(OUT / "ui_dark_image.png"))

# 保存对话框
theme_mod.apply(app, "light")
img_item = hist.items()[0]
dlg = SaveDialog(img_item, cfg, TMP / "out")
dlg.adjustSize()
dlg.show()
app.processEvents()
dlg.grab().save(str(OUT / "dialog_save.png"))

# 设置窗口
theme_mod.apply(app, "dark")
sd = SettingsDialog(cfg)
pass
sd.show()
app.processEvents()
sd.grab().save(str(OUT / "dialog_settings.png"))

print("saved to", OUT)
for f in sorted(OUT.glob("*.png")):
    print(f.name, f.stat().st_size)



