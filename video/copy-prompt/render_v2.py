"""UI Moments · Copy prompt tutorial, v2 (English, 1080x1350, 60 fps).

Look follows the published UI Moments episodes: pure black canvas, small
wordmark top left, a dense grid of dark cards with white monochrome motion,
and soft white light that drifts across the cards.

    python3 video/copy-prompt/render_v2.py OUT_DIR [frame ...]
"""
import math, os, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2                      # supersampling factor
W, H = 1080, 1350
FPS = 60
BG = (0, 0, 0)
CARD = (13, 13, 15)
FG = (250, 250, 250)
FG2 = (200, 200, 205)
FG3 = (128, 128, 136)

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, '..', '..', 'assets', 'fonts')
_fonts = {}
def font(size, weight=400, mono=False):
    key = (size, weight, mono)
    if key not in _fonts:
        name = 'GeistMono-latin-wght.woff2' if mono else 'Geist-latin-wght.woff2'
        f = ImageFont.truetype(os.path.join(FONT_DIR, name), size * S)
        f.set_variation_by_axes([weight])
        _fonts[key] = f
    return _fonts[key]

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def smooth(x):  # smootherstep, zero velocity at both ends
    x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10)
def seg(t, a, b): return clamp((t - a) / (b - a))
def rgba(c, a=1.0): return (*c[:3], int(255 * clamp(a)))
def breathe(t, period=4.0, phase=0.0): return 0.5 - 0.5 * math.cos(2 * math.pi * (t / period + phase))

class Canvas:
    def __init__(self):
        self.base = Image.new('RGBA', (W * S, H * S), (*BG, 255))
        self.light = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.base, 'RGBA')
        self.g = ImageDraw.Draw(self.light, 'RGBA')
    def bloom(self):
        out = self.base
        for scale, radius, gain in ((8, 10, 2), (4, 6, 1), (2, 3, 1)):
            small = self.light.resize((W * S // scale, H * S // scale), Image.BILINEAR)
            blur = small.filter(ImageFilter.GaussianBlur(radius)).resize((W * S, H * S), Image.BILINEAR)
            for _ in range(gain):
                out = Image.alpha_composite(out, blur)
        out = Image.alpha_composite(out, self.light)
        return out.convert('RGB').resize((W, H), Image.LANCZOS)

def P(*v): return [x * S for x in v]

def text(dr, x, y, s, f, fill, anchor='la'):
    dr.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)

def soft_spot(cv, x, y, r, a):
    """A soft light blob drawn into the light layer (bloom spreads it)."""
    cv.g.ellipse(P(x - r, y - r, x + r, y + r), fill=rgba(FG, a))

# ---------- monochrome motifs (all continuous, sine driven) ----------

def m_paper_fold(dr, cx, cy, s, t, a=1.0, w=2.0):
    half = s / 2
    k = 0.5 - 0.5 * math.cos(2 * math.pi * t / 2.4)      # 0..1..0, eased by cosine
    fold = 1 - 2 * k                                      # 1 -> -1 -> 1
    col = rgba(FG, a)
    dr.rounded_rectangle(P(cx - half, cy - half, cx, cy + half), radius=2 * S, outline=col, width=round(w * S))
    if fold >= 0:
        dr.rounded_rectangle(P(cx, cy - half, cx + half * max(fold, 0.02), cy + half), radius=2 * S, outline=col, width=round(w * S))
    else:
        f = -fold
        dr.rounded_rectangle(P(cx - half * max(f, 0.02), cy - half * (1 - 0.06 * f), cx, cy + half * (1 - 0.06 * f)), radius=2 * S, fill=rgba(FG, a * (0.55 + 0.4 * f)))

def m_ring(dr, cx, cy, s, t, a, w, i):
    r = s / 2
    start = (t * 140 + i * 40) % 360
    sweep = 60 + 200 * breathe(t, 2.2, i * 0.13)
    dr.arc(P(cx - r, cy - r, cx + r, cy + r), start, start + sweep, fill=rgba(FG, a), width=round(w * S))

def m_dots(dr, cx, cy, s, t, a, w, i):
    for j in range(3):
        k = breathe(t, 1.4, j * 0.18 + i * 0.05)
        r = s * (0.07 + 0.06 * k)
        x = cx + (j - 1) * s * 0.36
        dr.ellipse(P(x - r, cy - r, x + r, cy + r), fill=rgba(FG, a * (0.35 + 0.65 * k)))

def m_bars(dr, cx, cy, s, t, a, w, i):
    for j in range(5):
        k = breathe(t, 1.6, j * 0.12 + i * 0.07)
        h = s * (0.12 + 0.36 * k)
        x = cx + (j - 2) * s * 0.18
        dr.rounded_rectangle(P(x - s * 0.045, cy - h, x + s * 0.045, cy + h), radius=s * 0.045 * S, fill=rgba(FG, a))

def m_orbit(dr, cx, cy, s, t, a, w, i):
    r = s * 0.38
    dr.ellipse(P(cx - r, cy - r, cx + r, cy + r), outline=rgba(FG, a * 0.25), width=round(1.5 * S))
    for j in range(2):
        ang = 2 * math.pi * (t / 2.6 + j * 0.5 + i * 0.07)
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        rr = s * 0.08
        dr.ellipse(P(x - rr, y - rr, x + rr, y + rr), fill=rgba(FG, a))

def m_toggle(dr, cx, cy, s, t, a, w, i):
    k = smooth(breathe(t, 2.8, i * 0.11))
    hw, hh = s * 0.46, s * 0.24
    dr.rounded_rectangle(P(cx - hw, cy - hh, cx + hw, cy + hh), radius=hh * S, outline=rgba(FG, a), width=round(w * S),
                         fill=rgba(FG, a * 0.9 * k))
    x = cx - hw + hh + (2 * hw - 2 * hh) * k
    r = hh * 0.66
    dr.ellipse(P(x - r, cy - r, x + r, cy + r), fill=rgba(BG if k > 0.5 else FG, a) if k > 0.5 else rgba(FG, a))

def m_wave(dr, cx, cy, s, t, a, w, i):
    pts = []
    for k in range(41):
        u = k / 40
        x = cx - s / 2 + s * u
        env = math.sin(math.pi * u)
        pts.append(P(x, cy + s * 0.22 * env * math.sin(2 * math.pi * (u * 1.6 - t / 1.8 + i * 0.1)))[0:2])
    dr.line([(p[0], p[1]) for p in pts], fill=rgba(FG, a), width=round(w * S), joint='curve')

def m_squares(dr, cx, cy, s, t, a, w, i):
    for j in range(3):
        k = breathe(t, 2.4, j * 0.12 + i * 0.05)
        h = s * (0.16 + 0.16 * j) * (0.85 + 0.15 * k)
        dr.rounded_rectangle(P(cx - h, cy - h, cx + h, cy + h), radius=3 * S, outline=rgba(FG, a * (0.3 + 0.7 * k)), width=round(w * S))

def m_pendulum(dr, cx, cy, s, t, a, w, i):
    ang = 0.6 * math.sin(2 * math.pi * (t / 1.9 + i * 0.07))
    top = cy - s * 0.4
    L = s * 0.7
    x, y = cx + L * math.sin(ang), top + L * math.cos(ang)
    dr.line(P(cx, top, x, y), fill=rgba(FG, a * 0.6), width=round(1.5 * S))
    r = s * 0.1
    dr.ellipse(P(x - r, y - r, x + r, y + r), fill=rgba(FG, a))

def m_slider(dr, cx, cy, s, t, a, w, i):
    k = smooth(breathe(t, 3.0, i * 0.09))
    x0, x1 = cx - s * 0.45, cx + s * 0.45
    dr.line(P(x0, cy, x1, cy), fill=rgba(FG, a * 0.3), width=round(w * S))
    x = x0 + (x1 - x0) * k
    dr.line(P(x0, cy, x, cy), fill=rgba(FG, a), width=round(w * S))
    r = s * 0.1
    dr.ellipse(P(x - r, cy - r, x + r, cy + r), fill=rgba(FG, a))

def m_grid(dr, cx, cy, s, t, a, w, i):
    for gx in range(3):
        for gy in range(3):
            k = breathe(t, 2.0, (gx + gy) * 0.1 + i * 0.03)
            r = s * (0.04 + 0.05 * k)
            x, y = cx + (gx - 1) * s * 0.3, cy + (gy - 1) * s * 0.3
            dr.rounded_rectangle(P(x - r, y - r, x + r, y + r), radius=r * 0.3 * S, fill=rgba(FG, a * (0.3 + 0.7 * k)))

def m_clock(dr, cx, cy, s, t, a, w, i):
    r = s * 0.42
    dr.ellipse(P(cx - r, cy - r, cx + r, cy + r), outline=rgba(FG, a * 0.5), width=round(w * S))
    for L, sp in ((0.32, 1 / 3.0), (0.22, 1 / 12.0)):
        ang = 2 * math.pi * (t * sp + i * 0.1) - math.pi / 2
        dr.line(P(cx, cy, cx + s * L * math.cos(ang), cy + s * L * math.sin(ang)), fill=rgba(FG, a), width=round(w * S))

MOTIFS = [m_ring, m_dots, m_bars, m_orbit, m_toggle, m_wave, m_squares, m_pendulum, m_slider, m_grid, m_clock]

# ---------- layout ----------

COLS, ROWS = 6, 6
CW, GAP = 140, 14
GX0 = (W - (COLS * CW + (COLS - 1) * GAP)) / 2
GY0 = 168
FOCUS = (2, 2)  # col, row of the Paper Fold card

def card_rect(c, r):
    x = GX0 + c * (CW + GAP); y = GY0 + r * (CW + GAP)
    return x, y, x + CW, y + CW

def header(cv, step_label, a=1.0):
    text(cv.d, 72, 64, 'UI Moments', font(30, 620), rgba(FG, a))
    text(cv.d, 72, 104, step_label, font(20, 400), rgba(FG3, a))
    text(cv.d, W - 72, 70, 'Copy prompt', font(20, 450), rgba(FG3, a), anchor='ra')

def grid(cv, t, light_t):
    # the light that drifts across the grid (Lissajous path, never stops)
    lx = W / 2 + 330 * math.sin(2 * math.pi * light_t / 11.0 + 0.9)
    ly = GY0 + 3 * (CW + GAP) + 300 * math.sin(2 * math.pi * light_t / 7.3 + 0.2)
    fx0, fy0, fx1, fy1 = card_rect(*FOCUS)
    for r in range(ROWS):
        for c in range(COLS):
            x0, y0, x1, y1 = card_rect(c, r)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            dist = math.hypot(cx - lx, cy - ly)
            lit = math.exp(-(dist / 150) ** 2)                        # 0..1 how close the light is
            focus = (c, r) == FOCUS
            cv.d.rounded_rectangle(P(x0, y0, x1, y1), radius=20 * S, fill=CARD + (255,),
                                   outline=(26, 26, 29, 255), width=round(1.2 * S))
            if lit > 0.02 and not focus:
                cv.g.rounded_rectangle(P(x0, y0, x1, y1), radius=20 * S, outline=rgba(FG, 0.5 * lit), width=round(1.2 * S))
            i = r * COLS + c
            if focus:
                pulse = breathe(t, 3.2)
                cv.g.rounded_rectangle(P(x0, y0, x1, y1), radius=20 * S, outline=rgba(FG, 0.55 + 0.35 * pulse), width=round(1.6 * S))
                m_paper_fold(cv.g, cx, cy - 8, 46, t - 0.6, a=1.0, w=2.2)
                text(cv.d, x0 + 14, y1 - 30, 'Paper Fold', font(14, 500), rgba(FG2))
            else:
                a = 0.55 + 0.45 * lit
                MOTIFS[(i * 7) % len(MOTIFS)](cv.g if lit > 0.35 else cv.d, cx, cy, 46, t, a, 2.0, i)

def hook(cv, a=1.0):
    y = GY0 + ROWS * (CW + GAP) + 44
    text(cv.d, 72, y, 'Copy one prompt.', font(54, 600), rgba(FG, a))
    text(cv.d, 72, y + 66, 'Get the component.', font(54, 600), rgba(FG3, a))

def frame(t):
    cv = Canvas()
    header(cv, 'Any moment, into your project')
    grid(cv, t + 1.0, t + 3.0)
    hook(cv)
    return cv.bloom()

def render(i):
    frame(i / FPS).save(os.path.join(OUT, f'f{i:05d}.png'), compress_level=1)

if __name__ == '__main__':
    OUT = sys.argv[1] if len(sys.argv) > 1 else 'frames_v2'
    os.makedirs(OUT, exist_ok=True)
    only = [int(x) for x in sys.argv[2:]] or [0]
    with Pool(min(len(only), os.cpu_count())) as p:
        p.map(render, only)
