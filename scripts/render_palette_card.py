#!/usr/bin/env python3
"""
Generate a clean visual reference card (PNG) for all Retro Pop Duotone palettes
so users can pick colors visually without having to describe hex codes.
"""

import json
import sys
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

SKILL_DIR = Path(__file__).resolve().parent.parent
PALETTE_FILE = SKILL_DIR / "palettes" / "retro_pop.json"
DEFAULT_OUT = SKILL_DIR / "assets" / "retro_palette_card.png"


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc" if bold else "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                idx = 1 if (bold and path.endswith("PingFang.ttc")) else 0
                return ImageFont.truetype(path, size=size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(path, size=size)
                except Exception:
                    pass
    return ImageFont.load_default()


def draw_mini_portrait_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, dark_rgb, light_rgb):
    """Draw a cute stylized pop-art head silhouette inside the swatch so users feel the dark/light contrast."""
    # Hair / head shape in dark ink
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dark_rgb)
    # Face oval in light ink
    fx, fy = int(r * 0.68), int(r * 0.72)
    draw.ellipse([cx - fx, cy - fy + int(r * 0.14), cx + fx, cy + fy + int(r * 0.14)], fill=light_rgb)
    # Cute eyes & smile in dark ink
    er = max(3, int(r * 0.10))
    ex = int(r * 0.28)
    ey = cy + int(r * 0.08)
    draw.ellipse([cx - ex - er, ey - er, cx - ex + er, ey + er], fill=dark_rgb)
    draw.ellipse([cx + ex - er, ey - er, cx + ex + er, ey + er], fill=dark_rgb)
    # Smile arc
    sr = int(r * 0.22)
    draw.arc([cx - sr, ey + int(r * 0.05), cx + sr, ey + int(r * 0.42)], start=15, end=165, fill=dark_rgb, width=max(2, int(r * 0.07)))


def render_card(out_path: Path = DEFAULT_OUT):
    with open(PALETTE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    palettes = data["palettes"]
    groups = data["groups"]

    # Layout metrics (4 cards per row, supports multi-row groups like 8-color pop-contrast)
    width = 1440
    margin_x = 60
    header_h = 135
    group_header_h = 56
    card_w = 305
    card_h = 260
    gap_x = 33
    row_gap_y = 26
    group_gap_y = 44
    footer_h = 70

    total_rows_h = 0
    for group in groups:
        n_rows = (len(group["palettes"]) + 3) // 4
        total_rows_h += group_header_h + n_rows * card_h + max(0, n_rows - 1) * row_gap_y + group_gap_y

    height = header_h + total_rows_h + footer_h
    img = Image.new("RGB", (width, height), (250, 248, 244))
    draw = ImageDraw.Draw(img)

    f_title = load_font(42, bold=True)
    f_sub = load_font(22, bold=False)
    f_group = load_font(28, bold=True)
    f_id = load_font(24, bold=True)
    f_name = load_font(24, bold=True)
    f_desc = load_font(18, bold=False)
    f_hex = load_font(15, bold=False)

    # Header
    draw.text((margin_x, 34), "复古波普大头贴 · 精选配色参考卡", fill=(28, 28, 32), font=f_title)
    draw.text(
        (margin_x, 90),
        "直接告诉我想选哪一组（A组 / B组 / C组），或任意混搭编号（如：01, 05, 07, 08）",
        fill=(105, 105, 115),
        font=f_sub,
    )

    y = header_h
    for group in groups:
        # Group title pill bar
        draw.text((margin_x, y + 10), group["name"], fill=(42, 42, 48), font=f_group)
        y += group_header_h

        for idx, pid in enumerate(group["palettes"]):
            pal = palettes[pid]
            row = idx // 4
            col = idx % 4
            x = margin_x + col * (card_w + gap_x)
            cy_card = y + row * (card_h + row_gap_y)
            dark_rgb = hex_to_rgb(pal["dark"])
            light_rgb = hex_to_rgb(pal["light"])

            # Card container (rounded white card with subtle border)
            draw.rounded_rectangle(
                [x, cy_card, x + card_w, cy_card + card_h],
                radius=18,
                fill=(255, 255, 255),
                outline=(226, 224, 218),
                width=2,
            )

            # Top swatch preview area (light color bg + pop-art head icon in dark ink)
            swatch_h = 152
            draw.rounded_rectangle(
                [x + 12, cy_card + 12, x + card_w - 12, cy_card + 12 + swatch_h],
                radius=12,
                fill=light_rgb,
            )

            # Mini halftone dots in corners for texture hint
            for dx in range(x + 22, x + 78, 12):
                for dy in range(cy_card + 22, cy_card + 58, 12):
                    draw.ellipse([dx, dy, dx + 3, dy + 3], fill=dark_rgb)

            # Stylized pop-art head silhouette in center
            draw_mini_portrait_icon(
                draw,
                cx=x + card_w // 2,
                cy=cy_card + 12 + swatch_h // 2,
                r=46,
                dark_rgb=dark_rgb,
                light_rgb=light_rgb,
            )

            # ID badge in top-right of swatch
            badge_w, badge_h = 46, 30
            bx = x + card_w - 12 - badge_w - 10
            by = cy_card + 22
            draw.rounded_rectangle([bx, by, bx + badge_w, by + badge_h], radius=8, fill=dark_rgb)
            draw.text((bx + 9, by + 1), pal["id"], fill=(255, 255, 255), font=f_id)

            # Labels below swatch
            draw.text((x + 16, cy_card + 174), f"{pal['id']} {pal['name']}", fill=(28, 28, 32), font=f_name)
            draw.text((x + 16, cy_card + 206), pal["desc"], fill=(115, 115, 125), font=f_desc)

            # Small dark/light color chips at bottom right
            draw.ellipse([x + 16, cy_card + 234, x + 32, cy_card + 250], fill=dark_rgb, outline=(210, 210, 210))
            draw.text((x + 38, cy_card + 232), pal["dark"], fill=(130, 130, 138), font=f_hex)
            draw.ellipse([x + 132, cy_card + 234, x + 148, cy_card + 250], fill=light_rgb, outline=(200, 200, 200))
            draw.text((x + 154, cy_card + 232), pal["light"], fill=(130, 130, 138), font=f_hex)

        n_rows = (len(group["palettes"]) + 3) // 4
        y += n_rows * card_h + max(0, n_rows - 1) * row_gap_y + group_gap_y

    # Footer
    draw.text(
        (margin_x, height - 48),
        "提示：支持「矩形方格/联排」与「异形沿头轮廓模切」两种形状 · 可选复古网点或胶片颗粒质感",
        fill=(130, 130, 140),
        font=f_desc,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"Saved palette card to {out_path}")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    render_card(out)
