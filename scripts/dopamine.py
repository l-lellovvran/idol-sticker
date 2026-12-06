#!/usr/bin/env python3
"""
Idol Sticker Studio — Maximalist High-Saturation Dopamine Engine v3 (dopamine)

Rich, maximalist ("花里胡哨但不乱") Y2K / Pop Fan-Merch Engine:
- Original modular recombination (never copies any fixed template)
- Maximalist Rectangular Tiles:
    Layer 1: Vivid base texture (polka dots, diagonal stripes, radial rays, checkerboard, halftone, grid, rainbow)
    Layer 2: Center hero backing shape (layered neon star, jagged starburst, concentric rings, neon heart, glowing orbit)
    Layer 3: Rich scattered confetti, 4-point sparkles ✦, wavy ribbons, dashed arcs & doodle stars
    Layer 4: Vivid full-color portrait with double/neon outline
    Layer 5: 5–6 multi-scale Y2K decos (bow, wings, sparkle ✦, pixel cursor, lightning, music note, comic marks, etc.)
             + stylized pop typography (3D comic block text / cloud bubble / star badge / auto-contrast pill)
- Maximalist Die-Cut Stickers ("破框尖角 + 立体大字 + 高密度贴片 + 合体荧光粗描边"):
    Behind portrait: 2–3 protruding geometric pop shapes (spiky burst, tilted big stars, swirl) so the silhouette
                     breaks out with dynamic star-points instead of a plain potato oval!
    Around/Over edges: 4–5 multi-scale Y2K decos + 3D comic outlined custom name/slogan + fine sparkles
    Outer wrap: Unified high-saturation neon thick border + crisp thin white cut rim!
"""

import argparse
import colorsys
import json
import math
import random
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from retro_pop import (  # noqa: E402
    compose_sticker_sheet,
    crop_to_alpha,
    hex_to_rgb,
    load_ui_font,
    remove_background,
    rgb_to_hex,
)

BASE_TEXTURES = [
    "polka_dots",
    "radial_rays",
    "diag_stripes",
    "bold_stripes",
    "checkerboard",
    "halftone_cross",
    "grid_pop",
    "rainbow_soft",
]

HERO_SHAPES = [
    "big_outlined_star",
    "comic_starburst",
    "concentric_rings",
    "orbit_rings",
    "doodle_frame",
    "neon_heart",
    "zigzag_burst",
]

DOPAMINE_PALETTES = [
    # (base_bg, base_accent, hero_fill, hero_accent, outline_hex)
    ("#FFED29", "#0F2BFF", "#E82CFF", "#FFFFFF", "#1EE3FF"),
    ("#9B1BFF", "#FFE600", "#FF2E93", "#2DFF6A", "#FFE600"),
    ("#FF49B2", "#FF9AD5", "#FFF038", "#14D9FF", "#14D9FF"),
    ("#E62626", "#25A9E0", "#FFE600", "#FFFFFF", "#B5FF3B"),
    ("#DC1E1E", "#FFFFFF", "#FF7AC6", "#FFE600", "#FFE600"),
    ("#14C9FF", "#FFFFFF", "#FFE600", "#FF2E93", "#FF2E93"),
    ("#0EA842", "#D9FFE3", "#F2FF26", "#7B61FF", "#7B61FF"),
    ("#FF7A00", "#FFE39E", "#2B44FF", "#3BFF6F", "#FFE600"),
    ("#2B44FF", "#70C8FF", "#FF2E93", "#FFE600", "#B5FF3B"),
]

ALL_MICRO_DECOS = [
    "sparkle_star",
    "glow_star",
    "burst_star",
    "four_sparkle",
    "ribbon_bow",
    "anger_mark",
    "pop_question",
    "spiral",
    "pixel_heart",
    "sweat_drop",
    "sprout",
    "flower",
    "doodle_triangles",
    "pixel_cursor",
    "music_note",
    "lightning",
    "comic_bang",
    "mini_wings",
    "wavy_squiggle",
]


CUTE_DECOS = [
    "ribbon_bow",
    "flower",
    "sprout",
    "pixel_heart",
    "mini_wings",
    "four_sparkle",
    "sparkle_star",
    "glow_star",
]

COMIC_DECOS = [
    "burst_star",
    "lightning",
    "anger_mark",
    "pop_question",
    "pixel_cursor",
    "music_note",
    "comic_bang",
    "spiral",
    "sweat_drop",
    "wavy_squiggle",
    "doodle_triangles",
]

SWEET_PALETTES = [
    ("#FF49B2", "#FF9AD5", "#FFF038", "#14D9FF", "#14D9FF"),
    ("#14C9FF", "#FFFFFF", "#FF5EC4", "#FFE600", "#FF2E93"),
    ("#B57BFF", "#FFE6F7", "#FFE600", "#1EE3FF", "#1EE3FF"),
    ("#FF77C8", "#FFF0F8", "#5CE1E6", "#FFFFFF", "#FFE600"),
    ("#5CE1E6", "#E0FBFF", "#FF49B2", "#FFF038", "#FF49B2"),
    ("#FFE652", "#FFFFFF", "#FF5EC4", "#5CE1E6", "#FF5EC4"),
]

FRUITY_PALETTES = [
    ("#DC1E1E", "#FFFFFF", "#FFE600", "#FF7AC6", "#FFE600"),
    ("#FF7A00", "#FFE39E", "#2DFF6A", "#FFE600", "#FFE600"),
    ("#0EA842", "#D9FFE3", "#F2FF26", "#FF4D8D", "#FFE600"),
    ("#FFED29", "#FF5500", "#2DFF6A", "#FFFFFF", "#FF2E93"),
    ("#FF3B5C", "#FFE0E6", "#B5FF3B", "#FFE600", "#B5FF3B"),
    ("#7AE81C", "#F0FFD6", "#FF7A00", "#FFFFFF", "#FF3B5C"),
]

FANDOM_HUE_MAP = {
    "red": 0.0,
    "orange": 0.08,
    "yellow": 0.15,
    "green": 0.36,
    "cyan": 0.52,
    "blue": 0.60,
    "purple": 0.76,
    "pink": 0.90,
}


def _build_fandom_palettes(mood: str, count: int) -> List[Tuple[str, str, str, str, str]]:
    """Build vivid contrasting palettes anchored around a specific fandom color name or #HEX."""
    if mood.startswith("#") and len(mood) == 7:
        r, g, b = hex_to_rgb(mood)
        base_h, _, _ = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    else:
        base_h = FANDOM_HUE_MAP.get(mood.lower(), 0.60)

    out = []
    for i in range(count):
        h_main = (base_h + ((i % 3) - 1) * 0.035) % 1.0
        h_comp = (h_main + (0.44 if i % 2 == 0 else 0.56)) % 1.0
        h_tri = (h_main + 0.28) % 1.0
        c_bg = rgb_to_hex(tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_main, 0.52, 0.94)))
        c_acc = "#FFFFFF" if i % 2 == 0 else rgb_to_hex(tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_main, 0.78, 0.90)))
        c_hero = rgb_to_hex(tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_comp, 0.56, 0.96)))
        c_hero2 = "#FFE600" if i % 2 == 0 else "#FFFFFF"
        c_out = rgb_to_hex(tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_tri, 0.58, 0.98)))
        out.append((c_bg, c_acc, c_hero, c_hero2, c_out))
    return out


def is_light_color(hex_str: str) -> bool:
    r, g, b = hex_to_rgb(hex_str)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return lum > 168


def build_composable_recipes(
    count: int = 9,
    seed: int = 2026,
    head_only: bool = False,
    mood: str = "rainbow",
    density: str = "maximal",
    deco_vibe: str = "mix",
) -> List[Dict]:
    rng = random.Random(seed)
    bases = BASE_TEXTURES.copy()
    heroes = HERO_SHAPES.copy()
    rng.shuffle(bases)
    rng.shuffle(heroes)

    if mood == "rainbow":
        pals = DOPAMINE_PALETTES.copy()
    elif mood == "sweet":
        pals = SWEET_PALETTES.copy()
    elif mood == "fruity":
        pals = FRUITY_PALETTES.copy()
    else:
        pals = _build_fandom_palettes(mood, count)

    if deco_vibe == "cute":
        deco_pool = CUTE_DECOS
    elif deco_vibe == "comic":
        deco_pool = COMIC_DECOS
    else:
        deco_pool = ALL_MICRO_DECOS

    default_tags = [
        "SOOO ICONIC",
        "100% CUTE",
        "SAY WOW!",
        "POP STAR",
        "NICE DAY",
        "MY BIAS",
        "LUCKY YOU",
        "SUPER COOL",
        "SWEETIE!",
    ]
    text_styles = ["comic3d", "cloud", "pill", "comic3d", "star_badge", "pill", "comic3d", "cloud", "comic3d"]

    n_rect_decos = 2 if density == "clean" else 5
    n_diecut_decos = 2 if density == "clean" else 4
    n_diecut_backings = 1 if density == "clean" else 2

    recipes: List[Dict] = []
    for i in range(count):
        if i < len(pals):
            c_bg, c_acc, c_hero, c_hero2, c_out = pals[i]
        else:
            c_bg, c_acc, c_hero, c_hero2, c_out = pals[i % len(pals)]

        base_tex = bases[i % len(bases)]
        hero_shape = heroes[i % len(heroes)]
        decos = rng.sample(deco_pool, min(n_rect_decos, len(deco_pool)))
        if deco_vibe != "comic":
            if head_only and i == 0:
                decos = ["whiskers"] + decos[: max(1, n_rect_decos - 1)]
            elif i == 6 or (deco_vibe == "cute" and i % 3 == 0):
                decos = ["glow_cat_ears"] + decos[: max(1, n_rect_decos - 1)]

        diecut_backings = rng.sample(["protrude_burst", "protrude_star", "protrude_zigzag", "protrude_heart"], n_diecut_backings)
        diecut_decos = rng.sample(deco_pool, min(n_diecut_decos, len(deco_pool)))

        tag_fg = "#1A1A22" if is_light_color(c_hero) else "#FFFFFF"
        recipes.append(
            {
                "id": f"{i + 1:02d}",
                "slug": f"{base_tex}-{hero_shape}-{i + 1:02d}",
                "name": f"多巴胺{i + 1:02d} ({base_tex} × {hero_shape})",
                "base_tex": base_tex,
                "hero_shape": hero_shape,
                "bg_colors": [c_bg, c_acc, c_hero, c_hero2],
                "outline": c_out,
                "decos": decos,
                "diecut_backings": diecut_backings,
                "diecut_decos": diecut_decos,
                "density": density,
                "default_tag": default_tags[i % len(default_tags)],
                "tag_colors": [c_hero, tag_fg],
                "text_badge_style": text_styles[i % len(text_styles)],
                "seed": seed + i * 31,
            }
        )
    return recipes


def enhance_vivid_portrait(cutout_rgba: Image.Image) -> Image.Image:
    rgb = cutout_rgba.convert("RGB")
    alpha = cutout_rgba.getchannel("A")
    rgb = ImageEnhance.Brightness(rgb).enhance(1.06)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.08)
    rgb = ImageEnhance.Color(rgb).enhance(1.16)
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.12)
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


# ---------------------------------------------------------------------------
# Background Layers (Base Texture + Center Hero + Maximalist Confetti/Doodles)
# ---------------------------------------------------------------------------

def _star_points(cx: float, cy: float, r_out: float, r_in: float, n: int = 5, angle_deg: float = -90.0):
    pts = []
    for i in range(n * 2):
        ang = math.radians(angle_deg + i * (180.0 / n))
        r = r_out if (i % 2 == 0) else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def _draw_base_texture(img: Image.Image, base_tex: str, c_bg, c_acc):
    S = img.width
    d = ImageDraw.Draw(img)

    if base_tex == "polka_dots":
        step = S // 11
        r = int(step * 0.18)
        for row in range(-1, S // step + 2):
            for col in range(-1, S // step + 2):
                cx = col * step + (step // 2 if row % 2 else 0)
                cy = row * step
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c_acc + (225,))

    elif base_tex == "radial_rays":
        cx, cy = S * 0.5, S * 0.5
        n_rays = 16
        for i in range(n_rays):
            a0 = math.radians(i * (360.0 / n_rays))
            a1 = math.radians((i + 0.45) * (360.0 / n_rays))
            rad = S * 0.9
            d.polygon(
                [(cx, cy), (cx + rad * math.cos(a0), cy + rad * math.sin(a0)), (cx + rad * math.cos(a1), cy + rad * math.sin(a1))],
                fill=c_acc + (255,),
            )

    elif base_tex == "bold_stripes":
        n = 11
        sw = S / n
        for i in range(n):
            if i % 2 == 1:
                d.rectangle([int(i * sw), 0, int((i + 1) * sw) + 2, S], fill=c_acc + (255,))

    elif base_tex == "diag_stripes":
        step = S // 8
        for k in range(-S, S * 2, step * 2):
            d.polygon([(k, 0), (k + step, 0), (k + step - S, S), (k - S, S)], fill=c_acc + (240,))

    elif base_tex == "checkerboard":
        cell = S // 9
        for row in range(10):
            for col in range(10):
                if (row + col) % 2 == 1:
                    d.rectangle([col * cell, row * cell, (col + 1) * cell, (row + 1) * cell], fill=c_acc + (210,))

    elif base_tex == "halftone_cross":
        step = S // 24
        cx0, cy0 = S * 0.5, S * 0.5
        for row in range(26):
            for col in range(26):
                x, y = col * step + step // 2, row * step + step // 2
                d1 = abs((x - cx0) - (y - cy0)) / math.sqrt(2)
                d2 = abs((x - cx0) + (y - cy0)) / math.sqrt(2)
                strength = max(0.0, 1.0 - min(d1, d2) / (S * 0.30))
                if strength > 0.08:
                    r = int(step * 0.45 * strength)
                    if r >= 2:
                        d.ellipse([x - r, y - r, x + r, y + r], fill=c_acc + (245,))

    elif base_tex == "grid_pop":
        step = S // 10
        w_line = max(4, S // 190)
        for i in range(0, S + step, step):
            d.line([(i, 0), (i, S)], fill=c_acc + (175,), width=w_line)
            d.line([(0, i), (S, i)], fill=c_acc + (175,), width=w_line)

    elif base_tex == "rainbow_soft":
        arr = np.zeros((S, S, 4), dtype=np.uint8)
        yy = np.linspace(0, 1, S, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, S, dtype=np.float32)[None, :]
        t = yy * 0.72 + xx * 0.28
        c3 = np.array([255, 238, 56], dtype=np.float32)
        a0 = np.array(c_bg, dtype=np.float32)
        a1 = np.array(c_acc, dtype=np.float32)
        rgb = np.where(t[..., None] < 0.5, a0 * (1 - 2 * t[..., None]) + a1 * (2 * t[..., None]), a1 * (2 - 2 * t[..., None]) + c3 * (2 * t[..., None] - 1))
        arr[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        arr[..., 3] = 255
        img.paste(Image.fromarray(arr))


def _draw_hero_backing(img: Image.Image, hero_shape: str, c_hero, c_hero2, c_bg):
    S = img.width
    cx, cy = S * 0.5, S * 0.5
    d = ImageDraw.Draw(img)

    if hero_shape == "big_outlined_star":
        d.polygon(_star_points(cx, cy, S * 0.50, S * 0.23, n=5, angle_deg=-90), fill=(255, 255, 255, 255))
        d.polygon(_star_points(cx, cy, S * 0.46, S * 0.21, n=5, angle_deg=-90), fill=c_hero2 + (255,))
        d.polygon(_star_points(cx, cy, S * 0.40, S * 0.18, n=5, angle_deg=-90), fill=c_hero + (255,))

    elif hero_shape == "comic_starburst":
        d.polygon(_star_points(cx, cy, S * 0.50, S * 0.27, n=13, angle_deg=11), fill=(20, 20, 24, 255))
        d.polygon(_star_points(cx, cy, S * 0.47, S * 0.25, n=13, angle_deg=11), fill=(255, 255, 255, 255))
        d.polygon(_star_points(cx, cy, S * 0.43, S * 0.22, n=13, angle_deg=11), fill=c_hero + (255,))

    elif hero_shape == "concentric_rings":
        for r_f, col in zip([0.48, 0.40, 0.31, 0.22], [c_hero, c_hero2, c_hero, c_bg]):
            r = S * r_f
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (245,))

    elif hero_shape == "orbit_rings":
        for ang, col in [(-28, c_hero), (24, c_hero2), (5, (255, 255, 255))]:
            layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            rx, ry = S * 0.46, S * 0.25
            ld.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=col + (250,), width=max(12, S // 80))
            img.alpha_composite(layer.rotate(ang, resample=Image.Resampling.BICUBIC))

    elif hero_shape == "doodle_frame":
        m1, m2 = int(S * 0.055), int(S * 0.092)
        d.rounded_rectangle([m1, m1, S - m1, S - m1], radius=int(S * 0.06), outline=(255, 255, 255, 255), width=max(14, S // 70))
        d.rounded_rectangle([m2, m2, S - m2, S - m2], radius=int(S * 0.05), fill=c_hero + (225,), outline=c_hero2 + (255,), width=max(10, S // 110))

    elif hero_shape == "neon_heart":
        layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        pts = []
        for i in range(180):
            t = i * 2 * math.pi / 180
            hx = 16 * (math.sin(t) ** 3)
            hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + hx * S * 0.027, cy + hy * S * 0.027 + S * 0.02))
        ld.polygon(pts, fill=c_hero + (240,))
        ld.line(pts + [pts[0]], fill=c_hero2 + (255,), width=max(16, S // 70))
        img.alpha_composite(layer)

    elif hero_shape == "zigzag_burst":
        for r_out, r_in, col in [(0.54, 0.39, (255, 255, 255)), (0.50, 0.36, c_hero2), (0.43, 0.30, c_hero)]:
            d.polygon(_star_points(cx, cy, S * r_out, S * r_in, n=16, angle_deg=7), fill=col + (255,))


def _draw_confetti_and_sparkles(img: Image.Image, recipe: Dict):
    """Add rich, playful scattered confetti dots, tiny stars, 4-point sparkles ✦, and mini rings around edges."""
    S = img.width
    d = ImageDraw.Draw(img)
    rng = random.Random(recipe["seed"] + 99)
    palette = [hex_to_rgb(c) for c in recipe["bg_colors"]] + [(255, 255, 255), (255, 235, 40)]

    # Place 26 colorful confetti dots, hollow rings, and tiny stars strictly outside central face zone
    for _ in range(28):
        x = rng.uniform(0.05, 0.95) * S
        y = rng.uniform(0.05, 0.95) * S
        # Skip central portrait area
        if 0.28 * S < x < 0.72 * S and 0.24 * S < y < 0.76 * S:
            continue
        col = rng.choice(palette) + (245,)
        kind = rng.choice(["dot", "ring", "tiny_star", "four_star", "dash"])
        if kind == "dot":
            r = rng.uniform(0.008, 0.018) * S
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        elif kind == "ring":
            r = rng.uniform(0.012, 0.024) * S
            d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=max(4, S // 240))
        elif kind == "tiny_star":
            r = rng.uniform(0.016, 0.030) * S
            d.polygon(_star_points(x, y, r, r * 0.45, n=5, angle_deg=rng.uniform(0, 72)), fill=col)
        elif kind == "four_star":
            r = rng.uniform(0.018, 0.034) * S
            d.polygon(_star_points(x, y, r, r * 0.25, n=4, angle_deg=0), fill=(255, 255, 255, 255))
        else:
            ang = rng.uniform(0, math.pi)
            ln = rng.uniform(0.018, 0.032) * S
            d.line([(x - ln * math.cos(ang), y - ln * math.sin(ang)), (x + ln * math.cos(ang), y + ln * math.sin(ang))], fill=col, width=max(6, S // 180))


def render_layered_dopamine_bg(recipe: Dict, size: int = 800) -> Image.Image:
    S = size * 2
    c_bg = hex_to_rgb(recipe["bg_colors"][0])
    c_acc = hex_to_rgb(recipe["bg_colors"][1])
    c_hero = hex_to_rgb(recipe["bg_colors"][2])
    c_hero2 = hex_to_rgb(recipe["bg_colors"][3])

    img = Image.new("RGBA", (S, S), c_bg + (255,))
    _draw_base_texture(img, recipe["base_tex"], c_bg, c_acc)
    _draw_hero_backing(img, recipe["hero_shape"], c_hero, c_hero2, c_bg)
    if recipe.get("density", "maximal") != "clean":
        _draw_confetti_and_sparkles(img, recipe)
    return img.resize((size, size), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 4x-Supersampled Maximalist Micro-Decos & Stylized Pop Typography
# ---------------------------------------------------------------------------

def _make_sticker_canvas(px: int) -> Tuple[Image.Image, ImageDraw.ImageDraw, int]:
    S = px * 4
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im), S


def draw_deco_sparkle_star(px: int, fill_hex: str = "#229CFF", outline_hex: str = "#FFFFFF") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    d.polygon(_star_points(c, c, S * 0.45, S * 0.20, n=5), fill=hex_to_rgb(outline_hex) + (255,))
    d.polygon(_star_points(c, c, S * 0.35, S * 0.15, n=5), fill=hex_to_rgb(fill_hex) + (255,))
    d.ellipse([c - S * 0.08, c - S * 0.14, c + S * 0.02, c - S * 0.04], fill=(255, 255, 255, 200))
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_four_sparkle(px: int, fill_hex: str = "#FFE600", outline_hex: str = "#FF2E93") -> Image.Image:
    """Cute Y2K 4-point diamond sparkle cluster ✦."""
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    d.polygon(_star_points(c, c, S * 0.44, S * 0.12, n=4, angle_deg=0), fill=hex_to_rgb(outline_hex) + (255,))
    d.polygon(_star_points(c, c, S * 0.34, S * 0.08, n=4, angle_deg=0), fill=hex_to_rgb(fill_hex) + (255,))
    # Companion mini sparkle
    d.polygon(_star_points(S * 0.78, S * 0.24, S * 0.15, S * 0.04, n=4, angle_deg=0), fill=(255, 255, 255, 255))
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_ribbon_bow(px: int, fill_hex: str = "#FF3EA5") -> Image.Image:
    """Cute chunky Y2K coquette ribbon bow 🎀."""
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    col = hex_to_rgb(fill_hex) + (255,)
    # White outline backing
    l_loop = [(c, c), (S * 0.12, S * 0.20), (S * 0.10, S * 0.62)]
    r_loop = [(c, c), (S * 0.88, S * 0.20), (S * 0.90, S * 0.62)]
    l_tail = [(c - S * 0.04, c), (S * 0.22, S * 0.86), (S * 0.38, S * 0.78)]
    r_tail = [(c + S * 0.04, c), (S * 0.78, S * 0.86), (S * 0.62, S * 0.78)]
    for poly in (l_loop, r_loop, l_tail, r_tail):
        d.polygon(poly, fill=col, outline=(255, 255, 255, 255))
        d.line(poly + [poly[0]], fill=(255, 255, 255, 255), width=max(10, S // 24), joint="curve")
    r_k = S * 0.11
    d.ellipse([c - r_k - 6, c - r_k - 6, c + r_k + 6, c + r_k + 6], fill=(255, 255, 255, 255))
    d.ellipse([c - r_k, c - r_k, c + r_k, c + r_k], fill=(255, 230, 40, 255))
    return im.rotate(-12, resample=Image.Resampling.BICUBIC).resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_mini_wings(px: int) -> Image.Image:
    """Cute doodle angel wing."""
    im, d, S = _make_sticker_canvas(px)
    w = max(10, S // 22)
    pts = [(S * 0.15, S * 0.70), (S * 0.25, S * 0.22), (S * 0.82, S * 0.28), (S * 0.72, S * 0.48), (S * 0.84, S * 0.56), (S * 0.65, S * 0.68), (S * 0.50, S * 0.78)]
    d.polygon(pts, fill=(255, 255, 255, 255))
    d.line(pts + [pts[0]], fill=(255, 70, 165, 255), width=w, joint="curve")
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_wavy_squiggle(px: int, color_hex: str = "#1EE3FF") -> Image.Image:
    """Playful zigzag/wavy doodle ribbon."""
    im, d, S = _make_sticker_canvas(px)
    pts = [(S * (0.12 + i * 0.15), S * (0.35 if i % 2 == 0 else 0.65)) for i in range(6)]
    d.line(pts, fill=(255, 255, 255, 255), width=max(18, S // 12), joint="curve")
    d.line(pts, fill=hex_to_rgb(color_hex) + (255,), width=max(10, S // 20), joint="curve")
    return im.rotate(-18, resample=Image.Resampling.BICUBIC).resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_glow_star(px: int, color_hex: str = "#B8FF2E") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    pts = _star_points(c, c, S * 0.40, S * 0.17, n=5, angle_deg=-78)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(pts, outline=hex_to_rgb(color_hex) + (255,), width=max(10, S // 16))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(S * 0.035)))
    d.polygon(pts, outline=(255, 255, 255, 255), width=max(6, S // 30))
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_burst_star(px: int, fill_hex: str = "#FFE600", outline_hex: str = "#FF2E93") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    d.polygon(_star_points(c, c, S * 0.47, S * 0.22, n=10, angle_deg=12), fill=(255, 255, 255, 255))
    d.polygon(_star_points(c, c, S * 0.42, S * 0.19, n=10, angle_deg=12), fill=hex_to_rgb(outline_hex) + (255,))
    d.polygon(_star_points(c, c, S * 0.34, S * 0.14, n=10, angle_deg=12), fill=hex_to_rgb(fill_hex) + (255,))
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_anger_mark(px: int) -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    w_out, w_in, r = max(14, S // 11), max(8, S // 18), int(S * 0.24)
    for ox, oy, a0, a1 in [(-1, -1, 0, 90), (1, -1, 90, 180), (1, 1, 180, 270), (-1, 1, 270, 360)]:
        cx, cy = c + ox * int(S * 0.26), c + oy * int(S * 0.26)
        d.arc([cx - r, cy - r, cx + r, cy + r], start=a0, end=a1, fill=(255, 255, 255, 255), width=w_out)
        d.arc([cx - r, cy - r, cx + r, cy + r], start=a0, end=a1, fill=(235, 32, 32, 255), width=w_in)
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_pop_question(px: int, fill_hex: str = "#FF3EA5", outline_hex: str = "#FFFFFF") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    f = load_ui_font(int(S * 0.72), bold=True)
    cx, cy, out_r = int(S * 0.26), int(S * 0.08), max(6, S // 24)
    for dx in range(-out_r, out_r + 1, max(2, out_r // 3)):
        for dy in range(-out_r, out_r + 1, max(2, out_r // 3)):
            if dx * dx + dy * dy <= out_r * out_r:
                d.text((cx + dx, cy + dy), "?", fill=hex_to_rgb(outline_hex) + (255,), font=f)
    d.text((cx, cy), "?", fill=hex_to_rgb(fill_hex) + (255,), font=f)
    return im.rotate(12, resample=Image.Resampling.BICUBIC).resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_comic_bang(px: int, fill_hex: str = "#FFE600", outline_hex: str = "#FF2E93") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    f = load_ui_font(int(S * 0.68), bold=True)
    cx, cy, out_r = int(S * 0.16), int(S * 0.10), max(6, S // 24)
    for dx in range(-out_r, out_r + 1, max(2, out_r // 3)):
        for dy in range(-out_r, out_r + 1, max(2, out_r // 3)):
            if dx * dx + dy * dy <= out_r * out_r:
                d.text((cx + dx, cy + dy), "!!", fill=hex_to_rgb(outline_hex) + (255,), font=f)
    d.text((cx, cy), "!!", fill=hex_to_rgb(fill_hex) + (255,), font=f)
    return im.rotate(-14, resample=Image.Resampling.BICUBIC).resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_spiral(px: int, color_hex: str = "#FF86CC", outline_hex: str = "#FFFFFF") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    pts = []
    for i in range(180):
        t = i * 0.12
        r = (S * 0.02) + t * (S * 0.019)
        if r > S * 0.42:
            break
        pts.append((c + r * math.cos(t), c + r * math.sin(t)))
    if len(pts) > 2:
        d.line(pts, fill=hex_to_rgb(outline_hex) + (255,), width=max(14, S // 14), joint="curve")
        d.line(pts, fill=hex_to_rgb(color_hex) + (255,), width=max(8, S // 22), joint="curve")
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_pixel_heart(px: int, fill_hex: str = "#FFFFFF", outline_hex: str = "#FF3EA5") -> Image.Image:
    grid = [
        "00110001100",
        "01111011110",
        "11111111111",
        "11111111111",
        "11111111111",
        "01111111110",
        "00111111100",
        "00011111000",
        "00001110000",
        "00000100000",
    ]
    im = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cell = max(2, px // 13)
    ox, oy = (px - cell * 11) // 2, (px - cell * 10) // 2
    f_col, o_col = hex_to_rgb(fill_hex) + (255,), hex_to_rgb(outline_hex) + (255,)
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == "1":
                x0, y0 = ox + c * cell, oy + r * cell
                d.rectangle([x0 - 2, y0 - 2, x0 + cell + 2, y0 + cell + 2], fill=o_col)
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == "1":
                x0, y0 = ox + c * cell, oy + r * cell
                d.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=f_col)
    return im


def draw_deco_pixel_cursor(px: int) -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    pts = [
        (S * 0.22, S * 0.12),
        (S * 0.22, S * 0.80),
        (S * 0.40, S * 0.64),
        (S * 0.54, S * 0.88),
        (S * 0.66, S * 0.82),
        (S * 0.52, S * 0.58),
        (S * 0.76, S * 0.56),
    ]
    d.polygon(pts, fill=(255, 255, 255, 255))
    d.line(pts + [pts[0]], fill=(20, 20, 24, 255), width=max(10, S // 24), joint="curve")
    return im.rotate(-12, resample=Image.Resampling.BICUBIC).resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_music_note(px: int, color_hex: str = "#1EE3FF") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    col = hex_to_rgb(color_hex) + (255,)
    w = max(16, S // 12)
    d.ellipse([S * 0.16, S * 0.62, S * 0.46, S * 0.86], fill=(255, 255, 255, 255))
    d.ellipse([S * 0.52, S * 0.54, S * 0.82, S * 0.78], fill=(255, 255, 255, 255))
    d.line([(S * 0.42, S * 0.72), (S * 0.42, S * 0.22), (S * 0.78, S * 0.14), (S * 0.78, S * 0.64)], fill=(255, 255, 255, 255), width=w + 10)
    d.ellipse([S * 0.20, S * 0.65, S * 0.43, S * 0.83], fill=col)
    d.ellipse([S * 0.55, S * 0.57, S * 0.79, S * 0.75], fill=col)
    d.line([(S * 0.42, S * 0.72), (S * 0.42, S * 0.22), (S * 0.78, S * 0.14), (S * 0.78, S * 0.64)], fill=col, width=w)
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_lightning(px: int, fill_hex: str = "#FFE600", outline_hex: str = "#FF2E93") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    pts = [(S * 0.56, S * 0.08), (S * 0.24, S * 0.52), (S * 0.48, S * 0.52), (S * 0.36, S * 0.92), (S * 0.76, S * 0.44), (S * 0.52, S * 0.44)]
    d.polygon(pts, fill=hex_to_rgb(fill_hex) + (255,))
    d.line(pts + [pts[0]], fill=hex_to_rgb(outline_hex) + (255,), width=max(10, S // 24), joint="curve")
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_sweat_drop(px: int) -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    cx = S // 2
    d.polygon([(cx, int(S * 0.04)), (int(S * 0.84), int(S * 0.63)), (int(S * 0.16), int(S * 0.63))], fill=(255, 255, 255, 255))
    d.ellipse([int(S * 0.16), int(S * 0.36), int(S * 0.84), int(S * 0.94)], fill=(255, 255, 255, 255))
    d.polygon([(cx, int(S * 0.10)), (int(S * 0.78), int(S * 0.62)), (int(S * 0.22), int(S * 0.62))], fill=(45, 178, 255, 255))
    d.ellipse([int(S * 0.22), int(S * 0.40), int(S * 0.78), int(S * 0.88)], fill=(45, 178, 255, 255))
    d.ellipse([int(S * 0.34), int(S * 0.52), int(S * 0.48), int(S * 0.68)], fill=(210, 245, 255, 220))
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_sprout(px: int) -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    cx = S // 2
    d.line([(cx, int(S * 0.88)), (cx, int(S * 0.45))], fill=(255, 255, 255, 255), width=max(16, S // 12))
    d.line([(cx, int(S * 0.88)), (cx, int(S * 0.45))], fill=(38, 196, 68, 255), width=max(10, S // 18))
    d.ellipse([int(S * 0.10), int(S * 0.22), int(S * 0.52), int(S * 0.54)], fill=(255, 255, 255, 255))
    d.ellipse([int(S * 0.15), int(S * 0.26), int(S * 0.48), int(S * 0.50)], fill=(76, 232, 72, 255))
    d.ellipse([int(S * 0.48), int(S * 0.18), int(S * 0.90), int(S * 0.50)], fill=(255, 255, 255, 255))
    d.ellipse([int(S * 0.52), int(S * 0.22), int(S * 0.85), int(S * 0.46)], fill=(76, 232, 72, 255))
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_flower(px: int, petal_hex: str = "#FFE600", center_hex: str = "#FF4D8D") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    c = S // 2
    p_col, c_col = hex_to_rgb(petal_hex) + (255,), hex_to_rgb(center_hex) + (255,)
    dist, pr = S * 0.23, S * 0.17
    for i in range(6):
        ang = math.radians(i * 60)
        px0, py0 = c + dist * math.cos(ang), c + dist * math.sin(ang)
        d.ellipse([px0 - pr - 10, py0 - pr - 10, px0 + pr + 10, py0 + pr + 10], fill=(255, 255, 255, 255))
    for i in range(6):
        ang = math.radians(i * 60)
        px0, py0 = c + dist * math.cos(ang), c + dist * math.sin(ang)
        d.ellipse([px0 - pr, py0 - pr, px0 + pr, py0 + pr], fill=p_col)
    cr = S * 0.15
    d.ellipse([c - cr, c - cr, c + cr, c + cr], fill=c_col)
    return im.resize((px, px), Image.Resampling.LANCZOS)


def draw_deco_doodle_triangles(px: int, color_hex: str = "#FFE600") -> Image.Image:
    im, d, S = _make_sticker_canvas(px)
    col, w = hex_to_rgb(color_hex) + (255,), max(10, S // 24)
    d.polygon([(S * 0.18, S * 0.18), (S * 0.56, S * 0.28), (S * 0.24, S * 0.54)], outline=col, width=w)
    d.polygon([(S * 0.52, S * 0.55), (S * 0.86, S * 0.45), (S * 0.78, S * 0.84)], outline=col, width=w)
    return im.resize((px, px), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Stylized Pop Typography (3D Comic Block Text / Cloud Bubble / Auto-Contrast Pill)
# ---------------------------------------------------------------------------

def draw_comic3d_text(text: str, fill_hex: str = "#FFE600", stroke_hex: str = "#1C2BFF", font_size: int = 58, angle: float = -7.0) -> Image.Image:
    """Bold 3D pop-art outlined text with thick contrasting stroke + hard shadow (like FCC / ADAM / WOW!)."""
    f = load_ui_font(font_size * 2, bold=True)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = 44
    im = Image.new("RGBA", (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tx, ty = pad - bbox[0], pad - bbox[1]

    # 3D hard drop extrusion in stroke color
    s_col = hex_to_rgb(stroke_hex) + (255,)
    for depth in range(16, 0, -2):
        d.text((tx + depth, ty + depth), text, fill=s_col, font=f)
    # Thick white outer glow + colored stroke
    out_r = 12
    for dx in range(-out_r, out_r + 1, 3):
        for dy in range(-out_r, out_r + 1, 3):
            if dx * dx + dy * dy <= out_r * out_r:
                d.text((tx + dx, ty + dy), text, fill=(255, 255, 255, 255), font=f)
    in_r = 7
    for dx in range(-in_r, in_r + 1, 2):
        for dy in range(-in_r, in_r + 1, 2):
            if dx * dx + dy * dy <= in_r * in_r:
                d.text((tx + dx, ty + dy), text, fill=s_col, font=f)
    d.text((tx, ty), text, fill=hex_to_rgb(fill_hex) + (255,), font=f)

    im = im.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    im = im.resize((im.width // 2, im.height // 2), Image.Resampling.LANCZOS)
    b = im.getbbox()
    return im.crop(b) if b else im


def draw_cloud_text_badge(text: str, accent_hex: str = "#FF2E93", font_size: int = 34) -> Image.Image:
    """Cute white cloud bubble badge with crisp colored text (like '♡ friends ♡')."""
    f = load_ui_font(font_size, bold=True)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    w, h = tw + 68, th + 48
    im = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Puffy cloud puffs around center pill
    cx, cy = (w + 16) // 2, (h + 16) // 2
    puffs = [
        (cx - w * 0.28, cy, h * 0.44),
        (cx + w * 0.28, cy, h * 0.44),
        (cx - w * 0.10, cy - h * 0.16, h * 0.46),
        (cx + w * 0.12, cy - h * 0.14, h * 0.44),
        (cx, cy + h * 0.10, h * 0.44),
    ]
    for px0, py0, r in puffs:
        d.ellipse([px0 - r - 4, py0 - r - 4, px0 + r + 4, py0 + r + 4], fill=hex_to_rgb(accent_hex) + (255,))
    for px0, py0, r in puffs:
        d.ellipse([px0 - r, py0 - r, px0 + r, py0 + r], fill=(255, 255, 255, 255))
    d.text((cx - tw // 2 - bbox[0], cy - th // 2 - bbox[1]), text, fill=hex_to_rgb(accent_hex) + (255,), font=f)
    return im.rotate(-6, expand=True, resample=Image.Resampling.BICUBIC)


def draw_deco_text_tag(text: str, bg_hex: str, fg_hex: str, max_w: int = 260, angle: float = -8.0) -> Image.Image:
    # Auto-fix contrast so yellow/lime tags ALWAYS have crisp dark text!
    if is_light_color(bg_hex) and is_light_color(fg_hex):
        fg_hex = "#1A1A22"
    font = load_ui_font(34, bold=True)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 26, 16
    w, h = min(max_w + 80, tw + 2 * pad_x), th + 2 * pad_y
    tag = Image.new("RGBA", (w + 12, h + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(tag)
    d.rounded_rectangle([2, 2, w + 10, h + 10], radius=12, fill=(255, 255, 255, 255))
    d.rounded_rectangle([6, 6, w + 6, h + 6], radius=9, fill=hex_to_rgb(bg_hex) + (255,))
    d.text((6 + pad_x - bbox[0], 6 + pad_y - bbox[1]), text, fill=hex_to_rgb(fg_hex) + (255,), font=font)
    return tag.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)


def draw_glow_cat_ears_overlay(canvas: Image.Image, head_bbox: Tuple[int, int, int, int]):
    x0, y0, x1, y1 = head_bbox
    hw, hh = x1 - x0, y1 - y0
    ear_w, ear_h = int(hw * 0.24), int(hh * 0.16)
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    crisp = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd, cd = ImageDraw.Draw(glow), ImageDraw.Draw(crisp)
    lx, ly = x0 + int(hw * 0.18), y0 + int(hh * 0.08)
    rx, ry = x1 - int(hw * 0.18), y0 + int(hh * 0.08)
    for pts in (
        [(lx, ly + ear_h), (lx + int(ear_w * 0.15), ly - int(ear_h * 0.35)), (lx + ear_w, ly + int(ear_h * 0.45))],
        [(rx, ry + ear_h), (rx - int(ear_w * 0.15), ry - int(ear_h * 0.35)), (rx - ear_w, ry + int(ear_h * 0.45))],
    ):
        gd.polygon(pts, outline=(255, 255, 255, 255), width=14)
        cd.polygon(pts, outline=(255, 255, 255, 255), width=6)
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(9)))
    canvas.alpha_composite(crisp)


def draw_whiskers_overlay(canvas: Image.Image, head_bbox: Tuple[int, int, int, int]):
    x0, y0, x1, y1 = head_bbox
    hw, hh = x1 - x0, y1 - y0
    cy, w_len = y0 + int(hh * 0.64), int(hw * 0.14)
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    crisp = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd, cd = ImageDraw.Draw(glow), ImageDraw.Draw(crisp)
    for p0, p1 in [
        ((x0 + int(hw * 0.18), cy - 8), (x0 + int(hw * 0.18) - w_len, cy - 16)),
        ((x0 + int(hw * 0.18), cy + 10), (x0 + int(hw * 0.18) - w_len, cy + 18)),
        ((x1 - int(hw * 0.18), cy - 8), (x1 - int(hw * 0.18) + w_len, cy - 16)),
        ((x1 - int(hw * 0.18), cy + 10), (x1 - int(hw * 0.18) + w_len, cy + 18)),
    ]:
        gd.line([p0, p1], fill=(255, 255, 255, 230), width=10)
        cd.line([p0, p1], fill=(255, 255, 255, 255), width=4)
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)))
    canvas.alpha_composite(crisp)


def build_deco_sprite(name: str, px: int, recipe: Dict) -> Optional[Image.Image]:
    c1, c2 = recipe["bg_colors"][1], recipe["bg_colors"][2]
    if name == "sparkle_star":
        return draw_deco_sparkle_star(px, fill_hex=c1, outline_hex="#FFFFFF")
    if name == "four_sparkle":
        return draw_deco_four_sparkle(px, fill_hex="#FFE600", outline_hex=recipe["outline"])
    if name == "ribbon_bow":
        return draw_deco_ribbon_bow(px, fill_hex="#FF2E93")
    if name == "mini_wings":
        return draw_deco_mini_wings(px)
    if name == "wavy_squiggle":
        return draw_deco_wavy_squiggle(px, color_hex=recipe["outline"])
    if name == "glow_star":
        return draw_deco_glow_star(px, color_hex=c2)
    if name == "burst_star":
        return draw_deco_burst_star(px, fill_hex="#FFE600", outline_hex=recipe["outline"])
    if name == "anger_mark":
        return draw_deco_anger_mark(px)
    if name == "pop_question":
        return draw_deco_pop_question(px, fill_hex="#FF2E93", outline_hex="#FFFFFF")
    if name == "comic_bang":
        return draw_deco_comic_bang(px, fill_hex="#FFE600", outline_hex="#FF2E93")
    if name == "spiral":
        return draw_deco_spiral(px, color_hex=c2, outline_hex="#FFFFFF")
    if name == "pixel_heart":
        return draw_deco_pixel_heart(px, fill_hex="#FFFFFF", outline_hex="#FF2E93")
    if name == "pixel_cursor":
        return draw_deco_pixel_cursor(px)
    if name == "music_note":
        return draw_deco_music_note(px, color_hex=recipe["outline"])
    if name == "lightning":
        return draw_deco_lightning(px, fill_hex="#FFE600", outline_hex="#FF2E93")
    if name == "sweat_drop":
        return draw_deco_sweat_drop(px)
    if name == "sprout":
        return draw_deco_sprout(px)
    if name == "flower":
        return draw_deco_flower(px, petal_hex="#FFE600", center_hex="#FF3EA5")
    if name == "doodle_triangles":
        return draw_deco_doodle_triangles(px, color_hex="#FFE600")
    return None


def wrap_with_neon_outline(
    fg_rgba: Image.Image,
    outline_hex: str,
    border_px: int,
    bridge_px: int = 34,
    white_rim_px: int = 5,
) -> Image.Image:
    pad = border_px + bridge_px + white_rim_px + 14
    cw, ch = fg_rgba.width + 2 * pad, fg_rgba.height + 2 * pad
    padded = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    padded.paste(fg_rgba, (pad, pad))

    alpha_arr = np.array(padded.getchannel("A"), dtype=np.float32)
    smooth_a = gaussian_filter(alpha_arr, sigma=1.6)
    binary_fg = smooth_a > 105

    dist_out = distance_transform_edt(~binary_fg)
    inflated = dist_out <= (border_px + bridge_px)
    dist_in = distance_transform_edt(inflated)

    color_mask = np.clip((dist_in - bridge_px) / 1.8 + 0.5, 0.0, 1.0)
    color_alpha = (color_mask * 255).astype(np.uint8)

    result = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    if white_rim_px > 0:
        rim_mask = np.clip((dist_in - (bridge_px - white_rim_px)) / 1.8 + 0.5, 0.0, 1.0)
        rim_alpha = (rim_mask * 255).astype(np.uint8)
        rim_layer = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
        rim_layer.putalpha(Image.fromarray(rim_alpha))
        result.alpha_composite(rim_layer)

    border_layer = Image.new("RGBA", (cw, ch), hex_to_rgb(outline_hex) + (255,))
    border_layer.putalpha(Image.fromarray(color_alpha))
    result.alpha_composite(border_layer)
    result.alpha_composite(padded)

    bbox = result.getbbox()
    return result.crop(bbox) if bbox else result


# ---------------------------------------------------------------------------
# Mode A: Maximalist Rectangular Dopamine Tile
# ---------------------------------------------------------------------------

def make_dopamine_rect_tile(
    vivid_cutout: Image.Image,
    recipe: Dict,
    tile_size: int = 800,
    custom_text: Optional[str] = None,
    no_text: bool = False,
) -> Image.Image:
    bg = render_layered_dopamine_bg(recipe, size=tile_size)

    inner_max = int(tile_size * 0.66)
    scale = min(inner_max / vivid_cutout.width, inner_max / vivid_cutout.height)
    nw, nh = max(1, int(vivid_cutout.width * scale)), max(1, int(vivid_cutout.height * scale))
    resized = vivid_cutout.resize((nw, nh), Image.Resampling.LANCZOS)

    outlined = wrap_with_neon_outline(
        resized,
        outline_hex=recipe["outline"],
        border_px=max(10, int(tile_size * 0.022)),
        bridge_px=max(16, int(tile_size * 0.055)),
        white_rim_px=0,
    )

    ox = (tile_size - outlined.width) // 2
    oy = (tile_size - outlined.height) // 2
    bg.alpha_composite(outlined, (ox, oy))
    head_bbox = (ox, oy, ox + outlined.width, oy + outlined.height)

    # 5 varied-scale safe perimeter slots for rich maximalist energy!
    safe_slots = [
        (0.14, 0.15, 0.20),  # top-left large
        (0.86, 0.15, 0.19),  # top-right large
        (0.88, 0.50, 0.15),  # mid-right medium
        (0.12, 0.54, 0.15),  # mid-left medium
        (0.85, 0.84, 0.19),  # bottom-right large
    ]
    slot_idx = 0

    for deco in recipe.get("decos", []):
        if deco == "glow_cat_ears":
            draw_glow_cat_ears_overlay(bg, head_bbox)
            continue
        if deco == "whiskers":
            draw_whiskers_overlay(bg, head_bbox)
            continue
        sx, sy, sz_ratio = safe_slots[slot_idx % len(safe_slots)]
        slot_idx += 1
        sprite = build_deco_sprite(deco, px=int(tile_size * sz_ratio), recipe=recipe)
        if sprite is None:
            continue
        px0 = max(10, min(tile_size - sprite.width - 10, int(tile_size * sx - sprite.width / 2)))
        py0 = max(10, min(tile_size - sprite.height - 10, int(tile_size * sy - sprite.height / 2)))
        bg.alpha_composite(sprite, (px0, py0))

    if not no_text:
        label_text = custom_text if custom_text else recipe["default_tag"]
        style = recipe.get("text_badge_style", "comic3d")
        tbg, tfg = recipe["tag_colors"]
        if style == "comic3d":
            badge = draw_comic3d_text(label_text, fill_hex="#FFE600", stroke_hex=recipe["bg_colors"][1], font_size=48, angle=-7.0)
        elif style == "cloud":
            badge = draw_cloud_text_badge(label_text, accent_hex=recipe["bg_colors"][2], font_size=32)
        else:
            badge = draw_deco_text_tag(label_text, bg_hex=tbg, fg_hex=tfg, max_w=int(tile_size * 0.44))

        if badge.width > int(tile_size * 0.58):
            r = (tile_size * 0.58) / badge.width
            badge = badge.resize((int(badge.width * r), int(badge.height * r)), Image.Resampling.LANCZOS)
        bg.alpha_composite(badge, (int(tile_size * 0.04), tile_size - badge.height - int(tile_size * 0.035)))
    return bg


# ---------------------------------------------------------------------------
# Mode B: Maximalist Die-Cut Dopamine Sticker (Protruding Shapes + 3D Text + Rich Decos!)
# ---------------------------------------------------------------------------

def _draw_protruding_backing(canvas: Image.Image, kind: str, cx: int, cy: int, rad: int, fill_hex: str, accent_hex: str):
    d = ImageDraw.Draw(canvas)
    f_col = hex_to_rgb(fill_hex) + (255,)
    a_col = hex_to_rgb(accent_hex) + (255,)
    if kind == "protrude_burst":
        d.polygon(_star_points(cx, cy, rad * 1.15, rad * 0.52, n=9, angle_deg=17), fill=a_col)
        d.polygon(_star_points(cx, cy, rad * 0.92, rad * 0.38, n=9, angle_deg=17), fill=f_col)
    elif kind == "protrude_star":
        d.polygon(_star_points(cx, cy, rad * 1.12, rad * 0.48, n=5, angle_deg=-22), fill=a_col)
        d.polygon(_star_points(cx, cy, rad * 0.88, rad * 0.36, n=5, angle_deg=-22), fill=f_col)
    elif kind == "protrude_zigzag":
        d.polygon(_star_points(cx, cy, rad * 1.18, rad * 0.64, n=13, angle_deg=9), fill=f_col)
    else:
        # Protruding chunky circle/burst with dots
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=f_col)
        d.ellipse([cx - rad * 0.65, cy - rad * 0.65, cx + rad * 0.65, cy + rad * 0.65], fill=a_col)


def make_dopamine_diecut_sticker(
    vivid_cutout: Image.Image,
    recipe: Dict,
    sticker_size: int = 800,
    custom_text: Optional[str] = None,
    no_text: bool = False,
) -> Image.Image:
    inner_max = int(sticker_size * 0.64)
    scale = min(inner_max / vivid_cutout.width, inner_max / vivid_cutout.height)
    nw, nh = max(1, int(vivid_cutout.width * scale)), max(1, int(vivid_cutout.height * scale))
    resized = vivid_cutout.resize((nw, nh), Image.Resampling.LANCZOS)

    margin = int(sticker_size * 0.22)
    cw, ch = nw + 2 * margin, nh + 2 * margin
    assembled = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    # 1. PROTRUDING GEOMETRIC BACKING SHAPES behind portrait (creates exciting spiky star/burst silhouette!)
    backings = recipe.get("diecut_backings", ["protrude_burst", "protrude_star"])
    back_positions = [
        (margin + int(nw * 0.12), margin + int(nh * 0.72), int(sticker_size * 0.21), recipe["bg_colors"][0], recipe["bg_colors"][2]),
        (margin + int(nw * 0.90), margin + int(nh * 0.30), int(sticker_size * 0.20), recipe["bg_colors"][2], "#FFE600"),
    ]
    for kind, (bx, by, brad, c_fill, c_acc) in zip(backings, back_positions):
        _draw_protruding_backing(assembled, kind, bx, by, brad, c_fill, c_acc)

    # 2. Portrait on top of protruding shapes
    assembled.alpha_composite(resized, (margin, margin))

    # 3. 4 multi-scale Y2K micro-decos hugging the edges (rich, lively, NEVER blocking central face!)
    edge_anchors = [
        (margin + int(nw * 0.90), margin + int(nh * 0.18), 0.19),
        (margin + int(nw * 0.08), margin + int(nh * 0.26), 0.16),
        (margin + int(nw * 0.08), margin + int(nh * 0.76), 0.18),
        (margin + int(nw * 0.92), margin + int(nh * 0.76), 0.18),
    ]
    for deco, (ax, ay, sz_r) in zip(recipe.get("diecut_decos", [])[:4], edge_anchors):
        sprite = build_deco_sprite(deco, px=int(sticker_size * sz_r), recipe=recipe)
        if sprite is None:
            continue
        px0 = max(4, min(cw - sprite.width - 4, ax - sprite.width // 2))
        py0 = max(4, min(ch - sprite.height - 4, ay - sprite.height // 2))
        assembled.alpha_composite(sprite, (px0, py0))

    # 4. Bold 3D Comic Pop Typography (skipped if --no-text)
    if not no_text:
        label_text = custom_text if custom_text else recipe["default_tag"].split()[0]
        pop_txt = draw_comic3d_text(label_text, fill_hex="#FFE600", stroke_hex=recipe["bg_colors"][2], font_size=50, angle=-8.0)
        if pop_txt.width > int(cw * 0.84):
            r = (cw * 0.84) / pop_txt.width
            pop_txt = pop_txt.resize((int(pop_txt.width * r), int(pop_txt.height * r)), Image.Resampling.LANCZOS)
        tx = (cw - pop_txt.width) // 2
        ty = min(ch - pop_txt.height - 6, margin + nh - int(pop_txt.height * 0.32))
        assembled.alpha_composite(pop_txt, (tx, ty))

    bbox = assembled.getbbox()
    if bbox:
        assembled = assembled.crop(bbox)

    # Tighter bridge_px (0.045) preserves the spiky star/burst silhouette points!
    return wrap_with_neon_outline(
        assembled,
        outline_hex=recipe["outline"],
        border_px=max(14, int(sticker_size * 0.032)),
        bridge_px=max(14, int(sticker_size * 0.045)),
        white_rim_px=max(4, int(sticker_size * 0.008)),
    )


def main():
    parser = argparse.ArgumentParser(description="Idol Sticker Studio — Maximalist High-Saturation Dopamine Generator")
    parser.add_argument("--input", "-i", required=True, help="Input portrait image path")
    parser.add_argument("--output-dir", "-o", required=True, help="Output directory")
    parser.add_argument("--shape", choices=["rect", "diecut"], default="rect")
    parser.add_argument("--count", "-n", type=int, default=9, help="Number of stickers to generate (default: 9)")
    parser.add_argument("--seed", type=int, default=2026, help="Random recombination seed for fresh layouts")
    parser.add_argument("--mood", default="rainbow", help="Color mood: rainbow, sweet, fruity, or fandom color (pink/blue/purple/yellow/green/red/orange/#HEX)")
    parser.add_argument("--density", choices=["maximal", "clean"], default="maximal", help="Decoration density: maximal (花里胡哨) or clean (清爽聚焦)")
    parser.add_argument("--deco-vibe", choices=["mix", "cute", "comic"], default="mix", help="Decoration style: mix (全混搭), cute (甜萌系), comic (鬼马潮酷系)")
    parser.add_argument("--text", default=None, help="Optional custom text / idol name on sticker")
    parser.add_argument("--no-text", action="store_true", help="Disable all text labels on stickers")
    parser.add_argument("--head-only", action="store_true", help="Semantic head-only cutout")
    parser.add_argument("--head-ratio", type=float, default=None)
    parser.add_argument("--skip-rembg", action="store_true")
    parser.add_argument("--size", type=int, default=800)
    args = parser.parse_args()

    recipes = build_composable_recipes(
        count=args.count,
        seed=args.seed,
        head_only=args.head_only,
        mood=args.mood,
        density=args.density,
        deco_vibe=args.deco_vibe,
    )
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    src_img = Image.open(args.input).convert("RGBA")
    if args.skip_rembg:
        cutout = src_img
    else:
        print("Removing background" + (" (semantic head-only)..." if args.head_only else "..."))
        cutout = remove_background(src_img, head_only=args.head_only)

    cutout = crop_to_alpha(cutout, head_ratio=args.head_ratio)
    cutout_path = out_dir / "00_cutout.png"
    cutout.save(cutout_path)

    vivid = enhance_vivid_portrait(cutout)
    rendered: List[Image.Image] = []
    saved_files: List[str] = []

    for rec in recipes:
        if args.shape == "rect":
            img = make_dopamine_rect_tile(vivid, rec, tile_size=args.size, custom_text=args.text, no_text=args.no_text)
            fname = f"dopamine_rect_{rec['id']}_{rec['slug']}.png"
        else:
            img = make_dopamine_diecut_sticker(vivid, rec, sticker_size=args.size, custom_text=args.text, no_text=args.no_text)
            fname = f"dopamine_diecut_{rec['id']}_{rec['slug']}.png"

        fpath = out_dir / fname
        img.save(fpath)
        rendered.append(img)
        saved_files.append(str(fpath))

    composite_path = None
    if len(rendered) > 1:
        cols = 3 if len(rendered) in (3, 6, 9) else min(4, len(rendered))
        comp = compose_sticker_sheet(rendered, cols=cols, cell_size=680, padding=48)
        composite_path = out_dir / f"composite_dopamine_{args.shape}.png"
        comp.save(composite_path)

    info = {
        "style": "dopamine",
        "shape": args.shape,
        "count": len(rendered),
        "recipes": [r["name"] for r in recipes],
        "cutout": str(cutout_path),
        "stickers": saved_files,
        "composite": str(composite_path) if composite_path else None,
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
