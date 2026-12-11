"""UI Moments 特辑：AI 思考状态对照。逐帧绘制 12 种 AI 加载/状态 UI，输出 1080x1350 MP4。
用法: python3 render.py OUT.mp4 [--preview frame.png]"""
import math, os, sys, subprocess
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS, SECONDS = 1080, 1350, 30, 9
BG = (11, 11, 12); SURF = (22, 22, 24); LINE = (36, 36, 40)
FG = (250, 250, 250); FG2 = (200, 200, 205); FG3 = (150, 150, 157); FG4 = (70, 70, 76)
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
CJK = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
f = lambda p, s: ImageFont.truetype(p, s)
F_TITLE = f(CJK, 62); F_EYE = f(MONO, 20); F_SUB = f(CJK, 26)
F_LABEL = f(INTER % 'Medium', 25); F_CN = f(CJK, 19); F_SMALL = f(INTER % 'Medium', 21); F_MONO = f(MONO, 17)

COLS, ROWS, M, GAP, TOP = 3, 4, 44, 18, 250
CW = (W - 2 * M - (COLS - 1) * GAP) // COLS
CH = (H - TOP - 70 - (ROWS - 1) * GAP) // ROWS

STATES = [
    ('Thinking', '文字流光'), ('Searching the web', '来源逐个点亮'), ('Reading files', '扫描线读文档'),
    ('Generating', '逐字吐出'), ('Reasoning', '呼吸光球'), ('Planning', '清单逐项打勾'),
    ('Running code', '终端进度条'), ('Analyzing image', '取景框扫描'), ('Thought for 12s', '计时 + 圆环'),
    ('Calling tools', '节点间传信号'), ('Listening', '声波跳动'), ('Done', '完成的一下'),
]

def cell(i):
    r, c = divmod(i, COLS)
    return M + c * (CW + GAP), TOP + r * (CH + GAP)

def ease(t): return 1 - (1 - t) ** 3

def static_layer():
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((M, 64), 'UI MOMENTS  ·  AI STATES', font=F_EYE, fill=FG3)
    d.text((M, 100), 'AI 在“想”的时候，屏幕上该放什么？', font=F_TITLE, fill=FG)
    d.text((M, 186), '12 种 Thinking 状态，一屏看完', font=F_SUB, fill=FG3)
    for i, (en, cn) in enumerate(STATES):
        x, y = cell(i)
        d.rounded_rectangle((x, y, x + CW, y + CH), 22, fill=SURF, outline=LINE, width=1)
        d.text((x + 22, y + CH - 66), en, font=F_LABEL, fill=FG2)
        d.text((x + 22, y + CH - 34), cn, font=F_CN, fill=FG3)
        d.text((x + CW - 46, y + 18), '%02d' % (i + 1), font=F_MONO, fill=FG4)
    d.text((M, H - 52), '@guanmo_ai', font=F_EYE, fill=FG3)
    d.text((W - M - 250, H - 52), 'guanmo-ai/ui-moments', font=F_EYE, fill=FG4)
    return im

def text_mask(txt, font):
    w = int(font.getlength(txt)) + 4
    m = Image.new('L', (w, font.size + 12), 0)
    ImageDraw.Draw(m).text((0, 2), txt, font=font, fill=255)
    return m

SHIMMER = None

def draw_frame(n):
    global SHIMMER
    t = n / FPS
    base = STATIC.copy()
    glow = Image.new('RGB', (W, H), (0, 0, 0))
    d, g = ImageDraw.Draw(base), ImageDraw.Draw(glow)
    def both(fn, *a, gscale=1.0, **k):
        fn(d)(*a, **k)
        if 'fill' in k and isinstance(k['fill'], tuple):
            k = dict(k); k['fill'] = tuple(int(v * gscale) for v in k['fill'])
        if 'outline' in k and isinstance(k['outline'], tuple):
            k = dict(k); k['outline'] = tuple(int(v * gscale) for v in k['outline'])
        fn(g)(*a, **k)
    E = lambda dr: dr.ellipse; R = lambda dr: dr.rounded_rectangle; L = lambda dr: dr.line; A = lambda dr: dr.arc

    # 01 Thinking: shimmer text
    x, y = cell(0); cx, cy = x + CW // 2, y + 82
    if SHIMMER is None: SHIMMER = text_mask('Thinking…', f(INTER % 'SemiBold', 36))
    mw, mh = SHIMMER.size
    pos = ((t * 0.7) % 1.6 - 0.3) * mw
    xs = np.arange(mw)
    lum = 120 + 135 * np.exp(-((xs - pos) / (mw * 0.12)) ** 2)
    col = np.tile(lum[None, :], (mh, 1)).astype(np.uint8)
    tile = Image.merge('RGB', [Image.fromarray(col)] * 3)
    base.paste(tile, (cx - mw // 2, cy - mh // 2), SHIMMER)
    gl = Image.fromarray((np.tile((165 * np.exp(-((xs - pos) / (mw * 0.12)) ** 2))[None, :], (mh, 1))).astype(np.uint8))
    glow.paste(Image.merge('RGB', [gl] * 3), (cx - mw // 2, cy - mh // 2), SHIMMER)

    # 02 Searching: 5 source chips lighting in sequence
    x, y = cell(1); cy = y + 80
    k = (t * 2.2) % 7
    for j in range(5):
        px = x + 40 + j * 48
        on = ease(min(1, max(0, k - j)))
        r = 13 + 3 * on
        c = tuple(int(FG4[i] + (FG[i] - FG4[i]) * on) for i in range(3))
        both(E, (px - r, cy - r, px + r, cy + r), outline=c, width=3, gscale=on)
        if on > 0.5: both(E, (px - 4, cy - 4, px + 4, cy + 4), fill=c, gscale=on)
    d.text((x + 24, cy + 30), '%d sources' % max(1, min(5, int(k))), font=F_SMALL, fill=FG3)

    # 03 Reading files: doc with scan line
    x, y = cell(2); cx, cy = x + CW // 2, y + 78
    d.rounded_rectangle((cx - 38, cy - 48, cx + 38, cy + 48), 8, outline=FG3, width=2)
    for j in range(6): d.line((cx - 24, cy - 30 + j * 12, cx + (24 if j % 3 != 2 else 4), cy - 30 + j * 12), fill=FG4, width=3)
    sy = cy - 44 + ((math.sin(t * 2.4) + 1) / 2) * 88
    both(L, (cx - 50, sy, cx + 50, sy), fill=FG, width=2)

    # 04 Generating: typewriter lines + caret
    x, y = cell(3)
    full = [148, 200, 120]; prog = (t * 160) % 700
    for j, ln in enumerate(full):
        l = max(0, min(ln, prog - sum(full[:j])))
        if l > 0: d.rounded_rectangle((x + 24, y + 42 + j * 26, x + 24 + l, y + 54 + j * 26), 6, fill=FG3)
        if 0 < l < ln or (j == 2 and l >= ln):
            if int(t * 3) % 2 == 0 or l < ln:
                both(R, (x + 28 + l, y + 38 + j * 26, x + 31 + l, y + 58 + j * 26), 1, fill=FG)
    # 05 Reasoning: breathing orb
    x, y = cell(4); cx, cy = x + CW // 2, y + 82
    b = (math.sin(t * 2.6) + 1) / 2
    for rr, a in ((44, 0.25), (32, 0.5), (20 + 6 * b, 1.0)):
        rr = rr + 6 * b
        c = tuple(int(v * a) for v in FG)
        both(E, (cx - rr, cy - rr, cx + rr, cy + rr), outline=c if a < 1 else None, fill=None if a < 1 else c, width=2, gscale=0.4 + 0.6 * b)

    # 06 Planning: checklist ticks
    x, y = cell(5); k = (t * 1.3) % 5
    for j in range(3):
        yy = y + 40 + j * 34; on = min(1, max(0, k - j))
        bx = x + 28
        if on >= 1:
            both(R, (bx, yy, bx + 20, yy + 20), 6, fill=FG)
            d.line((bx + 5, yy + 10, bx + 9, yy + 15, bx + 16, yy + 5), fill=BG, width=3)
        elif on > 0:
            both(A, (bx, yy, bx + 20, yy + 20), -90, -90 + 360 * on, fill=FG, width=3)
        else:
            d.rounded_rectangle((bx, yy, bx + 20, yy + 20), 6, outline=FG4, width=2)
        d.rounded_rectangle((bx + 34, yy + 6, bx + 34 + (150, 110, 170)[j], yy + 14), 4, fill=FG3 if on >= 1 else FG4)

    # 07 Running code: terminal progress
    x, y = cell(6)
    p = ease(min(1, (t % 4.5) / 3.6))
    d.text((x + 24, y + 38), '$ python train.py', font=F_MONO, fill=FG3)
    d.rounded_rectangle((x + 24, y + 78, x + CW - 24, y + 90), 6, fill=(34, 34, 38))
    both(R, (x + 24, y + 78, x + 24 + max(12, (CW - 48) * p), y + 90), 6, fill=FG)
    d.text((x + 24, y + 100), '%3d%%' % int(p * 100), font=F_MONO, fill=FG2)

    # 08 Analyzing image: viewfinder corners scanning
    x, y = cell(7); cx, cy = x + CW // 2, y + 80
    d.rounded_rectangle((cx - 70, cy - 46, cx + 70, cy + 46), 10, fill=(30, 30, 34))
    d.polygon([(cx - 50, cy + 36), (cx - 10, cy - 6), (cx + 14, cy + 18), (cx + 30, cy + 4), (cx + 58, cy + 36)], fill=(48, 48, 54))
    s = 0.5 + 0.5 * math.sin(t * 2)
    bx0, by0 = cx - 40 + 30 * s, cy - 30 + 10 * s
    bw, bh = 56, 44
    for (ax, ay, dx, dy) in ((bx0, by0, 1, 1), (bx0 + bw, by0, -1, 1), (bx0, by0 + bh, 1, -1), (bx0 + bw, by0 + bh, -1, -1)):
        both(L, (ax, ay, ax + 14 * dx, ay), fill=FG, width=3); both(L, (ax, ay, ax, ay + 14 * dy), fill=FG, width=3)

    # 09 Thought for Ns: spinner arc + timer
    x, y = cell(8); cx, cy = x + 52, y + 80
    a0 = (t * 300) % 360
    d.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), outline=(40, 40, 44), width=4)
    both(A, (cx - 22, cy - 22, cx + 22, cy + 22), a0, a0 + 100, fill=FG, width=4)
    secs = min(12, int(t * 12 / 6))
    d.text((cx + 40, cy - 16), 'Thought for %ds' % secs, font=F_SMALL, fill=FG2)

    # 10 Calling tools: pulses between nodes
    x, y = cell(9); cy = y + 80
    nodes = [x + 44, x + CW // 2, x + CW - 44]
    d.line((nodes[0], cy, nodes[2], cy), fill=LINE, width=2)
    for nx in nodes: d.ellipse((nx - 14, cy - 14, nx + 14, cy + 14), fill=SURF, outline=FG3, width=2)
    for off in (0, 0.5):
        q = (t * 0.6 + off) % 1
        px = nodes[0] + (nodes[2] - nodes[0]) * q
        both(E, (px - 6, cy - 6, px + 6, cy + 6), fill=FG)
    for nx in nodes:
        q = 1 - min(1, abs(((t * 0.6) % 1) * (nodes[2] - nodes[0]) + nodes[0] - nx) / 30)
        if q > 0: both(E, (nx - 14, cy - 14, nx + 14, cy + 14), outline=FG, width=2, gscale=q)

    # 11 Listening: waveform bars
    x, y = cell(10); cy = y + 80
    for j in range(11):
        h = 8 + 34 * abs(math.sin(t * 4 + j * 0.7) * math.sin(t * 1.3 + j * 0.3))
        bx = x + 44 + j * 21
        both(R, (bx, cy - h, bx + 8, cy + h), 4, fill=FG if j % 2 == 0 else FG2)

    # 12 Done: check pop loop
    x, y = cell(11); cx, cy = x + CW // 2, y + 80
    ph = t % 3
    if ph < 1.6:
        a0 = (t * 360) % 360
        both(A, (cx - 26, cy - 26, cx + 26, cy + 26), a0, a0 + 270, fill=FG3, width=4, gscale=0.4)
    else:
        q = ease(min(1, (ph - 1.6) / 0.35)); r = 26 * (0.6 + 0.4 * q) + 4 * math.sin(min(1, (ph - 1.6) / 0.5) * math.pi)
        both(E, (cx - r, cy - r, cx + r, cy + r), fill=FG)
        c = min(1, (ph - 1.75) / 0.3)
        if c > 0:
            pts = [(cx - 11, cy), (cx - 3, cy + 9), (cx + 13, cy - 9)]
            if c < 0.4: pts = [pts[0], (pts[0][0] + (pts[1][0] - pts[0][0]) * c / 0.4, pts[0][1] + (pts[1][1] - pts[0][1]) * c / 0.4)]
            else:
                u = (c - 0.4) / 0.6; pts = [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) * u, pts[1][1] + (pts[2][1] - pts[1][1]) * u)]
            d.line(pts, fill=BG, width=5, joint='curve')

    small = glow.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    halo = small.resize((W, H), Image.BILINEAR)
    halo2 = glow.filter(ImageFilter.GaussianBlur(3))
    out = ImageChops.add(base, ImageChops.add(halo, halo2, scale=1.6))
    # fade in from black over 0.4s
    if t < 0.4: out = Image.blend(Image.new('RGB', (W, H), BG), out, t / 0.4)
    return out.tobytes()

STATIC = static_layer()

if __name__ == '__main__':
    out = sys.argv[1]
    if '--preview' in sys.argv:
        Image.frombytes('RGB', (W, H), draw_frame(int(FPS * 4.2))).save(sys.argv[sys.argv.index('--preview') + 1]); sys.exit()
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for fr in pool.imap(draw_frame, range(FPS * SECONDS), chunksize=8): ff.stdin.write(fr)
    ff.stdin.close(); ff.wait()
