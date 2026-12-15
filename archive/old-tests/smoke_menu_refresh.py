"""右键菜单自动升级自检：旧式命令能被识别并重写成加速版。"""
from __future__ import annotations

import sys
import winreg
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pastemate import winshell as w  # noqa: E402
from pastemate.config import Config  # noqa: E402

KEY = w.QUICK_KEY + r"\command"
OLD = '"E:\\豆包\\开发\\剪贴板工具\\dist\\浩哥剪贴板.exe" --quick "%V"'


def read() -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            return str(winreg.QueryValueEx(k, "")[0])
    except Exception:
        return ""


def write(value: str) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, value)


cfg = Config()
w.apply_menu(cfg)  # 先确保是正常状态
print("正常状态 is_stale:", w.is_stale())

write(OLD)
print("写入旧式命令后 is_stale:", w.is_stale())
print("刷新结果:", w.refresh_if_stale(cfg))
print("刷新后 is_stale:", w.is_stale())
print("当前命令:", read())
print("含启动器:", w.HELPER_NAME.lower() in read().lower())
