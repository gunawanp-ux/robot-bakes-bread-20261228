#!/usr/bin/env python3
"""A Friendly Robot Trying to Bake Bread.

Pure-stdlib procedural illustration: a tiny earnest kitchen robot, dusted
head-to-toe in flour and wearing a crooked chef hat, proudly presents a
hilariously lopsided sourdough loaf on a tray. Rendered at 2x and
box-downsampled to 1024x1024, written as PNG.
"""
import math, os, random, struct, zlib

S = 2
W = H = 1024 * S


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.rows = [bytearray(W * 3) for _ in range(H)]

    def span(self, y, x0, x1, col, alpha=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        row = self.rows[y]
        if alpha >= 0.999:
            row[x0 * 3:(x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
        else:
            ia = 1.0 - alpha
            r, g, b = col
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = int(row[i] * ia + r * alpha)
                row[i + 1] = int(row[i + 1] * ia + g * alpha)
                row[i + 2] = int(row[i + 2] * ia + b * alpha)

    def vgrad(self, y0, y1, top, bottom):
        y0, y1 = int(y0 * S), int(y1 * S)
        for y in range(max(0, y0), min(H, y1)):
            self.span(y, 0, W - 1, mix(top, bottom, (y - y0) / max(1, y1 - y0)))

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        if rot == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                d = (y - cy) / ry
                if abs(d) > 1:
                    continue
                dx = rx * math.sqrt(1 - d * d)
                self.span(y, cx - dx, cx + dx, col, alpha)
            return
        c, s = math.cos(rot), math.sin(rot)
        ey = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        A = (c / rx) ** 2 + (s / ry) ** 2
        for y in range(int(cy - ey), int(cy + ey) + 1):
            dy = y - cy
            B = 2 * dy * c * s * (1 / rx ** 2 - 1 / ry ** 2)
            C = dy * dy * ((s / rx) ** 2 + (c / ry) ** 2) - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self.span(y, cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A), col, alpha)

    def circle(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, alpha)

    def ring(self, cx, cy, rx, ry, thick, col, alpha=1.0):
        for y in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            yy = y / S
            d = (yy - cy) / ry
            if abs(d) > 1:
                continue
            dx = rx * math.sqrt(1 - d * d)
            di = (yy - cy) / max(1.0, ry - thick)
            if abs(di) < 1:
                dxi = (rx - thick) * math.sqrt(1 - di * di)
                self.span(y, (cx - dx) * S, (cx - dxi) * S, col, alpha)
                self.span(y, (cx + dxi) * S, (cx + dx) * S, col, alpha)
            else:
                self.span(y, (cx - dx) * S, (cx + dx) * S, col, alpha)

    def poly(self, pts, col, alpha=1.0):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(p)):
                x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], col, alpha)

    def rect(self, x0, y0, x1, y1, col, alpha=1.0):
        for y in range(int(y0 * S), int(y1 * S) + 1):
            self.span(y, x0 * S, x1 * S, col, alpha)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, col, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, col, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, col, alpha)

    def capsule(self, p1, p2, r, col, alpha=1.0):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln * r, dx / ln * r
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], col, alpha)
        self.circle(p1[0], p1[1], r, col, alpha)
        self.circle(p2[0], p2[1], r, col, alpha)

    def arc(self, cx, cy, r, a0, a1, thick, col, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pt = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev:
                self.capsule(prev, pt, thick / 2, col, alpha)
            prev = pt

    def glow(self, cx, cy, r, col, peak=0.5):
        for i in range(12, 0, -1):
            self.circle(cx, cy, r * i / 12, col, peak / 12)

    def blob(self, cx, cy, pts, col, alpha=1.0):
        """Smooth closed blob through polar control points (angle_deg, radius)."""
        ring_pts = []
        n = len(pts)
        for i in range(n):
            a0, r0 = pts[i]; a1, r1 = pts[(i + 1) % n]
            if a1 <= a0:
                a1 += 360
            for t in range(10):
                f = t / 10
                sm = f * f * (3 - 2 * f)
                a = math.radians(a0 + (a1 - a0) * f)
                r = r0 + (r1 - r0) * sm
                ring_pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(ring_pts, col, alpha)

    def save(self, path):
        raw = bytearray()
        for y in range(1024):
            raw.append(0)
            r0, r1 = self.rows[2 * y], self.rows[2 * y + 1]
            for x in range(1024):
                i = 6 * x
                raw += bytes(((r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2,
                              (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2,
                              (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2))

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


INK = (46, 42, 54); CREAM = (255, 240, 214); WHITE = (252, 250, 244)
WALL = (246, 205, 160); WALL2 = (238, 182, 128)
WOOD = (166, 106, 64); WOOD_D = (128, 78, 46)
TEAL = (64, 150, 152); TEAL_D = (42, 106, 112); SCREEN = (30, 52, 62)
GLOW = (140, 240, 220); CORAL = (238, 104, 84); PINK = (248, 158, 146)
CRUST = (196, 118, 52); CRUST_D = (152, 84, 36); CRUMB = (246, 214, 160)
FLOUR = (255, 252, 246); METAL = (196, 206, 214); METAL_D = (140, 154, 168)
YELLOW = (250, 196, 74)


def flour_puff(cv, x, y, r, alpha=0.9):
    for dx, dy, rr in [(0, 0, 1.0), (-0.55, 0.25, 0.62), (0.55, 0.2, 0.66), (0.1, -0.45, 0.6)]:
        cv.circle(x + dx * r, y + dy * r, rr * r, FLOUR, alpha)


def main():
    cv = Canvas()
    rng = random.Random(1228)

    # ---- warm kitchen wall, tiles, window, shelf ----
    cv.vgrad(0, 1024, WALL, WALL2)
    for gx in range(0, 1025, 128):                       # faint tile grid
        cv.rect(gx, 0, gx + 3, 700, mix(WALL, WOOD, 0.18), 0.5)
    for gy in range(0, 701, 128):
        cv.rect(0, gy, 1024, gy + 3, mix(WALL, WOOD, 0.18), 0.5)
    # arched window with morning light, left
    cv.rrect(64, 84, 300, 420, 90, WOOD)
    cv.rrect(84, 104, 280, 400, 74, (196, 228, 240))
    cv.circle(226, 176, 38, YELLOW)
    cv.glow(226, 176, 90, (255, 224, 140), 0.5)
    for cx, cy in [(140, 210), (210, 300)]:
        cv.ellipse(cx, cy, 52, 20, WHITE, 0.9)
        cv.ellipse(cx + 34, cy + 8, 40, 16, WHITE, 0.9)
    cv.rect(176, 104, 188, 400, WOOD)
    cv.rect(84, 244, 280, 256, WOOD)
    cv.rrect(52, 408, 312, 436, 10, WOOD_D)              # sill + herb pots
    for px, col in [(116, CORAL), (222, TEAL)]:
        cv.poly([(px - 26, 408), (px + 26, 408), (px + 18, 366), (px - 18, 366)], col)
        for a in (-0.7, -0.25, 0.2, 0.65):
            cv.ellipse(px + 26 * math.sin(a), 348 - 10 * math.cos(a), 11, 22,
                       (86, 168, 96), rot=a)
    # shelf with jars, right
    cv.rrect(700, 238, 976, 262, 8, WOOD)
    for jx, col, h in [(742, CORAL, 86), (822, TEAL, 108), (908, YELLOW, 76)]:
        cv.rrect(jx - 32, 238 - h, jx + 32, 238, 14, mix(col, WHITE, 0.45))
        cv.rrect(jx - 36, 238 - h - 18, jx + 36, 238 - h + 4, 9, WOOD_D)
        cv.ellipse(jx - 12, 238 - h / 2, 9, h / 3, WHITE, 0.55)
    # hanging utensils
    for ux in (724, 792, 860):
        cv.capsule((ux, 300), (ux, 356), 5, METAL_D)
    cv.circle(724, 384, 26, METAL); cv.circle(724, 384, 17, METAL_D)
    cv.rrect(772, 356, 812, 420, 16, WOOD)
    for i in range(4):
        cv.capsule((844 + i * 11, 356), (840 + i * 13, 404), 3.5, METAL_D)

    # ---- counter ----
    cv.rect(0, 742, 1024, 1024, WOOD)
    cv.rect(0, 742, 1024, 774, mix(WOOD, WHITE, 0.22))
    for gy in (830, 912, 986):
        cv.rect(0, gy, 1024, gy + 5, WOOD_D, 0.55)
    for _ in range(26):                                  # flour dust on counter
        flour_puff(cv, rng.uniform(20, 1004), rng.uniform(770, 990),
                   rng.uniform(9, 30), rng.uniform(0.35, 0.8))

    # ---- oven behind robot, glowing, door ajar ----
    cv.rrect(352, 470, 672, 756, 26, TEAL_D)
    cv.rrect(376, 540, 648, 724, 20, (52, 40, 44))
    cv.rrect(404, 572, 620, 700, 16, (255, 166, 84), 0.85)
    cv.rrect(404, 572, 620, 616, 16, (255, 206, 120), 0.9)
    for i in range(4):
        cv.circle(420 + i * 62, 508, 17, METAL)
        cv.capsule((420 + i * 62, 508), (420 + i * 62 + 10, 496), 4, INK)
    cv.rrect(392, 524, 632, 540, 8, METAL_D)

    # ================= ROBOT =================
    cx = 512
    cv.ellipse(cx, 952, 215, 34, WOOD_D, 0.55)           # shadow
    # stubby legs + big shoes, floury footprints
    cv.rrect(cx - 92, 842, cx - 34, 922, 22, METAL_D)
    cv.rrect(cx + 34, 842, cx + 92, 922, 22, METAL_D)
    cv.ellipse(cx - 78, 936, 66, 26, CORAL)
    cv.ellipse(cx + 84, 936, 66, 26, CORAL)
    cv.ellipse(cx - 96, 928, 34, 14, mix(CORAL, WHITE, 0.35))
    flour_puff(cv, cx - 120, 930, 22, 0.85); flour_puff(cv, cx + 128, 938, 18, 0.8)

    # arms first (behind body): left arm up in triumph, right holds tray
    cv.capsule((cx - 138, 640), (cx - 238, 520), 30, METAL)
    cv.circle(cx - 238, 520, 34, METAL_D)
    cv.capsule((cx - 238, 520), (cx - 262, 442), 26, METAL)   # forearm up
    # oven mitt on raised hand (thumbs-up-ish mitten)
    cv.ellipse(cx - 268, 404, 40, 52, CORAL, rot=0.25)
    cv.ellipse(cx - 232, 428, 17, 28, CORAL, rot=-0.7)        # thumb
    cv.rrect(cx - 300, 438, cx - 238, 468, 10, CREAM)
    flour_puff(cv, cx - 276, 392, 20, 0.9)
    # right arm reaching forward-down to tray
    cv.capsule((cx + 138, 650), (cx + 236, 726), 30, METAL)
    cv.circle(cx + 236, 726, 32, METAL_D)

    # body: rounded barrel, apron, heart light
    cv.rrect(cx - 152, 548, cx + 152, 876, 74, TEAL)
    cv.ellipse(cx - 104, 660, 34, 96, mix(TEAL, WHITE, 0.22), 0.55)
    cv.rrect(cx - 116, 640, cx + 116, 862, 40, CREAM)         # apron
    cv.rect(cx - 116, 640, cx + 116, 668, mix(CREAM, CORAL, 0.35))
    cv.ring(cx, 742, 56, 48, 9, CORAL, 0.9)                   # apron pocket heart ring
    cv.circle(cx - 17, 728, 19, CORAL); cv.circle(cx + 17, 728, 19, CORAL)
    cv.poly([(cx - 34, 736), (cx + 34, 736), (cx, 782)], CORAL)
    cv.capsule((cx - 90, 566), (cx, 640), 11, CREAM)          # apron straps
    cv.capsule((cx + 90, 566), (cx, 640), 11, CREAM)
    flour_puff(cv, cx - 96, 700, 30, 0.9)                     # flour splats on apron
    flour_puff(cv, cx + 88, 806, 24, 0.85)
    flour_puff(cv, cx + 30, 664, 16, 0.8)
    # flour handprint on belly
    hx, hy = cx - 44, 812
    cv.ellipse(hx, hy, 20, 24, FLOUR, 0.95)
    for i, a in enumerate((-0.9, -0.45, 0.0, 0.45, 0.9)):
        cv.capsule((hx + 20 * math.sin(a), hy - 16), (hx + 34 * math.sin(a), hy - 40 + abs(i - 2) * 6), 6, FLOUR, 0.95)

    # neck + head
    cv.rrect(cx - 34, 512, cx + 34, 562, 12, METAL_D)
    cv.rrect(cx - 158, 300, cx + 158, 540, 84, METAL)
    cv.ellipse(cx - 112, 408, 30, 86, mix(METAL, WHITE, 0.5), 0.6)
    # ear dials
    for ex in (cx - 168, cx + 168):
        cv.circle(ex, 428, 34, CORAL)
        cv.circle(ex, 428, 21, YELLOW)
        cv.circle(ex, 428, 8, INK)
    # face screen
    cv.rrect(cx - 122, 344, cx + 122, 506, 62, SCREEN)
    cv.ellipse(cx - 58, 392, 44, 26, mix(SCREEN, WHITE, 0.16), 0.8, rot=-0.4)
    # proud happy closed eyes (arcs), looking at loaf side
    cv.arc(cx - 56, 430, 27, 1.08 * math.pi, 1.92 * math.pi, 11, GLOW)
    cv.arc(cx + 58, 430, 27, 1.08 * math.pi, 1.92 * math.pi, 11, GLOW)
    # big open proud smile
    cv.ellipse(cx + 2, 466, 40, 27, GLOW)
    cv.ellipse(cx + 2, 452, 42, 16, SCREEN)
    cv.ellipse(cx + 2, 480, 24, 12, PINK)
    cv.ellipse(cx - 92, 464, 19, 12, PINK, 0.85)
    cv.ellipse(cx + 96, 464, 19, 12, PINK, 0.85)
    # flour dusted all over head: cap of flour + nose smudge + cheek splat
    flour_puff(cv, cx - 96, 330, 34, 0.95)
    flour_puff(cv, cx + 104, 352, 26, 0.9)
    flour_puff(cv, cx + 6, 446, 13, 0.95)                     # flour nose
    flour_puff(cv, cx - 128, 470, 20, 0.85)
    # antenna with tiny whisk
    cv.capsule((cx + 96, 308), (cx + 138, 238), 7, METAL_D)
    for a in (-0.55, -0.2, 0.15, 0.5):
        cv.arc(cx + 138 + 30 * math.sin(a), 212, 30, 0.6 * math.pi + a, 1.55 * math.pi + a, 4.5, METAL_D)

    # crooked chef hat, flour-dusted, sliding off one side
    hat_x, hat_y = cx - 44, 292
    cv.ellipse(hat_x - 62, hat_y - 62, 62, 56, WHITE, rot=-0.3)
    cv.ellipse(hat_x + 6, hat_y - 92, 74, 66, WHITE, rot=-0.15)
    cv.ellipse(hat_x + 72, hat_y - 58, 56, 50, WHITE, rot=0.2)
    cv.ellipse(hat_x + 6, hat_y - 96, 46, 36, mix(WHITE, (205, 215, 228), 0.5), 0.8)
    cv.poly([(hat_x - 104, hat_y - 34), (hat_x + 112, hat_y - 52),
             (hat_x + 104, hat_y + 6), (hat_x - 96, hat_y + 22)], WHITE)
    cv.poly([(hat_x - 104, hat_y - 34), (hat_x + 112, hat_y - 52),
             (hat_x + 108, hat_y - 30), (hat_x - 100, hat_y - 12)], mix(WHITE, (190, 200, 216), 0.55))
    flour_puff(cv, hat_x + 40, hat_y - 118, 24, 0.95)
    flour_puff(cv, hat_x - 78, hat_y - 44, 18, 0.9)

    # ================= THE LOPSIDED LOAF on a tray =================
    tx, ty = cx + 252, 742
    cv.ellipse(tx, ty + 58, 150, 20, WOOD_D, 0.45)
    cv.ellipse(tx, ty + 34, 158, 30, METAL_D)
    cv.ellipse(tx, ty + 26, 158, 30, METAL)
    cv.ellipse(tx, ty + 24, 132, 22, mix(METAL, WHITE, 0.45))
    # oven mitt under tray
    cv.ellipse(cx + 244, 748, 42, 34, CORAL, rot=0.4)
    cv.rrect(cx + 196, 724, cx + 238, 768, 10, CREAM)
    # loaf: one huge proud bulge, one sad flat end, flat bottom on the tray
    cv.ellipse(tx + 92, ty - 34, 76, 46, CRUST_D)             # flat tail end
    cv.ellipse(tx - 44, ty - 66, 112, 92, CRUST)              # giant bulge
    cv.ellipse(tx - 58, ty - 92, 86, 62, mix(CRUST, YELLOW, 0.38))
    cv.ellipse(tx + 92, ty - 46, 58, 32, mix(CRUST, YELLOW, 0.25))
    cv.rect(tx - 138, ty + 12, tx + 146, ty + 30, METAL)      # flatten loaf base into tray
    cv.ellipse(tx, ty + 26, 158, 30, METAL)
    cv.ellipse(tx, ty + 24, 132, 22, mix(METAL, WHITE, 0.45))
    # pale scoring slashes across the bulge, one tiny slash on the flat end
    for sx, sy, ln, ang in [(-104, -104, 58, -0.55), (-44, -128, 66, -0.5), (16, -104, 54, -0.45)]:
        cv.capsule((tx + sx - ln / 2 * math.cos(ang), ty + sy - ln / 2 * math.sin(ang)),
                   (tx + sx + ln / 2 * math.cos(ang), ty + sy + ln / 2 * math.sin(ang)), 9, CRUMB)
    cv.capsule((tx + 78, ty - 58), (tx + 112, ty - 44), 6, CRUMB)
    flour_puff(cv, tx - 84, ty - 138, 20, 0.8)
    flour_puff(cv, tx + 44, ty - 96, 14, 0.75)
    # proud steam hearts (two circles + triangle each)
    for sx, sy, sc in [(tx - 96, ty - 224, 1.0), (tx + 6, ty - 262, 1.3), (tx + 100, ty - 210, 0.85)]:
        cv.circle(sx - 15 * sc, sy - 8 * sc, 17 * sc, PINK, 0.92)
        cv.circle(sx + 15 * sc, sy - 8 * sc, 17 * sc, PINK, 0.92)
        cv.poly([(sx - 30 * sc, sy), (sx + 30 * sc, sy), (sx, sy + 38 * sc)], PINK, 0.92)
    for dx in (-120, 66):
        pts = [(tx + dx + 8 * math.sin(t / 10.0), ty - 196 - t) for t in range(0, 64, 8)]
        for a, b in zip(pts, pts[1:]):
            cv.capsule(a, b, 4, WHITE, 0.6)

    # ---- foreground mess: tipped flour sack, rolling pin, eggs, bowl ----
    # flour sack tipped over, spilling (left)
    cv.poly([(88, 902), (196, 838), (262, 880), (226, 972), (110, 978)], (226, 196, 150))
    cv.poly([(196, 838), (262, 880), (226, 972), (196, 920)], (206, 172, 124))
    cv.ellipse(150, 912, 40, 30, CORAL, 0.9)                  # sack label patch
    cv.ellipse(150, 912, 26, 18, CREAM)
    flour_puff(cv, 268, 948, 44, 0.95)
    flour_puff(cv, 330, 966, 30, 0.9)
    flour_puff(cv, 226, 868, 20, 0.9)
    # rolling pin
    cv.capsule((96, 1002), (300, 968), 25, mix(WOOD, WHITE, 0.25))
    cv.capsule((64, 1008), (104, 1000), 11, WOOD_D)
    cv.capsule((296, 969), (338, 962), 11, WOOD_D)
    flour_puff(cv, 196, 984, 20, 0.85)
    # eggs, one cracked with yolk escaping
    for ex, ey in [(884, 946), (936, 962)]:
        cv.ellipse(ex, ey, 30, 38, CREAM)
        cv.ellipse(ex - 10, ey - 14, 11, 16, WHITE, 0.9)
    cv.ellipse(828, 976, 52, 17, WHITE, 0.95)
    cv.circle(828, 968, 19, YELLOW)
    cv.circle(822, 962, 6, mix(YELLOW, WHITE, 0.6))
    cv.poly([(792, 946), (818, 924), (830, 950), (846, 928), (856, 954), (820, 962)], CREAM)
    # mixing bowl with dough overflowing (right of robot feet)
    bx, by = 724, 884
    cv.blob(bx, by - 46, [(180, 66), (240, 58), (300, 62), (0, 58), (60, 50), (120, 54)], CRUMB)
    cv.ellipse(bx - 58, by - 16, 22, 34, CRUMB)               # dough drip
    cv.poly([(bx - 92, by - 30), (bx + 92, by - 30), (bx + 62, by + 52), (bx - 62, by + 52)], CORAL)
    cv.ellipse(bx, by - 30, 92, 20, mix(CORAL, WHITE, 0.3))
    cv.ellipse(bx, by - 32, 76, 14, CRUMB)
    flour_puff(cv, bx + 40, by + 18, 18, 0.85)
    # scattered flour sparkles in the air
    for _ in range(60):
        cv.circle(rng.uniform(30, 994), rng.uniform(120, 760), rng.uniform(2, 5), FLOUR,
                  rng.uniform(0.35, 0.8))

    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    try:
        n = cv.save(out)
    except OSError:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
        n = cv.save(out)
    print(f"wrote {out} 1024x1024 {n} bytes")


if __name__ == "__main__":
    main()
