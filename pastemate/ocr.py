"""离线 OCR（可选）：装了 rapidocr 就用，没装则给出明确提示，不影响其他功能。
"""
from __future__ import annotations

import io

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

_engine = None
_backend = ""


def available() -> tuple[bool, str]:
    global _engine, _backend
    if _engine is not None:
        return True, _backend
    for module, name in (("rapidocr", "RapidOCR 2.x"), ("rapidocr_onnxruntime", "RapidOCR 1.x")):
        try:
            __import__(module)
            return True, name
        except Exception:
            continue
    return False, ""


def install_hint() -> str:
    return "离线 OCR 未安装。执行：pip install rapidocr onnxruntime 后重启 PasteMate 即可离线识别图片文字。"


def recognize(image: QImage) -> tuple[str, str]:
    """返回 (识别文本, 错误信息)。"""
    global _engine, _backend
    if image is None or image.isNull():
        return "", "没有可识别的图片"

    ok, _ = available()
    if not ok:
        return "", install_hint()

    if _engine is None:
        try:
            try:
                from rapidocr import RapidOCR  # 2.x

                _engine = RapidOCR()
                _backend = "rapidocr2"
            except Exception:
                from rapidocr_onnxruntime import RapidOCR  # 1.x

                _engine = RapidOCR()
                _backend = "rapidocr1"
        except Exception as exc:  # pragma: no cover
            return "", f"OCR 引擎加载失败：{exc}"

    try:
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        image.save(buf, "PNG")
        from PIL import Image  # Pillow

        pil = Image.open(io.BytesIO(bytes(buf.data()))).convert("RGB")
        import numpy as np

        arr = np.array(pil)

        if _backend == "rapidocr2":
            res = _engine(arr)
            texts = getattr(res, "txts", None)
            if texts:
                return "\n".join(texts), ""
            return "", "未识别到文字"
        result, _ = _engine(arr)
        if not result:
            return "", "未识别到文字"
        return "\n".join(line[1] for line in result), ""
    except Exception as exc:
        return "", f"识别失败：{exc}"
