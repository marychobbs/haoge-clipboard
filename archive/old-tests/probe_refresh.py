import sys
sys.path.insert(0, r"E:\豆包\开发\剪贴板工具")
sys.frozen = True
sys.executable = r"E:\豆包\开发\剪贴板工具\dist\浩哥剪贴板_v1.2.4_x64.exe"
from pastemate import winshell as w
from pastemate.config import Config

cfg = Config()
print("menu cfg:", cfg.get("menu_text_paste"), "|", cfg.get("menu_text_quick"),
      "|", cfg.get("menu_show_paste"), "|", cfg.get("menu_show_quick"))
print("refresh:", w.refresh_if_stale(cfg))
for key in (w.BG_KEY, w.DIR_KEY, w.QUICK_KEY, w.DIR_QUICK_KEY):
    print(key, "=>", w._read_command(key + r"\command"))
print("is_stale now:", w.is_stale())
