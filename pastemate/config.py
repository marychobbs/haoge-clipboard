"""配置与路径管理。"""
from __future__ import annotations

import json
import os
from pathlib import Path

# 内部标识：数据目录、单实例、注册表键名都用它，改名时保持不变，升级不丢历史
APP_ID = "PasteMate"
APP_NAME = "浩哥剪贴板"
APP_TITLE = "浩哥剪贴板"
APP_VERSION = "1.3.0"


def _appdata() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / APP_ID


def _localappdata() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / APP_ID


DEFAULT_CONFIG_DIR = _appdata()
DEFAULT_CACHE_DIR = _localappdata()
# 指针文件：记录用户自定义的数据目录。留在系统默认位置，才能"先知道去哪找数据"
POINTER_PATH = DEFAULT_CONFIG_DIR / "datadir.txt"


def _read_pointer() -> Path | None:
    try:
        if POINTER_PATH.is_file():
            txt = POINTER_PATH.read_text("utf-8").strip()
            if txt:
                p = Path(txt)
                if p.is_absolute() and p.is_dir():
                    return p
    except Exception:
        pass
    return None


def _write_pointer(target: Path | None) -> tuple[bool, str]:
    try:
        if target is None:
            if POINTER_PATH.exists():
                POINTER_PATH.unlink()
        else:
            DEFAULT_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            POINTER_PATH.write_text(str(target), "utf-8")
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, f"写入目录指针失败：{e}"


def _same(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except Exception:
        return str(a).lower() == str(b).lower()


CUSTOM_DIR = _read_pointer()
CONFIG_DIR = CUSTOM_DIR or DEFAULT_CONFIG_DIR
CACHE_DIR = CUSTOM_DIR or DEFAULT_CACHE_DIR
HISTORY_DIR = CACHE_DIR / "history"
for _d in (CONFIG_DIR, CACHE_DIR, HISTORY_DIR):
    _d.mkdir(parents=True, exist_ok=True)

CONFIG_PATH = CONFIG_DIR / "config.json"


def data_dir() -> Path:
    """当前生效的数据目录（设置、历史、收藏都在里面）。"""
    return CONFIG_DIR


def is_custom_data_dir() -> bool:
    return CUSTOM_DIR is not None


def set_data_dir(target: str | None) -> tuple[bool, str]:
    """切换数据目录：把设置与历史复制过去，并记下指针。传空 / 默认路径 = 恢复默认。

    返回 (是否成功, 提示信息)。切换后需要重启程序才完全生效。
    """
    from shutil import copy2, copytree

    txt = (target or "").strip()
    use_default = not txt
    if use_default:
        tgt = DEFAULT_CONFIG_DIR
    else:
        tgt = Path(txt)
        if not tgt.is_absolute():
            return False, "数据目录需要是完整路径"
        if _same(tgt, DEFAULT_CONFIG_DIR) or _same(tgt, DEFAULT_CACHE_DIR):
            tgt = DEFAULT_CONFIG_DIR
            use_default = True

    if tgt.exists() and not tgt.is_dir():
        return False, "所选路径不是文件夹"
    try:
        tgt.mkdir(parents=True, exist_ok=True)
        probe = tgt / ".pm_write_test"
        probe.write_text("ok", "utf-8")
        probe.unlink()
    except Exception as e:  # noqa: BLE001
        return False, f"目标目录不可写：{e}"

    if _same(tgt, CONFIG_DIR):
        ok, msg = _write_pointer(None if use_default else tgt)
        return ok, msg or "数据目录未变化"

    # 把现有设置与历史复制过去（不删除旧数据，万一想退回还能用）
    try:
        if CONFIG_PATH.exists():
            copy2(CONFIG_PATH, tgt / "config.json")
        srcs = [CONFIG_DIR / "history", DEFAULT_CACHE_DIR / "history"]
        if CUSTOM_DIR is not None:
            srcs.append(DEFAULT_CONFIG_DIR / "history")
        for src_hist in srcs:
            if src_hist.is_dir() and not _same(src_hist, tgt / "history"):
                copytree(src_hist, tgt / "history", dirs_exist_ok=True)
    except Exception as e:  # noqa: BLE001
        return False, f"迁移旧数据失败：{e}"

    ok, msg = _write_pointer(None if use_default else tgt)
    if not ok:
        return False, msg
    return True, "数据目录已切换"

DESKTOP = Path.home() / "Desktop"

DEFAULTS: dict = {
    "version": APP_VERSION,
    "last_dir": str(DESKTOP),
    "filename_pattern": "Clip_{datetime}",
    "text_auto_ext": True,
    "image_format": "auto",          # auto / png / jpg / webp
    "jpg_quality": 92,
    "theme": "auto",                 # auto / light / dark
    "hotkey": "Ctrl+Alt+X",
    "hotkey_enabled": True,
    "show_hotkey": "Ctrl+Alt+V",
    "show_hotkey_enabled": True,
    "monitor_enabled": False,
    "monitor_dir": str(Path.home() / "Pictures" / "PasteMate"),
    "monitor_only_images": False,
    "monitor_min_bytes": 0,
    "dedupe_window": 5,
    "history_limit": 80,
    "autostart": False,
    "hide_tray_icon": False,
    "win_w": 384,
    "win_h": 648,
    "menu_registered": False,
    "shortcut_created": False,
    "menu_text_paste": "粘贴为文件",
    "menu_text_quick": "快速粘贴为文件",
    "menu_show_paste": True,
    "menu_show_quick": True,
    "prefer_image": True,

    # ---- 生成器 ----
    "gen_tab": "uuid",
    "gen_hotkey": "Ctrl+Alt+G",
    "gen_hotkey_enabled": True,
    "uuid_version": "v4",
    "uuid_count": 1,
    "uuid_case": "lower",
    "uuid_dashes": True,
    "uuid_wrap": "none",
    "pwd_length": 16,
    "pwd_upper": True,
    "pwd_lower": True,
    "pwd_digits": True,
    "pwd_symbols": True,
    "pwd_exclude_similar": False,
    "pwd_need_digit": False,
    "pwd_need_symbol": False,
    "pwd_count": 1,
    "user_rules": [
        {"pattern": r"^\s*--\s*$", "ext": "sql", "label": "SQL 注释开头"},
    ],
}


class Config:
    def __init__(self) -> None:
        self._data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(CONFIG_PATH.read_text("utf-8"))
            if isinstance(raw, dict):
                for k, v in raw.items():
                    self._data[k] = v
                self._migrate()
        except Exception:
            pass

    def _migrate(self) -> None:
        """把旧版本的默认菜单文案换成新的简洁文案（自定义过的保持不动）。"""
        mapping = {
            "menu_text_paste": ("粘贴为文件 (PasteMate)", DEFAULTS["menu_text_paste"]),
            "menu_text_quick": ("快速粘贴为文件 (PasteMate)", DEFAULTS["menu_text_quick"]),
        }
        changed = False
        for key, (legacy, new) in mapping.items():
            if str(self._data.get(key, "")).strip() == legacy:
                self._data[key] = new
                changed = True
        if changed:
            self.save()

    def save(self) -> None:
        try:
            CONFIG_PATH.write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2), "utf-8"
            )
        except Exception:
            pass

    def get(self, key: str, default=None):
        return self._data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value) -> None:
        self._data[key] = value
        self.save()

    def update(self, mapping: dict) -> None:
        self._data.update(mapping)
        self.save()

    @property
    def data(self) -> dict:
        return self._data
