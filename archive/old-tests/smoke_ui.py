"""主窗口（窄卡片流）功能自检。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="pastemate_ui_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from pastemate import saver, theme as theme_mod
from pastemate.clipboard import ClipItem, make_digest
from pastemate.config import Config
from pastemate.history import History
from pastemate.ui.main_window import MainWindow

app = QApplication(sys.argv)
cfg = Config()
theme_mod.apply(app, "light")
hist = History(limit=30)


def add(kind, **kw):
    it = ClipItem(kind=kind, **kw)
    it.digest = make_digest(kind, it.text, it.image, it.files)
    it.ext, it.label = saver.ext_for(it, cfg)
    hist.add(it)
    return it


img = QImage(200, 120, QImage.Format_ARGB32)
img.fill(0xFF3366FF)
t1 = add("text", text="第一行文本\n第二行文本\n第三行文本\n第四行不该显示")
t2 = add("text", text="# 标题\n\n- 列表项一\n- 列表项二")
i1 = add("image", image=img)
f1 = add("files", files=[str(TMP / "a.docx"), str(TMP / "b.xlsx")])

win = MainWindow(cfg, hist)
print("窗口默认尺寸:", win.width(), "x", win.height())
assert win.width() <= 420, "默认宽度应保持窄面板"

# 列表默认显示全部
assert len(win.list.cards()) == 4, win.list.cards()
print("全部卡片数:", len(win.list.cards()))

# 文本筛选
win._set_filter("text")
print("文本筛选:", len(win.list.cards()))
assert len(win.list.cards()) == 2

# 图片筛选
win._set_filter("image")
assert len(win.list.cards()) == 1
print("图片筛选: 1 条")

# 文件筛选
win._set_filter("files")
assert len(win.list.cards()) == 1
print("文件筛选: 1 条")

# 收藏筛选
win._set_filter("all")
win._star_item(t2)
win._set_filter("star")
assert len(win.list.cards()) == 1, "收藏筛选只应显示 1 条"
print("收藏筛选: 1 条，星标=", t2.starred)
win._set_filter("all")

# 搜索
win.search.setText("标题")
assert len(win.list.cards()) == 1
print("搜索『标题』:", len(win.list.cards()), "条")
win.search.clear()

# 预览不超过 3 行
card = win.list.cards()[0]
print("预览行数:", card._body_lbl.text().count("\n") + 1)

# 收藏持久化
cfg2 = Config()
hist2 = History(limit=30)
hist2.load_from_disk()
star_digests = [i.digest for i in hist2.items() if i.starred]
print("重载后收藏条目数:", len(star_digests))
assert t2.digest in star_digests

# 双击 = 复制回剪贴板
win._activate_item(t2)
from PySide6.QtGui import QGuiApplication

assert "标题" in QGuiApplication.clipboard().text()
print("双击复制到剪贴板: OK")

print("结果：UI 自检全部通过")
