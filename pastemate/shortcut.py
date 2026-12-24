"""桌面快捷方式：首次运行自动建一个，以后不再打扰。

用 Windows 自带的 IShellLink COM 接口写 .lnk，不依赖 pywin32，
也不需要额外起进程；COM 不可用时退回系统自带脚本方式。
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import uuid
import winreg
from ctypes import wintypes
from pathlib import Path

LNK_NAME = "浩哥剪贴板.lnk"

_CLSID_SHELLLINK = "{00021401-0000-0000-C000-000000000046}"
_IID_SHELLLINK = "{000214F9-0000-0000-C000-000000000046}"
_IID_PERSISTFILE = "{0000010B-0000-0000-C000-000000000046}"


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    u = uuid.UUID(text)
    g = _GUID()
    g.Data1, g.Data2, g.Data3 = u.time_low, u.time_mid, u.time_hi_version
    for i, b in enumerate(u.bytes[8:]):
        g.Data4[i] = b
    return g


def _com_call(obj, index: int, argtypes: list, *args):
    """按虚表下标调用 COM 方法。"""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)
    hr = proto(vtbl[index])(obj, *args)
    if hr < 0:
        raise OSError(f"COM 调用失败 0x{hr & 0xFFFFFFFF:08X}")
    return hr


def _co_init() -> None:
    """确保当前线程的 COM 可用（Qt 一般已经初始化过，重复调用无害）。"""
    try:
        ctypes.windll.ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    except Exception:
        pass


def _new_shell_link() -> ctypes.c_void_p:
    """建一个空壳的 ShellLink 对象，失败返回空指针。"""
    ole32 = ctypes.windll.ole32
    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoCreateInstance.restype = ctypes.c_long
    punk = ctypes.c_void_p()
    try:
        hr = ole32.CoCreateInstance(
            ctypes.byref(_guid(_CLSID_SHELLLINK)),
            None,
            1,  # CLSCTX_INPROC_SERVER
            ctypes.byref(_guid(_IID_SHELLLINK)),
            ctypes.byref(punk),
        )
    except Exception:
        return ctypes.c_void_p()
    if hr < 0:
        return ctypes.c_void_p()
    return punk


def desktop_dir() -> Path:
    """桌面路径，兼容被重定向到 OneDrive 的情况。"""
    keys = (
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
    )
    for key_path in keys:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
                val, _ = winreg.QueryValueEx(k, "Desktop")
            p = Path(os.path.expandvars(str(val)))
            if p.is_dir():
                return p
        except Exception:
            continue
    return Path.home() / "Desktop"


def target_exe() -> tuple[str, str]:
    """快捷方式要指向的程序与参数（返回 (程序路径, 参数)）。"""
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable)), ""
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.exists() else Path(sys.executable)
    return str(exe), f'"{Path(sys.argv[0]).resolve()}"'


def read_target(lnk: Path) -> str:
    """读出现有快捷方式指向的程序，读不到返回空串。"""
    _co_init()
    punk = _new_shell_link()
    if not punk:
        return ""
    pf = ctypes.c_void_p()
    try:
        _com_call(
            punk,
            0,
            [ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)],
            ctypes.byref(_guid(_IID_PERSISTFILE)),
            ctypes.byref(pf),
        )
        _com_call(pf, 5, [ctypes.c_wchar_p, wintypes.DWORD], str(lnk), 0)  # IPersistFile::Load
        buf = ctypes.create_unicode_buffer(1024)
        find_data = ctypes.create_string_buffer(1024)
        _com_call(
            punk,
            3,
            [ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD],
            buf,
            1024,
            ctypes.cast(find_data, ctypes.c_void_p),
            0,
        )
        return buf.value
    except Exception:
        return ""
    finally:
        try:
            if pf:
                _com_call(pf, 2, [])
        except Exception:
            pass
        try:
            _com_call(punk, 2, [])
        except Exception:
            pass


def create(lnk: Path, target: str, args: str = "", workdir: str = "", desc: str = "") -> bool:
    """写一个 .lnk 指向 target。"""
    _co_init()
    punk = _new_shell_link()
    if not punk:
        return False
    pf = ctypes.c_void_p()
    try:
        _com_call(punk, 20, [ctypes.c_wchar_p], target)          # SetPath
        if args:
            _com_call(punk, 11, [ctypes.c_wchar_p], args)         # SetArguments
        if workdir:
            _com_call(punk, 9, [ctypes.c_wchar_p], workdir)       # SetWorkingDirectory
        if desc:
            _com_call(punk, 7, [ctypes.c_wchar_p], desc)          # SetDescription
        _com_call(
            punk,
            0,
            [ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)],
            ctypes.byref(_guid(_IID_PERSISTFILE)),
            ctypes.byref(pf),
        )
        _com_call(pf, 6, [ctypes.c_wchar_p, ctypes.c_int], str(lnk), 1)  # Save
        return lnk.is_file()
    except Exception:
        return False
    finally:
        for p in (pf, punk):
            try:
                if p:
                    _com_call(p, 2, [])
            except Exception:
                pass


def _create_by_script(lnk: Path, target: str, args: str, workdir: str) -> bool:
    """兜底：借系统自带的脚本宿主写快捷方式，全程不弹窗。"""
    ps = (
        "$s=New-Object -ComObject WScript.Shell;"
        f"$l=$s.CreateShortcut('{lnk}');"
        f"$l.TargetPath='{target}';"
        f"$l.Arguments='{args}';"
        f"$l.WorkingDirectory='{workdir}';"
        "$l.Save()"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return lnk.is_file()
    except Exception:
        return False


def create_desktop_shortcut(cfg, name: str = LNK_NAME) -> tuple[bool, str]:
    """手动创建/覆盖桌面快捷方式（设置里的按钮调用）。

    返回 (是否成功, 提示信息)；已存在时直接覆盖更新指向。
    """
    exe, exe_args = target_exe()
    if not exe:
        return False, "未找到程序路径，无法创建快捷方式。"
    lnk = desktop_dir() / name
    workdir = str(Path(exe).parent)
    ok = create(lnk, exe, args=exe_args, workdir=workdir, desc="浩哥剪贴板")
    if not ok or not lnk.is_file():
        ok = _create_by_script(lnk, exe, exe_args, workdir) or lnk.is_file()
    if ok:
        cfg.set("shortcut_created", True)
        return True, "桌面快捷方式已创建。"
    return False, "创建快捷方式失败，请检查桌面写入权限。"


def ensure_desktop_shortcut(cfg, name: str = LNK_NAME) -> bool:
    """首次运行建桌面快捷方式；已建过就什么都不做。

    返回是否新建成功（跳过时返回 False）。
    """
    if cfg.get("shortcut_created"):
        return False
    exe, exe_args = target_exe()
    if not exe:
        return False
    lnk = desktop_dir() / name
    if lnk.is_file():
        # 已经有同名快捷方式：不覆盖，只记下"做过了"
        cfg.set("shortcut_created", True)
        return False

    workdir = str(Path(exe).parent)
    ok = create(lnk, exe, args=exe_args, workdir=workdir, desc="浩哥剪贴板")
    if not ok or not lnk.is_file():
        ok = _create_by_script(lnk, exe, exe_args, workdir) or lnk.is_file()
    if ok:
        cfg.set("shortcut_created", True)
    return ok
