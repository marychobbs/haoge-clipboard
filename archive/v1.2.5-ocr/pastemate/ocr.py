"""离线 OCR：内置 RapidOCR（PP-OCRv6 轻量模型），纯本地、不联网。

引擎第一次调用时才初始化（约 1.5 秒），之后常驻内存；调用方应放在后台线程里，
否则主界面会僵住一下。
"""
from __future__ import annotations

import io
import threading

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

_lock = threading.Lock()
_engine = None
_backend = ""
_load_error = ""


def _backend_class():
    """返回 (引擎类, 后端名)；两个候选都没有时返回 (None, 原因)。"""
    errors = []
    for module, attr in (
        ("rapidocr", "RapidOCR"),          # 3.x / 2.x
        ("rapidocr_onnxruntime", "RapidOCR"),  # 1.x 老版本
    ):
        try:
            mod = __import__(module, fromlist=[attr])
            return getattr(mod, attr), "RapidOCR" if module == "rapidocr" else "RapidOCR 1.x"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{module}: {exc}")
    return None, "；".join(errors)


def available() -> tuple[bool, str]:
    if _engine is not None:
        return True, _backend
    cls, info = _backend_class()
    return (cls is not None), info


def status_text() -> str:
    ok, info = available()
    if ok:
        return f"离线 OCR 可用（{info}，模型内置，不联网）"
    return f"离线 OCR 不可用：{info}"


def install_hint() -> str:
    return (
        "OCR 引擎没能加载。如果是自己跑的源码版，先执行：\n"
        "    pip install rapidocr onnxruntime\n"
        "官方打包版自带引擎，出现这个提示请把程序重新解压或重新下载一份。"
    )


def _engine_instance():
    global _engine, _backend, _load_error
    with _lock:
        if _engine is not None:
            return _engine
        cls, info = _backend_class()
        if cls is None:
            _load_error = info
            return None
        try:
            _engine = cls()
            _backend = info
        except Exception as exc:  # noqa: BLE001
            _load_error = f"{type(exc).__name__}: {exc}"
            return None
        return _engine


def warmup() -> bool:
    """提前把模型读进内存（放在后台线程调用）。"""
    return _engine_instance() is not None


def _to_pil(image: QImage):
    """QImage -> PIL.Image（RGB）。走 PNG 字节，避免依赖 Qt 的像素格式差异。"""
    from PIL import Image

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    image.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return Image.open(io.BytesIO(data)).convert("RGB")


def recognize(image: QImage) -> tuple[str, str]:
    """识别一张图，返回 (文本, 错误信息)；只有文本时错误信息为空串。"""
    if image is None or image.isNull():
        return "", "没有可识别的图片"

    engine = _engine_instance()
    if engine is None:
        return "", _load_error or install_hint()

    try:
        pil = _to_pil(image)
        result = engine(pil)
    except Exception as exc:  # noqa: BLE001
        return "", f"识别失败：{type(exc).__name__}: {exc}"

    # 3.x 返回 RapidOCROutput（有 txts / scores），1.x 返回 (list, elapse)
    texts = getattr(result, "txts", None)
    scores = getattr(result, "scores", None)
    if texts is None and isinstance(result, tuple) and result:
        rows = result[0] or []
        texts = [r[1] for r in rows if len(r) > 1]
        scores = [r[2] for r in rows if len(r) > 2]

    lines: list[str] = []
    for i, t in enumerate(texts or ()):
        t = str(t or "").strip()
        if not t:
            continue
        if scores is not None and i < len(scores):
            try:
                if float(scores[i]) < 0.30:  # 太离谱的行直接丢掉
                    continue
            except Exception:  # noqa: BLE001
                pass
        lines.append(t)
    if not lines:
        return "", "没识别到文字（图片可能太小、太模糊，或者本来就是纯图形）"
    return "\n".join(lines), ""
