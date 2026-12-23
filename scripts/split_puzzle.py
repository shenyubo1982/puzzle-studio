#!/usr/bin/env python3
"""
原图拆拼图 · 通用自动化切图与前端研发交付包生成脚本
支持任意原图、任意网格 (cols x rows)、可选「已抽奖」归档态与独立印章、
一键生成 PNG + WebP + SVG + manifest.json + README.md + 离线交互页 + 在线分享单页 HTML + 双 ZIP。
"""

import argparse
import base64
import io
import json
import math
import os
import sys
import zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


def cubic_bezier(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(1, n + 1):
        t = i / n
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def jigsaw_edge_beziers(p_start, p_end, sign, tab_unit):
    x0, y0 = p_start
    x1, y1 = p_end
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    pad = (L - tab_unit) / 2.0

    def pt(u_norm, v_norm):
        along = pad + u_norm * tab_unit
        perp = v_norm * tab_unit * sign
        return (x0 + ux * along + nx * perp, y0 + uy * along + ny * perp)

    segs = []
    if pad > 1e-3:
        a = pt(0.0, 0.0)
        segs.append((p_start, a, a))
    segs.extend([
        (pt(0.22, 0.000), pt(0.32, -0.040), pt(0.37, -0.015)),
        (pt(0.42, 0.010), pt(0.33,  0.085), pt(0.37,  0.145)),
        (pt(0.41, 0.205), pt(0.45,  0.215), pt(0.50,  0.215)),
        (pt(0.55, 0.215), pt(0.59,  0.205), pt(0.63,  0.145)),
        (pt(0.67, 0.085), pt(0.58,  0.010), pt(0.63, -0.015)),
        (pt(0.68, -0.040), pt(0.78,  0.000), pt(1.00,  0.000)),
    ])
    if pad > 1e-3:
        a = pt(1.0, 0.0)
        segs.append((a, p_end, p_end))
    return segs


def reverse_beziers(start_pt, segs):
    pts = [start_pt] + [s[2] for s in segs]
    return [(segs[i][1], segs[i][0], pts[i]) for i in range(len(segs) - 1, -1, -1)]


def generate_balanced_edges(rows: int, cols: int):
    """Generate mathematically balanced interlocking tab/blank signs for any rows x cols grid."""
    if rows == 2 and cols == 3:
        return [[+1, +1], [-1, -1]], [[-1, -1, +1]]
    v_edges = [[(+1 if (r + c) % 2 == 0 else -1) for c in range(cols - 1)] for r in range(rows)]
    h_edges = [[(-1 if (r + c) % 2 == 0 else +1) for c in range(cols)] for r in range(rows - 1)]
    return v_edges, h_edges


def build_piece_path(row, col, rows, cols, cell_w, cell_h, corner_r, tab_unit, v_edges, h_edges):
    x0, y0 = col * cell_w, row * cell_h
    x1, y1 = x0 + cell_w, y0 + cell_h
    tl_r = (row == 0 and col == 0)
    tr_r = (row == 0 and col == cols - 1)
    br_r = (row == rows - 1 and col == cols - 1)
    bl_r = (row == rows - 1 and col == 0)
    k = 0.5522847498 * corner_r

    cmds = []
    start = (x0 + (corner_r if tl_r else 0), y0)

    if row == 0:
        cmds.append(('L', (x1 - (corner_r if tr_r else 0), y0)))
    else:
        for c1, c2, e in jigsaw_edge_beziers((x0, y0), (x1, y0), h_edges[row - 1][col], tab_unit):
            cmds.append(('C', c1, c2, e))

    if tr_r:
        cmds.append(('C', (x1 - corner_r + k, y0), (x1, y0 + corner_r - k), (x1, y0 + corner_r)))

    if col == cols - 1:
        cmds.append(('L', (x1, y1 - (corner_r if br_r else 0))))
    else:
        for c1, c2, e in jigsaw_edge_beziers((x1, y0), (x1, y1), -v_edges[row][col], tab_unit):
            cmds.append(('C', c1, c2, e))

    if br_r:
        cmds.append(('C', (x1, y1 - corner_r + k), (x1 - corner_r + k, y1), (x1 - corner_r, y1)))

    if row == rows - 1:
        cmds.append(('L', (x0 + (corner_r if bl_r else 0), y1)))
    else:
        fwd = jigsaw_edge_beziers((x0, y1), (x1, y1), h_edges[row][col], tab_unit)
        for c1, c2, e in reverse_beziers((x0, y1), fwd):
            cmds.append(('C', c1, c2, e))

    if bl_r:
        cmds.append(('C', (x0 + corner_r - k, y1), (x0, y1 - corner_r + k), (x0, y1 - corner_r)))

    if col == 0:
        cmds.append(('L', (x0, y0 + (corner_r if tl_r else 0))))
    else:
        fwd = jigsaw_edge_beziers((x0, y0), (x0, y1), -v_edges[row][col - 1], tab_unit)
        for c1, c2, e in reverse_beziers((x0, y0), fwd):
            cmds.append(('C', c1, c2, e))

    if tl_r:
        cmds.append(('C', (x0, y0 + corner_r - k), (x0 + corner_r - k, y0), (x0 + corner_r, y0)))

    return start, cmds


def sample_path_polygon(start, cmds, scale=1.0, steps_per_bezier=32):
    pts = [(start[0] * scale, start[1] * scale)]
    cur = start
    for cmd in cmds:
        if cmd[0] == 'L':
            cur = cmd[1]
            pts.append((cur[0] * scale, cur[1] * scale))
        elif cmd[0] == 'C':
            _, c1, c2, end = cmd
            pts.extend([(p[0] * scale, p[1] * scale) for p in cubic_bezier(cur, c1, c2, end, n=steps_per_bezier)])
            cur = end
    return pts


def path_to_svg_d(start, cmds):
    parts = [f"M {start[0]:.2f} {start[1]:.2f}"]
    for cmd in cmds:
        if cmd[0] == 'L':
            parts.append(f"L {cmd[1][0]:.2f} {cmd[1][1]:.2f}")
        elif cmd[0] == 'C':
            _, c1, c2, e = cmd
            parts.append(f"C {c1[0]:.2f} {c1[1]:.2f} {c2[0]:.2f} {c2[1]:.2f} {e[0]:.2f} {e[1]:.2f}")
    parts.append("Z")
    return " ".join(parts)


def zero_transparent_rgb(im: Image.Image) -> Image.Image:
    arr = np.array(im, dtype=np.uint8)
    if arr.ndim == 3 and arr.shape[2] == 4:
        arr[arr[:, :, 3] == 0] = 0
        return Image.fromarray(arr, mode="RGBA")
    return im


def save_dual(im: Image.Image, png_path: Path, webp_path: Path | None = None, webp_q: int = 90):
    cleaned = zero_transparent_rgb(im)
    cleaned.save(png_path, optimize=True, compress_level=9)
    if webp_path is not None:
        cleaned.save(webp_path, format="WEBP", quality=webp_q, method=6)


def hex_to_rgb(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def load_cn_font(size: int, bold: bool = True):
    candidates = [
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2 if bold else 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 1),
        ("/System/Library/Fonts/STHeiti Light.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
        ("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc", 0),
    ]
    for fp, idx in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(fp, size)
                except Exception:
                    pass
    return ImageFont.load_default()


def load_num_font(size: int):
    for fp in [
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ]:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def rasterize_mask(start, cmds, canvas, supersample=4):
    big = canvas * supersample
    im = Image.new("L", (big, big), 0)
    ImageDraw.Draw(im).polygon(sample_path_polygon(start, cmds, scale=supersample, steps_per_bezier=34), fill=255)
    return im.resize((canvas, canvas), Image.Resampling.LANCZOS)


def rasterize_board_mask(canvas, corner_r, supersample=4):
    big = canvas * supersample
    im = Image.new("L", (big, big), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, big - 1, big - 1], radius=corner_r * supersample, fill=255)
    return im.resize((canvas, canvas), Image.Resampling.LANCZOS)


def rasterize_internal_lines(rows, cols, cell_w, cell_h, tab_unit, v_edges, h_edges, canvas, stroke_width=4.5, offset=(0.0, 0.0), supersample=4):
    big = canvas * supersample
    im = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(im)
    ox, oy = offset[0] * supersample, offset[1] * supersample
    w = max(1, int(round(stroke_width * supersample)))

    for r in range(rows):
        for c_sep in range(cols - 1):
            x = (c_sep + 1) * cell_w
            y0, y1 = r * cell_h, (r + 1) * cell_h
            segs = jigsaw_edge_beziers((x, y0), (x, y1), -v_edges[r][c_sep], tab_unit)
            pts = [(p[0] + ox, p[1] + oy) for p in sample_path_polygon((x, y0), [('C', c1, c2, e) for c1, c2, e in segs], scale=supersample)]
            draw.line(pts, fill=255, width=w, joint="curve")

    for r_sep in range(rows - 1):
        for c in range(cols):
            y = (r_sep + 1) * cell_h
            x0, x1 = c * cell_w, (c + 1) * cell_w
            segs = jigsaw_edge_beziers((x0, y), (x1, y), h_edges[r_sep][c], tab_unit)
            pts = [(p[0] + ox, p[1] + oy) for p in sample_path_polygon((x0, y), [('C', c1, c2, e) for c1, c2, e in segs], scale=supersample)]
            draw.line(pts, fill=255, width=w, joint="curve")

    return im.resize((canvas, canvas), Image.Resampling.LANCZOS)


def make_bevel_piece(src_rgb, mask_l, glow_color=(255, 232, 168)):
    mask_arr = np.array(mask_l, dtype=np.float32) / 255.0
    rgb_arr = np.array(src_rgb, dtype=np.float32)

    def shift_arr(a, dx, dy):
        out = np.zeros_like(a)
        h, w = a.shape
        out[max(0, dy):min(h, h + dy), max(0, dx):min(w, w + dx)] = a[max(0, -dy):min(h, h - dy), max(0, -dx):min(w, w - dx)]
        return out

    blur_mask = np.array(mask_l.filter(ImageFilter.GaussianBlur(radius=3.5)), dtype=np.float32) / 255.0
    tl_edge = np.clip(mask_arr - shift_arr(blur_mask, 4, 4), 0.0, 1.0) * mask_arr
    br_edge = np.clip(mask_arr - shift_arr(blur_mask, -4, -4), 0.0, 1.0) * mask_arr
    fine_blur = np.array(mask_l.filter(ImageFilter.GaussianBlur(radius=1.2)), dtype=np.float32) / 255.0
    rim = np.clip((mask_arr - fine_blur) * 2.2 * mask_arr, 0.0, 1.0)

    out_rgb = rgb_arr.copy()
    hl = tl_edge[:, :, None] * 0.36
    out_rgb = out_rgb * (1.0 - hl) + np.array([255.0, 248.0, 232.0]) * hl
    sh = br_edge[:, :, None] * 0.28
    out_rgb = out_rgb * (1.0 - sh) + np.array([45.0, 25.0, 15.0]) * sh
    rim_k = rim[:, :, None] * 0.42
    out_rgb = out_rgb * (1.0 - rim_k) + np.array(glow_color, dtype=np.float32) * rim_k

    rgba = np.dstack([np.clip(out_rgb, 0, 255).astype(np.uint8), np.array(mask_l, dtype=np.uint8)])
    return zero_transparent_rgb(Image.fromarray(rgba, mode="RGBA"))


def build_gray_base(src_rgb, board_mask, internal_dark, internal_light):
    g_arr = 62.0 + (np.array(src_rgb.convert("L"), dtype=np.float32) / 255.0) * 144.0
    base = np.stack([
        np.clip(g_arr - 3.0, 0, 255),
        np.clip(g_arr - 1.0, 0, 255),
        np.clip(g_arr + 4.0, 0, 255),
    ], axis=-1)

    d_arr = np.array(internal_dark, dtype=np.float32)[:, :, None] / 255.0
    l_arr = np.array(internal_light, dtype=np.float32)[:, :, None] / 255.0
    base = base * (1.0 - d_arr * 0.42) + np.array([34.0, 38.0, 44.0]) * (d_arr * 0.42)
    base = base * (1.0 - l_arr * 0.48) + np.array([242.0, 245.0, 250.0]) * (l_arr * 0.48)

    bm_arr = np.array(board_mask, dtype=np.float32) / 255.0
    bm_blur = np.array(board_mask.filter(ImageFilter.GaussianBlur(radius=6.0)), dtype=np.float32) / 255.0
    inner_frame = np.clip(bm_arr - bm_blur, 0.0, 1.0)[:, :, None] * 0.35
    base = base * (1.0 - inner_frame) + np.array([40.0, 44.0, 52.0]) * inner_frame

    rgba = np.dstack([np.clip(base, 0, 255).astype(np.uint8), np.array(board_mask, dtype=np.uint8)])
    return zero_transparent_rgb(Image.fromarray(rgba, mode="RGBA"))


def add_slot_badges(gray_base_rgba, centers, canvas):
    im = gray_base_rgba.copy()
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    r = max(28, int(canvas * 0.038))
    font = load_num_font(int(r * 0.96))
    for idx, (cx, cy) in enumerate(centers, start=1):
        draw.ellipse([cx - r, cy - r + 4, cx + r, cy + r + 4], fill=(25, 30, 38, 60))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 168), outline=(255, 255, 255, 228), width=4)
        txt = str(idx)
        tb = draw.textbbox((0, 0), txt, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        draw.text((cx - tw / 2 - tb[0], cy - th / 2 - tb[1]), txt, fill=(75, 84, 98, 235), font=font)
    return zero_transparent_rgb(Image.alpha_composite(im, overlay))


def make_cropped_piece(layer_rgba, flat_rgba, pad=36):
    bbox = layer_rgba.split()[-1].getbbox()
    crop_layer = layer_rgba.crop(bbox)
    crop_flat = zero_transparent_rgb(flat_rgba.crop(bbox))
    w, h = crop_layer.size
    out_w, out_h = w + pad * 2, h + pad * 2

    shadow = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", (w, h), (38, 22, 10, 115))
    sh_layer.putalpha(crop_layer.split()[-1].point(lambda p: int(p * 0.42)))
    shadow.paste(sh_layer, (pad, pad + 10))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    fg = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    fg.paste(crop_layer, (pad, pad))
    return zero_transparent_rgb(Image.alpha_composite(shadow, fg)), crop_flat, bbox


def add_golden_glow(board_rgba, piece_mask, piece_layer):
    glow = Image.new("RGBA", board_rgba.size, (255, 192, 72, 0))
    glow.putalpha(piece_mask.filter(ImageFilter.GaussianBlur(radius=14)).point(lambda p: min(255, int(p * 0.72))))
    return zero_transparent_rgb(Image.alpha_composite(Image.alpha_composite(board_rgba, glow), piece_layer))


def make_complete_board(src_rgb, board_mask):
    rgba = ImageEnhance.Color(src_rgb.convert("RGBA")).enhance(1.04)
    rgba.putalpha(board_mask)
    bm_arr = np.array(board_mask, dtype=np.float32) / 255.0
    bm_inner = np.array(board_mask.filter(ImageFilter.GaussianBlur(radius=3.5)), dtype=np.float32) / 255.0
    rim = np.clip((bm_arr - bm_inner) * 2.6, 0.0, 1.0) * bm_arr
    arr = np.array(rgba, dtype=np.float32)
    rim_3 = rim[:, :, None] * 0.55
    arr[:, :, :3] = arr[:, :, :3] * (1.0 - rim_3) + np.array([255.0, 218.0, 120.0]) * rim_3
    return zero_transparent_rgb(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA"))


def make_drawn_stamp(main_text="已 抽 奖", top_text="★ 拼图已完成 ★", bottom_text="已完成抽奖", stamp_hex="#B63E22", size=440, angle=-14.0):
    ss = 3
    S = size * ss
    cx = cy = S // 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    r_c, g_c, b_c = hex_to_rgb(stamp_hex)
    rim_dark = (r_c, g_c, b_c, 245)
    rim_gold = (min(255, r_c + 36), min(255, g_c + 64), min(255, b_c + 40), 215)
    cream_bg = (255, 249, 240, 228)
    cream_txt = (255, 250, 242, 255)

    r_outer = int(162 * ss)
    r_inner = int(141 * ss)

    draw.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], fill=cream_bg)
    draw.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], outline=rim_dark, width=10 * ss)
    draw.ellipse([cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner], outline=rim_gold, width=3 * ss)

    r_dots = int(151 * ss)
    for deg in range(0, 360, 12):
        rad = math.radians(deg)
        dx, dy = cx + math.cos(rad) * r_dots, cy + math.sin(rad) * r_dots
        dr = 2.2 * ss
        draw.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=(225, 165, 95, 210))

    bw, bh = int(348 * ss), int(98 * ss)
    bx0, by0 = cx - bw // 2, cy - bh // 2
    draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=18 * ss, fill=rim_dark, outline=(255, 244, 224, 245), width=5 * ss)

    font_main = load_cn_font(54 * ss, bold=True)
    tb = draw.textbbox((0, 0), main_text, font=font_main)
    draw.text((cx - (tb[2] - tb[0]) / 2 - tb[0], cy - (tb[3] - tb[1]) / 2 - tb[1]), main_text, fill=cream_txt, font=font_main)

    font_top = load_cn_font(22 * ss, bold=True)
    tb2 = draw.textbbox((0, 0), top_text, font=font_top)
    draw.text((cx - (tb2[2] - tb2[0]) / 2 - tb2[0], cy - int(94 * ss) - (tb2[3] - tb2[1]) / 2 - tb2[1]), top_text, fill=rim_dark, font=font_top)

    font_bot = load_cn_font(21 * ss, bold=True)
    tb3 = draw.textbbox((0, 0), bottom_text, font=font_bot)
    tw3, th3 = tb3[2] - tb3[0], tb3[3] - tb3[1]
    chk_w, gap = 22 * ss, 8 * ss
    start_x = cx - (chk_w + gap + tw3) / 2
    by = cy + int(94 * ss)
    draw.line(
        [(start_x + 2 * ss, by + 1 * ss), (start_x + 9 * ss, by + 8 * ss), (start_x + 20 * ss, by - 7 * ss)],
        fill=rim_dark, width=4 * ss, joint="curve",
    )
    draw.text((start_x + chk_w + gap - tb3[0], by - th3 / 2 - tb3[1]), bottom_text, fill=rim_dark, font=font_bot)

    rotated = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False).resize((size, size), Image.Resampling.LANCZOS)
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sh_src = Image.new("RGBA", (size, size), (58, 24, 12, 120))
    sh_src.putalpha(rotated.split()[-1].point(lambda p: int(p * 0.28)))
    shadow.paste(sh_src, (0, 8))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=9))
    return zero_transparent_rgb(Image.alpha_composite(shadow, rotated))


def make_drawn_board(src_rgb, board_mask, stamp_rgba, canvas):
    soft = ImageEnhance.Contrast(ImageEnhance.Color(src_rgb).enhance(0.74)).enhance(0.94)
    arr = np.array(soft, dtype=np.float32) * 0.90 + np.array([250.0, 240.0, 226.0]) * 0.10

    bm_arr = np.array(board_mask, dtype=np.float32) / 255.0
    bm_inner = np.array(board_mask.filter(ImageFilter.GaussianBlur(radius=4.0)), dtype=np.float32) / 255.0
    rim = np.clip((bm_arr - bm_inner) * 2.4, 0.0, 1.0) * bm_arr
    rim_3 = rim[:, :, None] * 0.45
    arr = arr * (1.0 - rim_3) + np.array([214.0, 178.0, 142.0]) * rim_3

    base = Image.fromarray(np.dstack([np.clip(arr, 0, 255).astype(np.uint8), np.array(board_mask, dtype=np.uint8)]), mode="RGBA")
    st_size = int(canvas * 0.325)
    st_pad = int(canvas * 0.028)
    stamp_resized = stamp_rgba.resize((st_size, st_size), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    overlay.paste(stamp_resized, (canvas - st_size - st_pad, st_pad), stamp_resized)

    out = Image.alpha_composite(base, overlay)
    out.putalpha(Image.fromarray(np.minimum(np.array(out.split()[-1]), np.array(board_mask)), mode="L"))
    return zero_transparent_rgb(out)


def save_ui_svgs(ui_dir: Path, stamp_text="已抽奖", stamp_top="★ 拼图已完成 ★", stamp_bottom="已完成抽奖", stamp_hex="#B63E22"):
    ui_dir.mkdir(parents=True, exist_ok=True)
    (ui_dir / "badge_lock.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80" viewBox="0 0 80 80" fill="none">
  <circle cx="40" cy="40" r="34" fill="rgba(255,255,255,0.72)" stroke="rgba(255,255,255,0.92)" stroke-width="3"/>
  <rect x="27" y="38" width="26" height="20" rx="5" fill="#647082"/>
  <path d="M32 38V31C32 26.5817 35.5817 23 40 23C44.4183 23 48 26.5817 48 31V38" stroke="#647082" stroke-width="4" stroke-linecap="round"/>
  <circle cx="40" cy="47" r="3" fill="#FFF8EF"/>
</svg>
""", encoding="utf-8")

    (ui_dir / "glow_sunburst.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400" fill="none">
  <defs>
    <radialGradient id="g1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFE08A" stop-opacity="0.95"/>
      <stop offset="45%" stop-color="#FFB347" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#FFB347" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <circle cx="200" cy="200" r="196" fill="url(#g1)"/>
  <g stroke="#FFD86B" stroke-opacity="0.45" stroke-width="3" stroke-linecap="round">
    <line x1="200" y1="22" x2="200" y2="54"/><line x1="200" y1="346" x2="200" y2="378"/>
    <line x1="22" y1="200" x2="54" y2="200"/><line x1="346" y1="200" x2="378" y2="200"/>
    <line x1="74" y1="74" x2="98" y2="98"/><line x1="302" y1="302" x2="326" y2="326"/>
    <line x1="326" y1="74" x2="302" y2="98"/><line x1="98" y1="302" x2="74" y2="326"/>
  </g>
</svg>
""", encoding="utf-8")

    (ui_dir / "badge_complete.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" width="280" height="64" viewBox="0 0 280 64" fill="none">
  <defs>
    <linearGradient id="gold" x1="0" y1="0" x2="280" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#F7931E"/><stop offset="50%" stop-color="#FBB03B"/><stop offset="100%" stop-color="#E66C1F"/>
    </linearGradient>
  </defs>
  <rect x="4" y="6" width="272" height="52" rx="26" fill="url(#gold)" stroke="#FFF2C6" stroke-width="3"/>
  <text x="140" y="39" text-anchor="middle" fill="#FFFFFF" font-family="Hiragino Sans GB, PingFang SC, Helvetica Neue, sans-serif" font-size="22" font-weight="700" letter-spacing="2">★ 拼图全部点亮 ★</text>
</svg>
""", encoding="utf-8")

    clean_main = stamp_text.replace(" ", "")
    (ui_dir / "stamp_drawn.svg").write_text(f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="440" viewBox="0 0 440 440" fill="none">
  <defs>
    <filter id="stShadow" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#3A1A0E" flood-opacity="0.22"/>
    </filter>
  </defs>
  <g transform="rotate(-14 220 220)" filter="url(#stShadow)">
    <circle cx="220" cy="220" r="168" fill="#FFF9F0" fill-opacity="0.90"/>
    <circle cx="220" cy="220" r="164" stroke="{stamp_hex}" stroke-width="10"/>
    <circle cx="220" cy="220" r="144" stroke="#D97A4A" stroke-width="3" stroke-dasharray="10 7"/>
    <rect x="42" y="170" width="356" height="100" rx="18" fill="{stamp_hex}" stroke="#FFF3DF" stroke-width="5"/>
    <text x="220" y="236" text-anchor="middle" fill="#FFF9F0" font-family="Hiragino Sans GB, PingFang SC, STHeiti, sans-serif" font-size="56" font-weight="700" letter-spacing="10">{clean_main}</text>
    <text x="220" y="130" text-anchor="middle" fill="{stamp_hex}" font-family="Hiragino Sans GB, PingFang SC, STHeiti, sans-serif" font-size="24" font-weight="700" letter-spacing="4">{stamp_top}</text>
    <g transform="translate(132, 302)">
      <path d="M2 12 L9 19 L22 5" stroke="{stamp_hex}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
      <text x="32" y="19" fill="{stamp_hex}" font-family="Hiragino Sans GB, PingFang SC, STHeiti, sans-serif" font-size="22" font-weight="700" letter-spacing="3">{stamp_bottom}</text>
    </g>
  </g>
</svg>
""", encoding="utf-8")


def write_readme(pkg_dir: Path, manifest: dict):
    total = manifest["grid"]["totalPieces"]
    cols, rows = manifest["grid"]["columns"], manifest["grid"]["rows"]
    canvas = manifest["canvas"]["width"]
    has_drawn = "drawnCompletedWebp" in manifest["boards"]
    rows_md = "\n".join(
        f"| **{p['id']}** | {p['name']} | R{p['grid']['row']}, C{p['grid']['col']} | `{p['bbox']['x']}, {p['bbox']['y']}, {p['bbox']['width']}×{p['bbox']['height']}` | `({p['cellCenter']['x']}, {p['cellCenter']['y']})` | `layer_piece_{p['id']:02d}.webp` | `piece_{p['id']:02d}.webp` |"
        for p in manifest["pieces"]
    )
    drawn_row = "\n| 已抽奖归档层 | `35` | `assets/webp/boards/board_drawn.webp`（或叠 `stamp_drawn.webp`） | `hasDrawn === true` 时展示柔和归档图 + 已抽奖印章 |" if has_drawn else ""
    drawn_jsx = """
      {/* 4. 已抽奖归档态 */}
      <img
        src="assets/webp/boards/board_drawn.webp"
        className="abs-full"
        style={{ zIndex: 35, opacity: isComplete && hasDrawn ? 1 : 0, transition: 'opacity 360ms ease' }}
      />""" if has_drawn else ""
    ids_list = ", ".join(str(i) for i in range(1, total + 1))

    md = f"""# {manifest['title']} · 前端开发交付文档

> **画布规格**：`{canvas} × {canvas} px`（{cols} 列 × {rows} 行，共 {total} 格标准凹凸咬合拼图）  
> **线上首选**：`assets/webp/`（含透明通道，体积比 PNG 小约 90%）；无损原图位于 `assets/` 同名 PNG 目录。

## 一、零偏移叠层接入规范

所有 `layer_piece_XX` 与 `board_0_empty_gray` 保持 `{canvas}×{canvas}` 1:1 对齐，直接 `position: absolute; inset: 0` 叠加即可覆盖全部 $2^{{{total}}} = {2**total}$ 种任意顺序点亮组合，无需计算定位坐标。

| 层级 | `z-index` | 素材文件 | 显示条件 |
| :--- | :---: | :--- | :--- |
| 底层全灰画布 | `1` | `assets/webp/boards/board_0_empty_gray.webp` | 常驻（0/{total} 初始态） |
| 已点亮碎片层 | `10` | `assets/webp/layers/layer_piece_XX.webp` | `unlockedIds.includes(id)` |
| 集齐完整层 | `30` | `assets/webp/boards/board_complete.webp` | `unlockedIds.length === {total}`{(' && !hasDrawn' if has_drawn else '')} |{drawn_row}
| 获得碎片弹窗 | `100` | `assets/webp/pieces/piece_XX.webp` + `assets/ui_assets/glow_sunburst.svg` | 获得新碎片时弹出 |

### React 接入示例

```tsx
const ALL_IDS = [{ids_list}] as const;

export function PuzzleBoard({{ unlockedIds{', hasDrawn' if has_drawn else ''} }}: {{ unlockedIds: number[]{'; hasDrawn: boolean' if has_drawn else ''} }}) {{
  const isComplete = unlockedIds.length === {total};
  return (
    <div style={{{{ position: 'relative', width: '100%', aspectRatio: '1 / 1', borderRadius: 12, overflow: 'hidden' }}}}>
      <img src="assets/webp/boards/board_0_empty_gray.webp" className="abs-full" style={{{{ zIndex: 1 }}}} />
      {{ALL_IDS.map((id) => {{
        const code = String(id).padStart(2, '0');
        const lit = unlockedIds.includes(id);
        return (
          <img
            key={{id}}
            src={{`assets/webp/layers/layer_piece_${{code}}.webp`}}
            className="abs-full"
            style={{{{ zIndex: 10, opacity: lit ? 1 : 0, transform: lit ? 'scale(1)' : 'scale(0.96)', transition: 'opacity 320ms ease, transform 360ms ease' }}}}
          />
        );
      }})}}
      <img
        src="assets/webp/boards/board_complete.webp"
        className="abs-full"
        style={{{{ zIndex: 30, opacity: isComplete{(' && !hasDrawn' if has_drawn else '')} ? 1 : 0, transition: 'opacity 450ms ease' }}}}
      />{drawn_jsx}
    </div>
  );
}}
```

## 二、{total} 块拼图坐标与文件表（{canvas}×{canvas}）

| 编号 | 名称 | 行 / 列 | 像素 BBox (`x, y, w×h`) | 中心锚点 | 叠层素材 | 独立碎片 |
| :---: | :--- | :---: | :--- | :---: | :--- | :--- |
{rows_md}

## 三、Design Tokens

```css
:root {{
  --puzzle-bg-page: {manifest['designTokens']['bgPage']};
  --puzzle-brand-accent: {manifest['designTokens']['brandOrange']};
  --puzzle-brand-gold: {manifest['designTokens']['brandGold']};
  --puzzle-stamp-crimson: {manifest['designTokens']['stampCrimson']};
  --puzzle-text-primary: {manifest['designTokens']['textPrimary']};
  --puzzle-unlit-gray: {manifest['designTokens']['unlitGray']};
}}
```
"""
    (pkg_dir / "README.md").write_text(md, encoding="utf-8")


def encode_webp_resized(path: Path, max_side: int, quality: int = 74) -> bytes:
    im = Image.open(path)
    w, h = im.size
    if max_side > 0 and max(w, h) > max_side:
        scale = max_side / max(w, h)
        im = im.resize((int(round(w * scale)), int(round(h * scale))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="WEBP", quality=quality, method=6)
    return buf.getvalue()


def build_share_html(pkg_dir: Path, out_html: Path, manifest: dict, readme_md: str, share_max_side: int):
    total = manifest["grid"]["totalPieces"]
    cols = manifest["grid"]["columns"]
    has_drawn = "drawnCompletedWebp" in manifest["boards"]
    t = manifest["designTokens"]

    files_spec = [
        ("boards_0", "assets/webp/boards/board_0_empty_gray.webp", "image/webp", share_max_side, 72),
        ("boards_0_num", "assets/webp/boards/board_0_empty_gray_numbered.webp", "image/webp", share_max_side, 72),
        ("boards_complete", "assets/webp/boards/board_complete.webp", "image/webp", share_max_side, 76),
        ("svg_lock", "assets/ui_assets/badge_lock.svg", "image/svg+xml", 0, 0),
        ("svg_glow", "assets/ui_assets/glow_sunburst.svg", "image/svg+xml", 0, 0),
        ("svg_complete", "assets/ui_assets/badge_complete.svg", "image/svg+xml", 0, 0),
    ]
    if has_drawn:
        files_spec.extend([
            ("boards_drawn", "assets/webp/boards/board_drawn.webp", "image/webp", share_max_side, 76),
            ("stamp_webp", "assets/webp/ui_assets/stamp_drawn.webp", "image/webp", min(320, share_max_side), 80),
            ("svg_stamp", "assets/ui_assets/stamp_drawn.svg", "image/svg+xml", 0, 0),
        ])
    for i in range(1, total + 1):
        code = f"{i:02d}"
        files_spec.append((f"layer_{i}", f"assets/webp/layers/layer_piece_{code}.webp", "image/webp", share_max_side, 74))
        files_spec.append((f"piece_{i}", f"assets/webp/pieces/piece_{code}.webp", "image/webp", min(360, share_max_side), 76))

    asset_map = {}
    for key, rel, mime, ms, q in files_spec:
        raw = encode_webp_resized(pkg_dir / rel, ms, q) if mime == "image/webp" else (pkg_dir / rel).read_bytes()
        asset_map[key] = {"path": rel, "mime": mime, "b64": base64.b64encode(raw).decode("ascii"), "sizeKB": round(len(raw) / 1024, 1)}

    assets_json = json.dumps(asset_map, ensure_ascii=False)
    manifest_json = json.dumps(manifest, ensure_ascii=False)
    readme_json = json.dumps(readme_md, ensure_ascii=False)
    half_lit = max(1, total // 2)
    sample_piece = min(total, max(1, total - 1))

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{manifest['title']} · 完整 UI 设计与前端研发交付单</title>
<style>
  :root {{
    --bg: {t['bgPage']}; --card: #FFFFFF; --orange: {t['brandOrange']}; --orange-dark: {t['brandOrangeDark']};
    --gold: {t['brandGold']}; --crimson: {t['stampCrimson']}; --text: {t['textPrimary']}; --muted: {t['textSecondary']}; --border: {t['borderWarm']};
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; padding:0 0 64px; background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB",sans-serif; line-height:1.5; }}
  .topbar {{ position:sticky; top:0; z-index:200; background:rgba(255,247,236,0.92); backdrop-filter:blur(12px); border-bottom:1px solid var(--border); }}
  .topbar-inner {{ max-width:1220px; margin:0 auto; padding:12px 20px; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; }}
  .brand h1 {{ margin:0; font-size:17px; }}
  .brand span {{ font-size:12px; color:var(--muted); }}
  .wrap {{ max-width:1220px; margin:0 auto; padding:22px 20px 0; }}
  .sec {{ margin-bottom:34px; }}
  .sec-h {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:baseline; gap:8px; margin:0 0 12px; padding-bottom:8px; border-bottom:1px solid var(--border); }}
  .sec-h h2 {{ margin:0; font-size:17px; }}
  .sec-h span {{ font-size:12px; color:var(--muted); }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:18px; padding:18px; box-shadow:0 8px 24px rgba(130,74,24,0.06); }}
  button {{ border:none; border-radius:10px; padding:9px 14px; font-size:13px; font-weight:700; cursor:pointer; }}
  button:disabled {{ opacity:0.45; cursor:not-allowed; }}
  .btn-primary {{ background:linear-gradient(135deg,#F79432,#E6621C); color:#fff; }}
  .btn-crimson {{ background:linear-gradient(135deg,#D1522B,#A8351B); color:#fff; }}
  .btn-secondary {{ background:#F5E8D8; color:var(--text); }}
  .bench-grid {{ display:grid; grid-template-columns:400px 1fr; gap:22px; align-items:start; }}
  @media (max-width:860px) {{ .bench-grid {{ grid-template-columns:1fr; }} }}
  .board-frame {{ position:relative; width:100%; aspect-ratio:1/1; padding:8px; border-radius:18px; background:linear-gradient(145deg,#F8D990,#E69E3E); transition:all 0.35s ease; }}
  .board-frame.complete {{ box-shadow:0 0 0 4px rgba(255,214,102,0.55), 0 12px 30px rgba(244,123,43,0.34); }}
  .board-frame.drawn {{ background:linear-gradient(145deg,#E2CBB0,#C7A785); box-shadow:0 6px 16px rgba(120,88,54,0.16); }}
  .board-stage {{ position:relative; width:100%; height:100%; border-radius:12px; overflow:hidden; background:#dfe3e8; }}
  .board-stage img {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; display:block; pointer-events:none; }}
  .piece-layer {{ opacity:0; transform:scale(0.96); transition:opacity 0.3s ease, transform 0.34s ease; }}
  .piece-layer.lit {{ opacity:1; transform:scale(1); }}
  .complete-layer, .drawn-layer {{ opacity:0; transition:opacity 0.4s ease; z-index:20; }}
  .drawn-layer {{ z-index:22; }}
  .complete-layer.show, .drawn-layer.show {{ opacity:1; }}
  .hit-svg {{ position:absolute; inset:0; width:100%; height:100%; z-index:30; }}
  .hit-path {{ fill:transparent; cursor:pointer; }}
  .hit-path:hover {{ fill:rgba(255,224,130,0.22); }}
  .prog-head {{ display:flex; justify-content:space-between; font-size:13px; font-weight:700; margin:12px 0 6px; }}
  .prog-track {{ height:9px; background:#F1E3D3; border-radius:999px; overflow:hidden; }}
  .prog-fill {{ height:100%; width:0%; background:linear-gradient(90deg,#F8A13E,#F47B2B); transition:width 0.35s ease; }}
  .btn-row {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; }}
  .piece-grid {{ display:grid; grid-template-columns:repeat({min(cols, 4)},1fr); gap:10px; margin-top:10px; }}
  .p-card {{ border:1.5px solid var(--border); border-radius:12px; padding:10px; text-align:center; cursor:pointer; background:#FFFDF9; }}
  .p-card.lit {{ border-color:var(--orange); background:#FFF2E4; }}
  .p-card img {{ width:68px; height:68px; object-fit:contain; display:block; margin:0 auto 5px; }}
  .scenes-grid {{ display:grid; grid-template-columns:repeat({5 if has_drawn else 4},1fr); gap:12px; }}
  @media (max-width:1024px) {{ .scenes-grid {{ grid-template-columns:repeat(2,1fr); }} }}
  .phone-mock {{ position:relative; border-radius:18px; padding:11px 9px; overflow:hidden; background:linear-gradient(180deg,#FFF3E0,#FFF9F2,#FFEEDB); border:2px solid #F3D6B3; display:flex; flex-direction:column; gap:7px; }}
  .phone-mock.drawn-screen {{ background:linear-gradient(180deg,#FAF4EC,#FDFBF8,#F5ECE1); border-color:#E2D2C0; }}
  .pm-board {{ position:relative; width:100%; aspect-ratio:1/1; border-radius:10px; padding:4px; background:linear-gradient(145deg,#F7D388,#E39F42); }}
  .pm-board.muted {{ background:linear-gradient(145deg,#E2CBB0,#C7A785); }}
  .pm-board-inner {{ position:relative; width:100%; height:100%; border-radius:7px; overflow:hidden; }}
  .pm-board-inner img {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
  .pm-cta {{ text-align:center; font-size:11px; font-weight:700; padding:7px; border-radius:999px; background:linear-gradient(135deg,#F79432,#E6621C); color:#fff; }}
  .pm-cta.disabled {{ background:#EAE2D9; color:#8A796B; }}
  .gallery-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(170px,1fr)); gap:12px; }}
  .asset-card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; overflow:hidden; }}
  .checker {{ aspect-ratio:1/1; padding:10px; display:flex; align-items:center; justify-content:center; background-image:linear-gradient(45deg,#eee 25%,transparent 25%),linear-gradient(-45deg,#eee 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#eee 75%),linear-gradient(-45deg,transparent 75%,#eee 75%); background-size:16px 16px; background-position:0 0,0 8px,8px -8px,-8px 0; }}
  .checker img {{ max-width:100%; max-height:100%; object-fit:contain; }}
  .ameta {{ padding:8px 10px; border-top:1px solid var(--border); font-size:11px; }}
  .mini-dl {{ font-size:11px; font-weight:700; color:var(--orange-dark); background:rgba(244,123,43,0.14); padding:3px 8px; border-radius:6px; }}
  table {{ width:100%; border-collapse:collapse; font-size:12px; }}
  th, td {{ text-align:left; padding:7px 9px; border-bottom:1px solid var(--border); }}
  th {{ background:#FAF2E8; color:var(--muted); }}
  .modal-backdrop {{ position:fixed; inset:0; background:rgba(26,16,10,0.68); display:none; align-items:center; justify-content:center; padding:20px; z-index:999; }}
  .modal-backdrop.open {{ display:flex; }}
  .modal-box {{ width:100%; max-width:340px; border-radius:22px; padding:22px 18px 18px; text-align:center; background:linear-gradient(180deg,#FFFDF8,#FFF2DF); border:2px solid #F6CF86; }}
  .modal-glow {{ width:200px; height:200px; margin:10px auto; display:flex; align-items:center; justify-content:center; background-size:contain; background-position:center; background-repeat:no-repeat; }}
  .modal-glow img {{ max-width:150px; max-height:160px; object-fit:contain; }}
  .toast {{ position:fixed; left:50%; bottom:24px; transform:translateX(-50%); background:#2E2018; color:#fff; padding:8px 16px; border-radius:999px; font-size:12px; opacity:0; pointer-events:none; transition:opacity 0.25s; z-index:1000; }}
  .toast.show {{ opacity:1; }}
</style>
</head>
<body>
<div class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <h1>{manifest['title']} · 完整研发交付单</h1>
      <span>{manifest['grid']['columns']}×{manifest['grid']['rows']}（{total}格拼图）· 全场景 UI 稿 + 交互联调 + 一键打包下载全套切图</span>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn-secondary" id="btnDlManifest">下载 manifest.json</button>
      <button class="btn-primary" id="btnDlAllZip">⬇ 一键下载全套素材包 (.zip)</button>
    </div>
  </div>
</div>

<div class="wrap">
  <section class="sec">
    <div class="sec-h"><h2>1. 交互式全流程联调台</h2><span>点击拼图凹凸块或右侧卡片测试任意组合点亮与状态切换</span></div>
    <div class="card bench-grid">
      <div>
        <div class="board-frame" id="boardFrame">
          <div class="board-stage" id="boardStage">
            <img id="baseImg" alt="全灰底图">
            <img class="complete-layer" id="completeLayer" alt="">
            {'<img class="drawn-layer" id="drawnLayer" alt="">' if has_drawn else ''}
            <svg class="hit-svg" id="hitSvg" viewBox="0 0 {manifest['canvas']['width']} {manifest['canvas']['height']}"></svg>
          </div>
        </div>
        <div class="prog-head"><span id="progLabel">收集进度</span><span id="progText">0 / {total}</span></div>
        <div class="prog-track"><div class="prog-fill" id="progFill"></div></div>
        <div class="btn-row">
          <button class="btn-primary" id="btnNext">模拟获得下一块</button>
          <button class="btn-secondary" id="btnAll">全部点亮</button>
          {'<button class="btn-crimson" id="btnDraw" disabled>立即抽奖（标记已抽奖）</button>' if has_drawn else ''}
          <button class="btn-secondary" id="btnReset">重置 0/{total}</button>
          <button class="btn-secondary" id="btnToggleNum">切换编号底图</button>
        </div>
      </div>
      <div>
        <div class="piece-grid" id="pieceGrid"></div>
      </div>
    </div>
  </section>

  <section class="sec">
    <div class="sec-h"><h2>2. 核心场景 UI 设计图</h2><span>完整覆盖从 0/{total} 全灰底图到集齐{'与已抽奖归档' if has_drawn else '完成'}</span></div>
    <div class="scenes-grid" id="scenesGrid"></div>
  </section>

  <section class="sec">
    <div class="sec-h"><h2>3. 全部切图素材（支持单张下载或顶部一键打包）</h2><span>底图 + 同尺寸透明叠层 + 独立碎片 + 矢量装饰</span></div>
    <div class="gallery-grid" id="galleryGrid"></div>
  </section>

  <section class="sec">
    <div class="sec-h"><h2>4. 前端坐标与文件名规范</h2><span>详见 manifest.json 与 README.md</span></div>
    <div class="card">
      <table>
        <thead><tr><th>编号/名称</th><th>行列</th><th>像素 BBox</th><th>中心锚点</th><th>叠层素材</th><th>独立碎片</th></tr></thead>
        <tbody id="specTbody"></tbody>
      </table>
    </div>
  </section>
</div>

<div class="modal-backdrop" id="unlockModal">
  <div class="modal-box">
    <div style="font-size:12px;font-weight:800;color:#E0661A;">✦ 恭喜获得新拼图碎片 ✦</div>
    <h3 id="modalTitle" style="margin:6px 0 2px;font-size:18px;"></h3>
    <div id="modalDesc" style="font-size:12px;color:var(--muted);"></div>
    <div class="modal-glow" id="modalGlow"><img id="modalImg" src="" alt=""></div>
    <button class="btn-primary" style="width:100%;padding:11px;border-radius:999px;" id="modalConfirm">收下并点亮该格</button>
  </div>
</div>
<div class="toast" id="toast"></div>

<script>
const ASSETS = {assets_json};
const MANIFEST = {manifest_json};
const README_MD = {readme_json};
const TOTAL = MANIFEST.grid.totalPieces;
const HAS_DRAWN = Boolean(ASSETS.boards_drawn);

const dataUrl = k => `data:${{ASSETS[k].mime}};base64,${{ASSETS[k].b64}}`;
const b64ToU8 = b64 => {{ const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }};
const toast = m => {{ const el = document.getElementById('toast'); el.textContent = m; el.classList.add('show'); clearTimeout(toast._t); toast._t = setTimeout(() => el.classList.remove('show'), 2000); }};
const dlBlob = (b, name) => {{ const u = URL.createObjectURL(b), a = document.createElement('a'); a.href = u; a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => {{ URL.revokeObjectURL(u); a.remove(); }}, 300); }};

const CRC = (() => {{ const t = new Uint32Array(256); for (let n = 0; n < 256; n++) {{ let c = n; for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1); t[n] = c >>> 0; }} return t; }})();
const crc32 = b => {{ let c = 0xFFFFFFFF; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 0xFF] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }};
function buildZip(entries) {{
  const enc = new TextEncoder(), lp = [], cp = []; let off = 0;
  for (const {{ name, data }} of entries) {{
    const nb = enc.encode(name), crc = crc32(data), sz = data.length;
    const lh = new ArrayBuffer(30 + nb.length), lv = new DataView(lh);
    lv.setUint32(0,0x04034B50,true); lv.setUint16(4,20,true); lv.setUint16(6,0x0800,true); lv.setUint32(14,crc,true); lv.setUint32(18,sz,true); lv.setUint32(22,sz,true); lv.setUint16(26,nb.length,true);
    new Uint8Array(lh,30).set(nb); lp.push(new Uint8Array(lh), data);
    const ch = new ArrayBuffer(46 + nb.length), cv = new DataView(ch);
    cv.setUint32(0,0x02014B50,true); cv.setUint16(4,20,true); cv.setUint16(6,20,true); cv.setUint16(8,0x0800,true); cv.setUint32(16,crc,true); cv.setUint32(20,sz,true); cv.setUint32(24,sz,true); cv.setUint16(28,nb.length,true); cv.setUint32(42,off,true);
    new Uint8Array(ch,46).set(nb); cp.push(new Uint8Array(ch)); off += 30 + nb.length + sz;
  }}
  const cs = cp.reduce((s,p)=>s+p.length,0), eo = new ArrayBuffer(22), ev = new DataView(eo);
  ev.setUint32(0,0x06054B50,true); ev.setUint16(8,entries.length,true); ev.setUint16(10,entries.length,true); ev.setUint32(12,cs,true); ev.setUint32(16,off,true);
  return new Blob([...lp, ...cp, new Uint8Array(eo)], {{ type:'application/zip' }});
}}

const stage = document.getElementById('boardStage');
const completeLayer = document.getElementById('completeLayer');
document.getElementById('baseImg').src = dataUrl('boards_0');
completeLayer.src = dataUrl('boards_complete');
if (HAS_DRAWN) document.getElementById('drawnLayer').src = dataUrl('boards_drawn');
document.getElementById('modalGlow').style.backgroundImage = `url("${{dataUrl('svg_glow')}}")`;

const litSet = new Set(); let numbered = false, hasDrawn = false, pendingId = null;
const pieceGrid = document.getElementById('pieceGrid'), hitSvg = document.getElementById('hitSvg'), tbody = document.getElementById('specTbody');

MANIFEST.pieces.forEach(p => {{
  const img = document.createElement('img');
  img.className = 'piece-layer'; img.id = `layer-${{p.id}}`; img.src = dataUrl(`layer_${{p.id}}`);
  stage.insertBefore(img, completeLayer);

  const card = document.createElement('div');
  card.className = 'p-card'; card.dataset.id = p.id;
  card.innerHTML = `<img src="${{dataUrl(`piece_${{p.id}}`)}}"><div style="font-size:12px;font-weight:700">#${{p.id}} ${{p.name}}</div><div class="pstat" style="font-size:11px;color:var(--muted)">未获得</div>`;
  card.onclick = () => {{ litSet.has(p.id) ? litSet.delete(p.id) : litSet.add(p.id); render(); }};
  pieceGrid.appendChild(card);

  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', p.svgClipPath); path.setAttribute('class', 'hit-path');
  path.onclick = () => {{ litSet.has(p.id) ? litSet.delete(p.id) : litSet.add(p.id); render(); }};
  hitSvg.appendChild(path);

  const b = p.bbox, code = String(p.id).padStart(2,'0');
  const tr = document.createElement('tr');
  tr.innerHTML = `<td><strong>#${{p.id}}</strong> ${{p.name}}</td><td>R${{p.grid.row}},C${{p.grid.col}}</td><td><code>${{b.x}},${{b.y}} ${{b.width}}×${{b.height}}</code></td><td><code>(${{p.cellCenter.x}},${{p.cellCenter.y}})</code></td><td><code>layer_piece_${{code}}.webp</code></td><td><code>piece_${{code}}.webp</code></td>`;
  tbody.appendChild(tr);
}});

function render() {{
  const c = litSet.size, done = c === TOTAL;
  if (!done) hasDrawn = false;
  document.getElementById('progLabel').textContent = hasDrawn ? '活动状态' : (done ? '已集齐 · 获 1 次抽奖机会' : '收集进度');
  document.getElementById('progText').textContent = hasDrawn ? '已抽奖' : `${{c}} / ${{TOTAL}}`;
  document.getElementById('progFill').style.width = `${{c/TOTAL*100}}%`;
  document.getElementById('boardFrame').classList.toggle('complete', done && !hasDrawn);
  document.getElementById('boardFrame').classList.toggle('drawn', done && hasDrawn);
  completeLayer.classList.toggle('show', done && !hasDrawn);
  if (HAS_DRAWN) {{
    document.getElementById('drawnLayer').classList.toggle('show', done && hasDrawn);
    const bd = document.getElementById('btnDraw'); bd.disabled = !done;
    bd.textContent = hasDrawn ? '切回待抽奖态' : '立即抽奖（标记已抽奖）';
  }}
  MANIFEST.pieces.forEach(p => {{
    const lit = litSet.has(p.id);
    document.getElementById(`layer-${{p.id}}`).classList.toggle('lit', lit);
    const card = pieceGrid.querySelector(`[data-id="${{p.id}}"]`);
    card.classList.toggle('lit', lit); card.querySelector('.pstat').textContent = lit ? '已点亮 ✓' : '未获得';
  }});
}}

// Scenes preview
const sg = document.getElementById('scenesGrid');
const halfImgs = [dataUrl('boards_0')]; for (let i=1;i<={half_lit};i++) halfImgs.push(dataUrl(`layer_${{i}}`));
const scenes = [
  {{ tag:'A 初始全灰', title:'未获得碎片', imgs:[dataUrl('boards_0')], cta:'去完成任务获取碎片', cls:'' }},
  {{ tag:`B 收集点亮 ({half_lit}/${{TOTAL}})`, title:'部分拼图点亮', imgs:halfImgs, cta:'继续集卡点亮下一块', cls:'' }},
  {{ tag:'C 获得碎片弹窗', title:`#${sample_piece} 碎片弹窗`, imgs:halfImgs, modal:dataUrl('piece_{sample_piece}'), cta:'继续集卡', cls:'' }},
  {{ tag:`D 集齐待抽奖 (${{TOTAL}}/${{TOTAL}})`, title:'获 1 次抽奖机会', imgs:[dataUrl('boards_complete')], cta:'立即抽奖（剩余 1 次）', cls:'' }},
];
if (HAS_DRAWN) scenes.push({{ tag:'E 已抽奖归档', title:'已完成抽奖', imgs:[dataUrl('boards_drawn')], cta:'已完成抽奖', cls:'drawn-screen', disabled:true }});
scenes.forEach(s => {{
  const d = document.createElement('div');
  d.innerHTML = `<div style="font-size:12px;font-weight:700;margin-bottom:6px">${{s.tag}}</div>
    <div class="phone-mock ${{s.cls}}">
      <div style="text-align:center;font-size:13px;font-weight:800">${{s.title}}</div>
      <div class="pm-board ${{s.disabled?'muted':''}}"><div class="pm-board-inner">${{s.imgs.map(u=>`<img src="${{u}}">`).join('')}}</div></div>
      <div class="pm-cta ${{s.disabled?'disabled':''}}">${{s.cta}}</div>
      ${{s.modal ? `<div style="position:absolute;inset:0;background:rgba(28,18,12,0.65);display:flex;align-items:center;justify-content:center;padding:10px"><div style="width:100%;border-radius:14px;padding:10px;text-align:center;background:#FFFDF8;border:2px solid #F6CF86"><div style="font-size:10px;font-weight:800;color:#E0661A">✦ 恭喜获得新碎片 ✦</div><img src="${{s.modal}}" style="width:82px;height:82px;object-fit:contain;margin:6px auto;display:block"><div class="pm-cta" style="padding:5px;font-size:10px">收下并点亮</div></div></div>` : ''}}
    </div>`;
  sg.appendChild(d);
}});

// Gallery
const gg = document.getElementById('galleryGrid');
Object.entries(ASSETS).forEach(([k, a]) => {{
  const el = document.createElement('div'); el.className = 'asset-card';
  const fname = a.path.split('/').pop();
  el.innerHTML = `<div class="checker"><img src="${{dataUrl(k)}}"></div><div class="ameta"><div style="font-weight:700;word-break:break-all">${{fname}}</div><div style="display:flex;justify-content:space-between;align-items:center;margin-top:4px"><span style="color:var(--muted)">${{a.sizeKB}} KB</span><button class="mini-dl" data-k="${{k}}">下载</button></div></div>`;
  gg.appendChild(el);
}});
gg.addEventListener('click', e => {{ const b = e.target.closest('[data-k]'); if (b) {{ const a = ASSETS[b.dataset.k]; dlBlob(new Blob([b64ToU8(a.b64)], {{type:a.mime}}), a.path.split('/').pop()); toast('已下载 ' + a.path.split('/').pop()); }} }});

document.getElementById('btnNext').onclick = () => {{ const n = MANIFEST.pieces.find(p => !litSet.has(p.id)); if (!n) return; pendingId = n.id; document.getElementById('modalTitle').textContent = `${{n.id}}号 · ${{n.name}}`; document.getElementById('modalDesc').textContent = n.description; document.getElementById('modalImg').src = dataUrl(`piece_${{n.id}}`); document.getElementById('unlockModal').classList.add('open'); }};
document.getElementById('modalConfirm').onclick = () => {{ if (pendingId != null) {{ litSet.add(pendingId); pendingId = null; }} document.getElementById('unlockModal').classList.remove('open'); render(); }};
document.getElementById('btnAll').onclick = () => {{ MANIFEST.pieces.forEach(p => litSet.add(p.id)); hasDrawn = false; render(); }};
if (HAS_DRAWN) document.getElementById('btnDraw').onclick = () => {{ if (litSet.size === TOTAL) {{ hasDrawn = !hasDrawn; render(); }} }};
document.getElementById('btnReset').onclick = () => {{ litSet.clear(); hasDrawn = false; render(); }};
document.getElementById('btnToggleNum').onclick = () => {{ numbered = !numbered; document.getElementById('baseImg').src = dataUrl(numbered ? 'boards_0_num' : 'boards_0'); }};
document.getElementById('btnDlManifest').onclick = () => {{ dlBlob(new Blob([JSON.stringify(MANIFEST,null,2)], {{type:'application/json'}}), 'manifest.json'); toast('已下载 manifest.json'); }};
document.getElementById('btnDlAllZip').onclick = () => {{
  const enc = new TextEncoder(), root = '拼图前端切图素材包/';
  const entries = [{{ name: root+'README.md', data: enc.encode(README_MD) }}, {{ name: root+'manifest.json', data: enc.encode(JSON.stringify(MANIFEST,null,2)) }}];
  for (const [k, a] of Object.entries(ASSETS)) entries.push({{ name: root + a.path, data: b64ToU8(a.b64) }});
  dlBlob(buildZip(entries), '拼图前端切图素材包.zip'); toast('已打包下载 拼图前端切图素材包.zip');
}};
render();
</script>
</body>
</html>
"""
    out_html.write_text(html, encoding="utf-8")


def zip_folder(src_dir: Path, zip_path: Path, exclude_prefixes=()):
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(src_dir.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(src_dir).as_posix()
            if any(rel.startswith(pref) or rel.endswith(pref) for pref in exclude_prefixes):
                continue
            zf.write(p, arcname=f"{src_dir.name}/{rel}")


def main():
    parser = argparse.ArgumentParser(description="原图拆拼图：一键生成全套前端切图素材、交付文档与在线分享页")
    parser.add_argument("--image", required=True, help="原图文件路径")
    parser.add_argument("--out", required=True, help="输出根目录")
    parser.add_argument("--cols", type=int, default=3, help="列数（默认 3）")
    parser.add_argument("--rows", type=int, default=2, help="行数（默认 2）")
    parser.add_argument("--canvas", type=int, default=1200, help="导出正方形画布边长（默认 1200）")
    parser.add_argument("--corner-r", type=int, default=36, help="拼图盘外圆角像素（默认 36）")
    parser.add_argument("--title", default="活动拼图", help="活动标题")
    parser.add_argument("--pieces-json", default="", help="可选：自定义每块名称与描述（JSON 字符串或文件路径）")
    parser.add_argument("--no-drawn", action="store_true", help="不生成「已抽奖」归档状态与印章")
    parser.add_argument("--stamp-text", default="已 抽 奖", help="印章主文案")
    parser.add_argument("--stamp-top", default="★ 拼图已完成 ★", help="印章顶部小字")
    parser.add_argument("--stamp-bottom", default="已完成抽奖", help="印章底部小字")
    parser.add_argument("--accent", default="#F47B2B", help="品牌强调色")
    parser.add_argument("--bg-page", default="#FFF7EC", help="页面背景色")
    parser.add_argument("--stamp-color", default="#B63E22", help="印章主色")
    parser.add_argument("--share-max-side", type=int, default=720, help="在线分享单页内嵌 WebP 最大边长（默认 720）")
    args = parser.parse_args()

    src_path = Path(args.image)
    out_root = Path(args.out)
    pkg_dir = out_root / "交付包"
    assets_dir = pkg_dir / "assets"
    webp_dir = assets_dir / "webp"

    cols, rows = args.cols, args.rows
    total = cols * rows
    # Ensure canvas is cleanly divisible by cols & rows
    lcm_rc = math.lcm(cols, rows)
    canvas = (args.canvas // lcm_rc) * lcm_rc
    cell_w, cell_h = canvas // cols, canvas // rows
    tab_unit = min(cell_w, cell_h) * (1.0 if (cols == 3 and rows == 2) else 0.94)
    v_edges, h_edges = generate_balanced_edges(rows, cols)

    # Parse custom piece names if provided
    custom_meta = {}
    if args.pieces_json:
        pj = Path(args.pieces_json)
        raw_list = json.loads(pj.read_text(encoding="utf-8") if pj.exists() else args.pieces_json)
        for item in raw_list:
            custom_meta[int(item["id"])] = item

    dirs = {
        "boards": assets_dir / "boards",
        "layers": assets_dir / "layers",
        "pieces": assets_dir / "pieces",
        "pieces_flat": assets_dir / "pieces_flat",
        "single_lit": assets_dir / "single_lit",
        "ui_assets": assets_dir / "ui_assets",
        "w_boards": webp_dir / "boards",
        "w_layers": webp_dir / "layers",
        "w_pieces": webp_dir / "pieces",
        "w_single_lit": webp_dir / "single_lit",
        "w_ui": webp_dir / "ui_assets",
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    src = Image.open(src_path).convert("RGB")
    w, h = src.size
    side = min(w, h)
    src = src.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2)).resize((canvas, canvas), Image.Resampling.LANCZOS)

    board_mask = rasterize_board_mask(canvas, args.corner_r)
    internal_dark = rasterize_internal_lines(rows, cols, cell_w, cell_h, tab_unit, v_edges, h_edges, canvas, 4.5, (0.0, 0.0))
    internal_light = rasterize_internal_lines(rows, cols, cell_w, cell_h, tab_unit, v_edges, h_edges, canvas, 2.2, (2.0, 2.0))

    gray_base = build_gray_base(src, board_mask, internal_dark, internal_light)
    save_dual(gray_base, dirs["boards"] / "board_0_empty_gray.png", dirs["w_boards"] / "board_0_empty_gray.webp")

    piece_masks, piece_layers, piece_centers, manifest_pieces = [], [], [], []
    pid = 0
    for r in range(rows):
        for c in range(cols):
            pid += 1
            code = f"piece_{pid:02d}"
            cm = custom_meta.get(pid, {})
            name = cm.get("name", f"碎片{pid}")
            desc = cm.get("desc", f"第 {r+1} 行第 {c+1} 列拼图区域")

            start, cmds = build_piece_path(r, c, rows, cols, cell_w, cell_h, args.corner_r, tab_unit, v_edges, h_edges)
            svg_d = path_to_svg_d(start, cmds)
            mask = rasterize_mask(start, cmds, canvas)
            piece_masks.append(mask)

            layer_rgba = make_bevel_piece(src, mask)
            piece_layers.append(layer_rgba)
            save_dual(layer_rgba, dirs["layers"] / f"layer_{code}.png", dirs["w_layers"] / f"layer_{code}.webp")

            flat_rgba = src.convert("RGBA")
            flat_rgba.putalpha(mask)
            piece_sh, piece_fl, bbox = make_cropped_piece(layer_rgba, flat_rgba, pad=36)
            save_dual(piece_sh, dirs["pieces"] / f"{code}.png", dirs["w_pieces"] / f"{code}.webp")
            save_dual(piece_fl, dirs["pieces_flat"] / f"{code}_flat.png", None)

            single_lit = add_golden_glow(gray_base, mask, layer_rgba)
            save_dual(single_lit, dirs["single_lit"] / f"map_lit_{pid:02d}.png", dirs["w_single_lit"] / f"map_lit_{pid:02d}.webp")

            cx, cy = int(c * cell_w + cell_w / 2), int(r * cell_h + cell_h / 2)
            piece_centers.append((cx, cy))
            x0, y0, x1, y1 = bbox
            manifest_pieces.append({
                "id": pid, "code": code, "name": name, "description": desc,
                "grid": {"row": r, "col": c},
                "cellCenter": {"x": cx, "y": cy},
                "bbox": {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0},
                "bboxPercent": {
                    "left": round(x0 / canvas * 100, 3), "top": round(y0 / canvas * 100, 3),
                    "width": round((x1 - x0) / canvas * 100, 3), "height": round((y1 - y0) / canvas * 100, 3),
                },
                "files": {
                    "alignedLayerPng": f"assets/layers/layer_{code}.png",
                    "alignedLayerWebp": f"assets/webp/layers/layer_{code}.webp",
                    "croppedShadowedPng": f"assets/pieces/{code}.png",
                    "croppedShadowedWebp": f"assets/webp/pieces/{code}.webp",
                    "croppedFlatPng": f"assets/pieces_flat/{code}_flat.png",
                    "singleLitMapPng": f"assets/single_lit/map_lit_{pid:02d}.png",
                    "singleLitMapWebp": f"assets/webp/single_lit/map_lit_{pid:02d}.webp",
                },
                "svgClipPath": svg_d,
            })

    gray_num = add_slot_badges(gray_base, piece_centers, canvas)
    save_dual(gray_num, dirs["boards"] / "board_0_empty_gray_numbered.png", dirs["w_boards"] / "board_0_empty_gray_numbered.webp")

    prog = gray_base.copy()
    for i in range(total - 1):
        prog = zero_transparent_rgb(Image.alpha_composite(prog, piece_layers[i]))
        save_dual(prog, dirs["boards"] / f"board_{i+1}_of_{total}.png", dirs["w_boards"] / f"board_{i+1}_of_{total}.webp")

    complete = make_complete_board(src, board_mask)
    save_dual(complete, dirs["boards"] / "board_complete.png", dirs["w_boards"] / "board_complete.webp")

    save_ui_svgs(dirs["ui_assets"], args.stamp_text, args.stamp_top, args.stamp_bottom, args.stamp_color)

    boards_manifest = {
        "emptyGray": "assets/boards/board_0_empty_gray.png",
        "emptyGrayWebp": "assets/webp/boards/board_0_empty_gray.webp",
        "emptyGrayNumbered": "assets/boards/board_0_empty_gray_numbered.png",
        "emptyGrayNumberedWebp": "assets/webp/boards/board_0_empty_gray_numbered.webp",
        "complete": "assets/boards/board_complete.png",
        "completeWebp": "assets/webp/boards/board_complete.webp",
    }
    ui_manifest = {
        "lockBadge": "assets/ui_assets/badge_lock.svg",
        "glowSunburst": "assets/ui_assets/glow_sunburst.svg",
        "completeBadge": "assets/ui_assets/badge_complete.svg",
    }

    if not args.no_drawn:
        stamp = make_drawn_stamp(args.stamp_text, args.stamp_top, args.stamp_bottom, args.stamp_color)
        save_dual(stamp, dirs["ui_assets"] / "stamp_drawn.png", dirs["w_ui"] / "stamp_drawn.webp")
        drawn_board = make_drawn_board(src, board_mask, stamp, canvas)
        save_dual(drawn_board, dirs["boards"] / "board_drawn.png", dirs["w_boards"] / "board_drawn.webp")
        boards_manifest["drawnCompleted"] = "assets/boards/board_drawn.png"
        boards_manifest["drawnCompletedWebp"] = "assets/webp/boards/board_drawn.webp"
        ui_manifest["drawnStampSvg"] = "assets/ui_assets/stamp_drawn.svg"
        ui_manifest["drawnStampPng"] = "assets/ui_assets/stamp_drawn.png"
        ui_manifest["drawnStampWebp"] = "assets/webp/ui_assets/stamp_drawn.webp"

    # Seamless QA check
    sum_mask = np.zeros((canvas, canvas), dtype=np.int32)
    for m in piece_masks:
        sum_mask += np.array(m, dtype=np.int32)
    interior = np.array(board_mask) == 255
    min_sum, max_sum = int(sum_mask[interior].min()), int(sum_mask[interior].max())

    manifest = {
        "schemaVersion": "1.2.0",
        "title": f"{args.title} · {total}格拼图前端素材包",
        "canvas": {"width": canvas, "height": canvas, "cornerRadius": args.corner_r},
        "grid": {"columns": cols, "rows": rows, "totalPieces": total},
        "designTokens": {
            "bgPage": args.bg_page, "bgCard": "#FFFFFF",
            "brandOrange": args.accent, "brandOrangeDark": "#D95E14",
            "brandGold": "#E8B84B", "stampCrimson": args.stamp_color,
            "textPrimary": "#2E2018", "textSecondary": "#7B6659",
            "unlitGray": "#B8BEC6", "borderWarm": "#F0DFC8",
        },
        "boards": boards_manifest,
        "uiAssets": ui_manifest,
        "pieces": manifest_pieces,
        "qaCheck": {"seamlessInteriorAlphaMin": min_sum, "seamlessInteriorAlphaMax": max_sum},
    }
    (pkg_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    write_readme(pkg_dir, manifest)
    readme_md = (pkg_dir / "README.md").read_text(encoding="utf-8")

    # Build shareable compact HTML + offline copy inside package
    share_html = out_root / "研发交付单-在线分享版.html"
    build_share_html(pkg_dir, share_html, manifest, readme_md, args.share_max_side)
    (pkg_dir / "设计稿与交互联调页.html").write_text(share_html.read_text(encoding="utf-8"), encoding="utf-8")

    # Build dual ZIPs
    zip_full = out_root / "完整交付包-全量版.zip"
    zip_webp = out_root / "完整交付包-轻量WebP版.zip"
    zip_folder(pkg_dir, zip_full)
    zip_folder(pkg_dir, zip_webp, exclude_prefixes=(
        "assets/boards/", "assets/layers/", "assets/pieces/", "assets/pieces_flat/", "assets/single_lit/", "assets/ui_assets/stamp_drawn.png"
    ))

    print(f"OK: {total}格拼图全套交付包生成完毕 -> {out_root}")
    print(f"  Seamless QA: min={min_sum}, max={max_sum} (ideal=255)")
    print(f"  Share HTML:  {share_html.name} ({share_html.stat().st_size/1024:.1f} KB)")
    print(f"  WebP ZIP:    {zip_webp.name} ({zip_webp.stat().st_size/1024/1024:.2f} MB)")
    print(f"  Full ZIP:    {zip_full.name} ({zip_full.stat().st_size/1024/1024:.2f} MB)")


if __name__ == "__main__":
    main()
