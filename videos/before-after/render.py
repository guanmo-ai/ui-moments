"""UI Moments · AI Default vs. Refined (4:5, 60fps, seamless 12s loop).

Frames are drawn with Pillow + numpy at 2x and downsampled; encode with ffmpeg:
  python3 render.py OUT_DIR [frame ...]
  ffmpeg -framerate 60 -i OUT_DIR/f%04d.png -c:v libx264 -crf 16 -pix_fmt yuv420p out.mp4
"""
import math, os, sys
from functools import lru_cache
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, '..', '..', 'assets', 'fonts')
W, H, S, FPS, T = 1080, 1350, 2, 60, 12.0

BG = (11, 11, 12); CARD = (22, 22, 24); SURF2 = (34, 34, 37); SURF3 = (44, 44, 48)
FG = (250, 250, 250); FG2 = (200, 200, 205); FG3 = (150, 150, 157); INK = (11, 11, 12)
BLUE = (37, 99, 235); BLUE_D = (29, 78, 216); GREEN = (22, 163, 74); GRAY = (63, 63, 70); BORDER = (82, 82, 91)
# moving rim light: violet -> white -> amber -> rose (UI Moments glow palette)
STOPS = [(0, (139, 92, 246)), (.22, (236, 233, 255)), (.45, (245, 179, 91)), (.7, (244, 114, 182)), (1, (139, 92, 246))]

def A(c, a): return (int(c[0]), int(c[1]), int(c[2]), int(max(0, min(1, a)) * 255))
def lerp(a, b, p): return a + (b - a) * p
def lerpc(a, b, p): return tuple(lerp(x, y, p) for x, y in zip(a, b))
def clamp(p): return max(0.0, min(1.0, p))
def prog(u, a, b): return clamp((u - a) / (b - a))
def out3(p): return 1 - (1 - p) ** 3
def out5(p): return 1 - (1 - p) ** 5
def inout(p): return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2
def sine(p): return .5 - .5 * math.cos(math.pi * p)
def back(p, k=1.5): p -= 1; return 1 + (k + 1) * p ** 3 + k * p ** 2
def spring(p, z=6.0, w=10.0):
    """Critically-soft spring: one gentle overshoot, settles with no jitter."""
    if p >= 1: return 1.0
    return 1 - math.exp(-z * p) * (math.cos(w * p) + z / w * math.sin(w * p))

@lru_cache(None)
def font(kind, size, weight=400):
    f = ImageFont.truetype(os.path.join(FONTS, {'sans': 'Geist-latin-wght.woff2', 'mono': 'GeistMono-latin-wght.woff2'}[kind]), max(1, int(round(size * S))))
    f.set_variation_by_axes([weight])
    return f

def layer(img, box, fn, blur=0):
    pad = int(blur * 3 * S) + 4
    x0, y0, x1, y1 = [int(v * S) for v in box]
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad
    if x1 <= x0 or y1 <= y0: return
    L = Image.new('RGBA', (x1 - x0, y1 - y0), (0, 0, 0, 0))
    fn(ImageDraw.Draw(L), lambda *v: [c * S - (x0 if i % 2 == 0 else y0) for i, c in enumerate(v)])
    if blur: L = L.filter(ImageFilter.GaussianBlur(blur * S))
    img.alpha_composite(L, (max(0, x0), max(0, y0)), (max(0, -x0), max(0, -y0)))

def rrect(img, x0, y0, x1, y1, r, fill=None, outline=None, width=1, blur=0):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    layer(img, (x0, y0, x1, y1), lambda d, m: d.rounded_rectangle(m(x0, y0, x1, y1), radius=r * S, fill=fill, outline=outline, width=max(1, int(width * S))), blur)

def ellipse(img, x0, y0, x1, y1, fill=None, outline=None, width=1, blur=0):
    layer(img, (x0, y0, x1, y1), lambda d, m: d.ellipse(m(x0, y0, x1, y1), fill=fill, outline=outline, width=max(1, int(width * S))), blur)

def text(img, x, y, s, kind, size, fill, weight=400, anchor='mm'):
    if fill[3] <= 0 or size <= 1: return
    f = font(kind, size, weight); bb = f.getbbox(s, anchor=anchor)
    layer(img, (x + bb[0] / S - 2, y + bb[1] / S - 2, x + bb[2] / S + 2, y + bb[3] / S + 2),
          lambda d, m: d.text(m(x, y), s, font=f, fill=fill, anchor=anchor))

def tw(s, kind, size, weight=400): return font(kind, size, weight).getlength(s) / S

def check(img, cx, cy, sz, p, color, width=2.4):
    pts = [(cx - .45 * sz, cy + .02 * sz), (cx - .12 * sz, cy + .33 * sz), (cx + .48 * sz, cy - .3 * sz)]
    segs = [math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])]
    total, out = sum(segs) * p, [pts[0]]
    for i, L in enumerate(segs):
        if total <= 0: break
        f = min(1, total / L); out.append((lerp(pts[i][0], pts[i + 1][0], f), lerp(pts[i][1], pts[i + 1][1], f))); total -= L
    if len(out) < 2 or color[3] <= 0: return
    def fn(d, m):
        flat = m(*[c for pt in out for c in pt]); r = width * S / 2
        d.line(flat, fill=color, width=int(width * S))
        for i in range(0, len(flat), 2): d.ellipse((flat[i] - r, flat[i + 1] - r, flat[i] + r, flat[i + 1] + r), fill=color)
    layer(img, (cx - sz, cy - sz, cx + sz, cy + sz), fn)

# ---------------------------------------------------------------- layout
M, GAP, TOP, CH = 48, 16, 292, 240
CW = (W - 2 * M - GAP) / 2
COLS = [M, M + CW + GAP]
ROWS = [
    ('Save Button', 'swap', 'morph · 600ms'),
    ('Toggle', 'swap', 'spring · 420ms'),
    ('Segmented', 'swap', 'liquid · 480ms'),
    ('Email Field', 'swap', 'float · 450ms'),
]
SLOT = T / len(ROWS)
def card(c, r): x = COLS[c]; y = TOP + r * (CH + GAP); return x, y, x + CW, y + CH
def ccenter(c, r): x0, y0, x1, y1 = card(c, r); return (x0 + x1) / 2, y0 + 92

def static_bg():
    img = Image.new('RGBA', (W * S, H * S), A(BG, 1))
    # brand row
    for i in range(2):
        for j in range(2):
            x, y = M + i * 13, 52 + j * 13
            rrect(img, x, y, x + 10, y + 10, 3.4, outline=A(FG, 1), width=1.6)
    text(img, M + 36, 63, 'UI Moments', 'sans', 19, A(FG, 1), 600, anchor='lm')
    text(img, W - M, 63, '@guanmo_ai', 'sans', 16, A(FG2, 1), 450, anchor='rm')
    text(img, M - 3, 160, 'AI Default vs. Refined', 'sans', 60, A(FG, 1), 660, anchor='ls')
    text(img, M, 205, 'Same four controls. Only the motion changes.', 'sans', 20, A(FG2, 1), 400, anchor='ls')
    for c, (lab, lit) in enumerate([('AI DEFAULT', 0), ('REFINED', 1)]):
        x = COLS[c] + 4; y = 262
        if lit: ellipse(img, x - 9, y - 9, x + 9, y + 9, fill=A(FG, .45), blur=5)
        ellipse(img, x - 3.5, y - 3.5, x + 3.5, y + 3.5, fill=A(FG if lit else GRAY, 1))
        text(img, x + 14, y, lab, 'mono', 13, A(FG if lit else FG3, 1), 500, anchor='lm')
    for r, (name, sub0, sub1) in enumerate(ROWS):
        for c in range(2):
            x0, y0, x1, y1 = card(c, r)
            rrect(img, x0, y0, x1, y1, 20, fill=A(CARD, 1), outline=A(FG, .08))
            rrect(img, x0 + 1, y0 + 182, x1 - 1, y0 + 183, 0, fill=A(FG, .07))
            text(img, x0 + 22, y0 + 211, name, 'sans', 18, A(FG, 1), 600, anchor='lm')
            text(img, x1 - 22, y0 + 211, sub1 if c else 'instant swap', 'mono', 12.5, A(FG3, 1), 450, anchor='rm')
    return img

@lru_cache(None)
def ambient():
    """Soft light that breathes behind the refined column (alpha scaled per frame)."""
    L = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    x0 = COLS[1]
    ellipse(L, x0 + 40, TOP - 40, x0 + CW - 40, H - 120, fill=A((150, 120, 255), .10), blur=90)
    ellipse(L, x0 + 120, TOP - 30, x0 + CW - 120, TOP + 120, fill=A(FG, .06), blur=60)
    return L

def palette(f):
    f = f % 1.0
    for (a, ca), (b, cb) in zip(STOPS, STOPS[1:]):
        if a <= f <= b:
            p = (f - a) / (b - a); return [lerp(x, y, p) for x, y in zip(ca, cb)]
    return list(STOPS[0][1])

@lru_cache(None)
def _ring_geom(w, h, r, pad):
    """Angle field + sharp ring mask for a rounded rect of size w*h (2x px)."""
    lw, lh = w + 2 * pad, h + 2 * pad
    yy, xx = np.mgrid[0:lh, 0:lw].astype(np.float32)
    ang = (np.arctan2(yy - lh / 2, (xx - lw / 2) * (h / w)) / (2 * np.pi)).astype(np.float32)
    ring = Image.new('L', (lw, lh), 0)
    ImageDraw.Draw(ring).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), radius=r, outline=255, width=int(1.6 * S))
    fill = Image.new('L', (lw, lh), 0)
    ImageDraw.Draw(fill).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), radius=r, fill=255)
    halo = fill.filter(ImageFilter.GaussianBlur(16 * S))
    halo_np = np.asarray(halo, np.float32) * (1 - np.asarray(fill, np.float32) / 255)  # outside only
    soft = ring.filter(ImageFilter.GaussianBlur(3 * S))
    return ang, np.asarray(ring, np.float32), np.asarray(soft, np.float32), halo_np

def rim(img, x0, y0, x1, y1, r, rot, strength):
    """Flowing gradient rim light with a soft halo, the series' signature."""
    if strength <= 0.01: return
    pad = 60
    X0, Y0 = int(round(x0 * S)) - pad, int(round(y0 * S)) - pad
    w, h = int(round((x1 - x0) * S)), int(round((y1 - y0) * S))
    ang, ring, soft, halo = _ring_geom(w, h, int(r * S), pad)
    f = (ang + rot) % 1.0
    xs = [s for s, _ in STOPS]
    rgb = np.stack([np.interp(f, xs, [c[k] for _, c in STOPS]) for k in range(3)], -1)
    # brightness varies along the rim so the light reads as travelling
    hot = .55 + .45 * np.cos(2 * np.pi * (f - .22)) ** 2
    a = np.clip((ring * .95 + soft * .9) * hot + halo * .9 * hot, 0, 255) * strength
    out = np.dstack([rgb, a]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(out, 'RGBA'), (X0, Y0))

# ---------------------------------------------------------------- per-row state
def U(r, t):
    """Local time inside row r's 3s slot; -1 when not active."""
    u = t - r * SLOT
    return u if 0 <= u < SLOT else -1

def press(u, at):
    if u < at: return 1.0
    p1 = prog(u, at, at + .09)
    if u < at + .09: return 1 - .045 * out3(p1)
    return 1 - .045 + .045 * spring(prog(u, at + .09, at + .6))

def draw_button(img, c, t):
    cx, cy = ccenter(c, 0); u = U(0, t)
    if c == 0:
        col, label = BLUE, 'Save changes'
        if .5 <= u < 1.3: col, label = BLUE_D, 'Saving...'
        elif 1.3 <= u < 2.4: col, label = GREEN, 'Saved'
        rrect(img, cx - 96, cy - 24, cx + 96, cy + 24, 6, fill=A(col, 1))
        text(img, cx, cy + 1, label, 'sans', 17, A(FG, 1), 500)
        return
    breath = .5 + .5 * math.sin(2 * math.pi * t / 4)
    sc = press(u, .45) if u >= 0 else 1
    shrink = sine(prog(u, .55, .85)) if u >= 0 else 0
    grow = out5(prog(u, 1.3, 1.75)) if u >= 0 else 0
    back_ = inout(prog(u, 2.35, 2.85)) if u >= 0 else 0
    w = lerp(196, 48, shrink)
    if u >= 1.3: w = lerp(48, 132, grow)
    if u >= 2.35: w = lerp(132, 196, back_)
    hw, hh = w / 2 * sc, 24 * sc
    # idle breathing halo; brighter flash on success
    flash = math.sin(math.pi * prog(u, 1.3, 2.3)) if u >= 0 else 0
    rrect(img, cx - hw - 4, cy - hh - 2, cx + hw + 4, cy + hh + 6, hh, fill=A(FG, .07 + .05 * breath + .22 * flash), blur=12)
    ring = prog(u, 1.35, 2.1) if u >= 0 else 0
    if 0 < ring < 1:
        e = 4 + 22 * out3(ring)
        rrect(img, cx - hw - e, cy - hh - e, cx + hw + e, cy + hh + e, hh + e, outline=A(FG, .28 * (1 - ring) ** 1.5), width=1.2)
    rrect(img, cx - hw, cy - hh, cx + hw, cy + hh, hh, fill=A(FG, 1))
    a_lab = (1 - prog(u, .5, .66)) if 0 <= u < 2.35 else (out3(prog(u, 2.6, 2.95)) if u >= 2.35 else 1)
    text(img, cx, cy + 1, 'Save changes', 'sans', 17 * sc, A(INK, a_lab), 560)
    sp = (prog(u, .78, .9) * (1 - prog(u, 1.22, 1.32))) if u >= 0 else 0
    if sp > 0:
        ang = (u - .78) * 430 + 120 * math.sin(u * 3)
        layer(img, (cx - 12, cy - 12, cx + 12, cy + 12),
              lambda d, m: d.arc(m(cx - 9.5, cy - 9.5, cx + 9.5, cy + 9.5), ang, ang + 250, fill=A(INK, sp), width=int(2.4 * S)))
    if 1.3 <= u < 2.6:
        a = prog(u, 1.42, 1.7) * (1 - prog(u, 2.3, 2.5))
        check(img, cx - 34, cy, 13, out3(prog(u, 1.35, 1.7)) if u < 2.3 else 1, A(INK, a if u >= 2.3 else 1))
        text(img, cx - 18 + 6 * (1 - out3(a)), cy + 1, 'Saved', 'sans', 17, A(INK, a), 560, anchor='lm')

def toggle_state(u):
    """0 -> 1 on at .5, back at 2.1; spring both ways."""
    if u < 0: return 0, 0
    if u < 2.1: p = spring(prog(u, .5, 1.1), 5.5, 11); lin = prog(u, .5, .78)
    else: p = 1 - spring(prog(u, 2.1, 2.7), 5.5, 11); lin = prog(u, 2.1, 2.38)
    return p, math.sin(math.pi * lin)

def draw_toggle(img, c, t):
    cx, cy = ccenter(c, 1); u = U(1, t)
    if c == 0:
        on = .5 <= u < 2.1
        rrect(img, cx - 26, cy - 14, cx + 26, cy + 14, 14, fill=A(BLUE if on else GRAY, 1))
        kx = cx + 12 if on else cx - 12
        ellipse(img, kx - 11, cy - 11, kx + 11, cy + 11, fill=A(FG, 1))
        return
    p, st = toggle_state(u)
    col = clamp(p)
    breath = .5 + .5 * math.sin(2 * math.pi * (t / 4 + .25))
    rrect(img, cx - 40, cy - 22, cx + 40, cy + 22, 22, fill=A(FG, (.05 + .04 * breath) + .2 * col), blur=12)
    rrect(img, cx - 34, cy - 19, cx + 34, cy + 19, 19, fill=A(lerpc(SURF2, FG, col), 1), outline=A(FG, .12 * (1 - col)))
    kx = lerp(cx - 15, cx + 15, p)
    stretch = 11 * st
    kc = lerpc(FG, INK, col)
    rrect(img, kx - 15 - stretch / 2 + 1, cy - 13, kx + 15 + stretch / 2 + 1, cy + 17, 15, fill=A((0, 0, 0), .45), blur=3)
    rrect(img, kx - 15 - stretch / 2, cy - 15, kx + 15 + stretch / 2, cy + 15, 15, fill=A(kc, 1))
    # inner dot like the gallery's Ink Switch
    ellipse(img, kx - 3.2, cy - 3.2, kx + 3.2, cy + 3.2, fill=A(lerpc(INK, FG, col), .9))

TABS = ['Day', 'Week', 'Month']
def draw_tabs(img, c, t):
    cx, cy = ccenter(c, 2); u = U(2, t)
    if c == 0:
        act = 2 if .5 <= u < 2.1 else 0
        rrect(img, cx - 144, cy - 22, cx + 144, cy + 22, 4, fill=A(SURF2, 1), outline=A(BORDER, 1))
        for k, nm in enumerate(TABS):
            tx = cx - 96 + 96 * k
            if k == act: rrect(img, tx - 48, cy - 22, tx + 48, cy + 22, 4, fill=A(BLUE, 1))
            text(img, tx, cy + 1, nm, 'sans', 16, A(FG if k == act else FG2, 1), 500)
        return
    rrect(img, cx - 148, cy - 25, cx + 148, cy + 25, 25, fill=A(SURF2, .7), outline=A(FG, .09))
    if u < 0: p, lin = 0, 0
    elif u < 2.1: p = spring(prog(u, .5, 1.15), 5.5, 10); lin = prog(u, .5, .85)
    else: p = 1 - spring(prog(u, 2.1, 2.75), 5.5, 10); lin = prog(u, 2.1, 2.45)
    st = 30 * math.sin(math.pi * lin)
    px = lerp(cx - 96, cx + 96, p)
    rrect(img, px - 46 - st / 2, cy - 19 + 2, px + 46 + st / 2, cy + 19 + 4, 19, fill=A((0, 0, 0), .5), blur=4)
    rrect(img, px - 46 - st / 2, cy - 19, px + 46 + st / 2, cy + 19, 19, fill=A(FG, 1))
    for k, nm in enumerate(TABS):
        tx = cx - 96 + 96 * k
        cov = clamp(1 - abs(px - tx) / 62)
        text(img, tx, cy + 1, nm, 'sans', 16, A(lerpc(FG3, INK, sine(cov)), 1), 560)

EMAIL = 'hi@guanmo.ai'
def draw_input(img, c, t):
    cx, cy = ccenter(c, 3); u = U(3, t)
    typed = int(len(EMAIL) * prog(u, .7, 1.45)) if 0 <= u < 2.3 else 0
    if c == 0:
        foc = .5 <= u < 2.3
        rrect(img, cx - 150, cy - 24, cx + 150, cy + 24, 4, fill=A(SURF2, 1), outline=A(BLUE if foc else BORDER, 1), width=2 if foc else 1)
        if typed: text(img, cx - 136, cy + 1, EMAIL[:typed], 'sans', 17, A(FG, 1), 450, anchor='lm')
        elif not foc: text(img, cx - 136, cy + 1, 'Email', 'sans', 17, A(FG3, 1), 400, anchor='lm')
        return
    if u < 0: f = 0
    elif u < 2.3: f = out5(prog(u, .5, .95))
    else: f = 1 - inout(prog(u, 2.3, 2.8))
    breath = .5 + .5 * math.sin(2 * math.pi * (t / 4 + .5))
    if f > 0: rrect(img, cx - 158, cy - 32, cx + 158, cy + 32, 22, outline=A(FG, .09 * f), width=5)
    rrect(img, cx - 152, cy - 28, cx + 152, cy + 28, 17, fill=A(SURF2, .55), outline=A(FG, lerp(.1 + .04 * breath, .5, f)), width=1.2)
    text(img, cx - 134, lerp(cy + 1, cy - 11, f), 'Email', 'sans', lerp(17, 12, f), A(lerpc(FG3, FG2, f), 1), lerp(400, 500, f), anchor='lm')
    fade = 1 - prog(u, 2.3, 2.55) if u >= 2.3 else 1
    s = EMAIL[:typed] if u < 2.3 else EMAIL
    ty = cy + 9
    if u >= .7:
        n = len(EMAIL) * prog(u, .7, 1.45)
        # each glyph fades + rises in rather than popping
        x = cx - 134
        for k, ch in enumerate(EMAIL):
            a = clamp(n - k) if u < 2.3 else 1
            if a <= 0: break
            text(img, x, ty + 4 * (1 - out3(a)), ch, 'sans', 17, A(FG, a * fade), 450, anchor='lm')
            x += tw(ch, 'sans', 17, 450)
    if 0 <= u < 2.3 and f > .5:
        blink = .5 + .5 * math.cos(2 * math.pi * u * 1.4)
        n = len(EMAIL) * prog(u, .7, 1.45)
        caret = cx - 134 + tw(EMAIL[:int(n)], 'sans', 17, 450) + 2
        rrect(img, caret, ty - 9, caret + 1.6, ty + 9, 1, fill=A(FG, f * (1 if u < 1.5 else blink)))
    v = back(prog(u, 1.5, 1.9), 1.6) if 0 <= u else 0
    if u >= 2.3: v = 1 - inout(prog(u, 2.3, 2.6))
    if v > 0.01:
        r = 10 * v
        ellipse(img, cx + 124 - r, cy - r, cx + 124 + r, cy + r, fill=A(FG, 1))
        check(img, cx + 124, cy + .5, 8 * v, out3(prog(u, 1.6, 1.9)) if u < 2.3 else 1, A(INK, 1), 2)

# ---------------------------------------------------------------- frame
BG_IMG = None
def frame(n):
    global BG_IMG
    if BG_IMG is None: BG_IMG = static_bg()
    t = (n / FPS) % T
    img = BG_IMG.copy()
    # breathing ambient light behind the refined column
    amb = ambient(); k = .7 + .3 * math.sin(2 * math.pi * t / 6)
    img.alpha_composite(Image.merge('RGBA', (*amb.split()[:3], amb.getchannel('A').point(lambda v: int(v * k)))))
    # rim light glides from row to row (fades across the wrap so the loop is seamless)
    r = int(t // SLOT); u = t - r * SLOT
    nxt = (r + 1) % len(ROWS)
    mv = inout(prog(u, SLOT - .42, SLOT))
    a0, a1 = card(1, r), card(1, nxt)
    rot = -t / 6
    if nxt == 0:
        rim(img, *a0, 20, rot, 1 - mv)
        rim(img, *a1, 20, rot, mv)
    else:
        rim(img, *[lerp(p, q, mv) for p, q in zip(a0, a1)], 20, rot, 1)
    # matching soft outline on the default twin, so the eye reads the pair
    d0, d1 = card(0, r), card(0, nxt)
    dbox = [lerp(p, q, mv) for p, q in zip(d0, d1)] if nxt else d0
    rrect(img, *dbox, 20, outline=A(FG, .22 * (1 - (mv if nxt == 0 else 0))), width=1.2)
    if nxt == 0 and mv > 0: rrect(img, *d1, 20, outline=A(FG, .22 * mv), width=1.2)
    for c in range(2):
        draw_button(img, c, t); draw_toggle(img, c, t); draw_tabs(img, c, t); draw_input(img, c, t)
    return img.resize((W, H), Image.LANCZOS).convert('RGB')

def save(n):
    frame(n).save(os.path.join(os.environ['OUT'], f'f{n:04d}.png'), compress_level=1)

if __name__ == '__main__':
    OUT = sys.argv[1] if len(sys.argv) > 1 else 'frames'
    os.makedirs(OUT, exist_ok=True); os.environ['OUT'] = OUT
    frames = [int(a) for a in sys.argv[2:]] or range(int(T * FPS))
    with Pool(os.cpu_count()) as p: p.map(save, frames, chunksize=6)
