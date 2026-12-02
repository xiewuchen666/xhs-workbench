from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def draw_app_icon(size: int = 1024) -> Image.Image:
    """
    绘制圆角小红书珊瑚红工作台应用图标，保证 Windows 与 macOS 双端高分屏清晰锐利。
    """
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = int(size * 0.08)
    radius = int(size * 0.22)
    box = [margin, margin, size - margin, size - margin]

    # 绘制柔和渐变珊瑚红底板
    gradient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(gradient)
    top_color = (255, 36, 66)
    bottom_color = (255, 78, 108)
    for y in range(margin, size - margin):
        ratio = (y - margin) / max(1, (size - 2 * margin))
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * ratio)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * ratio)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * ratio)
        gdraw.line([(margin, y), (size - margin, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle(box, radius=radius, fill=255)
    img.paste(gradient, (0, 0), mask)

    draw = ImageDraw.Draw(img)

    # 中央白色工作台四格几何图形（左上、右上、左下圆角块 + 右下加号采集符号）
    pad = int(size * 0.25)
    gap = int(size * 0.065)
    cell = (size - 2 * pad - gap) // 2
    cell_radius = int(cell * 0.24)
    white = (255, 255, 255, 245)
    soft_white = (255, 255, 255, 210)

    # 左上（主看板）
    draw.rounded_rectangle(
        [pad, pad, pad + cell, pad + cell],
        radius=cell_radius,
        fill=white,
    )
    # 右上（趋势块）
    x2 = pad + cell + gap
    draw.rounded_rectangle(
        [x2, pad, x2 + cell, pad + cell],
        radius=cell_radius,
        fill=soft_white,
    )
    # 左下（词池块）
    y2 = pad + cell + gap
    draw.rounded_rectangle(
        [pad, y2, pad + cell, y2 + cell],
        radius=cell_radius,
        fill=soft_white,
    )

    # 右下（采集加号）
    cx = x2 + cell // 2
    cy = y2 + cell // 2
    arm = int(cell * 0.34)
    thick = max(6, int(size * 0.048))
    draw.rounded_rectangle(
        [cx - arm, cy - thick // 2, cx + arm, cy + thick // 2],
        radius=thick // 2,
        fill=white,
    )
    draw.rounded_rectangle(
        [cx - thick // 2, cy - arm, cx + thick // 2, cy + arm],
        radius=thick // 2,
        fill=white,
    )

    return img


def generate_icons(assets_dir: Path) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)
    master = draw_app_icon(1024)

    png_path = assets_dir / "icon.png"
    master.save(png_path, format="PNG")

    ico_path = assets_dir / "icon.ico"
    master.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    icns_path = assets_dir / "icon.icns"
    if sys.platform == "darwin":
        iconset_dir = assets_dir / "icon.iconset"
        iconset_dir.mkdir(exist_ok=True)
        for px in (16, 32, 128, 256, 512):
            master.resize((px, px), Image.Resampling.LANCZOS).save(
                iconset_dir / f"icon_{px}x{px}.png"
            )
            master.resize((px * 2, px * 2), Image.Resampling.LANCZOS).save(
                iconset_dir / f"icon_{px}x{px}@2x.png"
            )
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(icns_path)],
            check=True,
        )
    else:
        # 非 macOS 环境也可用 Pillow 生成基础 icns 占位，macOS CI 会用 iconutil 覆盖
        master.save(icns_path, format="ICNS")


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "assets"
    generate_icons(target)
