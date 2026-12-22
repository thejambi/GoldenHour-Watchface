#!/usr/bin/env python3
"""Bake the Golden Hour dial, once per screen shape.

    python3 tools/make_dial.py

Writes resources/data/{dial,date}_<screen>.bin, src/c/dial_gen.h, the launcher
icon and preview/dials.png. Needs Pillow and Playfair Display Bold (OFL)
installed; only rendered pixels ship, never the font.

dial.bin is one byte per pixel:
    bits 0-1  ink, 0..3
    bits 2-7  seconds sector 0..59, or 63 outside the inner spiral
So "is this pixel in the wedge" is one compare on the watch: sector < seconds.

On colour screens ink is antialiasing coverage, baked at 8x. Black-and-white
screens have no coverage to give, so there ink is 3 or nothing, faint lines
become dots, and ink 2 marks a halo the wedge's dither must stay out of.
"""
import math, os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FONT = os.path.expanduser('~/Library/Fonts/PlayfairDisplay-Bold.ttf')
PHI = (1 + 5 ** .5) / 2
SS = 8
# Placements as fractions of the spiral's radius at the same angle.
F_DOT, F_NUM, F_WEDGE, F_MIN, F_HOUR = .937, .775, .867, .57, .47
L1, L2 = 1 / 3, 2 / 3

SCREENS = {   # name: (w, h, round, bw, rectangle width, platform macros)
    'emery':  (200, 228, False, False, 138.0, ['EMERY']),
    'basalt': (144, 168, False, False, 101.0, ['BASALT']),
    'mono':   (144, 168, False, True,  101.0, ['DIORITE', 'FLINT']),
    'chalk':  (180, 180, True,  False, None,  ['CHALK']),
    'gabbro': (260, 260, True,  False, None,  ['GABBRO']),
}


class Geometry:
    """The golden rectangle, its squares, and the spiral of quarter circles."""
    def __init__(self, rx, ry, rw):
        self.rx, self.ry, self.rw, self.rh = rx, ry, rw, rw * PHI
        x, y, w, h = rx, ry, rw, self.rh
        self.squares, self.arcs = [], []
        for i in range(10):
            s, k = min(w, h), i % 4
            if k == 0:   sq, c, a = (x, y), (x, y + s), 270;               y += s; h -= s
            elif k == 1: sq, c, a = (x + w - s, y), (x + w - s, y), 0;      w -= s
            elif k == 2: sq, c, a = (x, y + h - s), (x + s, y + h - s), 90; h -= s
            else:        sq, c, a = (x, y), (x + s, y + s), 180;           x += s; w -= s
            self.squares.append((*sq, s)); self.arcs.append((*c, s, a))
        self.px = rx + rw * (5 - 5 ** .5) / 10     # the pole: diagonals cross
        self.py = ry + self.rh * (5 + 5 ** .5) / 10
        self.pts, prev = [], None                  # (unwrapped angle, radius)
        for cx, cy, r, a in self.arcs:
            for i in range(400):
                t = math.radians(a + 90 * i / 400)
                dx, dy = cx + r * math.cos(t) - self.px, cy + r * math.sin(t) - self.py
                ang = math.degrees(math.atan2(dx, -dy)) % 360
                if prev is not None: ang += 360 * round((prev - ang) / 360)
                else: ang -= 360 if ang > 180 else 0
                self.pts.append((ang, math.hypot(dx, dy))); prev = ang

    def radius(self, deg):
        """Pole to the spiral's outer turn, 0 <= deg <= 360."""
        for (a0, r0), (a1, r1) in zip(self.pts, self.pts[1:]):
            if a0 <= deg <= a1:
                return r0 + (r1 - r0) * (deg - a0) / ((a1 - a0) or 1)
        raise ValueError(deg)

    def at(self, deg, r):
        t = math.radians(deg)
        return self.px + r * math.sin(t), self.py - r * math.cos(t)


def text_1bit(s, size, box_h=None, base=0):
    f = ImageFont.truetype(FONT, round(size))
    im = Image.new('L', (80, 60)); d = ImageDraw.Draw(im); d.fontmode = '1'
    d.text((10, 30), s, font=f, fill=255, anchor='ls')
    l, t, r, b = im.getbbox()
    if box_h: t, b = 30 - base, 30 - base + box_h
    return r - l, b - t, [(x - l, y - t) for y in range(t, b) for x in range(l, r) if im.getpixel((x, y))]


def fit_circle(size, margin=2.5):
    """Fit the spiral from 12 o'clock on, not the rectangle, to a round screen."""
    g = Geometry(0, 0, 1)
    P = [g.at(a, g.radius(a)) for a in range(0, 361, 3)]
    best, step = (.5, .8), .2
    far = lambda c: max(math.dist(c, p) for p in P)
    while step > 1e-5:
        n = min(((best[0] + i * step, best[1] + j * step) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=far)
        if n == best: step /= 2
        best = n
    rw = (size / 2 - margin) / far(best)
    return Geometry(size / 2 - best[0] * rw, size / 2 - best[1] * rw, rw)


def bake(name, SW, SH, is_round, bw, rw):
    g = fit_circle(SW) if is_round else Geometry((SW - rw) / 2, (SH - rw * PHI) / 2, rw)
    RX, RY, RW, RH, PX, PY, radius, at = g.rx, g.ry, g.rw, g.rh, g.px, g.py, g.radius, g.at
    cov = [[0.0] * SW for _ in range(SH)]
    text_px = set()

    def stamp(fn, strength=1.0, text=False):
        """Draw at 8x, box down, keep the brighter of old and new."""
        im = Image.new('L', (SW * SS, SH * SS)); fn(ImageDraw.Draw(im))
        px = im.resize((SW, SH), Image.BOX).load()
        for y in range(SH):
            for x in range(SW):
                v = px[x, y] / 255 * strength
                if v > cov[y][x]: cov[y][x] = v
                if text and v >= .5: text_px.add((x, y))

    def stamp_1bit(x, y, s, size):
        """Text through FreeType's one-bit rasteriser, which keeps hairlines
        whole where thresholding a grey render would break them."""
        w, h, px = text_1bit(s, size)
        x0, y0 = round(x - w / 2), round(y - h / 2)
        for i, j in px:
            cov[y0 + j][x0 + i] = 1; text_px.add((x0 + i, y0 + j))

    def curve(pts, width):
        def f(d):
            r = width * SS / 2
            for x, y in pts:
                d.ellipse((x * SS - r, y * SS - r, x * SS + r, y * SS + r), fill=255)
        return f

    def px_set(x, y, v):
        if is_round and y >= round(RY + RH): return       # else a stray sliver
        if bw: v = 1 if v >= L2 or (x + y) % 3 == 0 else 0    # faint: dotted
        if 0 <= x < SW and 0 <= y < SH: cov[y][x] = max(cov[y][x], v)
    def hline(x0, x1, y, v):
        for x in range(round(x0), round(x1) + 1): px_set(x, round(y), v)
    def vline(x, y0, y1, v):
        for y in range(round(y0), round(y1) + 1): px_set(round(x), y, v)

    # Construction lines sit on whole pixels: a hairline smeared over two is fog.
    for x, y, s in g.squares[:4 if bw else 6]:
        hline(x, x + s, y, L1); hline(x, x + s, y + s, L1)
        vline(x, y, y + s, L1); vline(x + s, y, y + s, L1)
    hline(RX, RX + RW, RY, L2); hline(RX, RX + RW, RY + RH, L2)
    vline(RX, RY, RY + RH, L2); vline(RX + RW, RY, RY + RH, L2)

    # The four diagonals that meet at the pole, dashed. Too much for one bit.
    def dashes(x0, y0, x1, y1):
        n = int(max(abs(x1 - x0), abs(y1 - y0)))
        for i in range(n):
            if i % 5 < 2:
                px_set(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), L1)
    if not bw:
        dashes(RX, RY + RH, RX + RW, RY)
        dashes(RX, RY + RW, RX + RW, RY + RH)
        # The wedge's rim, let go once the coil is too tight for it and numerals.
        fine = [i / 2 for i in range(721)]
        stamp(curve([at(a, radius(a) * F_WEDGE) for a in fine if radius(a) > 48], 1.0), .45)
    outer = [(cx + r * math.cos(math.radians(a + i / 3)), cy + r * math.sin(math.radians(a + i / 3)))
             for cx, cy, r, a in g.arcs[:7] for i in range(271)]
    stamp(curve(outer, 1.9 if RW > 120 else 1.6))

    for m in range(60):
        R = radius(m * 6)
        x, y = at(m * 6, R * F_DOT)
        if m % 5 == 0:
            r = 1.15 + R / 156 * .75
            if R > 21:
                stamp(lambda d: d.ellipse(((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), fill=255))
        elif R > 36.95 or (m % 5 in (2, 3) and R > 21):   # thin where they fuse
            px_set(int(x), int(y), L2)

    for h in range(12):
        R = radius(h * 30)
        # Pull numerals inward as the coil tightens, or they run into the dots.
        x, y = at(h * 30, R * (F_NUM - .075 * max(0, min(1, (62 - R) / 30))))
        s = str(h or 12)
        if bw:
            # Two digits fuse this deep in the coil; the hour dots carry 10 and 11.
            if h < 10: stamp_1bit(x, y, s, 9 + .105 * R)
            continue
        f = ImageFont.truetype(FONT, (7.5 + .105 * R) * SS)
        l, t, rr, b = f.getbbox(s)
        stamp(lambda d: d.text((x * SS - (l + rr) / 2, y * SS - (t + b) / 2), s, font=f, fill=255), 1.15, True)

    lev = [[(3 if v >= .5 else 0) if bw else min(3, int(v * 3 + .5)) for v in row] for row in cov]
    if bw:
        for x, y in text_px:                              # halo round numerals
            for i in range(-1, 2):
                for j in range(-1, 2):
                    if 0 <= x + i < SW and 0 <= y + j < SH and not lev[y + j][x + i]:
                        lev[y + j][x + i] = 2

    RT = [radius(i / 10) for i in range(3601)]
    X0, Y0 = max(0, int(RX) - 1), max(0, int(RY) - 1)
    W = min(int(RW) + 4, SW - X0); H = min(int(RH) + 4, SH - Y0)
    data = bytearray()
    for y in range(Y0, Y0 + H):
        for x in range(X0, X0 + W):
            dx, dy = x + .5 - PX, y + .5 - PY
            a = math.degrees(math.atan2(dx, -dy)) % 360
            inside = math.hypot(dx, dy) <= RT[int(a * 10)] * F_WEDGE
            data.append((min(59, int(a / 6)) if inside else 63) << 2 | lev[y][x])
    open(f'{ROOT}/resources/data/dial_{name}.bin', 'wb').write(data)

    # Date glyphs: same ink, a byte a pixel.
    k = RW / 138; DH = round(20 * k)
    def glyph(s, size):
        if bw:
            w, h, px = text_1bit(s, size + .5, DH, round(14 * k))
            b = bytearray((w + 1) * h)
            for x, y in px: b[y * (w + 1) + x] = 3
            return w + 1, bytes(b)
        f = ImageFont.truetype(FONT, size * SS)
        w = math.ceil(f.getlength(s) / SS)
        im = Image.new('L', (w * SS, DH * SS))
        ImageDraw.Draw(im).text((0, round(14 * k) * SS), s, font=f, fill=255, anchor='ls')
        v = [p / 255 * 1.2 for p in im.resize((w, DH), Image.BOX).tobytes()]
        return w, bytes(min(3, int(p * 3 + .5)) for p in v)
    atlas, meta = bytearray(), []
    for s in ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']:
        w, b = glyph(s, max(9.5, 11.5 * k)); meta.append((len(atlas), w)); atlas += b
    for s in '0123456789':
        w, b = glyph(s, max(15, 19 * k)); meta.append((len(atlas), w)); atlas += b
    open(f'{ROOT}/resources/data/date_{name}.bin', 'wb').write(atlas)

    fx = lambda v: round(v * 16)
    left = max(RX, 0)
    if is_round:      # the circle, not the frame, is what the date must clear
        yy = RY + RW * .72 - SH / 2
        left = max(left, SW / 2 - math.sqrt((SW / 2) ** 2 - yy * yy) + 3)
    hdr = (f'#define DIAL_X {X0}\n#define DIAL_Y {Y0}\n#define DIAL_W {W}\n#define DIAL_H {H}\n'
           f'#define POLE_X {fx(PX)}\n#define POLE_Y {fx(PY)}\n'
           f'#define DATE_H {DH}\n#define DATE_CX {round((left + PX) / 2)}\n'
           f'#define DATE_Y1 {round(84 * k) if not is_round else round(RY + RW * .60)}\n'
           f'#define DATE_Y2 {round(84 * k) + round(18 * k) if not is_round else round(RY + RW * .60) + round(18 * k)}\n'
           'static const int16_t RADIUS[61] = {\n  '
           + ', '.join(str(fx(radius(min(360, i * 6)))) for i in range(61)) + '\n};\n'
           'static const struct { uint16_t off; uint8_t w; } DATE_G[17] = {\n  '
           + ', '.join('{%d,%d}' % m for m in meta) + '\n};\n')
    prev = Image.new('RGB', (260, 260), (60, 60, 60))
    B = [(0, 0, 0), (0, 0, 0), (0, 0, 0), (255, 255, 255)] if bw else [(0, 104, 202), (66, 129, 210), (166, 184, 227), (255, 255, 255)]
    for y in range(SH):
        for x in range(SW):
            if not is_round or math.hypot(x + .5 - SW / 2, y + .5 - SH / 2) <= SW / 2:
                prev.putpixel((x, y), B[lev[y][x]])
    print(name, 'rect', round(RW, 1), 'dial', W, H, len(data), 'date', len(atlas))
    return hdr, prev, g, outer


def main():
    out = ['// Generated by tools/make_dial.py. Do not edit.\n#pragma once\n'
           f'#define PCT_MIN {F_MIN * 100:.0f}\n#define PCT_HOUR {F_HOUR * 100:.0f}\n'
           f'#define PERMILLE_SEC {F_WEDGE * 1000:.0f}\n'
           '// POLE and RADIUS are in 1/16 px. RADIUS is the spiral every 6 degrees;\n'
           '// [60] is the limit just before 12. DATE_G is seven weekdays, ten digits.\n']
    sheet = Image.new('RGB', (260 * 5, 260)); res = {}
    for i, (name, (w, h, rnd, bw, rw, plats)) in enumerate(SCREENS.items()):
        hdr, prev, g, outer = res[name] = bake(name, w, h, rnd, bw, rw)
        out.append(('#if ' if i == 0 else '#elif ')
                   + ' || '.join(f'defined(PBL_PLATFORM_{p})' for p in plats) + '\n' + hdr)
        sheet.paste(prev, (260 * i, 0))
    out.append('#else\n#error "no dial baked for this platform"\n#endif\n')
    open(f'{ROOT}/src/c/dial_gen.h', 'w').write(''.join(out))
    sheet.resize((2600, 520), Image.NEAREST).save(f'{ROOT}/preview/dials.png')

    # Launcher icon: the bare spiral.
    _, _, g, outer = res['emery']; IS = 25
    im = Image.new('L', (IS * 16, IS * 16)); d = ImageDraw.Draw(im)
    k = 24 / g.rh; ox = (IS - g.rw * k) / 2 - g.rx * k; oy = .5 - g.ry * k
    for x, y in outer:
        x, y = (x * k + ox) * 16, (y * k + oy) * 16
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=255)
    a = im.resize((IS, IS), Image.BOX).point(lambda v: min(3, int(v / 255 * 3 + .5)) * 85)
    ic = Image.new('RGBA', (IS, IS), (255, 255, 255, 0)); ic.putalpha(a)
    ic.save(f'{ROOT}/resources/images/menu_icon.png')


if __name__ == '__main__':
    main()
