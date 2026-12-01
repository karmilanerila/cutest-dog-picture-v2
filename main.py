#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — V2 entry.

A husky puppy sitting in fresh snow at dusk, wearing a red knitted scarf,
big blue eyes looking up, pine trees and falling snowflakes behind it.

Procedural, standard-library only, fully deterministic: two runs produce
byte-identical PNG output. Writes one image to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png), max 1024x1024, well under 1 MiB.
"""

import hashlib
import math
import os
import random
import struct
import zlib

# Working canvas is rendered at 2x and box-downsampled for smooth edges.
SS = 2
OUT_W = 768
OUT_H = 768
W = OUT_W * SS
H = OUT_H * SS

SEED = 20261201


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (
        int(round(lerp(c1[0], c2[0], t))),
        int(round(lerp(c1[1], c2[1], t))),
        int(round(lerp(c1[2], c2[2], t))),
    )


class Canvas:
    """Simple RGB rasterizer with scanline fills and alpha blending."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= self.h:
            return
        x0 = clamp(int(x0), 0, self.w - 1)
        x1 = clamp(int(x1), 0, self.w - 1)
        if x1 < x0:
            return
        r, g, b = rgb
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[base:base + n * 3] = bytes((r, g, b)) * n

    def _span_alpha(self, y, x0, x1, rgb, alpha):
        if y < 0 or y >= self.h:
            return
        x0 = clamp(int(x0), 0, self.w - 1)
        x1 = clamp(int(x1), 0, self.w - 1)
        if x1 < x0:
            return
        r, g, b = rgb
        inv = 1.0 - alpha
        buf = self.px
        for x in range(x0, x1 + 1):
            i = (y * self.w + x) * 3
            buf[i] = int(round(r * alpha + buf[i] * inv))
            buf[i + 1] = int(round(g * alpha + buf[i + 1] * inv))
            buf[i + 2] = int(round(b * alpha + buf[i + 2] * inv))

    def fill_rect(self, x0, y0, x1, y1, rgb, alpha=1.0):
        for y in range(int(y0), int(y1) + 1):
            if alpha >= 1.0:
                self._span(y, x0, x1, rgb)
            else:
                self._span_alpha(y, x0, x1, rgb, alpha)

    def fill_ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        if rx <= 0 or ry <= 0:
            return
        y0 = int(math.ceil(cy - ry))
        y1 = int(math.floor(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            d2 = 1.0 - dy * dy
            if d2 < 0:
                continue
            dx = rx * math.sqrt(d2)
            if alpha >= 1.0:
                self._span(y, cx - dx, cx + dx, rgb)
            else:
                self._span_alpha(y, cx - dx, cx + dx, rgb, alpha)

    def fill_circle(self, cx, cy, r, rgb, alpha=1.0):
        self.fill_ellipse(cx, cy, r, r, rgb, alpha)

    def fill_poly(self, pts, rgb, alpha=1.0):
        """Scanline polygon fill (even-odd), pts = list of (x, y)."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = int(math.ceil(min(ys)))
        y1 = int(math.floor(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if y1p == y2p:
                    continue
                lo, hi = (y1p, y2p) if y1p < y2p else (y2p, y1p)
                if lo <= y < hi:
                    t = (y - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                if alpha >= 1.0:
                    self._span(y, xs[k], xs[k + 1], rgb)
                else:
                    self._span_alpha(y, xs[k], xs[k + 1], rgb, alpha)

    def draw_arc_dots(self, cx, cy, r, a0, a1, rgb, dot_r=5, steps=40):
        """A thin arc drawn as a chain of small filled circles."""
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = cx + r * math.cos(a)
            y = cy + r * math.sin(a)
            self.fill_circle(x, y, dot_r, rgb)

    def vgrad(self, stops):
        """Vertical gradient; stops = [(pos0..1, (r,g,b)), ...] sorted."""
        for y in range(self.h):
            t = y / (self.h - 1)
            c = stops[-1][1]
            for i in range(len(stops) - 1):
                p0, c0 = stops[i]
                p1, c1 = stops[i + 1]
                if p0 <= t <= p1:
                    f = 0.0 if p1 == p0 else (t - p0) / (p1 - p0)
                    c = mix(c0, c1, f)
                    break
            self._span(y, 0, self.w - 1, c)


# ---------------------------------------------------------------- palette
SKY_TOP = (84, 112, 150)
SKY_MID = (150, 178, 205)
SKY_LOW = (238, 228, 210)
HILL_FAR = (206, 221, 233)
HILL_NEAR = (219, 231, 240)
SNOW = (242, 246, 250)
SNOW_SHADE = (214, 226, 238)
PINE = (52, 84, 84)
PINE_DARK = (38, 64, 66)
FUR_GREY = (125, 138, 150)
FUR_GREY_DARK = (104, 117, 131)
FUR_WHITE = (244, 246, 248)
FUR_CREAM = (232, 234, 236)
NOSE = (26, 26, 34)
EYE_BLUE = (58, 123, 213)
EYE_BLUE_DARK = (38, 90, 175)
SCARF = (192, 57, 43)
SCARF_DARK = (150, 40, 30)
SCARF_LIGHT = (214, 84, 66)
PINK = (232, 164, 168)
BLUSH = (235, 170, 175)


def draw_pine(c, x, base_y, height, scale=1.0):
    """A snow-dusted pine tree: tiered triangles + trunk."""
    wdt = 150 * scale
    # trunk
    c.fill_rect(x - 14 * scale, base_y - 60 * scale,
                x + 14 * scale, base_y, (90, 70, 55))
    tiers = [
        (0.98, 0.42),
        (0.80, 0.62),
        (0.58, 0.82),
    ]
    for frac_w, frac_h in tiers:
        top = base_y - height * frac_h
        half = wdt * frac_w / 2.0
        c.fill_poly([(x, top), (x - half, base_y - height * frac_h + height * 0.34),
                     (x + half, base_y - height * frac_h + height * 0.34)],
                    PINE if frac_w > 0.7 else PINE_DARK)
        # snow cap on the tier's top edge
        c.fill_poly([(x, top), (x - half * 0.45, top + height * 0.10),
                     (x + half * 0.45, top + height * 0.10)], SNOW, alpha=0.95)


def draw_eye(c, cx, cy, r):
    """One big glossy blue eye with highlight."""
    c.fill_circle(cx, cy, r, (30, 30, 38))                    # outline ring
    c.fill_circle(cx, cy, r * 0.92, (250, 250, 252))          # sclera
    c.fill_circle(cx, cy, r * 0.78, EYE_BLUE_DARK)            # iris edge
    c.fill_circle(cx, cy, r * 0.66, EYE_BLUE)                 # iris
    c.fill_circle(cx, cy, r * 0.34, (12, 12, 18))             # pupil
    c.fill_circle(cx - r * 0.30, cy - r * 0.32, r * 0.20,
                  (255, 255, 255))                            # main highlight
    c.fill_circle(cx + r * 0.28, cy + r * 0.30, r * 0.09,
                  (255, 255, 255), alpha=0.85)                # second glint


def draw_dog(c):
    """The husky puppy, sitting centre-frame, looking slightly up."""
    # --- tail (behind body): low fluffy plume lying on the snow, tip
    # peeking out to the right of the haunch
    tail_pts = [(1150, 1330), (1230, 1305), (1290, 1255), (1320, 1205)]
    for (tx, ty), tr in zip(tail_pts, [78, 74, 66, 56]):
        c.fill_circle(tx, ty, tr, FUR_GREY)
    c.fill_circle(1325, 1195, 48, FUR_WHITE)  # white tail tip

    # --- body: sitting torso
    c.fill_ellipse(768, 1090, 340, 295, FUR_GREY)
    c.fill_ellipse(768, 1150, 235, 215, FUR_WHITE)  # chest
    # haunches
    c.fill_ellipse(505, 1265, 155, 135, FUR_GREY)
    c.fill_ellipse(1031, 1265, 155, 135, FUR_GREY)
    # soft shading under each haunch
    c.fill_ellipse(505, 1345, 120, 55, FUR_GREY_DARK, alpha=0.35)
    c.fill_ellipse(1031, 1345, 120, 55, FUR_GREY_DARK, alpha=0.35)
    # front legs + paws
    c.fill_ellipse(678, 1300, 96, 155, FUR_WHITE)
    c.fill_ellipse(858, 1300, 96, 155, FUR_WHITE)
    c.fill_ellipse(678, 1425, 102, 56, FUR_WHITE)
    c.fill_ellipse(858, 1425, 102, 56, FUR_WHITE)
    # toe lines
    for px in (678, 858):
        for dx in (-32, 0, 32):
            c.fill_rect(px + dx - 3, 1400, px + dx + 3, 1445,
                        FUR_GREY_DARK, alpha=0.45)

    # --- scarf (drawn before head so the chin overlaps its top edge)
    c.fill_ellipse(768, 935, 305, 72, SCARF)
    for dx in (-170, -85, 0, 85, 170):
        c.fill_rect(768 + dx - 12, 895, 768 + dx + 12, 975, SCARF_DARK,
                    alpha=0.85)
    c.fill_ellipse(768, 915, 305, 26, SCARF_LIGHT, alpha=0.55)
    # knot + dangling end on the puppy's left
    c.fill_circle(1005, 945, 58, SCARF)
    c.fill_circle(1005, 945, 58, SCARF_DARK, alpha=0.25)
    c.fill_poly([(988, 985), (1062, 985), (1085, 1140), (1012, 1140)],
                SCARF)
    c.fill_poly([(1000, 1050), (1072, 1050), (1078, 1082), (1004, 1082)],
                SCARF_DARK, alpha=0.8)
    # fringe
    for fx in range(1016, 1086, 16):
        c.fill_rect(fx, 1140, fx + 7, 1172, SCARF_DARK, alpha=0.9)

    # --- ears (upright triangles, pink inside)
    c.fill_poly([(560, 430), (470, 175), (705, 335)], FUR_GREY)
    c.fill_poly([(976, 430), (1066, 175), (831, 335)], FUR_GREY)
    c.fill_poly([(575, 400), (520, 235), (660, 340)], PINK)
    c.fill_poly([(961, 400), (1016, 235), (876, 340)], PINK)

    # --- head
    c.fill_circle(768, 620, 300, FUR_WHITE)
    # grey cap over the top of the head
    c.fill_ellipse(768, 545, 300, 205, FUR_GREY)
    # white blaze down the centre of the face
    c.fill_ellipse(768, 640, 112, 235, FUR_WHITE)
    # a little snow resting on top of the head
    c.fill_ellipse(768, 338, 100, 30, SNOW, alpha=0.92)
    c.fill_circle(700, 330, 12, SNOW, alpha=0.9)
    c.fill_circle(840, 326, 10, SNOW, alpha=0.9)
    # grey eye patches (husky mask)
    c.fill_ellipse(648, 600, 95, 72, FUR_GREY)
    c.fill_ellipse(888, 600, 95, 72, FUR_GREY)
    # muzzle
    c.fill_ellipse(768, 795, 212, 142, FUR_WHITE)
    # blush
    c.fill_ellipse(585, 800, 58, 36, BLUSH, alpha=0.4)
    c.fill_ellipse(951, 800, 58, 36, BLUSH, alpha=0.4)
    # eyebrows: small white slashes above the eyes
    c.fill_poly([(600, 505), (700, 490), (706, 516), (606, 530)],
                FUR_WHITE)
    c.fill_poly([(936, 505), (836, 490), (830, 516), (930, 530)],
                FUR_WHITE)

    # --- eyes
    draw_eye(c, 648, 615, 58)
    draw_eye(c, 888, 615, 58)

    # --- nose + mouth
    c.fill_poly([(718, 725), (818, 725), (768, 790)], NOSE)
    c.fill_circle(768, 728, 26, NOSE)
    c.fill_circle(745, 720, 12, (255, 255, 255), alpha=0.35)
    # smile: two small arcs under the nose
    c.draw_arc_dots(735, 800, 42, 0.15 * math.pi, 0.85 * math.pi,
                    NOSE, dot_r=5, steps=18)
    c.draw_arc_dots(801, 800, 42, 0.15 * math.pi, 0.85 * math.pi,
                    NOSE, dot_r=5, steps=18)
    # whisker dots on the muzzle
    for wx, wy in [(640, 770), (620, 800), (645, 830),
                   (896, 770), (916, 800), (891, 830)]:
        c.fill_circle(wx, wy, 5, FUR_GREY_DARK, alpha=0.5)


def draw_scene():
    rng = random.Random(SEED)
    c = Canvas(W, H)

    # --- sky: dusk blue fading to a warm pale horizon
    c.vgrad([(0.0, SKY_TOP), (0.55, SKY_MID), (1.0, SKY_LOW)])

    # --- low sun glow, upper right (many faint layers = smooth halo)
    for r, a in [(240, 0.05), (205, 0.06), (170, 0.07), (135, 0.09),
                 (100, 0.11), (70, 0.14)]:
        c.fill_circle(1230, 250, r, (255, 233, 176), alpha=a)
    c.fill_circle(1230, 250, 46, (255, 240, 200), alpha=0.8)

    # --- distant snowy hills
    c.fill_ellipse(260, 1330, 720, 270, HILL_FAR)
    c.fill_ellipse(1300, 1360, 760, 250, HILL_NEAR)

    # --- pine trees: left cluster, right cluster, one small far tree
    draw_pine(c, 210, 1230, 520, scale=1.0)
    draw_pine(c, 350, 1250, 380, scale=0.8)
    draw_pine(c, 1330, 1240, 480, scale=0.95)
    draw_pine(c, 1440, 1260, 340, scale=0.7)
    draw_pine(c, 640, 1180, 300, scale=0.6)

    # --- snow ground
    c.fill_ellipse(768, 1720, 1150, 470, SNOW)
    # soft blue shading drifts on the snow
    c.fill_ellipse(300, 1560, 420, 90, SNOW_SHADE, alpha=0.5)
    c.fill_ellipse(1250, 1500, 380, 80, SNOW_SHADE, alpha=0.45)
    c.fill_ellipse(768, 1620, 700, 90, SNOW_SHADE, alpha=0.35)

    # --- soft shadow under the puppy
    c.fill_ellipse(768, 1452, 430, 62, (150, 175, 200), alpha=0.5)

    # --- the puppy
    draw_dog(c)

    # --- foreground snow mounds in the bottom corners (depth)
    c.fill_ellipse(110, 1580, 270, 95, SNOW)
    c.fill_ellipse(1430, 1600, 250, 85, SNOW)

    # --- falling snowflakes (seeded, deterministic)
    for _ in range(130):
        fx = rng.uniform(20, W - 20)
        fy = rng.uniform(10, 1240)
        fr = rng.uniform(3, 9)
        fa = rng.uniform(0.45, 0.95)
        c.fill_circle(fx, fy, fr, (255, 255, 255), alpha=fa)
    # a few big foreground flakes with a sparkle cross
    for _ in range(9):
        fx = rng.uniform(60, W - 60)
        fy = rng.uniform(100, 1450)
        fr = rng.uniform(11, 17)
        c.fill_circle(fx, fy, fr, (255, 255, 255), alpha=0.85)
        c.fill_rect(fx - fr - 8, fy - 2, fx + fr + 8, fy + 2,
                    (255, 255, 255), alpha=0.5)
        c.fill_rect(fx - 2, fy - fr - 8, fx + 2, fy + fr + 8,
                    (255, 255, 255), alpha=0.5)

    return c


def downsample(src):
    """Box-average the 2x working canvas down to the output size."""
    out = bytearray(OUT_W * OUT_H * 3)
    sw = src.w
    spx = src.px
    for oy in range(OUT_H):
        sy = oy * SS
        for ox in range(OUT_W):
            sx = ox * SS
            r = g = b = 0
            for dy in range(SS):
                row = (sy + dy) * sw + sx
                for dx in range(SS):
                    i = (row + dx) * 3
                    r += spx[i]
                    g += spx[i + 1]
                    b += spx[i + 2]
            o = (oy * OUT_W + ox) * 3
            n = SS * SS
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out)


def png_bytes(rgb, w, h):
    """Encode raw RGB rows as a PNG (stdlib zlib + struct only)."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), level=9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", comp)
        + chunk(b"IEND", b"")
    )


def main():
    out_dir = (os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output").strip() \
        or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")

    canvas = draw_scene()
    rgb = downsample(canvas)
    data = png_bytes(rgb, OUT_W, OUT_H)

    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)

    sha = hashlib.sha256(data).hexdigest()
    print(f"wrote {path} ({len(data)} bytes, {OUT_W}x{OUT_H})")
    print(f"sha256: {sha}")


if __name__ == "__main__":
    main()
