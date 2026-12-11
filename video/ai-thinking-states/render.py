"""UI Moments · AI States — nine loading states an AI product shows while it works.

Every frame is drawn from a continuous time value, so motion stays smooth at any
frame rate. The clip loops seamlessly: every animation period divides LOOP.

Usage:
  python3 render.py --frame 0 out.png      # one still (first frame = cover)
  python3 render.py out.mp4                # full video, 60 fps
"""
import math, sys, subprocess
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, S = 1080, 1350, 2           # output size, supersample factor
FPS, LOOP = 60, 8.0               # seconds per seamless loop
REPEATS = 2                       # video length = LOOP * REPEATS

BG = np.array([8, 8, 9], np.float32)
CARD = (17, 17, 19)
INTER = '/usr/share/fonts/opentype/inter/%s.otf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
font = lambda name, size: ImageFont.truetype(INTER % name if '/' not in name else name, size * S)

# Grid
M, GAP, TOP, BOTTOM = 44, 18, 236, 74
COLS = ROWS = 3
CW = (W - 2 * M - GAP * (COLS - 1)) // COLS
CH = (H - TOP - BOTTOM - GAP * (ROWS - 1)) // ROWS

STATES = [
    ('Thinking',     'Shimmer sweep',     (245, 181, 68)),
    ('Searching',    'Radar, sources in', (79, 209, 232)),
    ('Reading',      'Line by line',      (98, 142, 255)),
    ('Reasoning',    'Branching paths',   (167, 139, 250)),
    ('Writing',      'Caret types',       (251, 113, 133)),
    ('Calling tools','Signal in transit', (45, 212, 191)),
    ('Listening',    'Voice waveform',    (251, 146, 60)),
    ('Thought for\u2026', 'Live timer ring',        (228, 228, 234)),
    ('Done',         'Check and ripple',  (110, 231, 183)),
]

def cell(i):
    r, c = divmod(i, COLS)
    return M + c * (CW + GAP), TOP + r * (CH + GAP)

def centre(i):
    x, y = cell(i)
    return x + CW / 2, y + 128

# Easing
def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def smooth(v): v = clamp(v); return v * v * (3 - 2 * v)
def ease_out(v): v = clamp(v); return 1 - (1 - v) ** 3
def ease_io(v): v = clamp(v); return 0.5 - 0.5 * math.cos(math.pi * v)
def breathe(t, period, offset=0.0): return 0.5 - 0.5 * math.cos(2 * math.pi * (t / period + offset))
def back_out(v, k=1.7):
    v = clamp(v); v -= 1
    return 1 + v * v * ((k + 1) * v + k)

def mix(c, a, bg=CARD):
    return tuple(int(bg[i] + (c[i] - bg[i]) * clamp(a)) for i in range(3))

def dim(c, a):
    return tuple(int(v * clamp(a)) for v in c)


class Canvas:
    """Draws the same shape on the base layer and, optionally, on the glow layer."""
    def __init__(self):
        self.base = Image.new('RGB', (W * S, H * S), tuple(int(v) for v in BG))
        self.glow = Image.new('RGB', (W * S, H * S), (0, 0, 0))
        self.cut = Image.new('L', (W * S, H * S), 0)       # where glow must not wash over (dark glyphs)
        self.d, self.g = ImageDraw.Draw(self.base), ImageDraw.Draw(self.glow)
        self.k = ImageDraw.Draw(self.cut)

    @staticmethod
    def sc(v): return [p * S for p in v]

    def circle(self, cx, cy, r, colour, a=1.0, glow=0.0, outline=False, width=2.0):
        box = self.sc((cx - r, cy - r, cx + r, cy + r))
        if outline:
            self.d.ellipse(box, outline=mix(colour, a), width=int(width * S))
            if glow: self.g.ellipse(box, outline=dim(colour, glow), width=int(width * S))
        else:
            self.d.ellipse(box, fill=mix(colour, a))
            if glow: self.g.ellipse(box, fill=dim(colour, glow))

    def line(self, pts, colour, a=1.0, glow=0.0, width=2.0):
        flat = [p * S for xy in pts for p in xy]
        self.d.line(flat, fill=mix(colour, a), width=int(width * S), joint='curve')
        if glow: self.g.line(flat, fill=dim(colour, glow), width=int(width * S), joint='curve')
        r = width / 2
        for x, y in (pts[0], pts[-1]):
            self.circle(x, y, r, colour, a, glow)

    def bar(self, x0, y0, x1, y1, colour, a=1.0, glow=0.0):
        if x1 - x0 < 0.5 or y1 - y0 < 0.5: return
        rad = min(x1 - x0, y1 - y0) / 2 * S
        box = self.sc((x0, y0, x1, y1))
        self.d.rounded_rectangle(box, rad, fill=mix(colour, a))
        if glow: self.g.rounded_rectangle(box, rad, fill=dim(colour, glow))

    def arc(self, cx, cy, r, start, end, colour, a=1.0, glow=0.0, width=4.0):
        if end - start < 0.5: return
        box = self.sc((cx - r, cy - r, cx + r, cy + r))
        self.d.arc(box, start, end, fill=mix(colour, a), width=int(width * S))
        if glow: self.g.arc(box, start, end, fill=dim(colour, glow), width=int(width * S))
        for ang in (start, end):
            rr = r - width / 2
            self.circle(cx + rr * math.cos(math.radians(ang)), cy + rr * math.sin(math.radians(ang)), width / 2, colour, a, glow)

    def text(self, x, y, s, f, colour, a=1.0, anchor='la', glow=0.0):
        self.d.text((x * S, y * S), s, font=f, fill=mix(colour, a, tuple(int(v) for v in BG)) if a < 1 else colour, anchor=anchor)
        if glow: self.g.text((x * S, y * S), s, font=f, fill=dim(colour, glow), anchor=anchor)


# ---------------------------------------------------------------- static layer
F_BRAND = font('Inter-SemiBold', 22)
F_HANDLE = font('Inter-Medium', 19)
F_TITLE = font('InterDisplay-SemiBold', 62)
F_SUB = font('Inter-Regular', 24)
F_NAME = font('Inter-SemiBold', 25)
F_DESC = font('Inter-Regular', 18)
F_IDX = font(MONO, 14)
F_FOOT = font(MONO, 16)
F_SHIMMER = font('InterDisplay-SemiBold', 44)
F_TIMER = font('Inter-Medium', 22)


def rounded_mask(w, h, r):
    m = Image.new('L', (w * S, h * S), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * S - 1, h * S - 1), r * S, fill=255)
    return m


def build_static():
    c = Canvas()
    d = c.d
    # brand mark (2x2 rounded squares, as in the site icon)
    for i in range(2):
        for j in range(2):
            x, y = M + i * 15, 52 + j * 15
            d.rounded_rectangle(c.sc((x, y, x + 11, y + 11)), 3.5 * S, outline=(250, 250, 250), width=int(1.8 * S))
    c.text(M + 40, 52, 'UI Moments', F_BRAND, (250, 250, 250))
    c.text(W - M, 54, '@guanmo_ai', F_HANDLE, (150, 150, 157), anchor='ra')
    c.text(M - 3, 108, 'How AI shows it’s thinking', F_TITLE, (250, 250, 250))
    c.text(M, 186, 'Nine loading states, one screen', F_SUB, (150, 150, 157))
    for i, (name, desc, colour) in enumerate(STATES):
        x, y = cell(i)
        d.rounded_rectangle(c.sc((x, y, x + CW, y + CH)), 26 * S, fill=CARD, outline=(31, 31, 35), width=int(1 * S))
        c.text(x + 22, y + 20, '%02d' % (i + 1), F_IDX, (78, 78, 84))
        c.text(x + 22, y + CH - 74, name, F_NAME, (244, 244, 246))
        c.text(x + 22, y + CH - 40, desc, F_DESC, (128, 128, 136))
    c.text(M, H - 50, 'github.com/guanmo-ai/ui-moments', F_FOOT, (96, 96, 104))
    c.text(W - M, H - 50, 'pure code · 60 fps', F_FOOT, (96, 96, 104), anchor='ra')
    return c.base


def build_halos():
    """Soft coloured light behind each widget, clipped to its card (float, 1x)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    halos = []
    for i, (_, _, colour) in enumerate(STATES):
        x, y = cell(i)
        cx, cy = centre(i)
        dist2 = ((xx - cx) ** 2 + ((yy - cy) * 1.15) ** 2)
        fall = np.exp(-dist2 / (2 * 92.0 ** 2))
        mask = np.zeros((H, W), np.float32)
        m = np.asarray(rounded_mask(CW, CH, 26).resize((CW, CH), Image.BOX), np.float32) / 255
        mask[y:y + CH, x:x + CW] = m
        halos.append((fall * mask)[..., None] * np.array(colour, np.float32)[None, None, :])
    return halos


STATIC = build_static()
HALOS = build_halos()
SHIMMER_MASK = None


# ------------------------------------------------------------------ widgets
def w_thinking(c, t, cx, cy, col):
    global SHIMMER_MASK
    word = 'Thinking'
    if SHIMMER_MASK is None:
        tw = int(F_SHIMMER.getlength(word)) + 8 * S
        m = Image.new('L', (tw, 70 * S), 0)
        ImageDraw.Draw(m).text((4 * S, 6 * S), word, font=F_SHIMMER, fill=255)
        SHIMMER_MASK = m
    m = SHIMMER_MASK
    mw, mh = m.size
    p = (t / 2.0) % 1.0
    pos = (-0.35 + 1.7 * ease_io(p)) * mw
    xs = np.arange(mw, dtype=np.float32)
    band = np.exp(-((xs - pos) / (mw * 0.16)) ** 2)
    base_level = 0.34 + 0.06 * breathe(t, 4.0)
    level = base_level + (1 - base_level) * band
    colour = np.array(col, np.float32)
    white = np.array([255, 246, 226], np.float32)
    row = (colour[None, :] * level[:, None]) * (1 - band[:, None] * 0.55) + white[None, :] * band[:, None] * 0.55 * level[:, None]
    img = Image.fromarray(np.repeat(row[None, :, :], mh, 0).clip(0, 255).astype(np.uint8))
    ox, oy = int(cx * S - mw / 2), int(cy * S - mh / 2 - 4 * S)
    c.base.paste(img, (ox, oy), m)
    glow_row = colour[None, :] * (band[:, None] * 0.9 + 0.12)
    c.glow.paste(Image.fromarray(np.repeat(glow_row[None], mh, 0).clip(0, 255).astype(np.uint8)), (ox, oy), m)
    # three breathing dots underneath
    for k in range(3):
        b = breathe(t, 1.0, -k * 0.16)
        c.circle(cx - 18 + k * 18, cy + 44, 3.2 + 1.2 * b, col, 0.25 + 0.75 * b, glow=0.6 * b)


def w_searching(c, t, cx, cy, col):
    for r in (32, 58, 84):
        c.circle(cx, cy, r, col, 0.13, outline=True, width=1.4)
    c.line([(cx - 88, cy), (cx + 88, cy)], col, 0.08, width=1)
    c.line([(cx, cy - 88), (cx, cy + 88)], col, 0.08, width=1)
    ang = (t / 2.0) % 1.0 * 360.0           # sweep, one turn per 2 s
    box = c.sc((cx - 84, cy - 84, cx + 84, cy + 84))
    trail = 70
    for k in range(trail, 0, -2):
        a = (1 - k / trail) ** 2 * 0.55
        c.d.pieslice(box, ang - k - 2, ang - k + 0.6, fill=mix(col, a))
        c.g.pieslice(box, ang - k - 2, ang - k + 0.6, fill=dim(col, a * 0.35))
    c.line([(cx, cy), (cx + 84 * math.cos(math.radians(ang)), cy + 84 * math.sin(math.radians(ang)))], col, 1.0, glow=0.9, width=2)
    blips = [(40, 0.55), (115, 0.8), (200, 0.4), (265, 0.7), (330, 0.35)]
    for bang, rr in blips:
        since = ((ang - bang) % 360) / 360.0            # 0 right after the sweep passes
        energy = math.exp(-since * 3.2)
        x = cx + 84 * rr * math.cos(math.radians(bang)); y = cy + 84 * rr * math.sin(math.radians(bang))
        c.circle(x, y, 3.4 + 2.2 * energy, col, 0.3 + 0.7 * energy, glow=energy)
        if since < 0.25:
            ring = since / 0.25
            c.circle(x, y, 4 + 12 * ease_out(ring), col, (1 - ring) * 0.7, glow=(1 - ring) * 0.5, outline=True, width=1.3)
    c.circle(cx, cy, 3.5, col, 1, glow=0.8)


def w_reading(c, t, cx, cy, col):
    x0, y0, x1, y1 = cx - 58, cy - 72, cx + 58, cy + 72
    c.d.rounded_rectangle(c.sc((x0, y0, x1, y1)), 12 * S, fill=mix(col, 0.05), outline=mix(col, 0.3), width=int(1.5 * S))
    widths = [88, 72, 84, 60, 80, 50]
    p = (t / 4.0) % 1.0
    head = p * (len(widths) + 1.6) - 0.8                  # reading head, in lines
    fade = 1 - smooth((p - 0.86) / 0.14)                  # gentle reset at loop end
    for i, w in enumerate(widths):
        y = y0 + 26 + i * 19
        read = smooth(head - i) * fade                    # 0 unread, 1 read
        active = math.exp(-((head - i - 0.5) ** 2) / 0.18) * fade
        fill = 0.2 + 0.35 * read + 0.45 * active
        c.bar(x0 + 16, y - 3.5, x0 + 16 + w, y + 3.5, col, fill, glow=active * 0.9 + read * 0.15)
    hy = y0 + 26 + clamp(head - 0.5, -0.4, len(widths) - 0.6) * 19
    c.line([(x0 - 10, hy), (x0 - 4, hy)], col, 0.9 * fade, glow=0.8 * fade, width=3)


def w_reasoning(c, t, cx, cy, col):
    root = (cx, cy + 70)
    mid = [(cx - 46, cy + 8), (cx + 46, cy + 8)]
    top = [(cx - 72, cy - 58), (cx - 22, cy - 66), (cx + 22, cy - 66), (cx + 72, cy - 58)]
    edges1 = [(root, m) for m in mid]
    edges2 = [(mid[0], top[0]), (mid[0], top[1]), (mid[1], top[2]), (mid[1], top[3])]
    p = (t / 4.0) % 1.0
    grow = ease_io(p / 0.7)                                # 0..1 over 2.8 s
    fade = 1 - smooth((p - 0.82) / 0.18)
    u1, u2 = clamp(grow * 2), clamp(grow * 2 - 1)
    for edges, u in ((edges1, u1), (edges2, u2)):
        for a, b in edges:
            c.line([a, b], col, 0.16, width=2)
            if u > 0:
                e = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
                c.line([a, e], col, 0.9 * fade, glow=0.55 * fade, width=2.2)
                if u < 1: c.circle(e[0], e[1], 3.6, (255, 255, 255), fade, glow=fade)
    c.circle(*root, 7, col, 0.95, glow=0.7)
    for n in mid:
        on = smooth(u1 * 1.05 - 0.05) * fade
        c.circle(*n, 6.5, col, 0.25 + 0.75 * on, glow=on * 0.8)
    for k, n in enumerate(top):
        on = smooth(u2 * 1.05 - 0.05) * fade
        pulse = 1 + 0.25 * breathe(t, 1.0, k * 0.25) * on
        c.circle(*n, 6 * pulse, col, 0.22 + 0.78 * on, glow=on * 0.8)


def w_writing(c, t, cx, cy, col):
    lines = [150, 196, 120, 168]
    x0, y0, lh = cx - 104, cy - 58, 30
    p = (t / 4.0) % 1.0
    typed = ease_io(p / 0.72) * sum(lines)
    fade = 1 - smooth((p - 0.84) / 0.16)
    caret_xy = (x0, y0)
    acc = 0
    for i, w in enumerate(lines):
        y = y0 + i * lh
        c.bar(x0, y - 5, x0 + w, y + 5, col, 0.08)
        lw = clamp(typed - acc, 0, w)
        if lw > 0:
            c.bar(x0, y - 5, x0 + lw, y + 5, col, 0.62 * fade, glow=0.12 * fade)
            caret_xy = (x0 + lw + 5, y)
        acc += w
    blink = 1.0 if p < 0.72 else 0.35 + 0.65 * breathe(t, 0.8)
    a = blink * fade + (1 - fade) * breathe(t, 0.8)
    cxr, cyr = caret_xy if fade > 0.02 else (x0, y0)
    c.bar(cxr - 1.6, cyr - 12, cxr + 1.6, cyr + 12, (255, 255, 255), a, glow=a)
    c.g.rounded_rectangle(c.sc((cxr - 3, cyr - 13, cxr + 3, cyr + 13)), 3 * S, fill=dim(col, a))


def bezier(p0, p1, p2, u):
    return ((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
            (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1])


def w_tools(c, t, cx, cy, col):
    a, b = (cx - 82, cy + 22), (cx + 82, cy + 22)
    ctrl = (cx, cy - 74)
    pts = [bezier(a, ctrl, b, k / 40) for k in range(41)]
    c.line(pts, col, 0.18, width=2)
    for k in range(3):                                     # packets, 2 s per trip
        u = ((t / 2.0) + k / 3) % 1.0
        e = ease_io(u)
        head = bezier(a, ctrl, b, e)
        tail = [bezier(a, ctrl, b, max(0, e - 0.16 * j / 10)) for j in range(11)]
        vis = math.sin(math.pi * u) ** 0.6
        c.line(tail[::-1], col, 0.7 * vis, glow=0.5 * vis, width=2.6)
        c.circle(*head, 4.2, (255, 255, 255), vis, glow=vis)
    for side, (x, y) in enumerate((a, b)):
        us = [((t / 2.0) + k / 3) % 1.0 for k in range(3)]
        arrive = clamp(sum(math.exp(-(u if side == 0 else 1 - u) * 10) for u in us))
        c.d.rounded_rectangle(c.sc((x - 22, y - 22, x + 22, y + 22)), 12 * S, fill=mix(col, 0.08 + 0.12 * arrive), outline=mix(col, 0.35 + 0.55 * arrive), width=int(1.6 * S))
        c.g.rounded_rectangle(c.sc((x - 22, y - 22, x + 22, y + 22)), 12 * S, outline=dim(col, 0.7 * arrive), width=int(2 * S))
        if side == 0:   # braces glyph "{ }"
            c.text(x, y + 1, '{ }', F_DESC, mix(col, 0.9), anchor='mm')
        else:           # tiny bolt-ish block
            c.text(x, y + 1, 'API', F_IDX, mix(col, 0.9), anchor='mm')
    c.circle(*bezier(a, ctrl, b, 0.5), 2.5, col, 0.5)


def w_listening(c, t, cx, cy, col):
    n = 15
    for k in range(n):
        x = cx - 98 + k * 14
        env = math.exp(-((k - (n - 1) / 2) / 4.6) ** 2)
        v = (0.55 * math.sin(2 * math.pi * (t * 1.0 + k * 0.11)) * math.sin(2 * math.pi * (t * 0.5 + k * 0.07))
             + 0.45 * math.sin(2 * math.pi * (t * 2.0 - k * 0.09)))
        h = 6 + 58 * env * (0.5 + 0.5 * v) * (0.75 + 0.25 * breathe(t, 2.0))
        c.bar(x - 3.6, cy - h, x + 3.6, cy + h, col, 0.55 + 0.45 * env, glow=0.3 + 0.5 * env * (0.5 + 0.5 * v))


def w_timer(c, t, cx, cy, col):
    rcx = cx
    r = 46
    c.circle(rcx, cy - 10, r, col, 0.1, outline=True, width=5)
    head = (t / 1.0) % 1.0 * 360 - 90                         # one lap per second
    span = 60 + 70 * breathe(t, 2.0)
    for k in range(12):                                     # comet tail
        a0 = head - span * (k + 1) / 12; a1 = head - span * k / 12
        c.arc(rcx, cy - 10, r, a0, a1 + 0.5, col, (1 - k / 12) ** 1.5, glow=(1 - k / 12) ** 2 * 0.8, width=5)
    sec = t % LOOP
    n = int(sec) + 1
    frac = sec - int(sec)
    flip = smooth((frac - 0.82) / 0.18)
    nxt = n % int(LOOP) + 1
    c.text(rcx, cy - 10 + 6 * flip, '%ds' % n, F_TIMER, col, a=1 - flip, anchor='mm')
    if flip > 0: c.text(rcx, cy - 10 - 6 * (1 - flip), '%ds' % nxt, F_TIMER, col, a=flip, anchor='mm')


def w_done(c, t, cx, cy, col):
    p = (t / 4.0) % 1.0
    r = 34
    spin = (t * 1.25 % 1.0) * 360
    close = smooth((p - 0.3) / 0.14)                        # arc closes into a ring
    fill = back_out((p - 0.42) / 0.16)                      # disc pops in
    check = ease_out((p - 0.5) / 0.16)
    out = smooth((p - 0.86) / 0.14)                         # back to spinner
    vis_spin = (1 - smooth((p - 0.44) / 0.06)) + out
    if vis_spin > 0.01:
        length = 90 + 70 * breathe(t, 2.0) + 270 * close
        c.arc(cx, cy, r, spin, spin + min(359, length), col, 0.85 * clamp(vis_spin), glow=0.5 * clamp(vis_spin), width=4)
    on = clamp(fill) * (1 - out)
    if on > 0.01:
        rr = r * (0.55 + 0.45 * fill)
        c.circle(cx, cy, rr, col, on, glow=0.75 * on)
        if check > 0:
            pts = [(cx - 14, cy + 1), (cx - 4, cy + 11), (cx + 15, cy - 10)]
            seg1 = clamp(check / 0.4); seg2 = clamp((check - 0.4) / 0.6)
            path = [pts[0], (pts[0][0] + (pts[1][0] - pts[0][0]) * seg1, pts[0][1] + (pts[1][1] - pts[0][1]) * seg1)]
            if seg2 > 0: path.append((pts[1][0] + (pts[2][0] - pts[1][0]) * seg2, pts[1][1] + (pts[2][1] - pts[1][1]) * seg2))
            dark = mix((10, 22, 17), on, mix(col, on))
            c.line(path, dark, 1.0, width=5)
            c.k.line([p * S for xy in path for p in xy], fill=int(255 * on), width=7 * S, joint='curve')
    for k in range(2):
        rp = (p - 0.48 - k * 0.1) / 0.34
        if 0 < rp < 1:
            a = (1 - rp) ** 2
            c.circle(cx, cy, r + 8 + 46 * ease_out(rp), col, a * 0.8, glow=a * 0.6, outline=True, width=1.6)


# Per-widget time offsets (s) so the very first frame, the cover, shows each state at a telling moment.
OFFSETS = [1.0, 0.35, 1.7, 2.8, 2.15, 0.15, 0.0, 5.55, 2.7]

WIDGETS = [w_thinking, w_searching, w_reading, w_reasoning, w_writing, w_tools, w_listening, w_timer, w_done]


def draw(t):
    c = Canvas()
    c.base.paste(STATIC)
    c.d = ImageDraw.Draw(c.base)
    for i, fn in enumerate(WIDGETS):
        cx, cy = centre(i)
        fn(c, t + OFFSETS[i], cx, cy, STATES[i][2])
    base = np.asarray(c.base.resize((W, H), Image.BOX), np.float32)
    glow1 = c.glow.resize((W, H), Image.BOX)
    near = np.asarray(glow1.filter(ImageFilter.GaussianBlur(4)), np.float32)
    small = glow1.resize((W // 4, H // 4), Image.BOX).filter(ImageFilter.GaussianBlur(6))
    far = np.asarray(small.resize((W, H), Image.BICUBIC), np.float32)
    keep = 1 - np.asarray(c.cut.resize((W, H), Image.BOX).filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
    out = base + (near * 0.9 + far * 1.5) * keep
    for i, halo in enumerate(HALOS):
        out += halo * (0.12 + 0.1 * breathe(t, 4.0, i * 0.11)) * (0.45 if i == 7 else 1.0)
    # film-like soft clip instead of hard white-out
    out = 255 * (1 - np.exp(-out / 255 * 1.05)) / (1 - math.exp(-1.05))
    return np.clip(out, 0, 255).astype(np.uint8)


def frame_bytes(n):
    return draw(n / FPS).tobytes()


if __name__ == '__main__':
    if sys.argv[1] == '--frame':
        n = int(sys.argv[2])
        Image.fromarray(draw(n / FPS)).save(sys.argv[3])
        sys.exit()
    out = sys.argv[1]
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
                           '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    with Pool() as pool:
        for fr in pool.imap(frame_bytes, range(int(FPS * LOOP * REPEATS)), chunksize=4):
            ff.stdin.write(fr)
    ff.stdin.close()
    sys.exit(ff.wait())
