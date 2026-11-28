#!/usr/bin/env python3
"""星探 StarFind v1.0 图标生成器（PIL，超采样抗锯齿）。

设计规格：
- 背景：135° 线性渐变 #8B5CF6 → #6366F1(55%) → #4F46E5，叠 (32,28) 径向白光 14%→0。
- 前景：108 网格、中心 (54,54)，四角宝石星 r(θ)=8.8+(31-8.8)|cos2θ|^1.8；
  左半白、右半 #DBD5FE；内核 R_tip=13/R_w=3.6 @18%；点缀小星白 @75%。
- 系统自适应前景须落在半径 33 的安全圆内；小星中心按安全半径约束取 (72,36)
  （文字规格写 (75,33)，该坐标的外接半径约 36.7，超出 ⌀66 安全区）。

用法：python3 tools/gen_icon.py
"""

import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "app", "src", "main", "res")
SS = 10  # 超采样倍率：108 -> 1080
N = 108 * SS
CX = CY = 54.0

DENSITIES = {
    "mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4,
}
FG_SIZES = {k: round(108 * v) for k, v in DENSITIES.items()}
ICON_SIZES = {k: round(48 * v) for k, v in DENSITIES.items()}


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def make_background() -> Image.Image:
    """108 网格背景线性渐变 + 径向柔光，输出 1080×1080 RGBA。"""
    stops = [(0.0, (139, 92, 246)), (0.55, (99, 102, 241)), (1.0, (79, 70, 229))]
    px = Image.new("RGBA", (N, N))
    data = []
    gx, gy, gr = 32 * SS, 28 * SS, 68 * SS
    for y in range(N):
        ty = y / (N - 1)
        for x in range(N):
            t = (x / (N - 1) + ty) / 2.0
            if t <= stops[1][0]:
                u = t / stops[1][0]
                c0, c1 = stops[0][1], stops[1][1]
            else:
                u = (t - stops[1][0]) / (1.0 - stops[1][0])
                c0, c1 = stops[1][1], stops[2][1]
            r, g, b = (lerp(c0[i], c1[i], u) for i in range(3))
            d = math.hypot(x - gx, y - gy) / gr
            if d < 1.0:
                a = 0.14 * (1.0 - d) ** 1.6
                r, g, b = (lerp(r, 255, a), lerp(g, 255, a), lerp(b, 255, a))
            data.append((int(r), int(g), int(b), 255))
    px.putdata(data)
    return px


def star_points(cx: float, cy: float, r_tip: float, r_waist: float, count: int = 240):
    """极坐标四角星，尖点朝 0/90/180/270°，返回超采样后的像素点列。"""
    pts = []
    for i in range(count):
        theta = 2.0 * math.pi * i / count
        r = r_waist + (r_tip - r_waist) * abs(math.cos(2 * theta)) ** 1.8
        pts.append(((cx + r * math.cos(theta)) * SS, (cy + r * math.sin(theta)) * SS))
    return pts


def fill_polygon(color, mask_value: int, pts, size: int = N) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=mask_value)
    layer = Image.new("RGBA", (size, size), color + (255,))
    layer.putalpha(mask)
    return layer


def make_foreground() -> Image.Image:
    """前景星芒 + 内核 + 点缀，透明底 1080×1080。"""
    main_pts = star_points(CX, CY, 31.0, 8.8)
    star_mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(star_mask).polygon(main_pts, fill=255)

    left = Image.new("RGBA", (N, N), (255, 255, 255, 255))
    left.putalpha(star_mask)
    half = Image.new("L", (N, N), 0)
    ImageDraw.Draw(half).rectangle((CX * SS, 0, N, N), fill=255)
    right_mask = ImageChops.multiply(star_mask, half)
    right = Image.new("RGBA", (N, N), (219, 213, 254, 255))
    right.putalpha(right_mask)
    fg = Image.alpha_composite(left, right)

    core = fill_polygon((79, 70, 229), 46, star_points(CX, CY, 13.0, 3.6))
    core.putalpha(core.getchannel("A").point(lambda a: a * 18 // 100))
    fg = Image.alpha_composite(fg, core)

    accent = fill_polygon((255, 255, 255), 191, star_points(72.0, 36.0, 7.0, 2.0))
    fg = Image.alpha_composite(fg, accent)
    return fg


def make_main_1024(bg: Image.Image, fg: Image.Image, star_mask: Image.Image) -> Image.Image:
    """1024 主图：柔光 + 圆角 r=230 + 1.5dp 白色 8% 内描边。"""
    glow_mask = star_mask.filter(ImageFilter.GaussianBlur(6 * SS))
    glow = Image.new("RGBA", (N, N), (255, 255, 255, 0))
    glow.putalpha(glow_mask.point(lambda a: a * 26 // 255))
    img = Image.alpha_composite(Image.alpha_composite(bg, glow), fg)

    canvas = img.resize((1024, 1024), Image.Resampling.LANCZOS)
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1023, 1023), radius=230, fill=255)
    canvas.putalpha(mask)
    stroke = Image.new("RGBA", (1024, 1024), (255, 255, 255, 0))
    ImageDraw.Draw(stroke).rounded_rectangle(
        (5, 5, 1018, 1018), radius=225, outline=(255, 255, 255, 20), width=6
    )
    return Image.alpha_composite(canvas, stroke)


def circle_crop(img: Image.Image) -> Image.Image:
    out = img.convert("RGBA")
    mask = Image.new("L", out.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, out.width - 1, out.height - 1), fill=255)
    out.putalpha(mask)
    return out


def save_png(img: Image.Image, path: str, size: int) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.resize((size, size), Image.Resampling.LANCZOS).save(path)
    with Image.open(path) as check:
        colors = check.convert("RGBA").getcolors(maxcolors=1 << 22)
        count = len(colors) if colors else (1 << 22)
        if count < 16:
            raise RuntimeError(f"{path} 疑似纯色（仅 {count} 色）")
        print(f"  {os.path.relpath(path, ROOT)}: {check.size[0]}×{check.size[1]}, {count} 色")


def main() -> None:
    bg = make_background()
    fg = make_foreground()
    star_mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(star_mask).polygon(star_points(CX, CY, 31.0, 8.8), fill=255)

    print("生成 adaptive 前景层：")
    for density, size in FG_SIZES.items():
        save_png(fg, os.path.join(RES, f"mipmap-{density}", "ic_launcher_foreground.png"), size)

    print("生成传统/圆形图标：")
    legacy = Image.alpha_composite(bg, fg)
    for density, size in ICON_SIZES.items():
        save_png(legacy, os.path.join(RES, f"mipmap-{density}", "ic_launcher.png"), size)
        save_png(circle_crop(legacy), os.path.join(RES, f"mipmap-{density}", "ic_launcher_round.png"), size)

    print("生成 1024 主图：")
    save_png(make_main_1024(bg, fg, star_mask), os.path.join(ROOT, "icon-1024.png"), 1024)
    print("✅ 图标生成完成（尺寸、非纯色校验通过；矢量绘制无随机噪点）")


if __name__ == "__main__":
    main()
