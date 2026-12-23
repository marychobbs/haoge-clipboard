# 更新日志（Changelog）

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与 [语义化版本](https://semver.org/lang/zh-CN/)。

## [1.3.2] — 2026-12-24

### 🎨 调整
- 主窗口宽度锁死，鼠标不能左右拖拽改变宽度；高度仍可上下调整。

## [1.3.1] — 2026-12-20

### ✨ 新增
- 设置「常规」页底部新增红色高亮「退出程序」按钮，点击先弹确认框，确认后完全退出程序（注销全部热键、隐藏托盘、关闭后台监听与生成器面板）。

## [1.3.0] — 2026-12-18

### ✨ 新增
- **生成器 · UUID**
  - 支持 v1 / v3 / v4 / v5，批量生成 1–100 条。
  - 大小写、横线、`{}` / `()` 包裹，以及 C# Guid / 字节数组 / 十六进制等附加格式。
  - 贴入 UUID 可解析校验版本、变体、格式；支持在各格式间一键互转；批量导出 txt。
- **生成器 · 密码**
  - 长度 4–64，大写 / 小写 / 数字 / 符号勾选，可排除易混字符 `0 O 1 l I`，必含数字 / 符号。
  - 可读密码、PIN 码（纯数字）两种附加模式。
  - 默认打码显示，眼睛图标临时预览；随机源使用 `secrets`（密码学安全随机），纯本地、不联网，不做密码保管库。
- **结果列表交互**
  - 支持多选（Ctrl 点选 / Shift 连选）、双击复制、复制选中 / 复制全部、右键菜单、逐条编号、导出 txt。
  - 复制完成弹出浮层反馈提示。
- **快捷键**：`Ctrl+Alt+G` 独立呼出 / 收起生成器面板（设置可改、可关）。

### 🔧 调整
- 主界面底部「粘贴为文件」「快速保存」按钮移除，相关入口保留在快捷键与托盘菜单。
- 生成器面板参数与上次所在标签页写入配置，下次打开保持。

### 📝 文档
- 重截界面与设置页截图，修复离屏渲染中中文显示为方框的问题。
- 补充生成器面板截图，README 改为居中头部版式并加版本 / 环境徽章。

## [1.2.13] — 2026-12-17

### 🔧 修复
- 小图标裁切尺寸修正（`_SMALL_MAX=64`），新增图标设计脚本。

## [1.2.12] — 2026-12-16

### 🔧 调整
- 图标四角透明化，去除白底白角。

## [1.2.11] — 2026-12-16

### ✨ 新增
- 首次运行自动在桌面创建快捷方式。

## [1.2.9] — 2026-12-15

### 📦 发布
- 打包发布。

## [1.2.8] — 2026-12-15

### 📦 发布
- 打包发布。

## [1.2.7] — 2026-12-15

### 📦 发布
- 设置窗口按分类重做；打包脚本支持一键发布（自动提交推送并上传 Release）。
- 成品 exe 走 Releases 附件，仓库只保留源码与文档。

[1.3.1]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.3.1
[1.3.0]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.3.0
[1.2.13]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.2.13
[1.2.12]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.2.12
[1.2.9]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.2.9
[1.2.8]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.2.8
[1.2.7]: https://github.com/marychobbs/haoge-clipboard/releases/tag/v1.2.7
