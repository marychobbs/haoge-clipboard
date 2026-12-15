"""Windows 集成：右键菜单、开机自启（全部写 HKCU，不需要管理员权限）。"""
from __future__ import annotations

import os
import shutil
import sys
import winreg
from pathlib import Path

MENU_TEXT = "粘贴为文件"
MENU_QUICK_TEXT = "快速粘贴为文件"
VERB_KEY = r"Software\Classes\Directory\Background\shell\PasteMate"
VERB_QUICK_KEY = r"Software\Classes\Directory\Background\shell\PasteMateQuick"
BG_KEY = VERB_KEY
QUICK_KEY = VERB_QUICK_KEY
DIR_KEY = r"Software\Classes\Directory\shell\PasteMate"
DIR_QUICK_KEY = r"Software\Classes\Directory\shell\PasteMateQuick"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "PasteMate"


def launch_command() -> str:
    """返回可写进注册表 command 的启动命令。"""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable)}"'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.exists() else Path(sys.executable)
    script = Path(sys.argv[0]).resolve()
    return f'"{exe}" "{script}"'


HELPER_NAME = "PasteMateQuick.exe"
# 启动器解包到固定位置：交付只需一个 exe，菜单命令也不会随主程序挪动而失效
HELPER_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "PasteMate" / "bin"


def main_exe() -> str:
    """主程序 exe 的绝对路径（用于启动器回退启动）。"""
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable))
    p = Path(sys.argv[0]).resolve()
    return str(p) if p.is_file() else ""


def _bundled_helper() -> Path | None:
    if getattr(sys, "frozen", False):
        p = Path(getattr(sys, "_MEIPASS", "")) / HELPER_NAME
    else:
        p = Path(__file__).resolve().parent.parent / "build_assets" / HELPER_NAME
    return p if p.is_file() else None


def ensure_helper() -> Path | None:
    """把内置的轻量启动器释放到 HELPER_DIR，返回可用路径。"""
    target = HELPER_DIR / HELPER_NAME
    src = _bundled_helper()
    try:
        if src is not None and (
            not target.is_file() or target.stat().st_size != src.stat().st_size
        ):
            HELPER_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
        if target.is_file():
            return target
    except Exception:
        pass
    # 兼容：老版本把启动器放在主程序旁边
    legacy = Path(main_exe()).with_name(HELPER_NAME)
    return legacy if legacy.is_file() else None


def helper_path() -> Path | None:
    """当前可用的启动器路径（不解包）。"""
    target = HELPER_DIR / HELPER_NAME
    if target.is_file():
        return target
    legacy = Path(main_exe()).with_name(HELPER_NAME)
    return legacy if legacy.is_file() else None


def verb_command(verb: str, target_token: str) -> str:
    """右键菜单 command：优先走轻量启动器，没有则退回主程序命令行。"""
    h = ensure_helper() or helper_path()
    if h is not None:
        exe = main_exe()
        tail = f' "{exe}"' if exe else ""
        return f'"{h}" {verb} "{target_token}"{tail}'
    return f'{launch_command()} --{verb} "{target_token}"'


def _icon_target() -> str:
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable))
    ico = Path(sys.argv[0]).resolve().parent / "app.ico"
    if ico.exists():
        return str(ico)
    return str(Path(sys.executable).with_name("pythonw.exe"))


def _write_key(root, path: str, values: dict[str, str]) -> None:
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_WRITE) as k:
        for name, val in values.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)


def register(
    paste_text: str = MENU_TEXT,
    quick_text: str = MENU_QUICK_TEXT,
    show_paste: bool = True,
    show_quick: bool = True,
) -> bool:
    """按用户自定义的文案与开关写入右键菜单（两个都关掉就等于移除）。"""
    try:
        unregister()
        icon = _icon_target()
        paste_text = (paste_text or MENU_TEXT).strip() or MENU_TEXT
        quick_text = (quick_text or MENU_QUICK_TEXT).strip() or MENU_QUICK_TEXT

        if show_paste:
            _write_key(winreg.HKEY_CURRENT_USER, BG_KEY, {"": paste_text, "Icon": icon})
            _write_key(winreg.HKEY_CURRENT_USER, BG_KEY + r"\command", {"": verb_command("paste", "%V")})
            _write_key(
                winreg.HKEY_CURRENT_USER,
                DIR_KEY,
                {"": paste_text, "Icon": icon},
            )
            _write_key(winreg.HKEY_CURRENT_USER, DIR_KEY + r"\command", {"": verb_command("paste", "%1")})

        if show_quick:
            _write_key(winreg.HKEY_CURRENT_USER, QUICK_KEY, {"": quick_text, "Icon": icon})
            _write_key(
                winreg.HKEY_CURRENT_USER, QUICK_KEY + r"\command", {"": verb_command("quick", "%V")}
            )
            _write_key(
                winreg.HKEY_CURRENT_USER,
                DIR_QUICK_KEY,
                {"": quick_text, "Icon": icon},
            )
            _write_key(
                winreg.HKEY_CURRENT_USER,
                DIR_QUICK_KEY + r"\command",
                {"": verb_command("quick", "%1")},
            )
        return True
    except Exception:
        return False


def apply_menu(cfg) -> bool:
    """按配置文件里的文案/开关刷新右键菜单。"""
    return register(
        cfg.get("menu_text_paste") or MENU_TEXT,
        cfg.get("menu_text_quick") or MENU_QUICK_TEXT,
        bool(cfg.get("menu_show_paste", True)),
        bool(cfg.get("menu_show_quick", True)),
    )


def unregister() -> bool:
    ok = True
    for path in (BG_KEY, DIR_KEY, QUICK_KEY, DIR_QUICK_KEY):
        # 必须先删子项，否则父项非空删不掉
        for sub in (path + r"\command", path):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
            except FileNotFoundError:
                pass
            except OSError:
                ok = False
    return ok


def is_registered() -> bool:
    """只要任一个菜单项（含「快速粘贴」单独开启的情况）存在就算已注册。"""
    for key in (BG_KEY + r"\command", QUICK_KEY + r"\command", BG_KEY, QUICK_KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key):
                return True
        except Exception:
            continue
    return False


def _read_command(key: str) -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            val, _ = winreg.QueryValueEx(k, "")
            return str(val or "")
    except Exception:
        return ""


def is_stale() -> bool:
    """菜单已存在，但命令不对（老写法，或指向的 exe 已改名/挪走）。

    老写法点一次要等好几秒；exe 改名后旧命令会直接失效，都需要重写一遍。
    """
    if not is_registered():
        return False
    cur_exe = ""
    if getattr(sys, "frozen", False):
        cur_exe = str(Path(sys.executable)).lower()
    for key in (BG_KEY, DIR_KEY, QUICK_KEY, DIR_QUICK_KEY):
        cur = _read_command(key + r"\command")
        if not cur:
            continue
        if HELPER_NAME.lower() not in cur.lower():
            return True
        # 命令里指向的主程序已经不是当前这个文件（改名、换目录、换版本）
        if cur_exe and cur_exe not in cur.lower():
            return True
    return False


def refresh_if_stale(cfg) -> bool:
    """检测到旧命令就按当前配置重写一次；返回是否重写过。"""
    if not is_stale():
        return False
    return apply_menu(cfg)


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_WRITE) as k:
            if enabled:
                winreg.SetValueEx(
                    k, RUN_VALUE, 0, winreg.REG_SZ, f"{launch_command()} --tray"
                )
            else:
                try:
                    winreg.DeleteValue(k, RUN_VALUE)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def is_autostart() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
        return True
    except Exception:
        return False
