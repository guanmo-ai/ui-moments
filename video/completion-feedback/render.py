"""UI Moments · Completion feedback — 16 "done" moments, rendered frame by frame.

Pure black, monochrome ink, soft bloom; 1080x1350 @ 60fps, seamless loop.
  python3 render.py out.mp4                 # full video
  python3 render.py frame.png --png 0       # a single frame at t seconds
Fonts: Geist / Geist Mono instanced to TTF from assets/fonts (see README).
"""
import math, os, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS, PERIOD, LOOPS = 1080, 1350, 60, 4.0, 4
T0 = 3.3
S = 3                                   # supersampling
FONTS = os.environ.get('UIM_FONTS', '/home/user/fonts')
BG = (0, 0, 0); CARD = (12, 12, 13); LINE = (30, 30, 33); RAISED = (35, 35, 38)
INK = (250, 250, 250); INK2 = (200, 200, 205); INK3 = (130, 130, 137); INK4 = (70, 70, 76)
GUT, GAP, TOP, BOT = 40, 14, 200, 74
COLS = ROWS = 4
TW = (W - 2 * GUT - (COLS - 1) * GAP) // COLS
TH = (H - TOP - BOT - (ROWS - 1) * GAP) // ROWS
CAP = 50                                # caption strip height

_fc = {}
def font(sz, w=500, mono=False):
    k = (round(sz * S), w, mono)
    if k not in _fc: _fc[k] = ImageFont.truetype(f'{FONTS}/{"GeistMono" if mono else "Geist"}-{w}.ttf', k[0])
    return _fc[k]

# ---------- easing ----------
def cl(x, a=0., b=1.): return max(a, min(b, x))
def seg(u, a, b): return cl((u - a) / (b - a))
def eo(x): return 1 - (1 - x) ** 4                          # ease-out quart
def eio(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def ss(x): return x * x * (3 - 2 * x)
def spring(x, k=7.5, w=11.):                               # settles with one soft overshoot
    if x <= 0: return 0.
    if x >= 1: return 1.
    return 1 - math.exp(-k * x) * math.cos(w * x)
def mix(a, b, t): return tuple(int(round(p + (q - p) * t)) for p, q in zip(a, b))
def A(c, a): return c + (int(255 * cl(a)),)
def breathe(u, period=2.0, lo=.0, hi=1.): return lo + (hi - lo) * (.5 - .5 * math.cos(2 * math.pi * u / period))
def reset(u): return eio(seg(u, 3.35, 3.85))                # done → idle crossfade at loop end

# ---------- drawing context: all coordinates in 1x tile units ----------
class C:
    def __init__(s, d, cx, cy): s.d, s.cx, s.cy = d, cx, cy
    def P(s, x, y): return ((s.cx + x) * S, (s.cy + y) * S)
    def circle(s, x, y, r, fill=None, outline=None, w=1.):
        if r <= 0: return
        a, b = s.P(x - r, y - r), s.P(x + r, y + r)
        s.d.ellipse([a, b], fill=fill, outline=outline, width=max(1, round(w * S)) if outline else 0)
    def rrect(s, x0, y0, x1, y1, r, fill=None, outline=None, w=1.):
        if x1 - x0 < .5 or y1 - y0 < .5: return
        s.d.rounded_rectangle([s.P(x0, y0), s.P(x1, y1)], radius=min(r, (x1 - x0) / 2, (y1 - y0) / 2) * S,
                              fill=fill, outline=outline, width=max(1, round(w * S)) if outline else 0)
    def line(s, pts, col, w):
        if len(pts) < 2: return
        q = [s.P(*p) for p in pts]
        s.d.line(q, fill=col, width=max(1, round(w * S)), joint='curve')
        for p in (q[0], q[-1]):
            r = w * S / 2; s.d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)
    def arc(s, x, y, r, a0, a1, col, w):
        if a1 - a0 < .3 or r <= 0: return
        s.d.arc([s.P(x - r, y - r), s.P(x + r, y + r)], a0, a1, fill=col, width=max(1, round(w * S)))
        for a in (a0, a1):
            px = x + (r - w / 2) * math.cos(math.radians(a)); py = y + (r - w / 2) * math.sin(math.radians(a))
            s.circle(px, py, w / 2 - .15, fill=col)
    def text(s, x, y, t, sz, col, anchor='mm', w=500, mono=False):
        s.d.text(s.P(x, y), t, font=font(sz, w, mono), fill=col, anchor=anchor)
    def tlen(s, t, sz, w=500, mono=False): return s.d.textlength(t, font=font(sz, w, mono)) / S
    def poly(s, pts, col): s.d.polygon([s.P(*p) for p in pts], fill=col)

def partial(pts, t):
    if t <= 0: return []
    L = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]; rem = sum(L) * cl(t); out = [pts[0]]
    for i, l in enumerate(L):
        if rem >= l: out.append(pts[i + 1]); rem -= l
        else:
            a, b = pts[i], pts[i + 1]; f = rem / l
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)); break
    return out

def check(c, x, y, r, t, col, w):
    pts = [(x - .46 * r, y + .02 * r), (x - .13 * r, y + .35 * r), (x + .48 * r, y - .32 * r)]
    c.line(partial(pts, t), col, w)

def swap_text(c, x, y, a, b, t, sz, col, anchor='mm', w=500, mono=False):
    """Vertical text swap (like the gallery's .swap): a slides up & out, b slides up & in."""
    ta, tb = ss(seg(t, 0, .45)), ss(seg(t, .3, 1))
    if ta < 1: c.text(x, y - 7 * eo(seg(t, 0, .6)), a, sz, A(col[:3], col[3] / 255 * (1 - ta)), anchor, w, mono)
    if tb > 0: c.text(x, y + 7 * (1 - eo(seg(t, .3, 1))), b, sz, A(col[:3], col[3] / 255 * tb), anchor, w, mono)

# ---------- the 16 moments ----------
def m_check(c, u):                                   # 01 Check Draw
    r = reset(u); a = 1 - r; b = breathe(u, 2.2)
    c.circle(0, 0, 38, outline=A(INK, .10 + .05 * b), w=2)
    c.arc(0, 0, 38, -90, -90 + 360 * eio(seg(u, .35, 1.2)), A(INK, a), 3)
    check(c, 0, 2, 30, eo(seg(u, 1.05, 1.55)), A(INK, a), 4)
    p = seg(u, 1.45, 2.6)
    if 0 < p < 1: c.circle(0, 0, 38 + 26 * eo(p), outline=A(INK, (1 - p) * .5 * a), w=1.5)

def m_save(c, u):                                    # 02 Save Button
    r = reset(u); shrink = eio(seg(u, .6, 1.0)); grow = spring(seg(u, 1.9, 2.5))
    press = 1 - .06 * math.sin(math.pi * seg(u, .35, .62))
    full, h = 128, 40
    wv = full + (h - full) * shrink if u < 1.9 else h + (full - h) * grow
    if r > 0: wv = full
    wv *= press; hv = h * press
    loading = .85 < u < 2.0 and r == 0
    if loading:
        c.rrect(-wv / 2, -hv / 2, wv / 2, hv / 2, hv / 2, outline=A(INK, .22), w=1.5)
        rot = (u - .8) * 400
        c.arc(0, 0, 11, rot, rot + 250, A(INK, seg(u, .85, 1.0) * (1 - seg(u, 1.85, 2.0))), 2.2)
    else:
        c.rrect(-wv / 2, -hv / 2, wv / 2, hv / 2, hv / 2, fill=A(INK, 1))
        if u < 1 or r > 0:
            c.text(0, 0, 'Save changes', 14, A(BG, (1 - seg(u, .42, .58)) if r == 0 else r), w=600)
        else:
            k = seg(u, 2.0, 2.35) * (1 - r)
            check(c, -26, .5, 10, eo(seg(u, 2.0, 2.4)), A(BG, 1 - r), 2.2)
            c.text(-14, 0, 'Saved', 14, A(BG, k), 'lm', w=600)

def m_copy(c, u):                                    # 03 Copy Button
    r = reset(u); t = eo(seg(u, .7, 1.05)) * (1 - r); pr = 1 - .05 * math.sin(math.pi * seg(u, .5, .75))
    wv, h = 132 * pr, 40 * pr
    c.rrect(-wv / 2, -h / 2, wv / 2, h / 2, h / 2, fill=A(RAISED, 1), outline=A(INK, .10 + .12 * t), w=1)
    ix = -wv / 2 + 22; sc = 1 - .6 * t
    if sc > .45:
        a = 1 - ss(t); q = 5 * sc
        c.rrect(ix - q + 1.5, -q - 1.5, ix + q + 1.5, q - 1.5, 2, outline=A(INK, a), w=1.4)
        c.rrect(ix - q - 1.5, -q + 1.5, ix + q - 1.5, q + 1.5, 2, fill=A(RAISED, a), outline=A(INK, a), w=1.4)
    check(c, ix, .5, 11, eo(seg(u, .8, 1.15)) * (1 - r), A(INK, 1), 1.8)
    swap_text(c, ix + 14, 0, 'Copy link', 'Copied', t, 14, A(INK, 1), 'lm')

def m_download(c, u):                                # 04 Download Ring
    r = reset(u); m = eio(seg(u, .5, .9)); p = eio(seg(u, .95, 2.0)); f = spring(seg(u, 2.0, 2.45))
    if r > 0: m = 1 - r; p = 0; f = 0
    wv = 132 + (40 - 132) * m; h = 40
    fillc = mix(RAISED, INK, f)
    c.rrect(-wv / 2, -h / 2, wv / 2, h / 2, h / 2, fill=A(fillc, 1), outline=A(INK, .12), w=1)
    if m < .6:
        a = 1 - m / .6
        c.line([(-44, -6), (-44, 5)], A(INK, a), 1.6); c.line([(-48.5, 1), (-44, 5.5), (-39.5, 1)], A(INK, a), 1.6)
        c.text(-32, 0, 'Download', 14, A(INK, a), 'lm')
    if 0 < p and f < 1:
        c.circle(0, 0, 11, outline=A(INK, .18 * (1 - f)), w=2)
        c.arc(0, 0, 11, -90, -90 + 360 * p, A(INK, 1 - f), 2)
    if f > 0: check(c, 0, .5, 13, eo(seg(u, 2.05, 2.4)), A(BG, 1 - r), 2.2)
    sc = spring(seg(u, 2.0, 2.5)) if r == 0 else 1 - r
    if r == 0 and u > 2.0: c.circle(0, 0, 20 + 14 * eo(seg(u, 2.0, 2.9)), outline=A(INK, .35 * (1 - seg(u, 2.0, 2.9))), w=1)

def m_plane(c, u):                                   # 05 Paper Plane
    r = reset(u); fly = seg(u, .7, 1.45); t = eo(seg(u, 1.1, 1.5)) * (1 - r)
    wv, h = 112, 40
    c.rrect(-wv / 2, -h / 2, wv / 2, h / 2, h / 2, fill=A(mix(INK, RAISED, t), 1))
    col = mix(BG, INK, t)
    # plane: flies up-right along a curve, leaving a fading trail
    px0, py0 = -30, 0
    if fly < 1:
        e = fly ** 2
        x = px0 + 120 * e; y = py0 - 70 * e + 18 * math.sin(math.pi * fly) * 0
        rot = -35 * eo(fly); sc = 1 - .35 * fly
        pts = [(-6, 0), (8, -7), (2, 7), (0, 1)]
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        P = [(x + (a * cr - b * sr) * sc, y + (a * sr + b * cr) * sc) for a, b in pts]
        c.poly(P, A(mix(BG, INK, cl(fly * 3)) if fly > 0 else BG, 1 - fly ** 3))
        if fly > 0:
            tr = [(px0 + 120 * (fly * k / 6) ** 2, py0 - 70 * (fly * k / 6) ** 2) for k in range(7)]
            c.line(tr[2:], A(INK, .25 * (1 - fly)), 1)
    tx = -12 + 6 * t
    swap_text(c, tx + 6 * (1 - t), 0, 'Send', 'Sent', t, 14, A(col, 1), 'lm', 600)
    check(c, -24, .5, 10, eo(seg(u, 1.3, 1.65)) * (1 - r), A(INK, 1), 1.8)

def m_toast(c, u):                                   # 06 Toast
    b = breathe(u, 2.4)
    c.rrect(-80, -56, 80, 20, 10, fill=A(CARD, 1), outline=A(INK, .10), w=1)
    for i, ww in enumerate((96, 122, 70)):
        c.rrect(-66, -42 + i * 15, -66 + ww, -36 + i * 15, 3, fill=A(INK, .10 + .03 * b))
    ins = spring(seg(u, .55, 1.15)); out = eio(seg(u, 3.35, 3.8))
    y = 42 + (1 - ins) * 34 + out * 34; a = cl(ins * 1.6) * (1 - out)
    if a <= 0: return
    c.rrect(-74, y - 17, 74, y + 17, 17, fill=A((24, 24, 26), a), outline=A(INK, .18 * a), w=1)
    c.circle(-55, y, 8, fill=A(INK, a)); check(c, -55, y + .5, 6.5, eo(seg(u, .9, 1.2)), A(BG, a), 1.6)
    c.text(-41, y, 'Changes saved', 13, A(INK, a), 'lm')

def m_ring(c, u):                                    # 07 Progress Ring
    r = reset(u); p = eio(seg(u, .3, 1.9)); g = seg(u, 1.9, 2.25)
    a = 1 - r
    c.circle(0, -4, 36, outline=A(INK, .10), w=4)
    c.arc(0, -4, 36, -90, -90 + 360 * p * a, A(INK, 1), 4)
    if g < 1: c.text(0, -4, f'{int(p * 100)}', 22, A(INK, (1 - g) * a if r else (1 - g)), w=600, mono=True)
    if g > 0: check(c, 0, -2, 26, eo(seg(u, 1.95, 2.4)), A(INK, a), 3.2)
    if r > 0 and g == 1 and False: pass
    c.text(0, 48, 'Complete' if g > .5 else 'Processing', 11, A(INK3, 1 if r == 0 else 1), mono=True)

def m_checklist(c, u):                               # 08 Checklist
    r = reset(u)
    for i, lab in enumerate(('Write the brief', 'Review design', 'Ship v2.0')):
        y = -30 + i * 30; t0 = .45 + i * .42; k = seg(u, t0, t0 + .3) * (1 - r)
        c.rrect(-72, y - 8, -56, y + 8, 4, fill=A(INK, ss(k)), outline=A(INK, .45 + .55 * k), w=1.2)
        check(c, -64, y + .5, 9, eo(seg(u, t0 + .08, t0 + .38)) * (1 - r), A(BG, 1), 1.6)
        dim = ss(seg(u, t0 + .15, t0 + .5)) * (1 - r)
        c.text(-46, y, lab, 13, A(mix(INK, INK3, dim), 1), 'lm')
        tw = c.tlen(lab, 13); s = eo(seg(u, t0 + .15, t0 + .5)) * (1 - r)
        if s > 0: c.line([(-46, y + .5), (-46 + tw * s, y + .5)], A(INK3, 1), 1.1)

def m_upload(c, u):                                  # 09 Upload
    r = reset(u); p = eio(seg(u, .3, 1.8)) * (1 - r); g = seg(u, 1.8, 2.15) * (1 - r)
    c.rrect(-80, -40, -58, -14, 4, outline=A(INK, .55), w=1.2)
    c.line([(-74, -24), (-64, -24)], A(INK, .4), 1); c.line([(-74, -29), (-66, -29)], A(INK, .4), 1)
    c.text(-48, -32, 'brand-kit.fig', 13, A(INK, 1), 'lm'); c.text(-48, -18, '24.6 MB', 10.5, A(INK3, 1), 'lm', mono=True)
    c.rrect(-80, 10, 80, 14, 2, fill=A(INK, .10))
    if p > .005: c.rrect(-80, 10, -80 + 160 * p, 14, 2, fill=A(INK, 1))
    swap_text(c, -80, 34, f'Uploading {int(p * 100)}%', 'Uploaded', g, 11, A(INK3 if g < .5 else INK, 1), 'lm')
    if g > 0: check(c, 74, 34, 10, eo(seg(u, 1.9, 2.25)) * (1 - r), A(INK, 1), 1.6)

def m_swipe(c, u):                                   # 10 Swipe to Confirm
    r = reset(u); p = eio(seg(u, .5, 1.6)); f = seg(u, 1.6, 1.95); wv, h = 176, 44
    if r > 0: p = 1 - r; f = 1 - r
    x0 = -wv / 2 + h / 2; x = x0 + (wv - h) * p
    c.rrect(-wv / 2, -h / 2, wv / 2, h / 2, h / 2, fill=A(RAISED, 1))
    c.rrect(-wv / 2, -h / 2, x + h / 2, h / 2, h / 2, fill=A(INK, .14 + .86 * ss(f)))
    if f < 1:
        b = breathe(u, 1.2)
        for i in range(3):
            c.line([(18 + i * 9, -4), (22 + i * 9, 0), (18 + i * 9, 4)], A(INK, (.25 + .5 * ((math.sin(u * 5 - i) + 1) / 2)) * (1 - p) ), 1.4)
    c.circle(x, 0, h / 2 - 4, fill=A(INK if f < 1 else BG, 1))
    if f < .5:
        c.line([(x - 6, 0), (x + 6, 0)], A(BG, 1 - 2 * f), 1.6); c.line([(x + 1.5, -4.5), (x + 6, 0), (x + 1.5, 4.5)], A(BG, 1 - 2 * f), 1.6)
    check(c, x, .5, 13, eo(seg(u, 1.7, 2.05)) * (1 - r), A(INK, 1), 2)
    if f > 0: c.text(-8, 0, 'Confirmed', 14, A(BG, ss(f)), w=600)

def m_hold(c, u):                                    # 11 Hold to Confirm
    r = reset(u); p = eio(seg(u, .4, 1.8)) if u < 1.8 else 1; done = spring(seg(u, 1.8, 2.3))
    if r > 0: p = 0; done = 1 - r
    press = 1 - .08 * ss(seg(u, .35, .5)) * (1 - ss(seg(u, 1.8, 2.0)))
    R = 30 * press
    c.circle(0, -6, 40, outline=A(INK, .10), w=2.5)
    c.arc(0, -6, 40, -90, -90 + 360 * p, A(INK, 1 - r), 2.5)
    c.circle(0, -6, R, fill=A(mix(RAISED, INK, ss(done)), 1))
    if done < .5: c.text(0, -6, 'Hold', 12, A(INK, 1 - done * 2), w=600)
    check(c, 0, -5, 22, eo(seg(u, 1.85, 2.25)) * (1 - r), A(BG, 1), 2.6)
    if r == 0 and u > 1.8:
        q = seg(u, 1.8, 2.8)
        for k in range(8):
            ang = k * math.pi / 4 - math.pi / 8; d0 = 46 + 10 * eo(q); d1 = d0 + 7 * (1 - q)
            c.line([(math.cos(ang) * d0, -6 + math.sin(ang) * d0), (math.cos(ang) * d1, -6 + math.sin(ang) * d1)], A(INK, (1 - q) * .8), 1.4)

def m_stepper(c, u):                                 # 12 Stepper
    r = reset(u); n = 4; x0 = -72; dx = 48
    p = eio(seg(u, .35, 2.0)) * (n - 1) * (1 - r)
    c.line([(x0, -8), (x0 + dx * (n - 1), -8)], A(INK, .14), 1.4)
    if p > .01: c.line([(x0, -8), (x0 + dx * p, -8)], A(INK, 1), 1.4)
    for i in range(n):
        x = x0 + dx * i; k = ss(seg(p, i - .1, i + .1)) if i < n - 1 else ss(seg(p, i - .15, i))
        pop = 1 + .25 * math.sin(math.pi * seg(p, i - .1, i + .35)) if 0 < p else 1
        c.circle(x, -8, 8 * pop, fill=A(mix(CARD, INK, k), 1), outline=A(mix(INK4, INK, k), 1), w=1.2)
        ct = eo(seg(p, i, i + .3)) if i < n - 1 else eo(seg(u, 2.0, 2.3)) * (1 - r)
        check(c, x, -7.5, 8, ct, A(BG, 1), 1.5)
        c.text(x, 16, ('Cart', 'Ship', 'Pay', 'Done')[i], 11, A(mix(INK3, INK, k), 1), mono=True)

def m_sync(c, u):                                    # 13 Sync
    r = reset(u); m = eio(seg(u, 1.5, 1.9)); spin = u * 220 + 300 * eio(seg(u, .3, 1.6))
    if r > 0: m = 1 - r
    a = 1 - m
    if a > 0:
        for base in (0, 180):
            a0 = spin + base + 25 + 50 * m; a1 = spin + base + 155 - 50 * m
            c.arc(0, -8, 28, a0, a1, A(INK, a), 3)
            ah = math.radians(a1); hx, hy = (28 - 1.5) * math.cos(ah), -8 + (28 - 1.5) * math.sin(ah)
            tx, ty = -math.sin(ah), math.cos(ah); nx, ny = math.cos(ah), math.sin(ah)
            c.poly([(hx + tx * 8, hy + ty * 8), (hx + nx * 6, hy + ny * 6), (hx - nx * 6, hy - ny * 6)], A(INK, a))
    if m > 0:
        c.circle(0, -8, 28 * (.7 + .3 * spring(m)), outline=A(INK, m), w=3)
        check(c, 0, -6, 20, eo(seg(u, 1.7, 2.1)) * (1 - r), A(INK, 1), 3)
    swap_text(c, 0, 42, 'Syncing…', 'Up to date', ss(seg(u, 1.7, 2.0)) * (1 - r), 11, A(INK3, 1), mono=True)

def m_read(c, u):                                    # 14 Read Receipt
    r = reset(u); k = spring(seg(u, .3, .8)); a = cl(seg(u, .3, .5)) * (1 - r)
    if a <= 0: return
    x1 = 84 + (1 - k) * 24; y = -12; wv = 150
    c.rrect(x1 - wv, y - 18, x1, y + 18, 14, fill=A(INK, a)); c.rrect(x1 - 14, y, x1, y + 18, 3, fill=A(INK, a))
    c.text(x1 - wv + 14, y, 'Shipped. Take a look', 13, A(BG, a), 'lm')
    sy = y + 34; s1 = eo(seg(u, 1.0, 1.25)); s2 = eo(seg(u, 1.6, 1.85))
    col = mix(INK3, INK, ss(seg(u, 1.6, 1.9)))
    check(c, x1 - 15, sy, 9, s1, A(col, a), 1.4); check(c, x1 - 9, sy, 9, s2, A(col, a), 1.4)
    st = 0 if u < 1.0 else (1 if u < 1.6 else 2)
    labs = ('Sending', 'Delivered', 'Read')
    t1 = ss(seg(u, 1.0, 1.25)); t2 = ss(seg(u, 1.6, 1.85))
    if t1 < 1: c.text(x1 - 24, sy, labs[0], 10.5, A(INK3, a * (1 - t1)), 'rm', mono=True)
    if 0 < t1 and t2 < 1: c.text(x1 - 24, sy, labs[1], 10.5, A(INK3, a * t1 * (1 - t2)), 'rm', mono=True)
    if t2 > 0: c.text(x1 - 24, sy, labs[2], 10.5, A(INK, a * t2), 'rm', mono=True)

_P = [((i * 137.508) % 360, 46 + (i * 37) % 40, (i * 53) % 100 / 100) for i in range(28)]
def m_burst(c, u):                                   # 15 Celebrate
    r = reset(u); s = spring(seg(u, .4, .9)) * (1 - r); y0 = -6
    c.circle(0, y0, 24 * s, fill=A(INK, 1))
    check(c, 0, y0 + 1, 17, eo(seg(u, .65, 1.0)) * (1 - r), A(BG, 1), 2.6)
    p = seg(u, .55, 2.3)
    if 0 < p < 1:
        e = eo(p)
        for ang, dist, sp in _P:
            th = math.radians(ang); x = math.cos(th) * dist * e; y = y0 + math.sin(th) * dist * e + 22 * p * p
            aa = (1 - ss(p)) * (.5 + .5 * sp)
            if sp > .55: c.circle(x, y, 1.6 + sp, fill=A(INK, aa))
            else:
                rot = th + p * 6 * (sp + .4); L = 4 + 3 * sp
                c.line([(x - math.cos(rot) * L / 2, y - math.sin(rot) * L / 2), (x + math.cos(rot) * L / 2, y + math.sin(rot) * L / 2)], A(INK, aa), 1.3)

def m_pay(c, u):                                     # 16 Payment
    r = reset(u); s = spring(seg(u, .35, .85)) * (1 - r); y0 = -18
    for i in range(2):
        q = seg(u, .75 + i * .35, 2.2 + i * .35)
        if 0 < q < 1: c.circle(0, y0, 26 + 22 * eo(q), outline=A(INK, (1 - q) * .45 * (1 - r)), w=1)
    c.circle(0, y0, 26 * s, fill=A(INK, 1))
    check(c, 0, y0 + 1, 19, eo(seg(u, .7, 1.05)) * (1 - r), A(BG, 1), 3)
    k = eo(seg(u, .95, 1.4)) * (1 - r)
    c.text(0, 30 + 6 * (1 - k), 'Payment complete', 13, A(INK, k), w=600)
    c.text(0, 47 + 6 * (1 - k), '$128.00', 11, A(INK3, k), mono=True)

MOMENTS = [('Check Draw', 'Stroke', m_check), ('Save Button', 'Morph', m_save), ('Copy Button', 'Swap', m_copy),
           ('Download Ring', 'Progress', m_download), ('Paper Plane', 'Send', m_plane), ('Toast', 'Notice', m_toast),
           ('Progress Ring', 'Count', m_ring), ('Checklist', 'Strike', m_checklist), ('Upload', 'Progress', m_upload),
           ('Swipe to Confirm', 'Slider', m_swipe), ('Hold to Confirm', 'Press', m_hold), ('Stepper', 'Flow', m_stepper),
           ('Sync', 'Status', m_sync), ('Read Receipt', 'Message', m_read), ('Celebrate', 'Burst', m_burst),
           ('Payment', 'Success', m_pay)]

# ---------- composition ----------
def tile_base(i, name, sub):
    im = Image.new('RGB', (TW * S, TH * S), BG); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, TW * S - 1, TH * S - 1], radius=16 * S, fill=CARD, outline=LINE, width=S)
    d.line([(0, (TH - CAP) * S), (TW * S, (TH - CAP) * S)], fill=LINE, width=S)
    d.text((14 * S, (TH - CAP + 18) * S), name, font=font(13, 600), fill=INK, anchor='lm')
    d.text((14 * S, (TH - CAP + 35) * S), sub, font=font(11, 400), fill=INK3, anchor='lm')
    d.text(((TW - 14) * S, (TH - CAP + 18) * S), f'{i + 1:02d}', font=font(11, 400, True), fill=INK4, anchor='rm')
    return im.resize((TW, TH), Image.LANCZOS)

BASES = FRAME_BG = CLIP = None
def init():
    global BASES, FRAME_BG, CLIP
    BASES = [tile_base(i, n, s) for i, (n, s, _) in enumerate(MOMENTS)]
    CLIP = Image.new('L', (TW, TH), 0); ImageDraw.Draw(CLIP).rounded_rectangle([1, 1, TW - 2, TH - CAP - 1], radius=15, fill=255)
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    d.text((GUT, 62), 'UI MOMENTS  /  COMPLETION', font=ImageFont.truetype(f'{FONTS}/GeistMono-400.ttf', 17), fill=INK3, anchor='lm')
    d.text((GUT - 3, 118), 'Done, done right.', font=ImageFont.truetype(f'{FONTS}/Geist-600.ttf', 58), fill=INK, anchor='lm')
    d.text((GUT, 166), '16 completion moments every product ships with.', font=ImageFont.truetype(f'{FONTS}/Geist-400.ttf', 22), fill=INK3, anchor='lm')
    d.text((W - GUT, 62), '@guanmo_ai', font=ImageFont.truetype(f'{FONTS}/GeistMono-400.ttf', 17), fill=INK3, anchor='rm')
    d.text((W // 2, H - BOT / 2 + 2), 'Bookmark it. Steal the timing.', font=ImageFont.truetype(f'{FONTS}/Geist-400.ttf', 18), fill=INK4, anchor='mm')
    FRAME_BG = im

def bloom(layer, k):
    a = layer.filter(ImageFilter.GaussianBlur(5)); b = layer.filter(ImageFilter.GaussianBlur(16))
    a.putalpha(a.getchannel('A').point(lambda v: int(v * .7 * k)))
    b.putalpha(b.getchannel('A').point(lambda v: int(v * .6 * k)))
    return a, b

def render_tile(i, t):
    row, col = divmod(i, COLS)
    u = (t + T0 - (row + col) * .09) % PERIOD               # gentle diagonal wave; frame 0 shows every card done
    big = Image.new('RGBA', (TW * S, TH * S), (0, 0, 0, 0))
    MOMENTS[i][2](C(ImageDraw.Draw(big), TW / 2, (TH - CAP) / 2), u)
    layer = big.resize((TW, TH), Image.LANCZOS)
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'), CLIP))
    k = .8 + .2 * breathe(t + i * .37, 3.2)                 # the whole card's light breathes
    g1, g2 = bloom(layer, k)
    base = BASES[i].convert('RGBA'); base.alpha_composite(g2); base.alpha_composite(g1); base.alpha_composite(layer)
    return base.convert('RGB')

def frame(n):
    t = n / FPS; im = FRAME_BG.copy()
    for i in range(len(MOMENTS)):
        r, c = divmod(i, COLS)
        im.paste(render_tile(i, t), (GUT + c * (TW + GAP), TOP + r * (TH + GAP)))
    return im.tobytes()

if __name__ == '__main__':
    out = sys.argv[1]
    if '--png' in sys.argv:
        init(); t = float(sys.argv[sys.argv.index('--png') + 1])
        Image.frombytes('RGB', (W, H), frame(round(t * FPS))).save(out); sys.exit()
    N = int(PERIOD * LOOPS * FPS)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    with Pool(initializer=init) as p:
        for b in p.imap(frame, range(N), chunksize=6): ff.stdin.write(b)
    ff.stdin.close(); ff.wait()
