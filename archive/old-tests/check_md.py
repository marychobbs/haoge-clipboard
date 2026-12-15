"""验证 Markdown 仍保留 .md。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pastemate import saver
from pastemate.clipboard import ClipItem
from pastemate.config import Config

cfg = Config()
samples = {
    "md1": "# 标题\n\n- 项目一\n- 项目二\n\n**加粗** 和 `code`",
    "md2": "## 二级标题\n1. 步骤\n2. 步骤\n```python\nprint(1)\n```",
    "md3": "# 只有标题",
    "py": "import os\ndef main():\n    return 1",
}
for k, v in samples.items():
    it = ClipItem(kind="text", text=v)
    print(f"{k:4s} 自动={saver.ext_for(it, cfg)[0]:5s} 菜单={saver.menu_ext_for(it, cfg)[0]:5s}")
