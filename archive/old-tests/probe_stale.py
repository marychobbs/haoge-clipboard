import sys, winreg
sys.path.insert(0, r"E:\豆包\开发\剪贴板工具")
sys.frozen = True
sys.executable = r"E:\豆包\开发\剪贴板工具\dist\浩哥剪贴板_v1.2.4_x64.exe"
from pastemate import winshell as w

print("registered:", w.is_registered())
for key in (w.BG_KEY, w.DIR_KEY, w.QUICK_KEY, w.DIR_QUICK_KEY):
    print(key, "=>", w._read_command(key + r"\command"))
print("is_stale:", w.is_stale())
