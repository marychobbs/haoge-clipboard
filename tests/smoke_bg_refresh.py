"""验证：面板藏在后台时复制的内容，按下快捷键呼出后应该直接出现在「全部」里。

历史 bug：后台捕获时因为窗口不可见而跳过刷新，呼出面板也不补刷，
结果要点一下「文本」分类再切回「全部」才看得见。

必须用临时 APPDATA / LOCALAPPDATA：这个脚本会真的读取系统剪贴板，
绝不能让它碰到用户真实的数据目录。
"""
import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="pm_bg_refresh_"))
os.environ["APPDATA"] = str(TMP / "roaming")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
(TMP / "roaming").mkdir(parents=True, exist_ok=True)
(TMP / "local").mkdir(parents=True, exist_ok=True)
os.environ.pop("QT_QPA_PLATFORM", None)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from pastemate.config import Config
from pastemate.history import History
from pastemate.ui.main_window import MainWindow

app = QApplication(sys.argv)


def pump(seconds: float = 0.4) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


cfg = Config()
hist = History(limit=20)
win = MainWindow(cfg, hist)
win.setAttribute(Qt.WA_DontShowOnScreen, True)   # 真的“显示”，但不画到屏幕上
win.hide()
pump(0.2)

cb = QGuiApplication.clipboard()
marker = f"后台捕获自检-{int(time.time())}"
cb.setText(marker)
pump(1.0)   # 等防抖定时器（220ms）跑完

print("历史条数：", len(hist.items()))
print("隐藏期间是否标记待刷新：", win._pending_refresh)
print("隐藏时列表卡片数：", len(win.list._cards))

win.show()          # 等价于快捷键呼出
pump(0.5)

texts = [(c.item.text or "") for c in win.list._cards]
print("呼出后卡片数：", len(texts))
print("第一条：", (texts[0][:24] if texts else "(空)"))

ok = any(marker in t for t in texts) and win._filter == "all"
print("结果：", "通过 ✓" if ok else "失败 ✗（刚复制的内容没出现在「全部」里）")

win.hide()
win.close()
pump(0.1)
sys.exit(0 if ok else 1)
