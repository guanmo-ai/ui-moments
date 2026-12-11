"""UI Moments · Before / After: AI 默认写法 vs 精致一点.

Renders 1920x1080 @30fps frames with Pillow (2x supersampled), then encode with ffmpeg:
  python3 render.py OUT_DIR && ffmpeg -framerate 30 -i OUT_DIR/f%04d.png -c:v libx264 -crf 18 -pix_fmt yuv420p out.mp4
"""
import math, os, sys
from functools import lru_cache
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, '..', '..', 'assets', 'fonts')
CJK = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
W, H, S, FPS, T = 1920, 1080, 2, 30, 12.0

BG = (11, 11, 12); PANEL = (17, 17, 19); SURF = (22, 22, 24); SURF2 = (34, 34, 37)
FG = (250, 250, 250); FG2 = (200, 200, 205); FG3 = (150, 150, 157); INK = (11, 11, 12)
BLUE = (37, 99, 235); BLUE_D = (29, 78, 216); GREEN = (22, 163, 74); GRAY = (63, 63, 70); BORDER = (82, 82, 91)

def A(c, a): return (c[0], c[1], c[2], int(max(0, min(1, a)) * 255))
def lerp(a, b, p): return a + (b - a) * p
def lerpc(a, b, p): return tuple(int(lerp(x, y, p)) for x, y in zip(a, b))
def clamp(p): return max(0.0, min(1.0, p))
def prog(u, a, b): return clamp((u - a) / (b - a))
def out3(p): return 1 - (1 - p) ** 3
def inout(p): return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2
def back(p, k=1.7): p -= 1; return 1 + (k + 1) * p ** 3 + k * p ** 2
def spring(p): return 1 - math.exp(-7 * p) * math.cos(11 * p) if p < 1 else 1.0

@lru_cache(None)
def font(kind, size, weight=400):
    path = {'cjk': CJK, 'sans': os.path.join(FONTS, 'Geist-latin-wght.woff2'),
            'mono': os.path.join(FONTS, 'GeistMono-latin-wght.woff2')}[kind]
    f = ImageFont.truetype(path, int(size * S))
    if kind != 'cjk': f.set_variation_by_axes([weight])
    return f

def layer(img, box, draw_fn, blur=0):
    """Draw with alpha on a local layer and composite (Pillow's draw replaces alpha)."""
    pad = int(blur * 3 * S) + 4
    x0, y0, x1, y1 = [int(v * S) for v in box]
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad
    lw, lh = x1 - x0, y1 - y0
    if lw <= 0 or lh <= 0: return
    L = Image.new('RGBA', (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    draw_fn(d, lambda *v: [(c * S - (x0 if i % 2 == 0 else y0)) for i, c in enumerate(v)])
    if blur: L = L.filter(ImageFilter.GaussianBlur(blur * S))
    img.alpha_composite(L, (max(0, x0), max(0, y0)), (max(0, -x0), max(0, -y0)))

def rrect(img, x0, y0, x1, y1, r, fill=None, outline=None, width=1, blur=0):
    def fn(d, m):
        d.rounded_rectangle(m(x0, y0, x1, y1), radius=r * S, fill=fill, outline=outline, width=int(width * S))
    layer(img, (x0, y0, x1, y1), fn, blur)

def ellipse(img, x0, y0, x1, y1, fill=None, outline=None, width=1, blur=0):
    layer(img, (x0, y0, x1, y1), lambda d, m: d.ellipse(m(x0, y0, x1, y1), fill=fill, outline=outline, width=int(width * S)), blur)

def text(img, x, y, s, kind, size, fill, weight=400, anchor='mm'):
    f = font(kind, size, weight)
    bb = f.getbbox(s, anchor=anchor)
    box = (x + bb[0] / S - 2, y + bb[1] / S - 2, x + bb[2] / S + 2, y + bb[3] / S + 2)
    layer(img, box, lambda d, m: d.text(m(x, y), s, font=f, fill=fill, anchor=anchor))

def tw(s, kind, size, weight=400):
    return font(kind, size, weight).getlength(s) / S

def check(img, cx, cy, sz, p, color, width=2.6):
    """Check mark drawn along its path by progress p."""
    pts = [(cx - .45 * sz, cy + .02 * sz), (cx - .12 * sz, cy + .33 * sz), (cx + .48 * sz, cy - .3 * sz)]
    segs = [math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])]
    total = sum(segs) * p
    out = [pts[0]]
    for i, L in enumerate(segs):
        if total <= 0: break
        f = min(1, total / L); out.append((lerp(pts[i][0], pts[i + 1][0], f), lerp(pts[i][1], pts[i + 1][1], f))); total -= L
    if len(out) < 2: return
    def fn(d, m):
        flat = m(*[c for pt in out for c in pt])
        d.line(flat, fill=color, width=int(width * S), joint='curve')
        for i in range(0, len(flat), 2):
            r = width * S / 2; d.ellipse((flat[i] - r, flat[i + 1] - r, flat[i] + r, flat[i + 1] + r), fill=color)
    layer(img, (cx - sz, cy - sz, cx + sz, cy + sz), fn)

# ---------------------------------------------------------------- layout
PANELS = [(80, 'AI 默认写法', 'DEFAULT'), (980, '精致一点', 'REFINED')]
PW, PY0, PY1 = 860, 172, 992
ROWS = ['按钮', '开关', '输入框', '分段选择', '提示']
RY = [342, 476, 610, 744, 878]
SLOT0, SLOT = 1.0, 1.9
CLICK = .5

def cxof(x0): return x0 + 530

def targets(x0):
    cx = cxof(x0)
    return [(cx, RY[0]), (cx, RY[1]), (cx, RY[2]), (cx + 120, RY[3]), (cx - 170, RY[4])]

def static_bg():
    img = Image.new('RGBA', (W * S, H * S), A(BG, 1))
    # glow behind the refined panel
    ellipse(img, 1050, 120, 1770, 620, fill=A(FG, .11), blur=110)
    ellipse(img, 1260, 150, 1560, 300, fill=A(FG, .06), blur=50)
    text(img, W / 2, 52, 'UI MOMENTS  ·  BEFORE / AFTER', 'mono', 15, A(FG3, 1), 500)
    text(img, W / 2, 106, '同样的控件，精致一点', 'cjk', 46, A(FG, 1))
    for k, (x0, name, tag) in enumerate(PANELS):
        rrect(img, x0, PY0, x0 + PW, PY1, 28, fill=A(PANEL, 1), outline=A(FG, .09 if k == 0 else .16))
        if k == 1:  # lit top edge
            rrect(img, x0 + 200, PY0 - 1, x0 + PW - 200, PY0 + 1, 1, fill=A(FG, .35), blur=3)
        dot = (x0 + 56, PY0 + 54)
        if k == 1: ellipse(img, dot[0] - 12, dot[1] - 12, dot[0] + 12, dot[1] + 12, fill=A(FG, .5), blur=6)
        ellipse(img, dot[0] - 5, dot[1] - 5, dot[0] + 5, dot[1] + 5, fill=A(FG if k else GRAY, 1))
        text(img, x0 + 74, PY0 + 54, name, 'cjk', 24, A(FG if k else FG2, 1), anchor='lm')
        text(img, x0 + PW - 52, PY0 + 54, tag, 'mono', 14, A(FG3, 1), 500, anchor='rm')
        rrect(img, x0 + 40, PY0 + 100, x0 + PW - 40, PY0 + 101, 0, fill=A(FG, .07))
    return img

def row_labels(img, x0, t):
    for i, name in enumerate(ROWS):
        u = t - (SLOT0 + SLOT * i)
        act = 1 if 0 <= u < SLOT else 0
        a = .95 if act else .4
        text(img, x0 + 56, RY[i], f'0{i + 1}', 'mono', 15, A(FG3, a), 500, anchor='lm')
        text(img, x0 + 92, RY[i], name, 'cjk', 20, A(FG2, a), anchor='lm')
        if act:
            p = out3(prog(u, 0, .3))
            rrect(img, x0 + 40, RY[i] - 14, x0 + 42, RY[i] + 14, 1, fill=A(FG, .8 * p))

def U(i, t): return t - (SLOT0 + SLOT * i)

# ---------------------------------------------------------------- default (left)
def left_controls(img, x0, t):
    cx = cxof(x0)
    # 01 button
    u = U(0, t); y = RY[0]
    col, label = BLUE, '保存更改'
    if u >= CLICK: col, label = BLUE_D, '保存中...'
    if u >= 1.35: col, label = GREEN, '已保存'
    rrect(img, cx - 100, y - 26, cx + 100, y + 26, 6, fill=A(col, 1))
    text(img, cx, y, label, 'cjk', 20, A(FG, 1))
    # 02 toggle
    u = U(1, t); y = RY[1]; on = u >= CLICK
    rrect(img, cx - 28, y - 15, cx + 28, y + 15, 15, fill=A(BLUE if on else GRAY, 1))
    kx = cx + 13 if on else cx - 13
    ellipse(img, kx - 12, y - 12, kx + 12, y + 12, fill=A(FG, 1))
    # 03 input
    u = U(2, t); y = RY[2]; foc = u >= CLICK
    rrect(img, cx - 180, y - 26, cx + 180, y + 26, 4, fill=A(SURF, 1), outline=A(BLUE if foc else BORDER, 1), width=2 if foc else 1)
    s = 'hi@guanmo.ai'; n = int(len(s) * prog(u, .65, 1.3))
    if not foc: text(img, cx - 164, y, '请输入邮箱', 'cjk', 18, A(FG3, 1), anchor='lm')
    elif n: text(img, cx - 164, y, s[:n], 'sans', 19, A(FG, 1), anchor='lm')
    # 04 tabs
    u = U(3, t); y = RY[3]; act = 2 if u >= CLICK else 0
    rrect(img, cx - 180, y - 24, cx + 180, y + 24, 4, fill=A(SURF, 1), outline=A(BORDER, 1))
    for k, nm in enumerate(['概览', '分析', '报告']):
        tx = cx - 120 + 120 * k
        if k == act: rrect(img, tx - 60, y - 24, tx + 60, y + 24, 4, fill=A(BLUE, 1))
        text(img, tx, y, nm, 'cjk', 18, A(FG if k == act else FG2, 1))
    # 05 toast
    u = U(4, t); y = RY[4]; bx = cx - 170
    rrect(img, bx - 70, y - 24, bx + 70, y + 24, 4, fill=A(SURF2, 1), outline=A(BORDER, 1))
    text(img, bx, y, '复制链接', 'cjk', 18, A(FG, 1))
    if u >= CLICK:
        rrect(img, cx - 40, y - 25, cx + 210, y + 25, 4, fill=A((39, 39, 42), 1))
        text(img, cx + 85, y, '已复制到剪贴板', 'cjk', 18, A(FG, 1))

# ---------------------------------------------------------------- refined (right)
def press(u, at=CLICK):
    p1 = prog(u, at, at + .1); p2 = prog(u, at + .1, at + .45)
    return 1 - .05 * out3(p1) + .05 * spring(p2) if u >= at + .1 else 1 - .05 * out3(p1)

def right_controls(img, x0, t):
    cx = cxof(x0)
    # 01 button: press -> morph to spinner -> success with check + ring
    u = U(0, t); y = RY[0]
    sc = press(u)
    shrink = inout(prog(u, .62, .92)); grow = out3(prog(u, 1.45, 1.8))
    w = lerp(lerp(200, 52, shrink), 176, grow) if u >= 1.45 else lerp(200, 52, shrink)
    hw, hh = w / 2 * sc, 26 * sc
    ring = prog(u, 1.5, 2.2)
    if 0 < ring < 1:
        e = 8 + 26 * out3(ring)
        rrect(img, cx - hw - e, y - hh - e, cx + hw + e, y + hh + e, hh + e, outline=A(FG, .35 * (1 - ring)), width=1.5)
    if u >= 1.45:
        rrect(img, cx - hw - 6, y - hh - 6, cx + hw + 6, y + hh + 6, hh + 6, fill=A(FG, .22 * (1 - prog(u, 1.6, 2.4))), blur=12)
    rrect(img, cx - hw, y - hh, cx + hw, y + hh, hh, fill=A(FG, 1))
    a_txt = 1 - prog(u, .6, .7)
    if a_txt > 0: text(img, cx, y, '保存更改', 'cjk', 20 * sc, A(INK, a_txt))
    sp = prog(u, .9, .98) * (1 - prog(u, 1.4, 1.48))
    if sp > 0:
        ang = (u - .9) * 520
        layer(img, (cx - 13, y - 13, cx + 13, y + 13),
              lambda d, m: d.arc(m(cx - 11, y - 11, cx + 11, y + 11), ang, ang + 270, fill=A(INK, sp), width=int(2.6 * S)))
    if u >= 1.5:
        a = prog(u, 1.55, 1.8)
        tx0 = cx - 44
        check(img, tx0, y, 15, out3(prog(u, 1.5, 1.8)), A(INK, 1))
        text(img, tx0 + 20 + 8 * (1 - out3(a)), y, '已保存', 'cjk', 20, A(INK, a), anchor='lm')
    # 02 toggle: spring knob, stretch, glow
    u = U(1, t); y = RY[1]
    p = spring(prog(u, CLICK, CLICK + .55)) if u >= CLICK else 0
    lin = prog(u, CLICK, CLICK + .3)
    stretch = 10 * math.sin(math.pi * clamp(lin))
    on = out3(prog(u, CLICK, CLICK + .3))
    if on: rrect(img, cx - 40, y - 24, cx + 40, y + 24, 24, fill=A(FG, .28 * on), blur=14)
    rrect(img, cx - 34, y - 19, cx + 34, y + 19, 19, fill=A(lerpc(SURF2, FG, on), 1), outline=A(FG, .14 * (1 - on)))
    kx = lerp(cx - 15, cx + 15, p)
    kc = lerpc(FG, INK, on)
    ellipse(img, kx - 15 - stretch / 2 + 0, y - 14 + 2, kx + 15 + stretch / 2, y + 14 + 3, fill=A((0, 0, 0), .35), blur=3)
    rrect(img, kx - 15 - stretch / 2, y - 15, kx + 15 + stretch / 2, y + 15, 15, fill=A(kc, 1))
    # 03 input: floating label, focus ring, caret, valid check
    u = U(2, t); y = RY[2]
    f = out3(prog(u, CLICK, CLICK + .3))
    if f: rrect(img, cx - 186, y - 34, cx + 186, y + 34, 20, outline=A(FG, .1 * f), width=5)
    rrect(img, cx - 180, y - 28, cx + 180, y + 28, 16, fill=A(SURF, 1), outline=A(FG, lerp(.12, .55, f)), width=1.2)
    text(img, cx - 160, lerp(y, y - 12, f), '邮箱', 'cjk', lerp(18, 13, f), A(lerpc(FG3, FG3, f), 1), anchor='lm')
    s = 'hi@guanmo.ai'; n = int(len(s) * prog(u, .65, 1.3))
    ty = y + 9
    if n: text(img, cx - 160, ty, s[:n], 'sans', 18, A(FG, 1), 450, anchor='lm')
    if f and u < 1.5 and (u * 2) % 1 < .6:
        caret = cx - 160 + (tw(s[:n], 'sans', 18, 450) if n else 0) + 2
        rrect(img, caret, ty - 10, caret + 2, ty + 10, 1, fill=A(FG, f))
    v = back(prog(u, 1.4, 1.75)) if u >= 1.4 else 0
    if v > 0:
        r = 11 * v
        ellipse(img, cx + 152 - r, y - r, cx + 152 + r, y + r, fill=A(FG, 1))
        check(img, cx + 152, y + .5, 9, prog(u, 1.5, 1.75), A(INK, 1), 2.2)
    # 04 segmented: sliding pill with spring + stretch
    u = U(3, t); y = RY[3]
    rrect(img, cx - 184, y - 26, cx + 184, y + 26, 18, fill=A(SURF, 1), outline=A(FG, .1))
    p = spring(prog(u, CLICK, CLICK + .6)) if u >= CLICK else 0
    lin = prog(u, CLICK, CLICK + .32)
    stretch = 26 * math.sin(math.pi * lin)
    px = lerp(cx - 120, cx + 120, p)
    rrect(img, px - 56 - stretch / 2, y - 20, px + 56 + stretch / 2, y + 20, 14, fill=A(FG, 1))
    for k, nm in enumerate(['概览', '分析', '报告']):
        tx = cx - 120 + 120 * k
        cov = clamp(1 - abs(px - tx) / 70)
        text(img, tx, y, nm, 'cjk', 18, A(lerpc(FG3, INK, cov), 1))
    # 05 toast: rises in with blur-ish fade, icon draws
    u = U(4, t); y = RY[4]; bx = cx - 170
    sc = press(u)
    rrect(img, bx - 70 * sc, y - 25 * sc, bx + 70 * sc, y + 25 * sc, 25 * sc, fill=A(SURF2, 1), outline=A(FG, .14))
    text(img, bx, y, '复制链接', 'cjk', 18 * sc, A(FG, 1))
    if u >= CLICK + .05:
        e = prog(u, CLICK + .05, CLICK + .5)
        b = back(e, 1.3); a = out3(prog(u, CLICK + .05, CLICK + .3))
        dy = 18 * (1 - b); s2 = lerp(.9, 1, b)
        tcx = cx + 95
        hw, hh = 125 * s2, 26 * s2
        if a < 1: rrect(img, tcx - hw, y - hh + dy, tcx + hw, y + hh + dy, hh, fill=A(FG, .5 * a), blur=6 * (1 - a))
        rrect(img, tcx - hw - 4, y - hh + dy + 6, tcx + hw + 4, y + hh + dy + 10, hh, fill=A((0, 0, 0), .5 * a), blur=10)
        rrect(img, tcx - hw, y - hh + dy, tcx + hw, y + hh + dy, hh, fill=A(FG, a))
        ix = tcx - hw + 26
        ellipse(img, ix - 11, y + dy - 11, ix + 11, y + dy + 11, fill=A(INK, a))
        check(img, ix, y + dy + .5, 8.5, out3(prog(u, CLICK + .3, CLICK + .6)), A(FG, a), 2.2)
        text(img, ix + 22, y + dy, '已复制到剪贴板', 'cjk', 18, A(INK, a), anchor='lm')

# ---------------------------------------------------------------- cursor
def cursor(img, x0, t):
    tg = targets(x0)
    rest = (x0 + 770, 960)
    pos, prev = rest, rest
    clickp = 0
    for i in range(5):
        u = U(i, t)
        if u < 0: break
        p = inout(prog(u, 0, .45))
        pos = (lerp(prev[0], tg[i][0], p), lerp(prev[1], tg[i][1], p))
        clickp = prog(u, CLICK - .06, CLICK + .2)
        prev = tg[i]
    fade = 1 - prog(t, 10.6, 11.0)
    if fade <= 0: return
    sc = 1 - .18 * math.sin(math.pi * clickp)
    if 0 < clickp < 1:
        r = 6 + 22 * out3(clickp)
        ellipse(img, pos[0] - r, pos[1] - r, pos[0] + r, pos[1] + r, outline=A(FG, .5 * (1 - clickp) * fade), width=1.5)
    k = 1.45 * sc
    shape = [(0, 0), (0, 17), (4.6, 13), (7.6, 19.6), (10.2, 18.5), (7.3, 12.2), (13, 12.2)]
    pts = [(pos[0] + 2 + x * k, pos[1] + y * k) for x, y in shape]
    bb = (pos[0] - 6, pos[1] - 6, pos[0] + 26, pos[1] + 34)
    layer(img, bb, lambda d, m: d.polygon(m(*[c for p in [(x + 1.5, y + 2.5) for x, y in pts] for c in p]), fill=A((0, 0, 0), .4 * fade)), blur=2)
    layer(img, bb, lambda d, m: d.polygon(m(*[c for p in pts for c in p]), fill=A(FG, fade), outline=A(INK, fade), width=int(1.4 * S)))

# ---------------------------------------------------------------- frame
BG_IMG = None
def frame(n):
    global BG_IMG
    if BG_IMG is None: BG_IMG = static_bg()
    t = n / FPS
    img = BG_IMG.copy()
    for k, (x0, _, _) in enumerate(PANELS):
        row_labels(img, x0, t)
        (left_controls if k == 0 else right_controls)(img, x0, t)
        cursor(img, x0, t)
    end = out3(prog(t, 10.7, 11.3))
    if end: text(img, W / 2, 1036, '左边能用，右边好用。差的就是这几百毫秒。', 'cjk', 22, A(FG2, end))
    text(img, W - 80, 1036, '@guanmo_ai', 'mono', 14, A(FG3, .8), 500, anchor='rm')
    intro = out3(prog(t, 0, .7))
    out = img.resize((W, H), Image.LANCZOS).convert('RGB')
    if intro < 1: out = Image.blend(Image.new('RGB', (W, H), BG), out, intro)
    return out

def save(n):
    OUT = os.environ["OUT"]
    frame(n).save(os.path.join(OUT, f'f{n:04d}.png'), compress_level=1)

if __name__ == '__main__':
    OUT = sys.argv[1] if len(sys.argv) > 1 else 'frames'
    os.makedirs(OUT, exist_ok=True); os.environ["OUT"] = OUT
    only = [int(a) for a in sys.argv[2:]]
    frames = only or range(int(T * FPS))
    with Pool(int(os.environ.get('JOBS', os.cpu_count()))) as p:
        p.map(save, frames, chunksize=4)
