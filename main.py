#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot — entrypoint (program/v1).

Draws one square 1024x1024 PNG illustration of a focused octopus chef in a
headband running a busy ramen kitchen, and writes it to /output/entry.png.

Pure stdlib only (zlib + struct): no external packages are installed in the
grading sandbox, so the PNG encoder and all drawing primitives are hand-written.
"""
import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------------------
# Palette (warm kitchen)
# ---------------------------------------------------------------------------
C_WALL      = (30, 20, 14)     # dark warm back wall
C_WALL2     = (44, 28, 18)     # slightly lighter wall band
C_COUNTER   = (150, 108, 60)   # wood counter front
C_COUNTER_S = (112, 76, 44)    # counter surface / shadow
C_BASE      = (70, 48, 30)     # counter base / kickplate
C_LAMP      = (255, 212, 90)   # warm lamplight
C_LAMP_DIM  = (255, 190, 70)
C_BROTH     = (255, 140, 55)   # glowing broth
C_BROSTEAM  = (250, 240, 225)  # steam
C_BOWL      = (248, 248, 248)  # ceramic bowl
C_BOWL_RIM  = (90, 60, 40)
C_NOODLE    = (255, 215, 70)   # yellow noodles
C_NOODLE_D  = (230, 170, 30)
C_OCT       = (240, 138, 78)   # octopus chef body (coral orange)
C_OCT_D     = (210, 100, 50)
C_HEADBAND  = (255, 255, 255)  # white chef headband
C_HEADBD_D  = (220, 220, 220)
C_CHOPSTICK = (205, 133, 63)
C_LADLE     = (170, 170, 175)
C_TOWEL     = (200, 60, 55)
C_GARNISH   = (255, 110, 150)
C_EYE       = (255, 255, 255)
C_PUPIL     = (20, 20, 20)

# ---------------------------------------------------------------------------
# Tiny RGBA canvas (all drawing is alpha-blended onto it)
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, color=C_WALL):
        self.w = w
        self.h = h
        r, g, b = color
        self.p = bytearray([r, g, b, 255]) * (w * h)

    def _idx(self, x, y):
        return (y * self.w + x) * 4

    def set(self, x, y, color, alpha=255):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            sr, sg, sb = color
            a = alpha / 255.0
            dr, dg, db, da = self.p[i], self.p[i + 1], self.p[i + 2], self.p[i + 3]
            # alpha composite src over dst (dst assumed opaque-ish)
            self.p[i] = int(dr * (1 - a) + sr * a)
            self.p[i + 1] = int(dg * (1 - a) + sg * a)
            self.p[i + 2] = int(db * (1 - a) + sb * a)
            self.p[i + 3] = 255

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            return self.p[i], self.p[i + 1], self.p[i + 2], self.p[i + 3]
        return (0, 0, 0, 0)

    def rect(self, x, y, w, h, color, alpha=255, round_r=0):
        x = int(x); y = int(y); w = int(w); h = int(h)
        if round_r > 0:
            rr = min(round_r, w // 2, h // 2)
            # body
            for dy in range(y + rr, y + h - rr):
                for dx in range(x, x + w):
                    self.set(dx, dy, color, alpha)
            for dx in range(x + rr, x + w - rr):
                for dy in range(y, y + rr):
                    self.set(dx, dy, color, alpha)
                for dy in range(y + h - rr, y + h):
                    self.set(dx, dy, color, alpha)
            # corners (circles)
            for cx, cy in ((x + rr, y + rr), (x + w - rr - 1, y + rr),
                           (x + rr, y + h - rr - 1), (x + w - rr - 1, y + h - rr - 1)):
                self.circle(cx, cy, rr, color, alpha)
        else:
            for dy in range(y, y + h):
                for dx in range(x, x + w):
                    self.set(dx, dy, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        cx = int(cx); cy = int(cy); r = int(r)
        r2 = r * r
        for dy in range(cy - r, cy + r + 1):
            for dx in range(cx - r, cx + r + 1):
                if (dx - cx) ** 2 + (dy - cy) ** 2 <= r2:
                    self.set(dx, dy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, start=0, end=2 * math.pi):
        cx = int(cx); cy = int(cy); rx = max(1, int(rx)); ry = max(1, int(ry))
        rx2 = rx * rx; ry2 = ry * ry
        for dy in range(cy - ry, cy + ry + 1):
            for dx in range(cx - rx, cx + rx + 1):
                ang = math.atan2(dy - cy, dx - cx) % (2 * math.pi)
                if start <= ang <= end or (start > end and (ang >= start or ang <= end)):
                    if ((dx - cx) ** 2) * ry2 + ((dy - cy) ** 2) * rx2 <= rx2 * ry2:
                        self.set(dx, dy, color, alpha)

    def line(self, x0, y0, x1, y1, color, width=1, alpha=255):
        """Thick line drawn as overlapping round caps."""
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)
        if dist == 0:
            self.circle(x0, y0, max(1, width // 2), color, alpha)
            return
        steps = max(int(dist), 1)
        rad = max(1, width // 2)
        ux = dx / dist
        uy = dy / dist
        for i in range(steps + 1):
            t = i / steps
            x = int(x0 + dx * t)
            y = int(y0 + dy * t)
            self.circle(x, y, rad, color, alpha)

    def polygon(self, pts, color, alpha=255):
        """Scanline fill of a polygon (list of (x,y))."""
        if len(pts) < 3:
            return
        pts = [(float(x), float(y)) for (x, y) in pts]
        min_y = int(math.floor(min(p[1] for p in pts)))
        max_y = int(math.ceil(max(p[1] for p in pts)))
        for y in range(min_y, max_y + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                    xs.append(x)
            xs.sort()
            for k in range(0, len(xs), 2):
                if k + 1 < len(xs):
                    x_a = int(math.ceil(xs[k]))
                    x_b = int(math.floor(xs[k + 1]))
                    for x in range(x_a, x_b + 1):
                        self.set(x, y, color, alpha)

    def radial_glow(self, cx, cy, r_max, inner_color, outer_color, alpha_base=120):
        cx = int(cx); cy = int(cy)
        step = max(2, int(r_max / 40))
        for r in range(r_max, 0, -step):
            t = r / r_max
            a = int(alpha_base * (1 - t) * (1 - t))
            if a <= 0:
                continue
            ic = inner_color
            oc = outer_color
            # blend color between inner (center) and outer (edge)
            col = (
                int(ic[0] * t + oc[0] * (1 - t)),
                int(ic[1] * t + oc[1] * (1 - t)),
                int(ic[2] * t + oc[2] * (1 - t)),
            )
            self.circle(cx, cy, r, col, a)

    def rgb(self):
        """Return flat RGB bytes (drop alpha, composite onto wall)."""
        out = bytearray()
        p = self.p
        for i in range(0, len(p), 4):
            out.append(p[i])
            out.append(p[i + 1])
            out.append(p[i + 2])
        return bytes(out)


# ---------------------------------------------------------------------------
# PNG encoder (stdlib only)
# ---------------------------------------------------------------------------
def _chunk(ctype, data):
    c = ctype.encode("latin-1")
    body = c + data
    crc = zlib.crc32(body) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + body + struct.pack(">I", crc)


def encode_png(rgb, w, h):
    sig = b"\x89PNG\r\n\x1a\n"
    chunks = [sig]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    # raw scanlines, filter byte 0 (none) per line
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    idat = zlib.compress(bytes(raw), level=9)
    chunks.append(_chunk("IHDR", ihdr))
    chunks.append(_chunk("IDAT", idat))
    chunks.append(_chunk("IEND", b""))
    return b"".join(chunks)


# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
def draw_scene(c):
    # ---- background wall --------------------------------------------------
    c.rect(0, 0, W, H, C_WALL)
    c.rect(0, 0, W, 320, C_WALL2)
    # subtle wall texture
    for y in range(0, 320, 24):
        c.rect(0, y, W, 14, (46, 30, 19), alpha=24)

    # ---- hanging warm lanterns (top) -------------------------------------
    for lx in (240, 784):
        c.rect(lx - 14, 102, 28, 40, (70, 50, 30))
        c.circle(lx, 96, 11, (170, 128, 72))
        c.rect(lx - 18, 140, 36, 4, (90, 60, 35))
        c.radial_glow(lx, 152, 260, C_LAMP, C_WALL2, alpha_base=115)

    # ---- counter band -----------------------------------------------------
    c.rect(0, 610, W, 100, C_BASE)          # kickplate
    c.rect(0, 560, W, 50, C_COUNTER_S)      # backsplash top edge
    c.rect(0, 560, W, 470, C_COUNTER)       # counter front face
    c.rect(0, 1000, W, 24, (40, 26, 14))    # floor shadow line

    # ---- big ramen pot (back center-left) ---------------------------------
    pot_cx, pot_cy, pot_r = 500, 495, 120
    c.circle(pot_cx, pot_cy + 8, pot_r + 10, (45, 30, 20))          # pot shadow
    c.circle(pot_cx, pot_cy, pot_r, (60, 40, 26))                   # pot body
    c.circle(pot_cx, pot_cy - 4, pot_r - 8, (30, 18, 10))           # pot interior
    c.ellipse(pot_cx, pot_cy - 26, pot_r + 6, 20, (170, 120, 70))   # pot rim
    c.ellipse(pot_cx, pot_cy - 28, pot_r - 2, 13, (40, 24, 14))
    # glowing broth surface
    c.ellipse(pot_cx, pot_cy - 34, pot_r - 16, 36, C_BROSTEAM, alpha=10)
    c.ellipse(pot_cx, pot_cy - 40, pot_r - 24, 26, C_BROTH, alpha=105)
    c.ellipse(pot_cx, pot_cy - 48, pot_r - 32, 16, (255, 185, 90), alpha=145)
    c.ellipse(pot_cx - 28, pot_cy - 52, 36, 13, (255, 210, 140), alpha=150)  # highlight
    # steam from pot (rising behind octopus)
    for sx, off in ((pot_cx - 26, 0), (pot_cx + 10, 18), (pot_cx - 8, 34)):
        draw_steam(c, sx, pot_cy - 86 + off, 55, 130, 0.6)

    # ---- octopus chef (focal: head + headband, right of pot) -------------
    ocx, ocy = 700, 500   # head center
    head_r = 96

    # mantle / body mass behind counter (large rounded octopus body)
    c.circle(ocx - 14, ocy + 58, 140, C_OCT_D)
    c.circle(ocx - 6, ocy + 26, 118, C_OCT)
    # subtle body highlight
    c.circle(ocx - 30, ocy + 10, 70, (248, 170, 110), alpha=30)

    # headband (white chef headband) wrapped around forehead
    c.rect(ocx - head_r, ocy - 34, head_r * 2, 52, C_HEADBAND)
    c.rect(ocx - head_r, ocy - 32, head_r * 2, 48, C_HEADBD_D, alpha=14)
    # headband knot on the left side
    c.circle(ocx - head_r + 18, ocy - 8, 24, C_HEADBAND)
    c.circle(ocx - head_r + 18, ocy - 8, 14, (232, 232, 232))
    # head
    c.circle(ocx, ocy, head_r, C_OCT)
    c.circle(ocx, ocy - 10, head_r - 6, (248, 156, 94))  # lighter top of head
    # warm rim light along top of head (separates from dark wall)
    c.circle(ocx, ocy - 40, head_r + 4, C_LAMP_DIM, alpha=30)

    # face: focused expression
    for ex, dx in ((ocx - 30, -1), (ocx + 30, -1)):
        c.circle(ex, ocy - 14, 14, C_EYE)
        c.circle(ex + dx, ocy - 16, 6, C_PUPIL)          # focused gaze
        c.circle(ex + dx - 2, ocy - 18, 2, (255, 255, 255))  # catchlight
    # focused brows
    c.line(ocx - 38, ocy - 28, ocx - 20, ocy - 34, C_OCT_D, width=5)
    c.line(ocx + 20, ocy - 34, ocx + 38, ocy - 28, C_OCT_D, width=5)
    # small determined mouth
    c.line(ocx - 12, ocy + 12, ocx + 12, ocy + 16, C_OCT_D, width=4)

    # ---- arms: four thick, distinct octopus limbs, each one clear task ---
    body0 = (ocx - 8, ocy + 28)

    def limb(angle_deg, length, base_w, tip_w, end_task, cups=True):
        """One thick tapered octopus arm curving from body0."""
        ang = math.radians(angle_deg)
        pts = []
        for i in range(length + 1):
            t = i / length
            a = ang + math.sin(t * math.pi) * 0.30
            x = body0[0] + math.cos(a) * (i * 0.92)
            y = body0[1] + math.sin(a) * (i * 0.92) + t * t * 3
            pts.append((x, y))
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            wd = max(1, int(base_w + (tip_w - base_w) * i / (len(pts) - 1)))
            c.line(int(x1), int(y1), int(x2), int(y2), C_OCT, width=wd)
            c.line(int(x1), int(y1), int(x2), int(y2), C_OCT_D, width=max(1, wd - 2))
        if cups:
            for i in range(0, len(pts), max(1, length // 5)):
                x, y = pts[i]
                c.circle(int(x), int(y), max(2, base_w // 6), (200, 90, 55), alpha=55)
        return int(pts[-1][0]), int(pts[-1][1])

    # Arm 1 (upper-left): ladle stirring the big pot  -> cooking action
    ex, ey = limb(160, 130, 34, 14, "ladle")
    c.line(ex - 10, ey + 4, ex - 42, ey - 22, C_LADLE, width=6)
    c.circle(ex - 46, ey - 26, 13, (40, 26, 16), alpha=92)

    # Arm 2 (upper-right): chopsticks lifting noodles -> serving action
    ex, ey = limb(22, 140, 34, 14, "chopsticks")
    c.line(ex + 8, ey - 6, ex + 44, ey - 28, C_CHOPSTICK, width=5)
    c.line(ex + 4, ey - 4, ex + 40, ey - 24, C_CHOPSTICK, width=5)
    c.line(ex + 44, ey - 28, ex + 70, ey - 6, C_NOODLE, width=10)
    c.line(ex + 70, ey - 6, ex + 98, ey - 30, C_NOODLE, width=7)
    c.circle(ex + 44, ey - 28, 5, C_NOODLE_D)

    # Arm 3 (lower-left): towel wiping the counter -> craft/humour
    ex, ey = limb(-105, 115, 32, 12, "towel")
    c.rect(ex - 14, ey - 16, 38, 26, C_TOWEL)
    c.circle(ex + 10, ey - 2, 7, (150, 36, 40))

    # Arm 4 (lower-right): placing a steaming bowl -> service
    ex, ey = limb(-10, 150, 34, 14, "bowl")
    c.circle(ex + 16, ey + 2, 28, C_BOWL)
    c.circle(ex + 16, ey + 2, 23, (232, 232, 232))
    c.ellipse(ex + 16, ey + 4, 22, 11, C_BOWL_RIM)
    draw_steam(c, ex + 16, ey - 42, 24, 70, 0.65)

    # ---- front counter bowls & steam -------------------------------------
    # big bowl front center (being filled)
    bcbx, bcby = 560, 718
    c.circle(bcbx, bcby, 48, C_BOWL)
    c.circle(bcbx, bcby, 42, (238, 238, 238))
    c.ellipse(bcbx, bcby + 4, 40, 15, C_BOWL_RIM)
    c.ellipse(bcbx, bcby - 6, 32, 16, C_BROTH, alpha=105)
    c.ellipse(bcbx, bcby - 10, 36, 10, C_NOODLE, alpha=98)
    c.ellipse(bcbx - 8, bcby - 14, 16, 8, (255, 225, 120), alpha=145)
    draw_steam(c, bcbx, bcby - 72, 42, 120, 0.72)
    c.line(bcbx - 22, bcby - 32, bcbx + 10, bcby - 2, C_CHOPSTICK, width=4)
    c.line(bcbx - 16, bcby - 30, bcbx + 16, bcby - 4, C_CHOPSTICK, width=4)

    # left bowl
    c.circle(300, 704, 38, C_BOWL)
    c.circle(300, 704, 33, (238, 238, 238))
    c.ellipse(300, 706, 30, 11, C_BOWL_RIM)
    draw_steam(c, 300, 644, 28, 82, 0.58)
    # right bowl
    c.circle(800, 694, 36, C_BOWL)
    c.circle(800, 694, 31, (238, 238, 238))
    c.ellipse(800, 696, 28, 11, C_BOWL_RIM)
    draw_steam(c, 800, 634, 26, 78, 0.54)

    # ---- warm counter glow under lanterns ---------------------------------
    c.radial_glow(560, 620, 320, C_LAMP_DIM, C_COUNTER, alpha_base=44)


def draw_steam(c, x, y, w_amp, height, alpha):
    """Rising wavy steam puffs."""
    for i in range(height // 10):
        yy = y - i * 10
        xx = x + math.sin(i * 0.9) * w_amp
        a = int(alpha * (1 - i / (height / 10)) * 255)
        c.circle(int(xx), yy, 18 - i // 4, C_BROSTEAM, max(0, min(255, a)))
    c.circle(int(x + math.sin(height * 0.02) * w_amp), y - height, 22, C_BROSTEAM,
             max(0, int(alpha * 0.35 * 255)))


def main():
    c = Canvas(W, H)
    draw_scene(c)
    rgb = c.rgb()
    png = encode_png(rgb, W, H)
    out_dir = "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print("wrote", path, len(png), "bytes")


if __name__ == "__main__":
    main()
