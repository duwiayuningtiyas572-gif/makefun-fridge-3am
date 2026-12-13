#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A stdlib-only procedural renderer. It paints, pixel by pixel, the inside of
a fridge at 3 a.m. where the food is living its secret night life:

  * top shelf    -- the birthday cake, one slice already stolen, pretending
                    it was never touched (shifty eyes), while the milk
                    carton stands guard with a toothpick spear;
  * middle shelf -- the leftovers holding a midnight meeting around a
                    bottle-cap table, the chairman tub waving its lid;
  * bottom shelf -- the pickles' poker game, cards and chips on the glass;
  * the door     -- a little round clock that reads 3:00, and magnets
                    spelling 3AM.

No third-party packages: the PNG is encoded by hand (zlib + struct).
Deterministic: the same run twice produces byte-identical output.
"""

import os
import random
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
INK = (8, 12, 24)          # near-black night blue
WALL_TOP = (38, 54, 82)
WALL_BOT = (13, 19, 34)
SHELF = (150, 175, 205)
SHELF_EDGE = (215, 232, 245)
GLOW = (255, 214, 140)     # warm fridge-bulb light
CREAM = (250, 240, 214)
CAKE_PINK = (232, 150, 168)
CAKE_DARK = (178, 84, 108)
MILK_WHITE = (244, 246, 248)
MILK_BLUE = (58, 110, 190)
MILK_RED = (205, 60, 60)
PICKLE = (110, 160, 70)
PICKLE_DARK = (70, 110, 44)
JAR_GLASS = (190, 215, 225)
CARD_WHITE = (245, 243, 235)
CHIP_RED = (200, 55, 55)
CHIP_BLUE = (55, 110, 200)
CHIP_CREAM = (235, 225, 190)


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- primitive pixel ops ------------------------------------------------
    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def blend(self, x, y, c, a):
        """Blend colour c over pixel (x, y) with alpha a in [0, 1]."""
        if 0 <= x < self.w and 0 <= y < self.h and a > 0.0:
            i = (y * self.w + x) * 3
            if a >= 1.0:
                self.px[i] = c[0]
                self.px[i + 1] = c[1]
                self.px[i + 2] = c[2]
            else:
                b = 1.0 - a
                self.px[i] = int(self.px[i] * b + c[0] * a)
                self.px[i + 1] = int(self.px[i + 1] * b + c[1] * a)
                self.px[i + 2] = int(self.px[i + 2] * b + c[2] * a)

    def add(self, x, y, c, a):
        """Additive blend (light)."""
        if 0 <= x < self.w and 0 <= y < self.h and a > 0.0:
            i = (y * self.w + x) * 3
            self.px[i] = min(255, int(self.px[i] + c[0] * a))
            self.px[i + 1] = min(255, int(self.px[i + 1] + c[1] * a))
            self.px[i + 2] = min(255, int(self.px[i + 2] + c[2] * a))

    def get(self, x, y):
        i = (y * self.w + x) * 3
        return (self.px[i], self.px[i + 1], self.px[i + 2])

    # -- shapes --------------------------------------------------------------
    def hline(self, x0, x1, y, c, a=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if a >= 1.0:
            for x in range(x0, x1 + 1):
                self.set(x, y, c)
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, c, a)

    def vline(self, x, y0, y1, c, a=1.0):
        if x < 0 or x >= self.w:
            return
        for y in range(max(0, y0), min(self.h - 1, y1) + 1):
            self.blend(x, y, c, a)

    def rect(self, x0, y0, x1, y1, c, a=1.0):
        for y in range(max(0, y0), min(self.h - 1, y1) + 1):
            self.hline(x0, x1, y, c, a)

    def vgrad_rect(self, x0, y0, x1, y1, top, bot):
        """Vertical gradient rectangle."""
        h = max(1, y1 - y0)
        for y in range(max(0, y0), min(self.h - 1, y1) + 1):
            t = (y - y0) / h
            c = (int(top[0] + (bot[0] - top[0]) * t),
                 int(top[1] + (bot[1] - top[1]) * t),
                 int(top[2] + (bot[2] - top[2]) * t))
            self.hline(x0, x1, y, c)

    def circle(self, cx, cy, r, c, a=1.0):
        r = int(r)
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.hline(cx - dx, cx + dx, cy + dy, c, a)

    def ellipse(self, cx, cy, rx, ry, c, a=1.0):
        rx = int(rx)
        ry = int(ry)
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / max(1, ry * ry)
            dx = int(rx * (t ** 0.5)) if t > 0 else 0
            self.hline(cx - dx, cx + dx, cy + dy, c, a)

    def ring(self, cx, cy, r, thick, c, a=1.0):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            dx2 = int(max(0, (r - thick) * (r - thick) - dy * dy) ** 0.5) \
                if abs(dy) < r - thick else 0
            self.hline(cx - dx, cx - dx2, cy + dy, c, a)
            self.hline(cx + dx2, cx + dx, cy + dy, c, a)

    def line(self, x0, y0, x1, y1, c, w=1, a=1.0):
        """Thick line via Bresenham + round caps."""
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        for s in range(steps + 1):
            x = int(x0 + dx * s / steps)
            y = int(y0 + dy * s / steps)
            self.circle(x, y, max(1, w // 2), c, a)

    def triangle(self, p0, p1, p2, c, a=1.0):
        pts = sorted([p0, p1, p2], key=lambda p: p[1])
        (x0, y0), (x1, y1), (x2, y2) = pts
        for y in range(max(0, y0), min(self.h - 1, y2) + 1):
            if y < y1:
                xa = x0 + (x1 - x0) * (y - y0) / max(1, y1 - y0)
                xb = x0 + (x2 - x0) * (y - y0) / max(1, y2 - y0)
            else:
                xa = x1 + (x2 - x1) * (y - y1) / max(1, y2 - y1)
                xb = x0 + (x2 - x0) * (y - y0) / max(1, y2 - y0)
            self.hline(int(min(xa, xb)), int(max(xa, xb)), y, c, a)

    def rrect(self, x0, y0, x1, y1, r, c, a=1.0):
        """Filled rounded rectangle."""
        r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
        self.rect(x0 + r, y0, x1 - r, y1, c, a)
        self.rect(x0, y0 + r, x1, y1 - r, c, a)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, c, a)

    def rrect_outline(self, x0, y0, x1, y1, r, c, w=2, a=1.0):
        self.line(x0 + r, y0, x1 - r, y0, c, w, a)
        self.line(x0 + r, y1, x1 - r, y1, c, w, a)
        self.line(x0, y0 + r, x0, y1 - r, c, w, a)
        self.line(x1, y0 + r, x1, y1 - r, c, w, a)
        for cx, cy, a0 in ((x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270),
                           (x0 + r, y1 - r, 90), (x1 - r, y1 - r, 0)):
            for ang in range(a0, a0 + 91, 6):
                import math
                rad = math.radians(ang)
                self.circle(int(cx + r * math.cos(rad)),
                            int(cy + r * math.sin(rad)), max(1, w // 2), c, a)

    def glow(self, cx, cy, radius, c, peak=0.85):
        """Additive radial glow, clipped to a bounding box."""
        r = int(radius)
        for dy in range(-r, r + 1):
            y = cy + dy
            if y < 0 or y >= self.h:
                continue
            dx = int((r * r - dy * dy) ** 0.5)
            for x in range(max(0, cx - dx), min(self.w - 1, cx + dx) + 1):
                d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / radius
                a = peak * (1.0 - d) * (1.0 - d)
                if a > 0.01:
                    self.add(x, y, c, a)

    def shadow(self, cx, cy, rx, ry, a=0.45):
        self.ellipse(cx, cy, rx, ry, (0, 0, 0), a)

    # -- faces ----------------------------------------------------------------
    def eye(self, x, y, r, look=(0, 0)):
        """A cartoon eye: white, dark pupil shifted by `look`."""
        self.circle(x, y, r, (245, 245, 240))
        self.circle(x + look[0], y + look[1], max(2, r // 2), (20, 18, 22))
        self.circle(x + look[0] - 1, y + look[1] - 1, 1, (255, 255, 255))

    def eye_pair(self, x0, x1, y, r, look=(0, 0)):
        self.eye(x0, y, r, look)
        self.eye(x1, y, r, look)

    def mouth_smile(self, cx, cy, w, h=6):
        import math
        for ang in range(20, 161, 4):
            rad = math.radians(ang)
            self.set(int(cx + w * math.cos(rad)),
                     int(cy + h * math.sin(rad)), (30, 20, 24))

    def mouth_flat(self, x0, x1, y):
        self.line(x0, y, x1, y, (30, 20, 24), 3)

    def mouth_o(self, cx, cy, r=5):
        self.circle(cx, cy, r, (30, 20, 24))
        self.circle(cx, cy, max(1, r - 2), (120, 40, 50))


# ------------------------------------------------------------------ 3x5 font
FONT_3X5 = {
    "3": ("111", "001", "111", "001", "111"),
    "A": ("010", "101", "111", "101", "101"),
    "M": ("101", "111", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"),
    "L": ("100", "100", "100", "100", "111"),
    "K": ("101", "101", "110", "101", "101"),
}


def draw_glyph(cv, ch, x, y, scale, c):
    rows = FONT_3X5.get(ch)
    if not rows:
        return
    for ry, row in enumerate(rows):
        for rx, bit in enumerate(row):
            if bit == "1":
                cv.rect(x + rx * scale, y + ry * scale,
                        x + rx * scale + scale - 1,
                        y + ry * scale + scale - 1, c)


def draw_text(cv, text, x, y, scale, c, gap=1):
    for i, ch in enumerate(text):
        draw_glyph(cv, ch, x + i * (3 * scale + gap * scale), y, scale, c)


# ------------------------------------------------------------------- scene
def paint(cv, rng):
    # ---- back wall: cold night gradient + faint vertical panels
    cv.vgrad_rect(0, 0, W - 1, H - 1, WALL_TOP, WALL_BOT)
    for px in (128, 384, 640, 896):
        cv.vline(px, 0, H - 1, (255, 255, 255), 0.03)
    for px in (256, 512, 768):
        cv.vline(px, 0, H - 1, (0, 0, 0), 0.10)

    # ---- door frame: dark edges left / right / top (we look into the fridge)
    cv.rect(0, 0, 34, H - 1, (5, 8, 16))
    cv.rect(W - 35, 0, W - 1, H - 1, (5, 8, 16))
    cv.rect(0, 0, W - 1, 26, (5, 8, 16))
    cv.vline(34, 0, H - 1, (120, 140, 170), 0.25)
    cv.vline(W - 35, 0, H - 1, (120, 140, 170), 0.25)

    # ---- fridge bulb + warm glow (the one light at 3 a.m.)
    cv.glow(512, 96, 430, GLOW, 0.55)
    cv.glow(512, 96, 190, (255, 235, 180), 0.75)
    cv.rrect(452, 52, 572, 92, 14, (60, 52, 40))
    cv.rrect(468, 60, 556, 86, 10, (255, 246, 214))
    cv.ellipse(512, 76, 34, 12, (255, 252, 235))
    cv.glow(512, 78, 60, (255, 250, 220), 0.9)

    # ---- shelves (glass slabs with bright front edges)
    shelf_ys = (352, 588, 822)
    for sy in shelf_ys:
        cv.rect(36, sy, W - 37, sy + 12, SHELF, 0.30)
        cv.rect(36, sy + 12, W - 37, sy + 16, SHELF_EDGE, 0.85)
        cv.rect(36, sy + 16, W - 37, sy + 20, (0, 0, 0), 0.25)

    # =================================================================
    # TOP SHELF: the cake pretending it was never touched + milk on guard
    # =================================================================
    # -- cake (centre-left), one slice pulled out to the right
    cake_cx, cake_base = 330, 352
    cv.shadow(cake_cx, cake_base - 2, 150, 14)
    # body
    cv.ellipse(cake_cx, cake_base - 6, 132, 26, CAKE_DARK)
    cv.rect(cake_cx - 132, cake_base - 96, cake_cx + 132, cake_base - 6,
            CAKE_PINK)
    cv.ellipse(cake_cx, cake_base - 96, 132, 26, CREAM)
    # frosting drips
    for dx, dl in ((-110, 26), (-70, 38), (-28, 22), (16, 34), (58, 24),
                   (100, 30)):
        cv.rrect(cake_cx + dx - 9, cake_base - 100, cake_cx + dx + 9,
                 cake_base - 100 + dl, 8, CREAM)
    # cherry on top
    cv.circle(cake_cx - 20, cake_base - 132, 13, (200, 30, 45))
    cv.circle(cake_cx - 24, cake_base - 136, 4, (255, 120, 130))
    cv.line(cake_cx - 20, cake_base - 144, cake_cx - 6, cake_base - 156,
            (60, 130, 60), 3)
    # the missing slice: a wedge-shaped gap on the right, crumbs + plate
    cv.triangle((cake_cx + 96, cake_base - 96), (cake_cx + 132, cake_base - 96),
                (cake_cx + 132, cake_base - 6), WALL_BOT, 0.9)
    cv.triangle((cake_cx + 96, cake_base - 96), (cake_cx + 132, cake_base - 96),
                (cake_cx + 118, cake_base - 40), (70, 40, 44), 0.9)
    for _ in range(14):
        cx = cake_cx + rng.randint(96, 150)
        cy = cake_base - rng.randint(4, 26)
        cv.circle(cx, cy, rng.randint(1, 3), (120, 70, 80))
    # the stolen slice, set aside on its own little plate, mid-bite
    sx, sy = 520, 330
    cv.ellipse(sx, sy + 20, 52, 9, (200, 205, 215))
    cv.triangle((sx - 40, sy - 18), (sx + 34, sy + 14), (sx - 40, sy + 14),
                CAKE_PINK)
    cv.line(sx - 40, sy - 18, sx + 34, sy + 14, CREAM, 5)
    cv.line(sx - 40, sy - 18, sx - 40, sy + 14, CAKE_DARK, 4)
    cv.circle(sx - 8, sy - 2, 5, (200, 30, 45))
    # cake face: shifty eyes glancing at the stolen slice, nervous mouth
    cv.eye_pair(cake_cx - 52, cake_cx + 8, cake_base - 58, 13, look=(7, 1))
    cv.mouth_flat(cake_cx - 34, cake_cx + 2, cake_base - 30)

    # -- milk carton standing guard (right of cake), toothpick spear
    mx, mbase = 700, 352
    cv.shadow(mx, mbase - 2, 78, 12)
    cv.rrect(mx - 52, mbase - 168, mx + 52, mbase, 8, MILK_WHITE)
    cv.triangle((mx - 52, mbase - 168), (mx + 52, mbase - 168),
                (mx + 18, mbase - 208), MILK_WHITE)
    cv.rrect(mx - 16, mbase - 214, mx + 16, mbase - 200, 5, MILK_BLUE)
    cv.rect(mx - 52, mbase - 96, mx + 52, mbase - 58, MILK_BLUE)
    cv.rect(mx - 52, mbase - 52, mx + 52, mbase - 44, MILK_RED)
    draw_text(cv, "MILK", mx - 30, mbase - 92, 2, (30, 60, 120))
    # guard face: stern eyes, flat mouth
    cv.eye_pair(mx - 24, mx + 24, mbase - 138, 10, look=(0, 2))
    cv.line(mx - 28, mbase - 142, mx - 12, mbase - 146, (30, 30, 34), 3)
    cv.line(mx + 12, mbase - 146, mx + 28, mbase - 142, (30, 30, 34), 3)
    cv.mouth_flat(mx - 16, mx + 16, mbase - 116)
    # toothpick spear held up, with a tiny flag
    cv.line(mx + 52, mbase - 60, mx + 96, mbase - 190, (230, 200, 150), 4)
    cv.triangle((mx + 96, mbase - 190), (mx + 96, mbase - 164),
                (mx + 122, mbase - 177), MILK_RED)
    # little flashlight beam sweeping toward the cake
    cv.triangle((mx - 60, mbase - 70), (mx - 210, mbase - 118),
                (mx - 210, mbase - 44), (255, 240, 180), 0.16)
    cv.circle(mx - 62, mbase - 70, 9, (250, 240, 200))
    cv.circle(mx - 62, mbase - 70, 5, (255, 255, 240))

    # -- small jam jar behind the cake, peeking
    jx, jbase = 178, 352
    cv.rrect(jx - 34, jbase - 96, jx + 34, jbase, 10, JAR_GLASS, 0.85)
    cv.rrect(jx - 30, jbase - 88, jx + 30, jbase - 8, 8, (165, 40, 55), 0.9)
    cv.rrect(jx - 38, jbase - 110, jx + 38, jbase - 92, 6, (200, 60, 70))
    cv.eye_pair(jx - 14, jx + 14, jbase - 56, 7, look=(3, 0))
    cv.mouth_smile(jx, jbase - 40, 10, 5)

    # =================================================================
    # MIDDLE SHELF: the leftovers' midnight meeting
    # =================================================================
    # bottle-cap table in the middle
    tx, ty = 512, 588
    cv.shadow(tx, ty - 2, 130, 12)
    cv.ellipse(tx, ty - 8, 118, 20, (150, 60, 60))
    cv.ellipse(tx, ty - 14, 118, 20, (200, 80, 80))
    cv.ellipse(tx, ty - 14, 96, 15, (225, 110, 110))
    # a tiny spoon "gavel" on the table
    cv.line(tx - 40, ty - 22, tx + 10, ty - 30, (210, 215, 225), 4)
    cv.ellipse(tx + 18, ty - 31, 12, 7, (210, 215, 225))

    def tub(cx, base, w, h, body, lid, look, mouth="smile", lid_ajar=0):
        cv.shadow(cx, base - 2, w // 2 + 14, 10)
        cv.rrect(cx - w // 2, base - h, cx + w // 2, base, 12, body)
        cv.rrect(cx - w // 2 - 6, base - h - 16 + lid_ajar,
                 cx + w // 2 + 6, base - h + 2 + lid_ajar, 8, lid)
        cv.eye_pair(cx - w // 4, cx + w // 4, base - h + 34, 9, look)
        if mouth == "smile":
            cv.mouth_smile(cx, base - h + 52, 12, 6)
        elif mouth == "flat":
            cv.mouth_flat(cx - 12, cx + 12, base - h + 56)
        else:
            cv.mouth_o(cx, base - h + 54, 5)

    # chairman tub, standing on the table, lid raised like a hand
    tub(512, 574, 118, 82, (235, 180, 90), (250, 205, 120), (0, -2),
        mouth="o", lid_ajar=-14)
    cv.line(512 + 52, 574 - 82 - 14, 512 + 78, 574 - 128, (250, 205, 120), 5)
    # audience tubs
    tub(330, 588, 104, 74, (140, 185, 110), (110, 150, 85), (4, 0))
    tub(700, 588, 104, 74, (225, 140, 90), (190, 110, 70), (-4, 0),
        mouth="flat")
    tub(212, 588, 92, 64, (200, 190, 160), (170, 155, 120), (3, 1))
    tub(816, 588, 92, 64, (150, 140, 190), (120, 110, 160), (-3, 1),
        mouth="o")
    # a bowl of soup listening in, bottom-left of the shelf
    bx, bbase = 420, 588
    cv.ellipse(bx, bbase - 4, 46, 12, (90, 60, 50))
    cv.ellipse(bx, bbase - 34, 46, 14, (210, 120, 60))
    cv.ellipse(bx, bbase - 34, 38, 10, (240, 160, 80))
    cv.eye_pair(bx - 16, bx + 16, bbase - 52, 6, look=(0, -2))
    cv.mouth_smile(bx, bbase - 40, 8, 4)

    # =================================================================
    # BOTTOM SHELF: the pickles' poker game
    # =================================================================
    # -- pickle jar, left, one pickle leaning out with cards
    jx, jbase = 250, 822
    cv.shadow(jx, jbase - 2, 92, 12)
    cv.rrect(jx - 62, jbase - 190, jx + 62, jbase, 14, JAR_GLASS, 0.55)
    cv.rrect(jx - 62, jbase - 190, jx + 62, jbase - 60, 14, (140, 170, 90),
             0.45)
    for dx in (-38, -12, 14, 40):
        cv.rrect(jx + dx - 13, jbase - 178, jx + dx + 13, jbase - 14, 12,
                 (135, 190, 85) if dx % 2 == 0 else (95, 150, 60))
        cv.vline(jx + dx - 14, jbase - 170, jbase - 22, (40, 70, 30), 0.6)
        cv.circle(jx + dx, jbase - 150, 3, (60, 100, 40))
        cv.circle(jx + dx, jbase - 100, 3, (60, 100, 40))
    cv.rrect(jx - 66, jbase - 212, jx + 66, jbase - 188, 8, (190, 60, 60))
    # the leaning pickle, holding two cards
    cv.rrect(jx + 54, jbase - 268, jx + 100, jbase - 178, 18, (135, 190, 85))
    cv.vline(jx + 77, jbase - 260, jbase - 186, (70, 120, 45), 0.6)
    cv.eye_pair(jx + 68, jx + 88, jbase - 246, 7, look=(-2, 0))
    cv.mouth_smile(jx + 78, jbase - 228, 10, 5)
    cv.rrect(jx + 98, jbase - 222, jx + 134, jbase - 170, 4, CARD_WHITE)
    cv.rrect_outline(jx + 98, jbase - 222, jx + 134, jbase - 170, 4,
                     (120, 115, 100), 2)
    cv.rrect(jx + 116, jbase - 232, jx + 152, jbase - 180, 4, CARD_WHITE)
    cv.rrect_outline(jx + 116, jbase - 232, jx + 152, jbase - 180, 4,
                     (120, 115, 100), 2)
    cv.circle(jx + 116, jbase - 196, 5, CHIP_RED)
    cv.circle(jx + 134, jbase - 206, 5, (30, 30, 34))

    # -- cards fanned on the shelf, centre: three separate cards, staggered
    for cx, cy, pip in ((462, 748, CHIP_RED), (512, 738, (30, 30, 34)),
                        (562, 748, CHIP_RED)):
        cv.rrect(cx - 26, cy, cx + 26, cy + 70, 6, CARD_WHITE)
        cv.rrect_outline(cx - 26, cy, cx + 26, cy + 70, 6,
                         (120, 115, 100), 2)
        cv.circle(cx, cy + 22, 8, pip)
        cv.circle(cx, cy + 48, 8, pip)
    # -- chip stacks
    for sx, col in ((640, CHIP_RED), (676, CHIP_BLUE), (712, CHIP_CREAM)):
        for k in range(5):
            cv.ellipse(sx, 812 - k * 9, 20, 7, col)
            cv.ellipse(sx, 812 - k * 9, 12, 4, (255, 255, 255), 0.35)

    # -- second pickle jar, right, wearing sunglasses, winning
    jx, jbase = 830, 822
    cv.shadow(jx, jbase - 2, 92, 12)
    cv.rrect(jx - 58, jbase - 176, jx + 58, jbase, 14, JAR_GLASS, 0.55)
    for dx in (-30, 0, 30):
        cv.rrect(jx + dx - 13, jbase - 164, jx + dx + 13, jbase - 14, 12,
                 PICKLE if dx != 0 else PICKLE_DARK)
    cv.rrect(jx - 62, jbase - 196, jx + 62, jbase - 174, 8, (60, 90, 140))
    # sunglasses
    cv.rrect(jx - 34, jbase - 128, jx - 6, jbase - 104, 6, (15, 15, 18))
    cv.rrect(jx + 6, jbase - 128, jx + 34, jbase - 104, 6, (15, 15, 18))
    cv.line(jx - 6, jbase - 116, jx + 6, jbase - 116, (15, 15, 18), 3)
    cv.mouth_smile(jx, jbase - 84, 14, 7)
    # its pile of won chips
    for sx, col in ((742, CHIP_BLUE), (766, CHIP_RED)):
        for k in range(4):
            cv.ellipse(sx, 812 - k * 9, 16, 6, col)

    # =================================================================
    # DOOR DETAILS: clock at 3:00, magnets, condensation, cold mist
    # =================================================================
    # -- little round clock on the back wall, top right: hands at 3:00
    ccx, ccy, cr = 878, 168, 56
    cv.circle(ccx, ccy, cr, (245, 243, 235))
    cv.ring(ccx, ccy, cr, 5, (40, 45, 60))
    for tick in range(12):
        import math
        a = math.radians(tick * 30)
        x0 = int(ccx + (cr - 10) * math.sin(a))
        y0 = int(ccy - (cr - 10) * math.cos(a))
        x1 = int(ccx + (cr - 4) * math.sin(a))
        y1 = int(ccy - (cr - 4) * math.cos(a))
        cv.line(x0, y0, x1, y1, (40, 45, 60), 3)
    cv.line(ccx, ccy, ccx, ccy - 30, (30, 30, 34), 5)   # minute hand: 12
    cv.line(ccx, ccy, ccx + 28, ccy, (30, 30, 34), 5)   # hour hand: 3
    cv.circle(ccx, ccy, 5, (200, 50, 50))

    # -- letter magnets on the right wall spelling 3AM
    for i, (ch, col) in enumerate((("3", (255, 200, 80)),
                                   ("A", (120, 200, 120)),
                                   ("M", (120, 160, 240)))):
        mx = 872 + i * 34
        my = 268
        cv.rrect(mx, my, mx + 28, my + 30, 5, col)
        draw_glyph(cv, ch, mx + 7, my + 7, 2, (30, 30, 34))

    # -- condensation droplets on the back wall + a few drips
    for _ in range(90):
        x = rng.randint(48, 976)
        y = rng.randint(40, 1000)
        r = rng.randint(2, 6)
        cv.circle(x, y, r, (200, 225, 240), 0.14)
        cv.circle(x, y, max(1, r - 2), (220, 240, 250), 0.10)
    for _ in range(12):
        x = rng.randint(60, 960)
        y = rng.randint(60, 700)
        ln = rng.randint(18, 60)
        cv.vline(x, y, y + ln, (210, 230, 245), 0.12)

    # -- cold mist pooling at the bottom
    for _ in range(18):
        ex = rng.randint(60, 960)
        ey = rng.randint(960, 1010)
        cv.ellipse(ex, ey, rng.randint(40, 100), rng.randint(6, 14),
                   (190, 210, 235), 0.07)

    # ---- vignette: darken the corners so the bulb light owns the frame
    cx0, cy0 = W // 2, H // 2
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            d = (((x - cx0) / 560.0) ** 2 + ((y - cy0) / 560.0) ** 2) ** 0.5
            if d > 0.72:
                a = min(0.42, (d - 0.72) * 0.9)
                for dx in (0, 1):
                    for dy in (0, 1):
                        cv.blend(x + dx, y + dy, (0, 0, 0), a)

    # ---- fine procedural grain over the whole frame (richness + size)
    for _ in range(26000):
        x = rng.randint(0, W - 1)
        y = rng.randint(0, H - 1)
        v = rng.randint(-14, 14)
        r, g, b = cv.get(x, y)
        cv.set(x, y, (max(0, min(255, r + v)),
                      max(0, min(255, g + v)),
                      max(0, min(255, b + v))))


# ------------------------------------------------------------------- PNG out
def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def write_png(cv, path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += cv.px[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, png)
    finally:
        os.close(fd)
    os.chmod(path, 0o644)
    return len(png)


def main():
    _in = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    rng = random.Random(20261213)  # fixed seed: byte-identical every run
    cv = Canvas(W, H)
    paint(cv, rng)
    size = write_png(cv, os.path.join(out, "entry.png"))
    print(f"wrote {os.path.join(out, 'entry.png')} ({size} bytes)")


if __name__ == "__main__":
    main()
