"""生成「浩哥剪贴板」图标设计方案（对齐浩哥影视的视觉风格）。

只出图给用户挑选，不改动程序。
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = 1024
SS = 2  # 超采样倍数
OUT = Path("docs/ui/design")

FONT_PATH = r"C:\Windows\Fonts\msyhbd.ttc"
TEXT = "浩哥剪贴板"


def background() -> Image.Image:
    """深蓝底 + 中心偏左上大光斑 + 右下青蓝补光 + 边缘压暗。"""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)

    img = np.ones((SIZE, SIZE, 3), float) * np.array([13, 20, 34], float)

    def glow(cx, cy, radius, color, strength, power=2.0):
        nonlocal img
        r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
        a = np.clip(1 - r, 0, 1)[:, :, None] ** power * strength
        img = img * (1 - a) + np.array(color, float) * a

    glow(SIZE * 0.30, SIZE * 0.22, SIZE * 0.88, (84, 106, 146), 0.78)   # 左上大光斑
    glow(SIZE * 0.80, SIZE * 0.86, SIZE * 0.62, (40, 118, 148), 0.38)   # 右下青蓝补光

    # 边缘压暗
    dx = (xx - SIZE / 2) / (SIZE / 2)
    dy = (yy - SIZE / 2) / (SIZE / 2)
    v = np.clip((dx ** 2 + dy ** 2) / 2, 0, 1)[:, :, None]
    img = img * (1 - v * 0.45)

    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def rounded_mask(size: int, radius_ratio: float = 0.222) -> Image.Image:
    m = Image.new("L", (size * SS, size * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [0, 0, size * SS - 1, size * SS - 1], radius=int(size * SS * radius_ratio), fill=255
    )
    return m.resize((size, size), Image.LANCZOS)


def _capsule(draw: ImageDraw.ImageDraw, x0, y0, x1, y1, w, fill=(255, 255, 255, 255)):
    draw.rounded_rectangle([x0, y0, x1, y1], radius=w / 2, fill=fill)


def figure_a() -> Image.Image:
    """斜放的剪贴板，内有三行短横线。"""
    S = SIZE * SS
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    stroke = int(30 * SS)

    # 画布位置（草图坐标，之后整体旋转）
    cx, cy = S * 0.5, S * 0.40
    bw, bh = 400 * SS, 480 * SS
    left, top = cx - bw / 2, cy - bh / 2
    right, bottom = left + bw, top + bh

    d.rounded_rectangle([left, top, right, bottom], radius=52 * SS, outline=(255, 255, 255, 255), width=stroke)

    # 顶部夹子
    clip_w, clip_h = 180 * SS, 76 * SS
    cl = cx - clip_w / 2
    d.rounded_rectangle(
        [cl, top - clip_h * 0.45, cl + clip_w, top + clip_h * 0.55],
        radius=34 * SS,
        fill=(255, 255, 255, 255),
    )

    # 三行内容线
    line_x = left + 74 * SS
    for i, w in enumerate((250, 180, 212)):
        y = top + 152 * SS + i * 92 * SS
        _capsule(d, line_x, y, line_x + w * SS, y + 30 * SS, 30 * SS)

    small = layer.resize((SIZE, SIZE), Image.LANCZOS)
    return small.rotate(-9, resample=Image.BICUBIC, center=(SIZE / 2, SIZE * 0.40))


def figure_b() -> Image.Image:
    """正立剪贴板，右下角叠一张纸，示意“粘贴为文件”。"""
    S = SIZE * SS
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    stroke = int(30 * SS)

    cx, cy = S * 0.47, S * 0.40
    bw, bh = 356 * SS, 440 * SS
    left, top = cx - bw / 2, cy - bh / 2
    right, bottom = left + bw, top + bh

    d.rounded_rectangle([left, top, right, bottom], radius=50 * SS, outline=(255, 255, 255, 255), width=stroke)

    clip_w, clip_h = 168 * SS, 72 * SS
    cl = cx - clip_w / 2
    d.rounded_rectangle(
        [cl, top - clip_h * 0.45, cl + clip_w, top + clip_h * 0.55],
        radius=32 * SS,
        fill=(255, 255, 255, 255),
    )

    line_x = left + 66 * SS
    for i, w in enumerate((210, 145)):
        y = top + 142 * SS + i * 86 * SS
        _capsule(d, line_x, y, line_x + w * SS, y + 28 * SS, 28 * SS)

    # 右下角叠纸
    p_w, p_h = 200 * SS, 235 * SS
    pl = right - p_w + 36 * SS
    pt = bottom - p_h + 36 * SS
    d.rounded_rectangle(
        [pl, pt, pl + p_w, pt + p_h],
        radius=30 * SS,
        fill=(255, 255, 255, 255),
    )
    inner = int(10 * SS)
    for i, cut in enumerate((34, 60, 74)):
        y = pt + 52 * SS + i * 54 * SS
        d.rounded_rectangle(
            [pl + 38 * SS, y, pl + p_w - cut * SS, y + inner],
            radius=inner / 2,
            fill=(30, 48, 74, 255),
        )

    return layer.resize((SIZE, SIZE), Image.LANCZOS)


def figure_c() -> Image.Image:
    """斜放剪贴板，中间一个对勾，示意“已复制”。"""
    S = SIZE * SS
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    stroke = int(30 * SS)

    cx, cy = S * 0.5, S * 0.40
    bw, bh = 400 * SS, 480 * SS
    left, top = cx - bw / 2, cy - bh / 2
    right, bottom = left + bw, top + bh

    d.rounded_rectangle([left, top, right, bottom], radius=52 * SS, outline=(255, 255, 255, 255), width=stroke)

    clip_w, clip_h = 180 * SS, 76 * SS
    cl = cx - clip_w / 2
    d.rounded_rectangle(
        [cl, top - clip_h * 0.45, cl + clip_w, top + clip_h * 0.55],
        radius=34 * SS,
        fill=(255, 255, 255, 255),
    )

    # 对勾
    p1 = (cx - 92 * SS, cy + 40 * SS)
    p2 = (cx - 22 * SS, cy + 112 * SS)
    p3 = (cx + 102 * SS, cy - 26 * SS)
    w = int(38 * SS)
    d.line([p1, p2], fill=(255, 255, 255, 255), width=w, joint="curve")
    d.line([p2, p3], fill=(255, 255, 255, 255), width=w, joint="curve")
    for p in (p1, p2, p3):
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=(255, 255, 255, 255))

    small = layer.resize((SIZE, SIZE), Image.LANCZOS)
    return small.rotate(-9, resample=Image.BICUBIC, center=(SIZE / 2, SIZE * 0.40))


def _shadow(layer: Image.Image, strength: int = 45, blur: int = 16) -> Image.Image:
    """按图层的 alpha 生成柔和投影层。"""
    sh = Image.new("RGBA", layer.size, (4, 8, 16, 255))
    sh.putalpha(layer.split()[3].point(lambda v: v * strength // 100))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def compose(fig: Image.Image, text: str, text_y: int = 700) -> Image.Image:
    canvas = background().convert("RGBA")

    # 图形略放大、上移，并带柔和投影
    scale = 0.98
    side = int(SIZE * scale)
    fig2 = fig.resize((side, side), Image.LANCZOS)
    off = ((SIZE - side) // 2, -int(SIZE * 0.035))
    canvas.alpha_composite(_shadow(fig2), (off[0], off[1] + 16))
    canvas.alpha_composite(fig2, off)

    # 文字
    draw = ImageDraw.Draw(canvas)
    size = 112
    font = ImageFont.truetype(FONT_PATH, size)
    while True:
        box = draw.textbbox((0, 0), text, font=font)
        if box[2] - box[0] <= SIZE * 0.66:
            break
        size -= 3
        font = ImageFont.truetype(FONT_PATH, size)
    box = draw.textbbox((0, 0), text, font=font)
    tw = box[2] - box[0]
    tx, ty = (SIZE - tw) / 2 - box[0], text_y - box[1]

    tlayer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(tlayer).text((tx, ty), text, font=font, fill=(255, 255, 255, 255))
    canvas.alpha_composite(_shadow(tlayer, strength=55, blur=10), (0, 6))
    canvas.alpha_composite(tlayer)

    # 圆角
    canvas.putalpha(rounded_mask(SIZE))
    return canvas


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    variants = {
        "A_三行列表": figure_a(),
        "B_叠纸": figure_b(),
        "C_对勾": figure_c(),
    }
    for name, fig in variants.items():
        img = compose(fig, TEXT)
        img.save(OUT / f"{name}_1024.png")
        # 小尺寸预览：256 与 48
        for s in (256, 48, 32):
            t = img.resize((s, s), Image.LANCZOS)
            bgc = Image.new("RGBA", (s, s), (32, 32, 32, 255))
            bgc.alpha_composite(t)
            bgc.convert("RGB").resize((384, 384), Image.NEAREST).save(OUT / f"{name}_{s}.png")
    print("已生成：", ", ".join(variants))


if __name__ == "__main__":
    main()
