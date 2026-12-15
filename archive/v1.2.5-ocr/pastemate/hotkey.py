"""全局快捷键（RegisterHotKey + Qt 原生事件过滤，无需第三方库）。"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

user32 = ctypes.windll.user32

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
}

_VK_NAMES = {
    "space": 0x20, "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "backspace": 0x08, "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "printscreen": 0x2C, "pause": 0x13, "capslock": 0x14,
}
for _i in range(1, 25):
    _VK_NAMES[f"f{_i}"] = 0x6F + _i  # VK_F1 = 0x70


def parse_hotkey(text: str) -> tuple[int, int] | None:
    """'Ctrl+Alt+X' -> (mods, vk)；无法解析返回 None。"""
    if not text:
        return None
    parts = [p.strip().lower() for p in text.replace(" ", "").split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods = 0
    key = None
    for p in parts:
        if p in _MODS:
            mods |= _MODS[p]
        else:
            key = p
    if key is None or mods == 0:
        return None
    if key in _VK_NAMES:
        vk = _VK_NAMES[key]
    elif len(key) == 1 and key.isalnum():
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit():
        n = int(key[1:])
        vk = 0x6F + n if 1 <= n <= 24 else None
        if vk is None:
            return None
    else:
        return None
    return mods | MOD_NOREPEAT, vk


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[], None], hotkey_id: int = 0xBEED) -> None:
        super().__init__()
        self.callback = callback
        self.hotkey_id = hotkey_id

    def nativeEventFilter(self, eventType, message):  # noqa: N802
        try:
            if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                msg = wt.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and int(msg.wParam) == self.hotkey_id:
                    self.callback()
                    return True, 0
        except Exception:
            pass
        return False, 0


class Hotkey:
    def __init__(
        self,
        app: QCoreApplication,
        callback: Callable[[], None],
        hotkey_id: int = 0xBEED,
    ) -> None:
        self.app = app
        self.callback = callback
        self._filter = _Filter(callback, hotkey_id)
        self._installed = False
        self._registered = False
        self.current = ""
        app.installNativeEventFilter(self._filter)
        self._installed = True

    def register(self, text: str) -> bool:
        self.unregister()
        parsed = parse_hotkey(text)
        if not parsed:
            return False
        mods, vk = parsed
        try:
            ok = user32.RegisterHotKey(None, self._filter.hotkey_id, mods, vk)
        except Exception:
            ok = 0
        self._registered = bool(ok)
        self.current = text if ok else ""
        return self._registered

    def unregister(self) -> None:
        if self._registered:
            try:
                user32.UnregisterHotKey(None, self._filter.hotkey_id)
            except Exception:
                pass
        self._registered = False
        self.current = ""

    def close(self) -> None:
        self.unregister()
        if self._installed:
            try:
                self.app.removeNativeEventFilter(self._filter)
            except Exception:
                pass
            self._installed = False
