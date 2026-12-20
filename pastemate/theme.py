"""深浅色主题（自动跟随系统）。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import QApplication

LIGHT = {
    "bg": "#F5F6F8",
    "surface": "#FFFFFF",
    "surface2": "#EEF1F6",
    "border": "#E1E5EC",
    "text": "#1B1F27",
    "muted": "#7A8494",
    "accent": "#2F6BFF",
    "accent_hover": "#1F58E6",
    "accent_text": "#FFFFFF",
    "danger": "#E5484D",
    "danger_hover": "#D63A3F",
    "danger_pressed": "#C23338",
}

DARK = {
    "bg": "#14161A",
    "surface": "#1C1F25",
    "surface2": "#242832",
    "border": "#2E3440",
    "text": "#E8EBF1",
    "muted": "#8F99AA",
    "accent": "#4C86FF",
    "accent_hover": "#6599FF",
    "accent_text": "#0B1020",
    "danger": "#FF6369",
    "danger_hover": "#FF7B80",
    "danger_pressed": "#F05358",
}

_current = "light"


def is_dark_system() -> bool:
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except Exception:
        return False


def resolve(mode: str) -> str:
    if mode == "dark":
        return "dark"
    if mode == "light":
        return "light"
    return "dark" if is_dark_system() else "light"


def palette(mode: str | None = None) -> dict:
    m = mode or _current
    return DARK if m == "dark" else LIGHT


def _assets(mode: str) -> dict[str, str]:
    """按主题生成 QSS 需要的小图标（勾选、箭头），返回 posix 路径。"""
    from .config import CACHE_DIR

    c = DARK if mode == "dark" else LIGHT
    fg = c["muted"]
    box = CACHE_DIR / "qss"
    box.mkdir(parents=True, exist_ok=True)

    def w(name: str, svg: str) -> str:
        p = box / f"{name}_{mode}.svg"
        p.write_text(svg, "utf-8")
        return p.as_posix()

    check = w(
        "check",
        '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
        f'<path d="M2.5 7.4 L5.6 10.4 L11.6 4" fill="none" stroke="{c["accent_text"]}" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    )
    up = w(
        "up",
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
        f'<path d="M2 6.6 L5 3.4 L8 6.6" fill="none" stroke="{fg}" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>',
    )
    down = w(
        "down",
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
        f'<path d="M2 3.4 L5 6.6 L8 3.4" fill="none" stroke="{fg}" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>',
    )
    caret = w(
        "caret",
        '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12">'
        f'<path d="M2.5 4.5 L6 8 L9.5 4.5" fill="none" stroke="{fg}" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>',
    )
    return {"check": check, "up": up, "down": down, "caret": caret}


def qss(mode: str) -> str:
    c = DARK if mode == "dark" else LIGHT
    a = _assets(mode)
    return f"""
* {{ font-family: "Microsoft YaHei UI", "Segoe UI", "PingFang SC", sans-serif; font-size: 13px; }}

QWidget {{ color: {c['text']}; }}
QMainWindow, QDialog, #Root {{ background: {c['bg']}; }}

#Card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px; }}
QScrollArea > QWidget > QWidget {{ background: {c['bg']}; }}
#HeaderTitle {{ font-size: 16px; font-weight: 600; }}
#PageTitle {{ font-size: 15px; font-weight: 600; }}
#AppTitle {{ font-size: 13px; font-weight: 600; }}

/* ---- 设置：左侧分类导航 ---- */
QListWidget#Nav {{
    background: {c['surface']}; border: 1px solid {c['border']};
    border-radius: 10px; padding: 6px; outline: none;
}}
QListWidget#Nav::item {{
    padding: 9px 10px; border-radius: 7px; color: {c['muted']}; font-size: 13px;
}}
QListWidget#Nav::item:hover {{ background: {c['surface2']}; color: {c['text']}; }}
QListWidget#Nav::item:selected {{
    background: {c['accent']}; color: {c['accent_text']}; font-weight: 600;
}}
#PageStack {{ background: transparent; }}

/* ---- 窄卡片列表 ---- */
#ClipScroll, #ClipHolder {{ background: {c['bg']}; border: none; }}
#ClipCard {{
    background: {c['surface2']}; border: 1px solid transparent; border-radius: 10px;
}}
#ClipCard:hover {{ border-color: {c['border']}; }}
#ClipCard[selected="true"] {{ border-color: {c['accent']}; }}
#ClipCard[copied="true"] {{ border-color: {c['accent']}; }}
#CardMeta {{ color: {c['muted']}; font-size: 11px; }}
#CardBody {{ color: {c['text']}; font-size: 13px; }}
QToolButton#CardBtn {{ background: transparent; border: none; border-radius: 5px; }}
QToolButton#CardBtn:hover {{ background: {c['border']}; }}
QToolButton#CardBtn[copied="true"] {{ background: {c['accent']}; }}
QToolButton#ToolBtn {{ background: transparent; border: none; border-radius: 6px; }}
QToolButton#ToolBtn:hover {{ background: {c['surface2']}; }}
QToolButton#ToolBtn:checked {{ background: {c['surface2']}; }}
QPushButton#Tab {{
    background: transparent; border: none; border-radius: 6px;
    padding: 4px 9px; color: {c['muted']}; font-size: 12px;
}}
QPushButton#Tab:hover {{ background: {c['surface2']}; }}
QPushButton#Tab:checked {{ background: {c['accent']}; color: {c['accent_text']}; font-weight: 600; }}
QLineEdit#Search {{
    background: {c['surface2']}; border: 1px solid {c['border']};
    border-radius: 9px; padding: 6px 8px;
}}
QLineEdit#Search:focus {{ border-color: {c['accent']}; }}
#HeaderSub, #Muted, QLabel#Muted {{ color: {c['muted']}; font-size: 12px; }}
#Chip {{
    background: {c['surface2']}; color: {c['accent']};
    border: 1px solid {c['border']}; border-radius: 9px;
    padding: 2px 8px; font-size: 11px;
}}

QPushButton {{
    background: {c['surface2']}; border: 1px solid {c['border']};
    border-radius: 8px; padding: 7px 14px; color: {c['text']};
}}
QPushButton:hover {{ background: {c['border']}; }}
QPushButton:pressed {{ background: {c['border']}; }}
QPushButton:disabled {{ color: {c['muted']}; }}

QPushButton#Primary {{
    background: {c['accent']}; color: {c['accent_text']};
    border: 1px solid {c['accent']}; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {c['accent_hover']}; border-color: {c['accent_hover']}; }}
QPushButton#Danger {{ color: {c['danger']}; }}

/* 红色实心高亮按钮（危险操作） */
QPushButton#DangerSolid {{
    background: {c['danger']}; color: #FFFFFF;
    border: 1px solid {c['danger']}; font-weight: 600;
}}
QPushButton#DangerSolid:hover {{ background: {c['danger_hover']}; border-color: {c['danger_hover']}; }}
QPushButton#DangerSolid:pressed {{ background: {c['danger_pressed']}; border-color: {c['danger_pressed']}; }}
QPushButton#Link {{ background: transparent; border: none; color: {c['accent']}; padding: 4px 6px; }}

QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit, QListWidget, QScrollArea {{
    background: {c['surface']}; border: 1px solid {c['border']};
    border-radius: 8px; padding: 6px 8px; selection-background-color: {c['accent']};
    selection-color: {c['accent_text']};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 18px; }}
QComboBox QAbstractItemView {{
    background: {c['surface']}; border: 1px solid {c['border']};
    selection-background-color: {c['accent']}; selection-color: {c['accent_text']};
}}

QListWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; }}
QListWidget::item {{ padding: 8px; border-radius: 8px; margin: 2px 4px; }}
QListWidget::item:selected {{ background: {c['surface2']}; border: 1px solid {c['accent']}; color: {c['text']}; }}
QListWidget::item:hover {{ background: {c['surface2']}; }}

QCheckBox {{ spacing: 6px; }}
QCheckBox::indicator {{ width: 15px; height: 15px; border-radius: 4px; border: 1px solid {c['border']}; background: {c['surface']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: url("{a['check']}"); }}
QCheckBox::indicator:hover {{ border-color: {c['accent']}; }}

QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox::down-arrow {{ image: url("{a['caret']}"); width: 12px; height: 12px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    background: {c['surface2']}; border: 1px solid {c['border']}; width: 18px;
}}
QSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; border-top-right-radius: 7px; }}
QSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; border-bottom-right-radius: 7px; }}
QSpinBox::up-arrow {{ image: url("{a['up']}"); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url("{a['down']}"); width: 10px; height: 10px; }}

QSplitter::handle {{ background: transparent; width: 6px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QStatusBar {{ background: {c['surface']}; color: {c['muted']}; border-top: 1px solid {c['border']}; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['surface2']}; }}
QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px; }}
"""


def apply(app: QApplication, mode: str = "auto") -> str:
    global _current
    _current = resolve(mode)
    app.setStyleSheet(qss(_current))
    return _current

def current() -> str:
    return _current
