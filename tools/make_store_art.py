#!/usr/bin/env python3
"""Store icons (48, 144) and the 720x320 banner, drawn from the dial's geometry.

    python3 tools/make_store_art.py
"""
import math
from PIL import Image, ImageDraw, ImageFont
from make_dial import Geometry, FONT, ROOT, PHI, F_DOT, F_NUM, F_WEDGE, F_MIN, F_HOUR

# Blueprint as the watch's panel shows it.
BG, FAINT, WEDGE, INK = (0, 104, 202), (66, 129, 210), (66, 129, 210), (255, 255, 255)
SS = 4


def clock(d, g, sec, line, full=True, hands=(10 + 8 / 60, 8)):
    P = lambda x, y: (x * SS, y * SS)
    def seg(a, b, w, c): d.line([P(*a), P(*b)], fill=c, width=max(1, round(w * SS)))
    def dot(x, y, r, c): d.ellipse([*P(x - r, y - r), *P(x + r, y + r)], fill=c)
    pole = (g.px, g.py)
    rim = [g.at(a / 2, g.radius(a / 2) * F_WEDGE) for a in range(0, int(sec * 12) + 1)]
    d.polygon([P(*pole)] + [P(*p) for p in rim], fill=WEDGE)
    if full:
        mix = (133, 168, 225)
        for x, y, s in g.squares[:6]:
            d.rectangle([*P(x, y), *P(x + s, y + s)], outline=mix, width=max(1, round(line * .4 * SS)))
        d.rectangle([*P(g.rx, g.ry), *P(g.rx + g.rw, g.ry + g.rh)], outline=INK, width=round(line * .5 * SS))
    for cx, cy, r, a in g.arcs[:7]:
        for i in range(0, 721):
            t = math.radians(a + i / 8)
            dot(cx + r * math.cos(t), cy + r * math.sin(t), line / 2, INK)
    if full:
        for m in range(60):
            R = g.radius(m * 6); k = R / g.radius(0)
            dot(*g.at(m * 6, R * F_DOT), g.rw * (.006 + .008 * k if m % 5 == 0 else .0025 + .002 * k), INK)
        for h in range(12):
            R = g.radius(h * 30); s = str(h or 12)
            f = ImageFont.truetype(FONT, round((g.rw * .045 + .115 * R) * SS))
            x, y = g.at(h * 30, R * (F_NUM - .03 * (R < g.rw * .4)))
            l, t, r, b = f.getbbox(s)
            d.text((x * SS - (l + r) / 2, y * SS - (t + b) / 2), s, font=f, fill=INK)
        tip = lambda a, k: g.at(a, g.radius(a) * k)
        ha, ma = hands[0] % 12 * 30, hands[1] * 6
        seg(pole, tip(ha, F_HOUR), line * 2.6, INK); seg(g.at(ha, line * 3), tip(ha, F_HOUR - .03), line * 1.2, BG)
        seg(pole, tip(ma, F_MIN), line * 1.5, INK)
    s = g.at(sec * 6, g.radius(sec * 6) * F_WEDGE)
    seg(pole, s, line * .7, INK); dot(*s, line * 1.6, INK)
    dot(*pole, line * 2.2, INK); dot(*pole, line * .9, BG)


def icon(size):
    h = size * .86; w = h / PHI
    im = Image.new('RGB', (size * SS, size * SS), BG)
    clock(ImageDraw.Draw(im), Geometry((size - w) / 2, (size - h) / 2, w), 18, size * .034, full=False)
    im.resize((size, size), Image.LANCZOS).save(f'{ROOT}/store/icon_{"small" if size == 48 else "large"}_{size}.png')


def banner():
    W, H = 720, 320
    im = Image.new('RGB', (W * SS, H * SS), BG); d = ImageDraw.Draw(im)
    h = 284; w = h / PHI
    clock(d, Geometry(W - w - 44, (H - h) / 2, w), 18, 2.4)
    f = ImageFont.truetype(FONT, 60 * SS); s = ImageFont.truetype(FONT.replace('Bold', 'Regular'), 22 * SS)
    d.text((56 * SS, 150 * SS), 'Golden Hour', font=f, fill=INK, anchor='ls')
    d.text((60 * SS, 196 * SS), 'A clock wound around', font=s, fill=INK, anchor='ls')
    d.text((60 * SS, 226 * SS), 'the golden spiral.', font=s, fill=INK, anchor='ls')
    im.resize((W, H), Image.LANCZOS).save(f'{ROOT}/store/banner_720x320.png')


icon(48); icon(144); banner()
