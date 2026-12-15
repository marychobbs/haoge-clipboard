"""复制反馈自检：点复制后按钮变勾并高亮，1.3 秒后复原。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pastemate import theme as theme_mod  # noqa: E402
from pastemate.clipboard import ClipItem  # noqa: E402
from pastemate.ui.clip_list import ClipCard  # noqa: E402

app = QApplication([])
docs = Path(__file__).resolve().parent.parent / "docs"

for mode in ("light", "dark"):
    theme_mod.apply(app, mode)
    item = ClipItem(kind="text", text="复制反馈测试：点一下右边的复制按钮，会变成打勾并高亮。")
    card = ClipCard(item)
    card.resize(360, card.sizeHint().height())
    card.show()

    def clicked_once(c=card, m=mode):
        before = c.btn_copy.property("copied")
        c.flash_copied()
        app.processEvents()
        after = c.btn_copy.property("copied")
        card_state = c.property("copied")
        print(f"[{m}] 复制前 copied={before} 复制后按钮 copied={after} 卡片 copied={card_state}")
        c.grab().save(str(docs / f"card_copied_{m}.png"))
        QTimer.singleShot(1500, check_restore)

    def check_restore(c=card, m=mode):
        print(f"[{m}] 1.5 秒后按钮 copied={c.btn_copy.property('copied')} 卡片 copied={c.property('copied')}")
        loop.quit()

    loop = QEventLoop()
    QTimer.singleShot(150, clicked_once)
    loop.exec()

print("完成")
