#!/usr/bin/env python3
"""
Idol Sticker Studio — Retro Pop Duotone Engine (retro-pop)

Supports:
- Automatic portrait background removal (rembg)
- Auto-leveled Duotone (Risograph / Pop Art) color mapping
- Authentic Halftone dot matrix (Fig 1 style) or Film Grain (Fig 2 style)
- Rectangular shape (single tile or vertical multi-palette strip)
- Die-cut head-contour shape (smooth colored border + optional white cut rim + printable sheet)
"""

import argparse
import colorsys
import json
import math
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from scipy.ndimage import binary_dilation, binary_opening, distance_transform_edt, gaussian_filter, label
from skimage.morphology import convex_hull_image

SKILL_DIR = Path(__file__).resolve().parent.parent
PALETTE_FILE = SKILL_DIR / "palettes" / "retro_pop.json"


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def load_palettes() -> Dict:
    with open(PALETTE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def generate_harmonic_palettes(
    style_group: str,
    extra_needed: int,
    start_index: int = 1,
) -> List[Dict]:
    """
    Procedurally generate additional harmonious Risograph duotone palettes
    when the user asks for more variants (--count N) than curated presets.
    Enforces the dark-ink / bright-highlight luminance contrast rule.
    """
    generated: List[Dict] = []
    golden_step = 0.381966  # golden ratio conjugate for maximally distinct hues
    base_hue = 0.07

    for i in range(extra_needed):
        h_dark = (base_hue + (i + 1) * golden_step) % 1.0
        if style_group == "pop-contrast":
            # Complementary / split-complementary contrast (140°–215° hue jump)
            shift = 0.42 if (i % 2 == 0) else 0.56
            h_light = (h_dark + shift) % 1.0
            s_dark, l_dark = 0.78, 0.30
            s_light, l_light = 0.88, 0.80
            label_prefix = "撞色扩展"
        elif style_group == "candy-pop":
            # Analogous / vibrant candy
            h_light = (h_dark + 0.10) % 1.0
            s_dark, l_dark = 0.75, 0.34
            s_light, l_light = 0.86, 0.82
            label_prefix = "糖果扩展"
        else:
            # Soft film
            h_light = (h_dark + 0.06) % 1.0
            s_dark, l_dark = 0.62, 0.30
            s_light, l_light = 0.55, 0.88
            label_prefix = "胶片扩展"

        dr, dg, db = colorsys.hls_to_rgb(h_dark, l_dark, s_dark)
        lr, lg, lb = colorsys.hls_to_rgb(h_light, l_light, s_light)
        dark_hex = rgb_to_hex((int(dr * 255), int(dg * 255), int(db * 255)))
        light_hex = rgb_to_hex((int(lr * 255), int(lg * 255), int(lb * 255)))

        idx_num = start_index + i
        generated.append(
            {
                "id": f"X{idx_num:02d}",
                "slug": f"auto-{style_group}-{idx_num:02d}",
                "name": f"{label_prefix}{idx_num}",
                "group": style_group,
                "dark": dark_hex,
                "light": light_hex,
                "desc": f"自动和谐配色 ({dark_hex} × {light_hex})",
            }
        )
    return generated


def resolve_palette_list(spec: str, data: Dict, count: Optional[int] = None) -> List[Dict]:
    """
    Resolve a group id (pop-contrast/candy-pop/film-soft/all) or comma-separated palette IDs (01,05,07).
    If count is given:
      - trims to count if fewer than resolved
      - procedurally extends with harmonious duotone palettes if count exceeds curated presets!
    """
    spec = spec.strip()
    groups = {g["id"]: g["palettes"] for g in data["groups"]}
    palettes = data["palettes"]
    style_for_auto = spec if spec in groups else "pop-contrast"

    if spec == "sampler12":
        # 3 color formulas × 4 representative palettes each = 12-card first-pass sampler
        ids = []
        for g in data["groups"]:
            ids.extend(g["palettes"][:4])
    elif spec == "all":
        ids = list(palettes.keys())
    elif spec in groups:
        ids = list(groups[spec])
    else:
        ids = []
        for token in spec.split(","):
            t = token.strip()
            if not t:
                continue
            if t in groups:
                ids.extend(groups[t])
            elif t.zfill(2) in palettes:
                ids.append(t.zfill(2))
            else:
                matched = [
                    pid
                    for pid, p in palettes.items()
                    if p["slug"] == t or p["name"] == t
                ]
                if matched:
                    ids.append(matched[0])
                else:
                    raise ValueError(f"Unknown palette or group: '{t}'")
    if not ids:
        raise ValueError("No palettes resolved.")

    resolved = [palettes[pid] for pid in ids]
    if count is not None and count > 0:
        if count <= len(resolved):
            resolved = resolved[:count]
        else:
            extra = generate_harmonic_palettes(
                style_group=style_for_auto,
                extra_needed=count - len(resolved),
                start_index=1,
            )
            resolved.extend(extra)
    return resolved


def clean_cutout_contour(rgba: Image.Image) -> Image.Image:
    """
    Universal post-cutout contour cleanup applied to EVERY portrait (full-body, half-body, or head-only):
    1. Removes thin stray background wires/shadows/wisps via circular morphological opening.
    2. Drops detached floating specks (keeps main subject component).
    3. Gently smooths & tightens semi-transparent halo fringes so edges flow cleanly.
    """
    arr_a = np.array(rgba.getchannel("A"), dtype=np.float32)
    ys, xs = np.where(arr_a > 40)
    if len(xs) == 0 or len(ys) == 0:
        return rgba

    fg_span = max(int(xs.max() - xs.min()), int(ys.max() - ys.min()))
    # Circular structuring element sized gently (~1.2% of subject span, clamped 3..7 px)
    r = max(3, min(7, int(fg_span * 0.012)))
    yy, xx = np.ogrid[-r : r + 1, -r : r + 1]
    disk = (xx * xx + yy * yy) <= (r * r)

    # Opening deletes thin stray cables/shadows sticking out of trousers/hats while preserving solid silhouette
    fg_bin = arr_a > 80
    opened = binary_opening(fg_bin, structure=disk)

    # Keep only the main connected component
    labeled, n = label(opened)
    if n > 0:
        sizes = [(int((labeled == i).sum()), i) for i in range(1, n + 1)]
        _, main_id = max(sizes)
        main_mask = labeled == main_id
    else:
        main_mask = fg_bin

    # Softly re-expand by 1.5px and blend with original alpha so anti-aliasing stays smooth & natural
    dist_out = distance_transform_edt(~main_mask)
    keep_zone = np.clip(1.0 - (dist_out - 1.5) / 2.2, 0.0, 1.0)
    cleaned_a = arr_a * keep_zone
    # Smooth & tighten faint hazy halos
    cleaned_a = gaussian_filter(cleaned_a, sigma=1.0)
    cleaned_a = np.clip((cleaned_a - 35.0) / (205.0 - 35.0) * 255.0, 0, 255).astype(np.uint8)

    out = rgba.copy()
    out.putalpha(Image.fromarray(cleaned_a))
    return out


def remove_background(img: Image.Image, head_only: bool = False) -> Image.Image:
    """
    Remove background using rembg.
    If head_only=True, uses semantic clothing segmentation (u2net_cloth_seg) to cleanly
    strip away clothes/shoulders/jackets/scarves along the real head, hair, ear & jawline contour!
    """
    from rembg import new_session, remove

    rgba = img.convert("RGBA")
    if not head_only:
        return clean_cutout_contour(remove(rgba).convert("RGBA"))

    s_person = new_session("u2net")
    s_human = new_session("u2net_human_seg")
    s_cloth = new_session("u2net_cloth_seg")

    m_person = np.array(remove(rgba, session=s_person, only_mask=True))
    if m_person.ndim == 3:
        m_person = m_person[..., 0]

    m_human = np.array(remove(rgba, session=s_human, only_mask=True))
    if m_human.ndim == 3:
        m_human = m_human[..., 0]

    # Intersect general saliency (sharp hair/hat edges) with human-only seg (drops boxes/props!)
    m_base = np.minimum(m_person, m_human)

    m_cloth_raw = np.array(remove(rgba, session=s_cloth, only_mask=True))
    if m_cloth_raw.ndim == 3:
        m_cloth_raw = m_cloth_raw[..., 0]

    h, w = rgba.height, rgba.width
    if m_cloth_raw.shape[0] == 3 * h:
        cloth_union = np.maximum(
            np.maximum(m_cloth_raw[0:h, :], m_cloth_raw[h : 2 * h, :]),
            m_cloth_raw[2 * h : 3 * h, :],
        )
    else:
        cloth_union = m_cloth_raw

    # Dilate clothing mask slightly to remove dark collar fringes, then softly feather subtraction
    cloth_bin = binary_dilation(cloth_union > 60, iterations=4)
    cloth_soft = gaussian_filter(cloth_bin.astype(np.float32), sigma=1.2)
    head_alpha = np.clip(m_base.astype(np.float32) * (1.0 - cloth_soft), 0, 255)

    # Keep only the head connected component (large & near top, automatically drops hands/arms)
    labeled, n = label(head_alpha > 40)
    best_label, best_score = 0, -1.0
    for cid in range(1, n + 1):
        ys, xs = np.where(labeled == cid)
        area = len(ys)
        if area < 500:
            continue
        mean_y = float(ys.mean()) / max(h, 1)
        score = area * (1.25 - mean_y)
        if score > best_score:
            best_score = score
            best_label = cid

    if best_label > 0:
        # Intersect the head's convex hull with the original person mask (m_base):
        # - Outer hair/ear/head contours stay 100% exact (m_base is 0 outside the person)
        # - Any concave bite carved by a scarf/collar between hair tips and chin/neck
        #   is automatically filled smoothly with the real pixels from the photo!
        head_bin = labeled == best_label
        hull = convex_hull_image(head_bin)
        hull_soft = gaussian_filter(hull.astype(np.float32), sigma=1.2)
        final_alpha = np.clip(m_base.astype(np.float32) * hull_soft, 0, 255).astype(np.uint8)
    else:
        final_alpha = m_base.astype(np.uint8)

    out = rgba.copy()
    out.putalpha(Image.fromarray(final_alpha))
    return clean_cutout_contour(out)


def crop_to_alpha(
    img: Image.Image,
    head_ratio: Optional[float] = None,
    pad_ratio: float = 0.04,
) -> Image.Image:
    """Trim transparent margins; optionally keep top head_ratio (0.0-1.0) if user wants to keep collar/scarf strip."""
    rgba = img.convert("RGBA")
    alpha = np.array(rgba.getchannel("A"), dtype=np.float32)
    ys, xs = np.where(alpha > 20)
    if len(xs) == 0 or len(ys) == 0:
        return rgba

    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1

    if head_ratio is not None and 0.1 < head_ratio < 1.0:
        new_h = int((y1 - y0) * head_ratio)
        y1 = min(y1, y0 + new_h)
        sub_alpha = alpha[y0:y1, x0:x1]
        _, sxs = np.where(sub_alpha > 20)
        if len(sxs) > 0:
            x1 = x0 + int(sxs.max()) + 1
            x0 = x0 + int(sxs.min())

    w, h = x1 - x0, y1 - y0
    pad = int(max(w, h) * pad_ratio)
    cx0 = max(0, x0 - pad)
    cy0 = max(0, y0 - pad)
    cx1 = min(rgba.width, x1 + pad)
    cy1 = min(rgba.height, y1 + pad)
    return rgba.crop((cx0, cy0, cx1, cy1))


def compute_normalized_luminance(rgba: Image.Image, contrast: float = 1.15) -> np.ndarray:
    """Return normalized luminance [0, 1] auto-leveled on opaque pixels so faces stay bright and crisp."""
    arr = np.array(rgba, dtype=np.float32)
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0

    mask = a > 30
    if np.any(mask):
        lo = float(np.percentile(lum[mask], 3))
        hi = float(np.percentile(lum[mask], 97))
        if hi - lo > 0.05:
            lum = (lum - lo) / (hi - lo)
    lum = np.clip(lum, 0.0, 1.0)

    # Gentle S-curve for pop-art punch while keeping midtone skin clear
    if contrast != 1.0:
        lum = np.clip((lum - 0.5) * contrast + 0.5, 0.0, 1.0)
    # Slight lift in highlights so skin looks luminous
    lum = np.power(lum, 0.92)
    return np.clip(lum, 0.0, 1.0)


def apply_halftone(lum: np.ndarray, dot_size: int = 8) -> np.ndarray:
    """
    Create classic Risograph / Pop-Art halftone screen pattern.
    Returns a blending factor in [0, 1] (0 = dark ink, 1 = light ink).
    """
    h, w = lum.shape
    # Slight blur to average luminance per dot cell
    smooth = gaussian_filter(lum, sigma=dot_size * 0.25)

    # Build periodic dot grid
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Center of each cell in [0, dot_size)
    cx = ((xx % dot_size) / dot_size) - 0.5
    cy = ((yy % dot_size) / dot_size) - 0.5
    dist = np.sqrt(cx * cx + cy * cy)  # 0 at center, ~0.707 at corners

    # Darkness drives dot radius: darker areas -> larger ink dots
    darkness = 1.0 - smooth
    radius = np.sqrt(np.clip(darkness, 0.0, 1.0)) * 0.68

    # Soft anti-aliased edge for authentic ink bleed
    edge = 0.08
    dot_mask = np.clip((dist - radius) / edge + 0.5, 0.0, 1.0)

    # Blend 65% halftone dots + 35% continuous tone so facial features remain super clear
    return np.clip(dot_mask * 0.62 + lum * 0.38, 0.0, 1.0)


def apply_grain(lum: np.ndarray, strength: float = 0.055, seed: int = 42) -> np.ndarray:
    """Add subtle vintage film grain."""
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, strength, size=lum.shape).astype(np.float32)
    return np.clip(lum + noise, 0.0, 1.0)


def render_duotone(
    cutout_rgba: Image.Image,
    dark_hex: str,
    light_hex: str,
    texture: str = "halftone",
    dot_size: int = 7,
) -> Image.Image:
    """Map cutout portrait to duotone RGB while preserving original alpha."""
    lum = compute_normalized_luminance(cutout_rgba)

    if texture == "halftone":
        t = apply_halftone(lum, dot_size=dot_size)
    elif texture == "grain":
        t = apply_grain(lum, strength=0.05)
    else:
        t = lum

    dark_rgb = np.array(hex_to_rgb(dark_hex), dtype=np.float32)
    light_rgb = np.array(hex_to_rgb(light_hex), dtype=np.float32)

    out_rgb = dark_rgb * (1.0 - t[..., None]) + light_rgb * t[..., None]
    out_rgb = np.clip(out_rgb, 0, 255).astype(np.uint8)

    alpha = np.array(cutout_rgba.getchannel("A"), dtype=np.uint8)
    out = np.dstack([out_rgb, alpha])
    return Image.fromarray(out, mode="RGBA")


def make_rect_tile(
    cutout_rgba: Image.Image,
    palette: Dict,
    tile_size: int = 800,
    texture: str = "halftone",
    margin_ratio: float = 0.08,
) -> Image.Image:
    """Render Fig 1 style square tile: light-colored background + centered duotone portrait."""
    inner_max = int(tile_size * (1.0 - 2 * margin_ratio))
    scale = min(inner_max / cutout_rgba.width, inner_max / cutout_rgba.height)
    new_w = max(1, int(cutout_rgba.width * scale))
    new_h = max(1, int(cutout_rgba.height * scale))
    resized = cutout_rgba.resize((new_w, new_h), Image.Resampling.LANCZOS)

    dot_size = max(5, int(tile_size / 115))
    duotone = render_duotone(
        resized,
        dark_hex=palette["dark"],
        light_hex=palette["light"],
        texture=texture,
        dot_size=dot_size,
    )

    bg = Image.new("RGBA", (tile_size, tile_size), hex_to_rgb(palette["light"]) + (255,))
    ox = (tile_size - new_w) // 2
    oy = (tile_size - new_h) // 2
    bg.alpha_composite(duotone, (ox, oy))
    return bg


def make_diecut_sticker(
    cutout_rgba: Image.Image,
    palette: Dict,
    sticker_size: int = 900,
    texture: str = "grain",
    border_ratio: float = 0.055,
    outer_white_rim: bool = True,
) -> Image.Image:
    """Render Fig 2 style die-cut head sticker: duotone portrait + smooth colored contour border."""
    border_px = max(10, int(sticker_size * 0.045))
    bridge_px = max(24, int(sticker_size * 0.14))
    rim_px = max(4, int(sticker_size * 0.010)) if outer_white_rim else 0
    total_pad = border_px + bridge_px + rim_px + 16

    # Keep portrait size constant regardless of bridge_px padding (excess pad is trimmed at the end)
    inner_max = int(sticker_size * 0.82)
    scale = min(inner_max / cutout_rgba.width, inner_max / cutout_rgba.height)
    new_w = max(1, int(cutout_rgba.width * scale))
    new_h = max(1, int(cutout_rgba.height * scale))
    resized = cutout_rgba.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Place centered on transparent canvas
    canvas_w = new_w + 2 * total_pad
    canvas_h = new_h + 2 * total_pad
    padded = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    padded.paste(resized, (total_pad, total_pad))

    dot_size = max(5, int(sticker_size / 120))
    duotone = render_duotone(
        padded,
        dark_hex=palette["dark"],
        light_hex=palette["light"],
        texture=texture,
        dot_size=dot_size,
    )

    # Smooth contour dilation + rolling-ball morphological closing to bridge sharp concave notches
    # Tighten threshold slightly (alpha > 120) and lightly smooth silhouette so hazy halos from
    # cluttered backgrounds / nearby foreground props never create bumpy bulges on the die-cut edge!
    alpha_arr = np.array(padded.getchannel("A"), dtype=np.float32)
    smooth_alpha = gaussian_filter(alpha_arr, sigma=2.5)
    binary_fg = smooth_alpha > 120

    # Step 1: Inflate by (border_px + bridge_px) to bridge narrow inward notches
    dist_out = distance_transform_edt(~binary_fg)
    inflated = dist_out <= (border_px + bridge_px)
    # Step 2: Erode back by bridge_px (exact Euclidean distance transform = smooth rolling-ball closing!)
    dist_in = distance_transform_edt(inflated)
    # Signed distance to the smooth closed border contour (0 at contour, >0 inside, <0 outside)
    # Wait: for outer white rim, we just shift the threshold slightly outward by rim_px
    color_mask = np.clip((dist_in - bridge_px) / 1.8 + 0.5, 0.0, 1.0)
    color_alpha = (color_mask * 255).astype(np.uint8)
    light_rgb = hex_to_rgb(palette["light"])

    result = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    if outer_white_rim and rim_px > 0:
        rim_mask = np.clip((dist_in - (bridge_px - rim_px)) / 1.8 + 0.5, 0.0, 1.0)
        rim_alpha = (rim_mask * 255).astype(np.uint8)
        rim_layer = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
        rim_layer.putalpha(Image.fromarray(rim_alpha, mode="L"))
        result.alpha_composite(rim_layer)

    border_layer = Image.new("RGBA", (canvas_w, canvas_h), light_rgb + (255,))
    border_layer.putalpha(Image.fromarray(color_alpha, mode="L"))
    result.alpha_composite(border_layer)

    # Composite duotone portrait on top
    result.alpha_composite(duotone)

    # Trim excess transparent margin cleanly
    bbox = result.getbbox()
    if bbox:
        result = result.crop(bbox)
    return result


def compose_vertical_strip(tiles: List[Image.Image], gap: int = 0) -> Image.Image:
    """Stack square tiles vertically like Fig 1."""
    w = max(t.width for t in tiles)
    h = sum(t.height for t in tiles) + gap * max(0, len(tiles) - 1)
    strip = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    y = 0
    for t in tiles:
        strip.alpha_composite(t, ((w - t.width) // 2, y))
        y += t.height + gap
    return strip


def compose_sticker_sheet(
    stickers: List[Image.Image],
    cols: int = 4,
    cell_size: int = 700,
    padding: int = 60,
    bg_color: Tuple[int, int, int] = (248, 246, 242),
    add_shadow: bool = True,
) -> Image.Image:
    """Arrange multiple stickers onto a clean printable / preview sheet."""
    n = len(stickers)
    cols = min(cols, n)
    rows = math.ceil(n / cols)
    sheet_w = cols * cell_size + (cols + 1) * padding
    sheet_h = rows * cell_size + (rows + 1) * padding
    sheet = Image.new("RGBA", (sheet_w, sheet_h), bg_color + (255,))

    for idx, st in enumerate(stickers):
        r = idx // cols
        c = idx % cols
        scale = min((cell_size * 0.88) / st.width, (cell_size * 0.88) / st.height)
        nw = max(1, int(st.width * scale))
        nh = max(1, int(st.height * scale))
        st_resized = st.resize((nw, nh), Image.Resampling.LANCZOS)

        cx = padding + c * (cell_size + padding) + (cell_size - nw) // 2
        cy = padding + r * (cell_size + padding) + (cell_size - nh) // 2

        if add_shadow:
            alpha = st_resized.getchannel("A")
            shadow = Image.new("RGBA", (nw + 30, nh + 30), (0, 0, 0, 0))
            s_mask = Image.new("L", (nw + 30, nh + 30), 0)
            s_mask.paste(alpha, (15, 15))
            s_mask = s_mask.filter(ImageFilter.GaussianBlur(10))
            s_mask = s_mask.point(lambda p: int(p * 0.22))
            shadow.paste((25, 20, 20), (0, 0), s_mask)
            sheet.alpha_composite(shadow, (cx - 10, cy - 6))

        sheet.alpha_composite(st_resized, (cx, cy))

    return sheet


def load_ui_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc" if bold else "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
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


def make_texture_reference_card(
    cutout_rgba: Image.Image,
    palette: Dict,
    shape: str = "rect",
    size: int = 640,
    outer_white_rim: bool = True,
) -> Image.Image:
    """
    Generate a 3-panel texture comparison reference card using the user's own portrait:
    halftone (复古印刷网点) vs grain (柔润胶片颗粒) vs clean (纯净双色调).
    """
    textures = [
        ("halftone", "1 · 复古印刷网点 (halftone)", "孔版印刷 / 波普点阵复古感"),
        ("grain", "2 · 柔润胶片颗粒 (grain)", "细腻柔润的复古胶片颗粒感"),
        ("clean", "3 · 纯净双色调 (clean)", "顺滑干净、无网点无噪点"),
    ]
    pad = 48
    header_h = 96
    label_h = 84
    card_w = size
    card_h = size + label_h
    total_w = 3 * card_w + 4 * pad
    total_h = header_h + card_h + pad

    canvas = Image.new("RGBA", (total_w, total_h), (248, 246, 242, 255))
    draw = ImageDraw.Draw(canvas)
    f_title = load_ui_font(34, bold=True)
    f_name = load_ui_font(24, bold=True)
    f_desc = load_ui_font(18, bold=False)

    draw.text((pad, 28), "质感实图参考对比 · 直接挑一种最喜欢的质感", fill=(28, 28, 32), font=f_title)

    for idx, (tex_key, title, desc) in enumerate(textures):
        x = pad + idx * (card_w + pad)
        y = header_h
        if shape == "rect":
            sample = make_rect_tile(cutout_rgba, palette, tile_size=size, texture=tex_key)
        else:
            st = make_diecut_sticker(
                cutout_rgba,
                palette,
                sticker_size=size,
                texture=tex_key,
                outer_white_rim=outer_white_rim,
            )
            sample = Image.new("RGBA", (size, size), (240, 238, 234, 255))
            scale = min((size * 0.88) / st.width, (size * 0.88) / st.height)
            st_r = st.resize((max(1, int(st.width * scale)), max(1, int(st.height * scale))), Image.Resampling.LANCZOS)
            sample.alpha_composite(st_r, ((size - st_r.width) // 2, (size - st_r.height) // 2))

        canvas.alpha_composite(sample, (x, y))
        draw.text((x + 4, y + size + 16), title, fill=(28, 28, 32), font=f_name)
        draw.text((x + 4, y + size + 50), desc, fill=(110, 110, 120), font=f_desc)

    return canvas


def main():
    parser = argparse.ArgumentParser(description="Idol Sticker Studio — Retro Pop Duotone Generator")
    parser.add_argument("--input", "-i", required=True, help="Input portrait image path")
    parser.add_argument("--output-dir", "-o", required=True, help="Output directory")
    parser.add_argument(
        "--shape",
        choices=["rect", "diecut"],
        default="rect",
        help="Sticker shape: 'rect' (square / strip like Fig 1) or 'diecut' (head-contour like Fig 2)",
    )
    parser.add_argument(
        "--palettes",
        "-p",
        default="pop-contrast",
        help="Group id (pop-contrast, candy-pop, film-soft, all) or comma-separated IDs (e.g. 01,05,07,08)",
    )
    parser.add_argument(
        "--count",
        "-n",
        type=int,
        default=None,
        help="Desired number of color variants (e.g. 8, 12, 16); auto-generates harmonious extra palettes if exceeding curated presets",
    )
    parser.add_argument(
        "--texture",
        choices=["halftone", "grain", "clean"],
        default=None,
        help="Texture style (default: halftone for rect, grain for diecut)",
    )
    parser.add_argument(
        "--layout",
        choices=["single", "strip", "sheet"],
        default=None,
        help="Composite layout (default: strip for rect with >1 palettes, sheet for diecut with >1 palettes)",
    )
    parser.add_argument(
        "--head-only",
        action="store_true",
        help="Use semantic clothing segmentation (u2net_cloth_seg) to cleanly remove clothes/shoulders and keep ONLY the real head contour",
    )
    parser.add_argument(
        "--head-ratio",
        type=float,
        default=None,
        help="Optional top crop ratio (e.g. 0.45) if you want to keep a scarf/collar strip instead of full clothing removal",
    )
    parser.add_argument(
        "--texture-preview",
        action="store_true",
        help="Also generate a 3-panel texture comparison reference image (halftone vs grain vs clean) on the user's portrait",
    )
    parser.add_argument("--skip-rembg", action="store_true", help="Skip background removal if input is already cutout PNG")
    parser.add_argument("--size", type=int, default=800, help="Sticker pixel size (default: 800)")
    parser.add_argument("--no-white-rim", action="store_true", help="Disable thin outer white rim on die-cut stickers")
    args = parser.parse_args()

    palette_data = load_palettes()
    selected = resolve_palette_list(args.palettes, palette_data, count=args.count)

    texture = args.texture or ("halftone" if args.shape == "rect" else "grain")
    if args.layout is None:
        if len(selected) > 1:
            layout = "strip" if args.shape == "rect" else "sheet"
        else:
            layout = "single"
    else:
        layout = args.layout

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    src_img = Image.open(args.input).convert("RGBA")
    if args.skip_rembg:
        cutout = src_img
    else:
        print("Removing background with rembg" + (" (semantic head-only)..." if args.head_only else "..."))
        cutout = remove_background(src_img, head_only=args.head_only)

    cutout = crop_to_alpha(cutout, head_ratio=args.head_ratio)
    cutout_path = out_dir / "00_cutout.png"
    cutout.save(cutout_path)

    rendered: List[Image.Image] = []
    saved_files: List[str] = []

    for pal in selected:
        if args.shape == "rect":
            img = make_rect_tile(cutout, pal, tile_size=args.size, texture=texture)
            fname = f"rect_{pal['id']}_{pal['slug']}.png"
        else:
            img = make_diecut_sticker(
                cutout,
                pal,
                sticker_size=args.size,
                texture=texture,
                outer_white_rim=not args.no_white_rim,
            )
            fname = f"diecut_{pal['id']}_{pal['slug']}.png"

        fpath = out_dir / fname
        img.save(fpath)
        rendered.append(img)
        saved_files.append(str(fpath))

    composite_path = None
    if layout == "strip" and len(rendered) > 1:
        comp = compose_vertical_strip(rendered, gap=0)
        composite_path = out_dir / f"composite_strip_{args.shape}.png"
        comp.save(composite_path)
    elif layout == "sheet" and len(rendered) > 1:
        cols = 4 if len(rendered) >= 4 else len(rendered)
        comp = compose_sticker_sheet(rendered, cols=cols)
        composite_path = out_dir / f"composite_sheet_{args.shape}.png"
        comp.save(composite_path)

    texture_preview_path = None
    if args.texture_preview:
        ref_pal = selected[0]
        tex_card = make_texture_reference_card(
            cutout,
            palette=ref_pal,
            shape=args.shape,
            size=640,
            outer_white_rim=not args.no_white_rim,
        )
        texture_preview_path = out_dir / f"texture_reference_{args.shape}.png"
        tex_card.save(texture_preview_path)

    result_info = {
        "shape": args.shape,
        "texture": texture,
        "layout": layout,
        "palettes": [f"{p['id']}-{p['name']}" for p in selected],
        "cutout": str(cutout_path),
        "stickers": saved_files,
        "composite": str(composite_path) if composite_path else None,
        "texture_reference": str(texture_preview_path) if texture_preview_path else None,
    }
    print(json.dumps(result_info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
