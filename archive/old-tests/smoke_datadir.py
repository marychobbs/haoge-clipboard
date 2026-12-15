"""数据目录切换自检（完全隔离，不碰真实配置）。"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

root_tmp = Path(tempfile.mkdtemp(prefix="pm_dd_"))
# 隔离：把 APPDATA / LOCALAPPDATA 指到临时目录，再导入 config
os.environ["APPDATA"] = str(root_tmp / "Roaming")
os.environ["LOCALAPPDATA"] = str(root_tmp / "Local")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pastemate import config  # noqa: E402

target = root_tmp / "自定义数据"
print("默认目录:", config.DEFAULT_CONFIG_DIR)
print("当前目录:", config.data_dir(), "自定义?", config.is_custom_data_dir())

(config.HISTORY_DIR / "demo.json").write_text('{"kind":"text","text":"hi"}', "utf-8")
cfg = config.Config()
cfg.update({"filename_pattern": "TEST_{counter}"})

ok, msg = config.set_data_dir(str(target))
print("切换:", ok, msg)
print("新目录 config.json:", (target / "config.json").is_file())
print("新目录 history:", (target / "history" / "demo.json").is_file())
print("指针:", config.POINTER_PATH.read_text("utf-8") if config.POINTER_PATH.exists() else None)

importlib.reload(config)
print("重启后目录:", config.data_dir())
print("重启后模板:", json.loads(config.CONFIG_PATH.read_text("utf-8"))["filename_pattern"])
print("重启后历史:", len(list(config.HISTORY_DIR.glob("*.json"))))

ok2, msg2 = config.set_data_dir("相对路径/xx")
print("相对路径被拒:", (not ok2), msg2)

ok3, msg3 = config.set_data_dir("")
importlib.reload(config)
print("恢复默认:", ok3, msg3, "->", config.data_dir(), "指针还在?", config.POINTER_PATH.exists())
print("恢复后历史:", len(list(config.HISTORY_DIR.glob("*.json"))))

shutil.rmtree(root_tmp, ignore_errors=True)
print("完成")
