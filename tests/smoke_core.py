import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pastemate.config, pastemate.clipboard, pastemate.detector, pastemate.naming
import pastemate.saver, pastemate.history, pastemate.theme, pastemate.hotkey
import pastemate.winshell, pastemate.ocr
print("core ok")

from pastemate.detector import detect_text
cases = [
    '{"a": 1, "b": [1,2]}',
    "import os\ndef f():\n    pass",
    "# 标题\n\n- 项目\n- 项目2",
    "SELECT * FROM users WHERE id = 1;",
    "https://www.example.com/path",
    "a,b,c\n1,2,3\n4,5,6",
    "public class Demo {\n  void Run() {}\n}",
    "FROM ubuntu:22.04\nRUN apt-get update",
    "这是一段普通的中文笔记，记录今天要做的事情。",
    "[core]\nname = test\n\n[ui]\ntheme = dark",
    "name: test\nversion: 1\nitems:\n  - a\n  - b",
    "<?php echo 'hi'; ?>",
    "$name = \"x\"\nGet-ChildItem -Path C:\\",
]
for c in cases:
    print(repr(c[:28]), "->", detect_text(c))

from pastemate import naming
print("name:", naming.build_basename("Clip_{datetime}", counter=2, width=800, height=600))
print("with ext:", naming.with_ext("Clip_20261214_191500", "png"))
print("hotkey parse:", pastemate.hotkey.parse_hotkey("Ctrl+Alt+X"))
