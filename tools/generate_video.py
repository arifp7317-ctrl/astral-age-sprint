#!/usr/bin/env python3
"""Generate 'The Starlight Pilgrim' — a 60s vertical 80s New Age space-magic
fantasy video for the make.fun Astral Age Sprint bounty.

Everything is drawn procedurally with numpy/PIL (nebula noise, starfields,
chrome geometry, glowing sigils, a hooded traveller silhouette) and the
soundtrack is synthesized from scratch. No borrowed footage, art, music or
characters. Run on your own machine:

    python3 tools/generate_video.py

Writes video.mp4 (1080x1920, 30fps, H.264 + AAC) at the repo root, then the
keyframes sheet with the exact ffmpeg commands from the competition rules.
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

W, H = 1080, 1920          # final frame
BW, BH = 1240, 2204        # base canvas (zoom headroom)
FPS = 30
SHOT = 7.5                 # seconds per shot
NSHOTS = 8
DUR = SHOT * NSHOTS        # 60 s

FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
FONT_SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ---------------------------------------------------------------- helpers
def value_noise(w, h, cell, seed):
    rng = np.random.default_rng(seed)
    gw, gh = w // cell + 2, h // cell + 2
    grid = rng.random((gh, gw)).astype(np.float32)
    img = Image.fromarray((grid * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def fbm(w, h, seed, cells=(96, 48, 24, 12)):
    n = np.zeros((h, w), dtype=np.float32)
    amp, tot = 1.0, 0.0
    for cell in cells:
        n += amp * value_noise(w, h, cell, seed + cell)
        tot += amp
        amp *= 0.5
    return n / tot


def color_map(field, stops):
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    out = np.zeros(field.shape + (3,), dtype=np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(field, xs, cols[:, ch])
    return out


def to_img(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def screen(a, b):
    A = np.asarray(a, dtype=np.float32)
    B = np.asarray(b, dtype=np.float32)
    return to_img(255.0 - (255.0 - A) * (255.0 - B) / 255.0)


def vignette(img, strength=0.45):
    yy, xx = np.mgrid[0:img.height, 0:img.width].astype(np.float32)
    cx, cy = img.width / 2.0, img.height / 2.0
    d = np.sqrt(((xx - cx) / (img.width * 0.62)) ** 2 + ((yy - cy) / (img.height * 0.62)) ** 2)
    mask = np.clip(1.0 - strength * np.clip(d - 0.55, 0, 1) ** 1.5, 0, 1)
    arr = np.asarray(img, dtype=np.float32) * mask[..., None]
    return to_img(arr)


def add_stars(img, seed, n=260, ymax=1.0, bright=1.0):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x = rng.uniform(0, img.width)
        y = rng.uniform(0, img.height * ymax)
        r = rng.uniform(0.6, 2.2) * bright
        a = int(rng.uniform(90, 255))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
        if r > 1.7 and rng.random() < 0.25:
            L = r * 4
            d.line([x - L, y, x + L, y], fill=(255, 255, 255, a // 2), width=1)
            d.line([x, y - L, x, y + L], fill=(255, 255, 255, a // 2), width=1)
    return img


def nebula_base(seed, stops, stars=260, dark_top=True):
    f = fbm(BW, BH, seed)
    # stretch contrast and bias the field so colours pool in clouds
    f = np.clip((f - 0.42) * 1.9, 0, 1) ** 1.25
    arr = color_map(f, stops)
    img = to_img(arr)
    if dark_top:
        # darken the very top so titles stay readable
        grad = np.linspace(0.55, 1.0, BH, dtype=np.float32)[:, None, None]
        img = to_img(np.asarray(img, dtype=np.float32) * grad)
    add_stars(img, seed + 7, n=stars)
    return vignette(img, 0.4)


def glow_copy(img, blur=16):
    return img.filter(ImageFilter.GaussianBlur(blur))


def crystal(d, x, base_y, w, h, tilt=0.0, hue=(150, 190, 235)):
    """A chrome crystal shard; d is an ImageDraw on an RGB image."""
    top_x = x + tilt * h
    pts = [(top_x, base_y - h),
           (x - w / 2, base_y - h * 0.25),
           (x - w * 0.32, base_y),
           (x + w * 0.32, base_y),
           (x + w / 2, base_y - h * 0.25)]
    # left facet (bright), right facet (dark), centre sheen
    d.polygon([(top_x, base_y - h), (x - w / 2, base_y - h * 0.25),
               (x - w * 0.32, base_y), (x, base_y)], fill=(200, 225, 255))
    d.polygon([(top_x, base_y - h), (x + w / 2, base_y - h * 0.25),
               (x + w * 0.32, base_y), (x, base_y)], fill=(70, 95, 140))
    d.polygon([(top_x, base_y - h), (x - w * 0.12, base_y - h * 0.35),
               (x + w * 0.12, base_y - h * 0.35)], fill=(235, 245, 255))
    d.line([(top_x, base_y - h), (x - w / 2, base_y - h * 0.25)], fill=(255, 255, 255), width=3)
    d.line([(top_x, base_y - h), (x + w / 2, base_y - h * 0.25)], fill=(220, 235, 255), width=3)


def draw_traveller(layer, x, feet_y, s, rim=(150, 205, 255), staff=True, orb=True):
    """Hooded traveller silhouette on an RGBA layer. x = centre, feet_y = base,
    s = figure height in px. Rim light on the upper-left edge."""
    d = ImageDraw.Draw(layer)
    # --- rim pass (offset up-left, will be blurred by caller if wanted)
    rim_pts = cloak_points(x - 3, feet_y - 3, s)
    d.polygon(rim_pts, fill=rim + (255,))
    hood_cx, hood_cy, hood_r = x - 3, feet_y - 3 - s * 0.90, s * 0.115
    d.ellipse([hood_cx - hood_r, hood_cy - hood_r, hood_cx + hood_r, hood_cy + hood_r],
              fill=rim + (255,))
    # --- body pass
    body = (10, 10, 20, 255)
    d.polygon(cloak_points(x, feet_y, s), fill=body)
    d.ellipse([hood_cx + 3, hood_cy + 3 - hood_r, hood_cx + 3 + hood_r, hood_cy + 3 + hood_r],
              fill=body)
    # pointed hood tip
    d.polygon([(hood_cx - hood_r * 0.7, hood_cy - hood_r * 0.4),
               (hood_cx + hood_r * 0.55, hood_cy - hood_r * 1.55),
               (hood_cx + hood_r * 0.85, hood_cy - hood_r * 0.25)], fill=body)
    # face shadow + two faint glowing eyes
    d.ellipse([hood_cx - hood_r * 0.45, hood_cy - hood_r * 0.35,
               hood_cx + hood_r * 0.45, hood_cy + hood_r * 0.45], fill=(2, 2, 6, 255))
    d.ellipse([hood_cx - hood_r * 0.28, hood_cy - hood_r * 0.12,
               hood_cx - hood_r * 0.10, hood_cy + hood_r * 0.06], fill=(170, 225, 255, 255))
    d.ellipse([hood_cx + hood_r * 0.10, hood_cy - hood_r * 0.12,
               hood_cx + hood_r * 0.28, hood_cy + hood_r * 0.06], fill=(170, 225, 255, 255))
    if staff:
        sx = x + s * 0.17
        d.line([sx, feet_y - s * 0.15, sx, feet_y - s * 1.02], fill=body, width=max(3, int(s * 0.012)))
        if orb:
            ox, oy, orad = sx, feet_y - s * 1.06, s * 0.055
            d.ellipse([ox - orad, oy - orad, ox + orad, oy + orad], fill=(190, 235, 255, 255))


def cloak_points(x, feet_y, s):
    # a cloak that flares from narrow shoulders to a wide hem
    return [(x - s * 0.085, feet_y - s * 0.86),
            (x - s * 0.115, feet_y - s * 0.62),
            (x - s * 0.155, feet_y - s * 0.30),
            (x - s * 0.175, feet_y),
            (x + s * 0.175, feet_y),
            (x + s * 0.155, feet_y - s * 0.30),
            (x + s * 0.115, feet_y - s * 0.62),
            (x + s * 0.085, feet_y - s * 0.86)]


def sigil_layer(cx, cy, r, color=(90, 230, 255), seed=5):
    layer = Image.new("RGB", (BW, BH), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rad, w in [(r, 6), (r * 0.82, 3), (r * 0.55, 4), (r * 0.30, 3)]:
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=color, width=w)
    rng = np.random.default_rng(seed)
    for k in range(24):
        a = 2 * math.pi * k / 24
        x1 = cx + math.cos(a) * r * 0.86
        y1 = cy + math.sin(a) * r * 0.86
        x2 = cx + math.cos(a) * r * 0.98
        y2 = cy + math.sin(a) * r * 0.98
        d.line([x1, y1, x2, y2], fill=color, width=4)
    # inner star
    pts = []
    for k in range(10):
        ang = math.pi * k / 5 - math.pi / 2
        rad = r * 0.52 if k % 2 == 0 else r * 0.22
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    d.polygon(pts, outline=color, width=4)
    # rune ticks around the inner ring
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.26
        x1 = cx + math.cos(a) * r * 0.62
        y1 = cy + math.sin(a) * r * 0.62
        x2 = cx + math.cos(a + 0.18) * r * 0.70
        y2 = cy + math.sin(a + 0.18) * r * 0.70
        d.line([x1, y1, x2, y2], fill=color, width=3)
    return layer


def planet_layer(cx, cy, r, seed=11):
    """Ringed planet with horizontal bands, on an RGBA layer."""
    layer = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    # bands as a numpy disc
    yy, xx = np.mgrid[0:BH, 0:BW].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 1.08) ** 2)
    inside = dist <= r
    band = 0.5 + 0.5 * np.sin((yy - cy) * 0.045 + 1.2 * np.sin((yy - cy) * 0.011))
    base = np.zeros((BH, BW, 3), dtype=np.float32)
    c1 = np.array([235, 190, 150], dtype=np.float32)
    c2 = np.array([150, 110, 170], dtype=np.float32)
    c3 = np.array([90, 70, 130], dtype=np.float32)
    m = band[..., None]
    base = np.where(m > 0.66, c1, np.where(m > 0.33, c2, c3))
    # terminator shadow on the right side
    shade = np.clip(1.0 - 0.85 * np.clip((xx - cx) / r, 0, 1) ** 1.4, 0.15, 1.0)
    base *= shade[..., None]
    alpha = np.where(inside, 255, 0).astype(np.uint8)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    img.putalpha(Image.fromarray(alpha, "L"))
    layer.alpha_composite(img)
    d = ImageDraw.Draw(layer)
    # ring: two ellipses, back half hidden behind the planet is skipped
    for wdt, col in [(26, (210, 190, 230, 170)), (10, (255, 240, 220, 220))]:
        d.ellipse([cx - r * 1.75, cy - r * 0.34, cx + r * 1.75, cy + r * 0.34],
                  outline=col, width=wdt)
    return layer


def aurora_array(phase, palette=((90, 255, 190), (80, 160, 255), (200, 120, 255))):
    """Flowing aurora ribbons as an RGB float array (BH x BW x 3)."""
    yy, xx = np.mgrid[0:BH, 0:BW].astype(np.float32)
    out = np.zeros((BH, BW, 3), dtype=np.float32)
    for i, (band_y, amp, freq, col) in enumerate(
            [(520, 90, 0.004, palette[0]), (760, 120, 0.003, palette[1]),
             (1010, 80, 0.005, palette[2])]):
        yc = band_y + amp * np.sin(xx * freq + phase + i * 1.7) + 40 * np.sin(xx * 0.0012 + phase * 0.6)
        g = np.exp(-((yy - yc) ** 2) / (2 * 55.0 ** 2))
        strength = 0.5 + 0.5 * np.sin(xx * 0.002 + phase * 1.3 + i)
        for ch in range(3):
            out[..., ch] += g * (0.35 + 0.65 * strength) * col[ch] * 0.55
    return out


def title_text(img, text, y, size=64, color=(235, 240, 255), spacing=14):
    d = ImageDraw.Draw(img, "RGBA")
    font = ImageFont.truetype(FONT_SERIF, size)
    # letterspaced draw
    widths = [d.textlength(ch, font=font) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = (img.width - total) / 2
    for ch, wch in zip(text, widths):
        d.text((x, y), ch, font=font, fill=color + (235,))
        x += wch + spacing
    return img


def small_text(img, text, y, size=30, color=(200, 215, 240)):
    d = ImageDraw.Draw(img, "RGBA")
    font = ImageFont.truetype(FONT_SANS, size)
    w = d.textlength(text, font=font)
    d.text(((img.width - w) / 2, y), text, font=font, fill=color + (210,))
    return img

# ---------------------------------------------------------------- shot construction
DEEP = [(0.0, (8, 6, 26)), (0.35, (28, 14, 64)), (0.6, (90, 40, 120)),
        (0.8, (190, 80, 140)), (1.0, (255, 170, 110))]
TEAL = [(0.0, (6, 10, 28)), (0.4, (16, 40, 80)), (0.65, (40, 110, 140)),
        (0.85, (140, 90, 170)), (1.0, (255, 190, 140))]
VIOLET = [(0.0, (10, 6, 30)), (0.4, (40, 18, 80)), (0.65, (110, 50, 140)),
          (0.85, (200, 100, 150)), (1.0, (255, 180, 120))]
DUSK = [(0.0, (12, 8, 34)), (0.4, (52, 24, 84)), (0.65, (130, 60, 110)),
        (0.85, (220, 120, 110)), (1.0, (255, 200, 140))]


def ridge_layer(y_base, color=(8, 8, 18), seed=3, glow=(255, 170, 110)):
    layer = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed)
    pts = [(0, BH)]
    xs = np.linspace(0, BW, 14)
    ys = y_base + rng.uniform(-46, 46, size=len(xs))
    pts += list(zip(xs, ys)) + [(BW, BH)]
    d.polygon(pts, fill=color + (255,))
    # horizon glow line
    glow_img = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_img)
    gd.line(list(zip(xs, ys)), fill=glow + (200,), width=5)
    glow_img = glow_img.filter(ImageFilter.GaussianBlur(10))
    layer = Image.alpha_composite(layer, glow_img)
    return layer


def ground_shade(img, y0=1500):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, y0, BW, BH], fill=(5, 5, 14, 150))
    return img


def add_traveller(base, x, feet_y, s, rim=(150, 205, 255), staff=True, orb=True):
    rim_layer = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    draw_traveller(rim_layer, x, feet_y, s, rim=rim, staff=staff, orb=orb)
    # soft rim halo: blur the rim-coloured shapes only
    halo = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.polygon(cloak_points(x - 4, feet_y - 4, s), fill=rim + (90,))
    halo = halo.filter(ImageFilter.GaussianBlur(14))
    base = Image.alpha_composite(base.convert("RGBA"), halo)
    base = Image.alpha_composite(base, rim_layer)
    return base


def shot1():
    base = nebula_base(101, DEEP)
    base = Image.alpha_composite(base.convert("RGBA"), planet_layer(820, 560, 330))
    base = Image.alpha_composite(base, ridge_layer(1780, seed=3))
    base = add_traveller(base, int(BW * 0.42), int(BH * 0.87), 430)
    base = base.convert("RGB")
    title_text(base, "ASTRAL AGE", 150, size=66)
    small_text(base, "T H E   S T A R L I G H T   P I L G R I M", 250, size=28)
    return {"base": base, "zoom": (1.0, 1.12), "center": ((BW * 0.5, BH * 0.42), (BW * 0.5, BH * 0.42)),
            "particles": (201, 70, (255, 210, 140))}


def shot2():
    base = nebula_base(202, TEAL)
    # crystal cluster with glow
    glow_img = Image.new("RGB", (BW, BH), (0, 0, 0))
    gd = ImageDraw.Draw(glow_img)
    d = ImageDraw.Draw(base)
    shards = [(300, 2050, 150, 620, -0.06), (470, 2080, 200, 820, 0.04),
              (660, 2060, 170, 700, -0.03), (850, 2080, 210, 900, 0.05),
              (1020, 2060, 140, 560, -0.05), (180, 2070, 110, 420, 0.08)]
    for x, by, w, h, tilt in shards:
        crystal(gd, x, by, w, h, tilt)
    base = screen(base, glow_copy(glow_img, 22))
    d = ImageDraw.Draw(base)
    for x, by, w, h, tilt in shards:
        crystal(d, x, by, w, h, tilt)
    base = ground_shade(base, 1950)
    base = add_traveller(base, int(BW * 0.30), int(BH * 0.90), 380)
    return {"base": base.convert("RGB"), "zoom": (1.05, 1.15),
            "center": ((BW * 0.35, BH * 0.55), (BW * 0.62, BH * 0.50)),
            "particles": (202, 50, (140, 230, 255))}


def shot3():
    base = nebula_base(303, VIOLET)
    sig = sigil_layer(BW // 2, 1350, 300)
    base = screen(base, glow_copy(sig, 26))
    base = screen(base, sig)
    base = ground_shade(base, 1850)
    base = add_traveller(base, BW // 2, int(BH * 0.82), 360)
    pulse = sig  # per-frame pulse handled by overlay
    return {"base": base.convert("RGB"), "zoom": (1.0, 1.10),
            "center": ((BW * 0.5, BH * 0.60), (BW * 0.5, BH * 0.60)),
            "particles": (203, 60, (120, 235, 255)),
            "pulse_layer": pulse, "pulse_alpha": (0.15, 0.45)}


def shot4():
    base = nebula_base(404, DUSK)
    # chrome monolith: dark body with a vertical sheen, bright rim, big runes
    mono = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    md = ImageDraw.Draw(mono)
    x0, y0, x1, y1 = 640, 620, 980, 1980
    # soft cyan glow behind the slab
    halo = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.rounded_rectangle([x0 - 30, y0 - 30, x1 + 30, y1 + 30], radius=80,
                         fill=(70, 160, 220, 110))
    mono = Image.alpha_composite(mono, halo.filter(ImageFilter.GaussianBlur(30)))
    md = ImageDraw.Draw(mono)
    md.rounded_rectangle([x0, y0, x1, y1], radius=60, fill=(52, 62, 92, 255))
    md.rounded_rectangle([x0 + 26, y0 + 26, x1 - 26, y1 - 26], radius=46,
                         outline=(215, 230, 255, 255), width=8)
    # vertical sheen band
    md.polygon([(x0 + 70, y0), (x0 + 210, y0), (x0 + 110, y1), (x0 - 10, y1)],
               fill=(255, 255, 255, 46))
    md.line([x0 + 4, y0 + 60, x0 + 4, y1 - 60], fill=(240, 248, 255, 255), width=6)
    # big bright runes
    rng = np.random.default_rng(9)
    for ky in range(y0 + 170, y1 - 140, 150):
        for kx in range(x0 + 80, x1 - 90, 100):
            if rng.random() < 0.65:
                md.rectangle([kx, ky, kx + 52, ky + 16], fill=(120, 245, 255, 255))
    base = Image.alpha_composite(base.convert("RGBA"), mono)
    base = Image.alpha_composite(base, ridge_layer(1830, seed=8, glow=(255, 150, 90)))
    base = add_traveller(base, int(BW * 0.28), int(BH * 0.90), 400)
    return {"base": base.convert("RGB"), "zoom": (1.08, 1.18),
            "center": ((BW * 0.62, BH * 0.55), (BW * 0.62, BH * 0.55)),
            "particles": (204, 40, (255, 200, 150))}


def shot5():
    base = nebula_base(505, [(0.0, (8, 8, 24)), (0.5, (24, 26, 64)),
                             (1.0, (90, 70, 140))], stars=420)
    base = Image.alpha_composite(base.convert("RGBA"), ridge_layer(1900, seed=12, glow=(120, 255, 190)))
    base = add_traveller(base, BW // 2, int(BH * 0.92), 300)
    return {"base": base.convert("RGB"), "zoom": (1.0, 1.06),
            "center": ((BW * 0.5, BH * 0.45), (BW * 0.5, BH * 0.45)),
            "particles": (205, 46, (180, 255, 210)), "aurora": True}


def shot6():
    base = nebula_base(606, VIOLET)
    tx, ty, s = BW // 2, int(BH * 0.93), 900
    base = add_traveller(base, tx, ty, s, rim=(190, 220, 255), staff=True, orb=True)
    # big orb glow (static part baked in)
    ox, oy = tx + int(s * 0.17), ty - int(s * 1.06)
    glow = Image.new("RGB", (BW, BH), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([ox - 190, oy - 190, ox + 190, oy + 190], fill=(120, 200, 255))
    base = screen(base.convert("RGB"), glow_copy(glow, 60))
    return {"base": base, "zoom": (1.02, 1.12),
            "center": ((BW * 0.5, BH * 0.55), (BW * 0.5, BH * 0.55)),
            "particles": (206, 60, (190, 235, 255)),
            "orb": (ox, oy)}


def shot7():
    base = nebula_base(707, DEEP)
    base = Image.alpha_composite(base.convert("RGBA"), ridge_layer(1900, seed=15, glow=(140, 220, 255)))
    base = add_traveller(base, BW // 2, int(BH * 0.93), 380)
    return {"base": base.convert("RGB"), "zoom": (1.0, 1.08),
            "center": ((BW * 0.5, BH * 0.42), (BW * 0.5, BH * 0.42)),
            "particles": (207, 56, (150, 220, 255)), "portal": (BW // 2, 780)}


def shot8():
    base = nebula_base(808, DUSK)
    base = Image.alpha_composite(base.convert("RGBA"), ridge_layer(1880, seed=18, glow=(255, 200, 130)))
    base = add_traveller(base, BW // 2, int(BH * 0.91), 520)
    title_text(base, "ASTRAL AGE", 150, size=60)
    small_text(base, "T O   B E   C O N T I N U E D", 240, size=26)
    return {"base": base.convert("RGB"), "zoom": (1.05, 1.15),
            "center": ((BW * 0.5, BH * 0.50), (BW * 0.5, BH * 0.50)),
            "particles": (208, 80, (255, 220, 160)), "portal": (BW // 2, 700)}


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]


# ---------------------------------------------------------------- frame rendering
def make_particles(seed, n, color):
    rng = np.random.default_rng(seed)
    return {
        "x": rng.uniform(0, W, n), "y": rng.uniform(0, H, n),
        "r": rng.uniform(1.0, 3.2, n), "vx": rng.uniform(-6, 6, n),
        "vy": rng.uniform(-14, -4, n), "ph": rng.uniform(0, 6.28, n),
        "sp": rng.uniform(0.6, 2.2, n), "color": color,
    }


def draw_particles(frame, parts, t):
    d = ImageDraw.Draw(frame, "RGBA")
    n = len(parts["x"])
    for i in range(n):
        x = (parts["x"][i] + parts["vx"][i] * t) % W
        y = (parts["y"][i] + parts["vy"][i] * t) % H
        a = int(110 + 120 * math.sin(t * parts["sp"][i] * 2 + parts["ph"][i]))
        a = max(20, min(255, a))
        r = parts["r"][i]
        c = parts["color"]
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
    return frame


def portal_overlay(t, cx, cy, pulse=1.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 1.15) ** 2)
    R = 330 * (1 + 0.03 * math.sin(t * 2.4))
    ring = np.exp(-((r - R) ** 2) / (2 * 26.0 ** 2)) * 235
    core = np.exp(-(r ** 2) / (2 * 150.0 ** 2)) * 225 * pulse
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[..., 0] = (ring * 0.55 + core * 0.75)
    arr[..., 1] = (ring * 0.85 + core * 0.95)
    arr[..., 2] = (ring + core)
    return to_img(arr)


def render_frame(shot, t):
    """t in [0,1] across the shot. Returns an RGB PIL image W x H."""
    s0, s1 = shot["zoom"]
    s = s0 + (s1 - s0) * t
    cw, ch = int(BW / s), int(BH / s)
    (cx0, cy0), (cx1, cy1) = shot["center"]
    cx = cx0 + (cx1 - cx0) * t
    cy = cy0 + (cy1 - cy0) * t
    x0 = int(np.clip(cx - cw / 2, 0, BW - cw))
    y0 = int(np.clip(cy - ch / 2, 0, BH - ch))
    frame = shot["base"].crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
    if "pulse_layer" in shot:
        lo, hi = shot["pulse_alpha"]
        alpha = lo + (hi - lo) * (0.5 + 0.5 * math.sin(t * math.pi * 4))
        pl = shot["pulse_layer"].crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
        frame = Image.blend(frame, screen(frame, pl), alpha)
    if shot.get("aurora"):
        au = aurora_array_at(W, H, t * 2.2)
        frame = screen(frame, au)
    if "portal" in shot:
        pcx, pcy = shot["portal"]
        # map base coords to frame coords
        fx = (pcx - x0) / cw * W
        fy = (pcy - y0) / ch * H
        po = portal_overlay(t, fx, fy)
        frame = screen(frame, po)
    if "orb" in shot:
        ox, oy = shot["orb"]
        fx = (ox - x0) / cw * W
        fy = (oy - y0) / ch * H
        pulse = 0.75 + 0.25 * math.sin(t * math.pi * 3)
        gl = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.ellipse([fx - 130 * pulse, fy - 130 * pulse, fx + 130 * pulse, fy + 130 * pulse],
                   fill=(110, 190, 255))
        frame = screen(frame, glow_copy(gl, 40))
    frame = draw_particles(frame, shot["_parts"], t * SHOT)
    return frame


def aurora_array_at(w, h, phase):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = np.zeros((h, w, 3), dtype=np.float32)
    for i, (band_y, amp, freq, col) in enumerate(
            [(650, 70, 0.007, (90, 255, 190)), (900, 95, 0.005, (80, 160, 255)),
             (1150, 60, 0.009, (200, 120, 255))]):
        yc = band_y + amp * np.sin(xx * freq + phase + i * 1.7) + 24 * np.sin(xx * 0.0022 + phase * 0.6)
        g = np.exp(-((yy - yc) ** 2) / (2 * 52.0 ** 2))
        strength = 0.5 + 0.5 * np.sin(xx * 0.0035 + phase * 1.3 + i)
        for ch in range(3):
            out[..., ch] += g * (0.35 + 0.65 * strength) * col[ch] * 0.8
    return to_img(out)


def render_segment(idx, shot, out_path):
    nframes = int(SHOT * FPS)
    shot["_parts"] = make_particles(*shot["particles"])
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(nframes):
        t = f / nframes
        frame = render_frame(shot, t)
        proc.stdin.write(np.asarray(frame, dtype=np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for segment {idx}")
    print(f"  segment {idx} done ({nframes} frames) -> {out_path}", flush=True)


# ---------------------------------------------------------------- audio
def synth_audio(path, duration=DUR):
    sr = 44100
    n = int(sr * duration)
    t = np.arange(n, dtype=np.float32) / sr
    chords = [
        (110.00, 164.81, 196.00, 246.94, 261.63),   # Am9
        (87.31, 110.00, 130.81, 164.81),           # Fmaj7
        (130.81, 164.81, 196.00, 246.94),          # Cmaj7
        (98.00, 123.47, 146.83, 164.81),           # G6
    ]
    chord_len = duration / len(chords)
    audio = np.zeros(n, dtype=np.float32)
    for ci, freqs in enumerate(chords):
        start = int(ci * chord_len * sr)
        end = int(min((ci + 1) * chord_len, duration) * sr)
        tt = t[start:end] - ci * chord_len
        env = np.minimum(1.0, tt / 2.0) * np.minimum(1.0, (chord_len - tt) / 3.0 + 0.15)
        env = np.clip(env, 0, 1)
        for f in freqs:
            for det in (1.0, 1.004):
                osc = np.sin(2 * np.pi * f * det * tt)
                osc += 0.30 * np.sin(2 * np.pi * f * 2 * det * tt)
                osc += 0.12 * np.sin(2 * np.pi * f * 3 * det * tt)
                audio[start:end] += 0.055 * osc * env
        # sub drone on the chord root
        audio[start:end] += 0.10 * np.sin(2 * np.pi * freqs[0] / 2 * tt) * env
    # bell plucks, pentatonic
    rng = np.random.default_rng(42)
    penta = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    for _ in range(14):
        at = rng.uniform(2, duration - 3)
        f = penta[rng.integers(0, len(penta))]
        i0 = int(at * sr)
        ln = int(2.2 * sr)
        tt = np.arange(ln, dtype=np.float32) / sr
        pluck = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.2)
        pluck += 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 3.0)
        audio[i0:i0 + ln] += 0.16 * pluck
    # soft shimmer
    noise = rng.standard_normal(n).astype(np.float32)
    shimmer = np.zeros(n, dtype=np.float32)
    shimmer[1:] = 0.995 * shimmer[:-1] + 0.005 * noise[1:]
    audio += 0.012 * shimmer
    # fade in/out
    fade = np.minimum(1.0, t / 1.5) * np.minimum(1.0, (duration - t) / 2.5)
    audio *= np.clip(fade, 0, 1)
    peak = np.max(np.abs(audio))
    audio = (audio / peak * 0.85 * 32767).astype(np.int16)
    stereo = np.repeat(audio[:, None], 2, axis=1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    print(f"  audio done -> {path}", flush=True)


# ---------------------------------------------------------------- assembly
def assemble(tmpdir):
    segs = [os.path.join(tmpdir, f"seg-{i}.mp4") for i in range(NSHOTS)]
    # xfade chain: 7 fades of 0.8s, offsets 6.7, 13.4, ...
    inputs = []
    for s in segs:
        inputs += ["-i", s]
    filt = "[0:v][1:v]xfade=transition=fade:duration=0.8:offset=6.7[x1]"
    cur = "x1"
    total = 2 * SHOT - 0.8
    for k in range(2, NSHOTS):
        off = 6.7 * k
        filt += f";[{cur}][{k}:v]xfade=transition=fade:duration=0.8:offset={off:.1f}[x{k}]"
        cur = f"x{k}"
        total += SHOT - 0.8
    filt += f";[{cur}]format=yuv420p[vout]"
    out = os.path.join(ROOT, "video.mp4")
    audio = os.path.join(tmpdir, "audio.wav")
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + [
        "-i", audio, "-filter_complex", filt,
        "-map", "[vout]", "-map", f"{NSHOTS}:a",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "128k", "-shortest", out]
    print("  assembling video.mp4 ...", flush=True)
    subprocess.run(cmd, check=True)
    print(f"  video done -> {out} ({os.path.getsize(out)/1e6:.1f} MB)", flush=True)
    return out


def make_keyframes():
    import shutil
    tmp = os.path.join(ROOT, ".kf_tmp")
    os.makedirs(tmp, exist_ok=True)
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", os.path.join(ROOT, "video.mp4")],
                       capture_output=True, text=True, check=True).stdout.strip()
    dur = float(d)
    print(f"  video duration {dur:.2f}s", flush=True)
    for i in range(8):
        t = (i + 0.5) * dur / 8
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}",
                        "-i", os.path.join(ROOT, "video.mp4"), "-frames:v", "1",
                        "-vf", "scale=248:441:force_original_aspect_ratio=decrease,"
                               "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
                        os.path.join(tmp, f"still-{i}.png")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i",
                    os.path.join(tmp, "still-%d.png"),
                    "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
                    "-q:v", "3", os.path.join(ROOT, "keyframes.jpg")], check=True)
    kf = os.path.join(ROOT, "keyframes.jpg")
    size = os.path.getsize(kf)
    print(f"  keyframes.jpg {size} bytes", flush=True)
    if size > 1048576:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i",
                        os.path.join(tmp, "still-%d.png"),
                        "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
                        "-q:v", "8", kf], check=True)
        print(f"  re-encoded at q8: {os.path.getsize(kf)} bytes", flush=True)
    shutil.rmtree(tmp)


def main():
    tmpdir = os.path.join(ROOT, ".build_tmp")
    os.makedirs(tmpdir, exist_ok=True)
    shots = [fn() for fn in SHOTS]
    for i, shot in enumerate(shots):
        print(f"rendering shot {i + 1}/8 ...", flush=True)
        render_segment(i, shot, os.path.join(tmpdir, f"seg-{i}.mp4"))
    synth_audio(os.path.join(tmpdir, "audio.wav"))
    assemble(tmpdir)
    make_keyframes()
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
