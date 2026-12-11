"""UI Moments · 完成反馈合集：逐帧绘制 12 个"完成"时刻并编码成 MP4。
用法: python3 render.py out.mp4 [--frames N] [--png frame.png]
"""
import math, random, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS, DUR, PERIOD = 1080, 1350, 30, 12.0, 3.0
S = 2  # 超采样
FONT = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
BG = (11, 11, 12); SURF = (22, 22, 24); LINE = (38, 38, 42)
FG = (250, 250, 250); FG2 = (200, 200, 205); FG3 = (150, 150, 157)
OK = (92, 228, 155)
GUT, GAP, TOP, BOT = 36, 16, 150, 70
COLS, ROWS = 3, 4
TW = (W - 2 * GUT - (COLS - 1) * GAP) // COLS
TH = (H - TOP - BOT - (ROWS - 1) * GAP) // ROWS
LABEL_H = 44

_fc = {}
def font(sz):
    k = int(sz)
    if k not in _fc: _fc[k] = ImageFont.truetype(FONT, k)
    return _fc[k]

def cl(x, a=0., b=1.): return max(a, min(b, x))
def seg(u, a, b): return cl((u - a) / (b - a))
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x, s=1.7):
    x -= 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def mix(c1, c2, t): return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))
def al(c, a): return c + (int(255 * cl(a)),)
def fade_all(u): return 1 - seg(u, 2.55, 2.95)

# ---------- 绘图工具（坐标均为超采样后的像素） ----------
def check_pts(cx, cy, r):
    return [(cx - .45 * r, cy + .02 * r), (cx - .12 * r, cy + .34 * r), (cx + .48 * r, cy - .32 * r)]

def partial_poly(pts, t):
    if t <= 0: return []
    L = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    tot = sum(L) * t; out = [pts[0]]
    for i, l in enumerate(L):
        if tot >= l: out.append(pts[i + 1]); tot -= l
        else:
            a, b = pts[i], pts[i + 1]; f = tot / l
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)); break
    return out

def stroke(d, pts, col, w):
    if len(pts) < 2: return
    d.line(pts, fill=col, width=w, joint='curve')
    r = w / 2
    for p in (pts[0], pts[-1]): d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

def check(d, cx, cy, r, t, col, w):
    stroke(d, partial_poly(check_pts(cx, cy, r), t), col, w)

def circle(d, cx, cy, r, **kw): d.ellipse([cx - r, cy - r, cx + r, cy + r], **kw)

def arc(d, cx, cy, r, a0, a1, col, w):
    if a1 - a0 < .5: return
    d.arc([cx - r, cy - r, cx + r, cy + r], a0, a1, fill=col, width=w)
    for a in (a0, a1):
        x = cx + (r - w / 2) * math.cos(math.radians(a)); y = cy + (r - w / 2) * math.sin(math.radians(a))
        circle(d, x, y, w / 2 - .5, fill=col)

def text(d, xy, s, sz, col, anchor='mm'): d.text(xy, s, font=font(sz * S), fill=col, anchor=anchor)

# ---------- 12 个动效 ----------
def a_check_draw(d, u, cx, cy):
    f = fade_all(u); r = 70 * S
    arc(d, cx, cy, r, -90, -90 + 360 * eio(seg(u, .25, 1.0)), al(OK, f), 7 * S)
    check(d, cx, cy + 4 * S, r * .78, eo(seg(u, .95, 1.35)), al(OK, f), 9 * S)
    p = seg(u, 1.3, 2.1)
    if 0 < p < 1: circle(d, cx, cy, r + 40 * S * eo(p), outline=al(OK, (1 - p) * .6 * f), width=3 * S)

def a_button(d, u, cx, cy):
    f = fade_all(u); press = 1 - .05 * math.sin(math.pi * seg(u, .35, .6))
    shrink = eio(seg(u, .6, 1.0)); grow = eback(seg(u, 1.75, 2.15), 1.2)
    bw_full, bh = 190 * S, 56 * S
    w = bw_full + (bh - bw_full) * shrink
    if u > 1.75: w = bh + (bw_full - bh) * grow
    w *= press; h = bh * press
    done = u > 1.75
    col = mix(FG, OK, cl(grow * 1.4)) if done else FG
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=h / 2,
                        fill=al(col, f) if not (0.95 < u < 1.75) else None,
                        outline=al(FG, f * .35) if 0.95 < u < 1.75 else None, width=2 * S)
    if u < .75: text(d, (cx, cy), '保存更改', 20, al(BG, f * (1 - seg(u, .6, .75))))
    elif u < 1.75:
        a = (u - .8) * 540
        arc(d, cx, cy, 15 * S, a, a + 260, al(FG, seg(u, .85, 1.0)), 4 * S)
    else:
        k = seg(u, 1.85, 2.2)
        check(d, cx - 44 * S, cy + 1 * S, 13 * S, eo(k), al(BG, f), 4 * S)
        text(d, (cx + 12 * S, cy), '已保存', 20, al(BG, f * k))

def a_toast(d, u, cx, cy):
    f = 1.0; card = (cx - 120 * S, cy - 90 * S, cx + 120 * S, cy + 40 * S)
    d.rounded_rectangle(card, radius=14 * S, outline=al(FG, .14), width=2 * S)
    for i, ww in enumerate((150, 190, 120)):
        d.rounded_rectangle([card[0] + 20 * S, card[1] + (24 + i * 26) * S, card[0] + (20 + ww) * S, card[1] + (36 + i * 26) * S], radius=6 * S, fill=al(FG, .12))
    ins = eback(seg(u, .4, .9), 1.4); out = eio(seg(u, 2.3, 2.7))
    y = cy + 70 * S + (1 - ins) * 60 * S + out * 60 * S; a = cl(ins * 1.5) * (1 - out)
    if a <= 0: return
    tw, th = 220 * S, 52 * S
    d.rounded_rectangle([cx - tw / 2, y - th / 2, cx + tw / 2, y + th / 2], radius=th / 2, fill=al((34, 34, 37), a), outline=al(FG, .22 * a), width=2 * S)
    circle(d, cx - 78 * S, y, 13 * S, fill=al(OK, a))
    check(d, cx - 78 * S, y + 1 * S, 10 * S, eo(seg(u, .7, 1.0)), al(BG, a), 3 * S)
    text(d, (cx - 56 * S, y), '已保存到草稿', 19, al(FG, a), 'lm')

def a_ring(d, u, cx, cy):
    f = fade_all(u); r = 66 * S; p = eio(seg(u, .2, 1.6)); g = seg(u, 1.6, 1.9)
    circle(d, cx, cy, r, outline=al(FG, .1 * f), width=8 * S)
    arc(d, cx, cy, r, -90, -90 + 360 * p, al(mix(FG, OK, g), f), 8 * S)
    if g < 1: text(d, (cx, cy), f'{int(round(p * 100))}%', 30, al(FG, f * (1 - g)))
    check(d, cx, cy + 3 * S, 40 * S, eo(seg(u, 1.7, 2.05)), al(OK, f), 8 * S)

def a_todo(d, u, cx, cy):
    f = fade_all(u)
    for i, lab in enumerate(('写周报', '回复客户邮件', '发布 v2.0')):
        y = cy - 62 * S + i * 62 * S; t0 = .4 + i * .45; k = seg(u, t0, t0 + .25)
        bx = cx - 110 * S
        if k > 0: d.rounded_rectangle([bx - 14 * S, y - 14 * S, bx + 14 * S, y + 14 * S], radius=7 * S, fill=al(OK, f * cl(k * 2)))
        else: d.rounded_rectangle([bx - 14 * S, y - 14 * S, bx + 14 * S, y + 14 * S], radius=7 * S, outline=al(FG, .5 * f), width=2 * S)
        check(d, bx, y + 1 * S, 11 * S, eo(seg(u, t0 + .05, t0 + .3)), al(BG, f), 3 * S)
        tx = bx + 30 * S; dim = seg(u, t0 + .2, t0 + .45)
        text(d, (tx, y), lab, 20, al(mix(FG, FG3, dim), f * (1 - .4 * dim)), 'lm')
        tw = d.textlength(lab, font=font(20 * S)); s = eo(seg(u, t0 + .15, t0 + .45))
        if s > 0: stroke(d, [(tx, y + 1 * S), (tx + tw * s, y + 1 * S)], al(FG3, f), 2 * S)

def a_upload(d, u, cx, cy):
    f = fade_all(u); p = eio(seg(u, .25, 1.5)); g = seg(u, 1.5, 1.8)
    x0, x1 = cx - 115 * S, cx + 115 * S; y = cy + 10 * S
    d.rounded_rectangle([x0, cy - 70 * S, x0 + 34 * S, cy - 28 * S], radius=6 * S, outline=al(FG, .6 * f), width=2 * S)
    text(d, (x0 + 48 * S, cy - 58 * S), 'design-final.fig', 18, al(FG, f), 'lm')
    text(d, (x0 + 48 * S, cy - 36 * S), '24.6 MB', 14, al(FG3, f), 'lm')
    d.rounded_rectangle([x0, y - 5 * S, x1, y + 5 * S], radius=5 * S, fill=al(FG, .1 * f))
    if p > 0: d.rounded_rectangle([x0, y - 5 * S, x0 + (x1 - x0) * max(p, .04), y + 5 * S], radius=5 * S, fill=al(mix(FG, OK, g), f))
    if g < 1: text(d, (x1, y + 32 * S), f'上传中 {int(p * 100)}%', 16, al(FG3, f * (1 - g)), 'rm')
    k = seg(u, 1.6, 1.9)
    if k > 0:
        check(d, x0 + 10 * S, y + 33 * S, 11 * S, eo(k), al(OK, f), 3 * S)
        text(d, (x0 + 26 * S, y + 32 * S), '上传完成', 17, al(OK, f * k), 'lm')

def a_copy(d, u, cx, cy):
    f = fade_all(u); bw, bh = 250 * S, 54 * S; y = cy + 24 * S
    d.rounded_rectangle([cx - bw / 2, y - bh / 2, cx + bw / 2, y + bh / 2], radius=12 * S, fill=al((28, 28, 31), f), outline=al(FG, .16 * f), width=2 * S)
    text(d, (cx - bw / 2 + 18 * S, y), '$ npm i ui-moments', 17, al(FG2, f), 'lm')
    ix = cx + bw / 2 - 30 * S; k = seg(u, .6, .8); sc = 1 - .25 * math.sin(math.pi * seg(u, .5, .75))
    if k < 1:
        a = f * (1 - k); q = 8 * S * sc
        d.rounded_rectangle([ix - q + 3 * S, y - q - 3 * S, ix + q + 3 * S, y + q - 3 * S], radius=3 * S, outline=al(FG, a * .7), width=2 * S)
        d.rounded_rectangle([ix - q - 2 * S, y - q + 2 * S, ix + q - 2 * S, y + q + 2 * S], radius=3 * S, fill=al((28, 28, 31), a), outline=al(FG, a), width=2 * S)
    check(d, ix, y + 1 * S, 12 * S * sc, eo(seg(u, .7, 1.0)), al(OK, f), 3 * S)
    tp = eback(seg(u, .7, 1.0), 2.0) * (1 - seg(u, 2.1, 2.4))
    if tp > 0:
        ty = y - bh / 2 - 34 * S - (1 - tp) * 10 * S; tw = 92 * S
        d.rounded_rectangle([ix - tw / 2, ty - 18 * S, ix + tw / 2, ty + 18 * S], radius=9 * S, fill=al(FG, cl(tp)))
        d.polygon([(ix - 7 * S, ty + 17 * S), (ix + 7 * S, ty + 17 * S), (ix, ty + 25 * S)], fill=al(FG, cl(tp)))
        text(d, (ix, ty), '已复制', 17, al(BG, cl(tp)))

def a_pay(d, u, cx, cy):
    f = fade_all(u); s = eback(seg(u, .25, .65), 2.0); r = 46 * S * s; y = cy - 34 * S
    for i in range(2):
        p = seg(u, .6 + i * .3, 1.8 + i * .3)
        if 0 < p < 1: circle(d, cx, y, 46 * S + 30 * S * eo(p), outline=al(OK, (1 - p) * .55 * f), width=3 * S)
    if r > 0: circle(d, cx, y, r, fill=al(OK, f))
    check(d, cx, y + 3 * S, 30 * S, eo(seg(u, .6, .95)), al(BG, f), 7 * S)
    k = eo(seg(u, .85, 1.2))
    text(d, (cx, y + 84 * S + (1 - k) * 10 * S), '支付成功', 22, al(FG, f * k))
    text(d, (cx, y + 112 * S + (1 - k) * 10 * S), '¥ 128.00', 16, al(FG3, f * k))

_CONF = [(random.Random(i).uniform(0, 2 * math.pi), random.Random(i * 7 + 1).uniform(160, 290), random.Random(i * 3 + 2).choice([FG, OK, (255, 200, 87), (120, 170, 255), (255, 120, 150)]), random.Random(i * 5 + 3).random()) for i in range(30)]
def a_confetti(d, u, cx, cy):
    f = fade_all(u); s = eback(seg(u, .3, .6), 2.2); y = cy - 4 * S
    if s > 0: circle(d, cx, y, 34 * S * s, fill=al(FG, f))
    check(d, cx, y + 2 * S, 22 * S, eo(seg(u, .5, .8)), al(BG, f), 6 * S)
    p = seg(u, .45, 2.1)
    if 0 < p < 1:
        tt = p * 1.6
        for ang, v, col, sp in _CONF:
            x = cx + math.cos(ang) * v * S * eo(p) * .75
            yy = y + math.sin(ang) * v * S * eo(p) * .75 + 60 * S * tt * tt
            a = (1 - p) * f; rot = (sp * 6 + 4) * tt
            sz = (4 + sp * 3) * S; c, s_ = math.cos(rot), math.sin(rot)
            if sp > .5: circle(d, x, yy, sz * .6, fill=al(col, a))
            else:
                pts = [(x + c * dx - s_ * dy, yy + s_ * dx + c * dy) for dx, dy in ((-sz, -sz / 2.5), (sz, -sz / 2.5), (sz, sz / 2.5), (-sz, sz / 2.5))]
                d.polygon(pts, fill=al(col, a))

def a_stepper(d, u, cx, cy):
    f = fade_all(u); n = 4; x0 = cx - 120 * S; dx = 80 * S; y = cy - 6 * S
    d.line([(x0, y), (x0 + dx * (n - 1), y)], fill=al(FG, .12 * f), width=3 * S)
    p = eio(seg(u, .3, 1.8)) * (n - 1)
    if p > 0: d.line([(x0, y), (x0 + dx * p, y)], fill=al(OK, f), width=3 * S)
    for i in range(n):
        x = x0 + dx * i; k = seg(p, i - .05, i + .15)
        rr = (11 + (6 if i == n - 1 else 0) * eback(seg(u, 1.8, 2.1))) * S
        circle(d, x, y, rr, fill=al(mix((34, 34, 37), OK, k), f), outline=al(mix(FG3, OK, k), f), width=2 * S)
        if i < n - 1 and k > .5: check(d, x, y + 1 * S, 8 * S, eo(seg(k, .5, 1)), al(BG, f), 2 * S)
        lab = ('填写', '确认', '支付', '完成')[i]
        text(d, (x, y + 34 * S), lab, 15, al(mix(FG3, FG, k), f))
    check(d, x0 + dx * (n - 1), y + 1 * S, 12 * S, eo(seg(u, 1.85, 2.15)), al(BG, f), 3 * S)

def a_sync(d, u, cx, cy):
    f = fade_all(u); y = cy - 14 * S; r = 42 * S; m = seg(u, 1.4, 1.75)
    rot = 360 * eio(seg(u, .2, 1.5)) * 2
    if m < 1:
        for b in (0, 180):
            a0 = rot + b + 20 + 60 * m; a1 = rot + b + 160 - 60 * m
            arc(d, cx, y, r, a0, a1, al(FG, f * (1 - m)), 6 * S)
            ah = math.radians(a1); hx, hy = cx + (r - 3 * S) * math.cos(ah), y + (r - 3 * S) * math.sin(ah)
            tx, ty = -math.sin(ah), math.cos(ah); nx, ny = math.cos(ah), math.sin(ah); L = 13 * S
            d.polygon([(hx + tx * L, hy + ty * L), (hx + nx * L * .8, hy + ny * L * .8), (hx - nx * L * .8, hy - ny * L * .8)], fill=al(FG, f * (1 - m)))
    if m > 0:
        circle(d, cx, y, r * eback(m, 1.6), outline=al(OK, f), width=6 * S)
        check(d, cx, y + 3 * S, 26 * S, eo(seg(u, 1.6, 1.95)), al(OK, f), 6 * S)
    k = seg(u, 1.6, 1.9)
    text(d, (cx, y + 84 * S), '同步中…' if k < .5 else '已同步 · 刚刚', 17, al(OK if k >= .5 else FG3, f * (abs(k - .5) * 2 if 0 < k < 1 else 1)))

def a_message(d, u, cx, cy):
    f = fade_all(u); k = eback(seg(u, .25, .6), 1.4); a = cl(seg(u, .25, .45)) * f
    bw, bh = 200 * S, 54 * S; x1 = cx + 110 * S + (1 - k) * 40 * S; y = cy - 20 * S
    d.rounded_rectangle([x1 - bw, y - bh / 2, x1, y + bh / 2], radius=20 * S, fill=al(FG, a))
    d.rectangle([x1 - 18 * S, y + bh / 2 - 18 * S, x1, y + bh / 2], fill=al(FG, a))
    text(d, (x1 - bw + 20 * S, y), '方案改好了，你看看', 18, al(BG, a), 'lm')
    sy = y + bh / 2 + 24 * S; sx = x1 - 6 * S
    st = 0 if u < .9 else (1 if u < 1.35 else 2)
    if a <= 0: return
    if st == 0:
        circle(d, sx - 8 * S, sy, 7 * S, outline=al(FG3, a), width=2 * S)
        d.line([(sx - 8 * S, sy - 4 * S), (sx - 8 * S, sy), (sx - 5 * S, sy + 2 * S)], fill=al(FG3, a), width=2 * S)
        text(d, (sx - 22 * S, sy), '发送中', 14, al(FG3, a), 'rm')
    else:
        g = seg(u, 1.35, 1.6); col = mix(FG3, OK, g)
        check(d, sx - 14 * S, sy, 9 * S, eo(seg(u, .9, 1.1)), al(col, a), 2 * S)
        if st == 2: check(d, sx - 5 * S, sy, 9 * S, eo(seg(u, 1.35, 1.55)), al(col, a), 2 * S)
        text(d, (sx - 30 * S, sy), '已读' if st == 2 else '已送达', 14, al(col, a), 'rm')

ANIMS = [('对勾描边', a_check_draw), ('按钮 · 加载到完成', a_button), ('保存提示', a_toast), ('进度环收尾', a_ring),
         ('待办勾选', a_todo), ('上传完成', a_upload), ('复制成功', a_copy), ('支付成功', a_pay),
         ('庆祝粒子', a_confetti), ('步骤完成', a_stepper), ('同步完成', a_sync), ('消息已读', a_message)]

def tile_base(i, name):
    im = Image.new('RGB', (TW * S, TH * S), BG); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, TW * S - 1, TH * S - 1], radius=18 * S, fill=SURF, outline=LINE, width=2 * S)
    text(d, (18 * S, (TH - LABEL_H / 2) * S), f'{i + 1:02d}', 13, FG3, 'lm')
    text(d, (48 * S, (TH - LABEL_H / 2) * S), name, 15, FG2, 'lm')
    d.line([(0, (TH - LABEL_H) * S), (TW * S, (TH - LABEL_H) * S)], fill=LINE, width=1 * S)
    return im.resize((TW, TH), Image.LANCZOS)

BASES = None; FRAME_BG = None
def init():
    global BASES, FRAME_BG
    BASES = [tile_base(i, n) for i, (n, _) in enumerate(ANIMS)]
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    # 顶部柔光
    glow = Image.new('L', (W, H), 0); ImageDraw.Draw(glow).ellipse([W * .15, -260, W * .85, 260], fill=26)
    im = Image.composite(Image.new('RGB', (W, H), (60, 200, 130)), im, glow.filter(ImageFilter.GaussianBlur(90)))
    d = ImageDraw.Draw(im)
    d.text((GUT, 46), '完成反馈', font=font(52), fill=FG, anchor='lm')
    d.text((GUT, 104), '做产品一定会用到的 12 个「完成」时刻', font=font(24), fill=FG3, anchor='lm')
    d.text((W - GUT, 46), 'UI MOMENTS', font=font(20), fill=FG3, anchor='rm')
    d.text((W // 2, H - BOT / 2 + 4), '@guanmo_ai · 收藏起来，下次做「完成」状态直接对照', font=font(18), fill=FG3, anchor='mm')
    FRAME_BG = im

def render_tile(i, u):
    base = BASES[i].copy()
    layer = Image.new('RGBA', (TW * S, TH * S), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    ANIMS[i][1](d, u, TW * S / 2, (TH - LABEL_H) * S / 2 + 8 * S)
    layer = layer.resize((TW, TH), Image.LANCZOS)
    clip = Image.new('L', (TW, TH), 0); ImageDraw.Draw(clip).rounded_rectangle([2, 2, TW - 3, TH - LABEL_H - 1], radius=16, fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'), clip))
    # 发光：模糊层叠加
    g = layer.filter(ImageFilter.GaussianBlur(14))
    ga = g.getchannel('A').point(lambda v: int(v * .75)); g.putalpha(ga)
    base = base.convert('RGBA'); base.alpha_composite(g); base.alpha_composite(layer)
    return base.convert('RGB')

def frame(n):
    t = n / FPS; im = FRAME_BG.copy()
    for i in range(len(ANIMS)):
        r, c = divmod(i, COLS)
        u = (t - i * .11) % PERIOD
        im.paste(render_tile(i, u), (GUT + c * (TW + GAP), TOP + r * (TH + GAP)))
    return im.tobytes()

if __name__ == '__main__':
    out = sys.argv[1]
    if '--png' in sys.argv:
        init(); t = float(sys.argv[sys.argv.index('--png') + 1])
        Image.frombytes('RGB', (W, H), frame(int(t * FPS))).save(out); sys.exit()
    N = int(DUR * FPS)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    with Pool(initializer=init) as p:
        for b in p.imap(frame, range(N), chunksize=4): ff.stdin.write(b)
    ff.stdin.close(); ff.wait()
