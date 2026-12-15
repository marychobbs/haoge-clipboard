"""把快速粘贴菜单写回「旧式」命令，用于验证程序启动时的自动升级。"""
from __future__ import annotations

import sys
import winreg
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pastemate import winshell as w  # noqa: E402

OLD = '"{}" --quick "%V"'.format(w.main_exe() or "E:\\豆包\\开发\\剪贴板工具\\dist\\浩哥剪贴板.exe")
KEY = w.QUICK_KEY + r"\command"
with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_WRITE) as k:
    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, OLD)
print("已写回旧式:", OLD)
print("is_stale:", w.is_stale())
