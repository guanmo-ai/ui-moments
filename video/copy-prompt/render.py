"""UI Moments · "Copy prompt" tutorial video (about 31 s, 1080x1080).

Renders frames with Pillow, then encodes with ffmpeg:
    python3 video/copy-prompt/render.py OUT_DIR
    ffmpeg -framerate 30 -i OUT_DIR/f%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 out.mp4
"""
import math, os, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W = H = 1080
FPS = 30
TOTAL = 31.0
BG = (11, 11, 12)
SURF = (22, 22, 24)
SURF2 = (34, 34, 37)
LINE = (40, 40, 44)
FG = (250, 250, 250)
FG2 = (200, 200, 205)
FG3 = (150, 150, 157)

CJK = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
_fonts = {}
def font(size, mono=False):
    key = (size, mono)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(MONO if mono else CJK, size)
    return _fonts[key]

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x):
    x = clamp(x); return 1 - (1 - x) ** 3
def ease_io(x):
    x = clamp(x); return 3 * x * x - 2 * x * x * x
def seg(t, a, b): return clamp((t - a) / (b - a))
def mix(c1, c2, k): return tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
def alpha(c, a): return (*c[:3], int(255 * clamp(a)))

class Frame:
    """Two layers: a flat UI layer and a glow layer that gets bloomed."""
    def __init__(self):
        self.ui = Image.new('RGBA', (W, H), (*BG, 255))
        self.fx = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ui, 'RGBA')
        self.g = ImageDraw.Draw(self.fx, 'RGBA')
    def finish(self, fade=1.0):
        small = self.fx.resize((W // 4, H // 4), Image.BILINEAR)
        wide = small.filter(ImageFilter.GaussianBlur(14)).resize((W, H), Image.BILINEAR)
        near = self.fx.resize((W // 2, H // 2), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BILINEAR)
        out = self.ui
        out = Image.alpha_composite(out, wide)
        out = Image.alpha_composite(out, wide)
        out = Image.alpha_composite(out, near)
        out = Image.alpha_composite(out, self.fx)
        out = out.convert('RGB')
        if fade < 1:
            out = Image.blend(Image.new('RGB', (W, H), BG), out, clamp(fade))
        return out

def text_c(draw, cx, y, s, f, fill):
    w = draw.textlength(s, font=f)
    draw.text((cx - w / 2, y), s, font=f, fill=fill)

def caption(fr, t, a, b, step, s):
    k = ease(seg(t, a, a + 0.5)) * (1 - ease(seg(t, b - 0.4, b)))
    if k <= 0: return
    f = font(40)
    y = 70 - 14 * (1 - k)
    badge = f'{step}'
    fr.g.ellipse((140, y + 2, 188, y + 50), outline=alpha(FG, k), width=3)
    text_c(fr.g, 164, y + 4, badge, font(32), alpha(FG, k))
    fr.d.text((208, y), s, font=f, fill=alpha(FG, k))

def cursor(fr, x, y, press=0.0):
    pts = [(x, y), (x, y + 38), (x + 10, y + 29), (x + 18, y + 46), (x + 25, y + 43), (x + 17, y + 26), (x + 30, y + 26)]
    fr.d.polygon(pts, fill=FG, outline=BG)
    if press > 0:
        r = 10 + 50 * press
        fr.g.ellipse((x - r, y - r, x + r, y + r), outline=alpha(FG, 1 - press), width=4)

def loader(draw, cx, cy, size, t, a=1.0, width=6):
    """Paper Fold style: a square whose right half folds over and back."""
    s = size / 2
    phase = (t % 1.6) / 1.6
    fold = math.cos(phase * 2 * math.pi)  # 1 -> -1 -> 1
    col = alpha(FG, a)
    draw.rectangle((cx - s, cy - s, cx, cy + s), outline=col, width=width)
    hw = s * abs(fold)
    if fold >= 0:
        draw.rectangle((cx, cy - s, cx + max(hw, 1), cy + s), outline=col, width=width)
    else:
        draw.rectangle((cx - max(hw, 1), cy - s * 0.92, cx, cy + s * 0.92), fill=alpha(FG, a * 0.85))

def glyph(draw, i, cx, cy, t, a):
    """Small motifs for the other gallery cards."""
    col = alpha(FG2, a)
    k = i % 8
    if k == 0:  # toggle
        on = (math.sin(t * 2 + i) > 0)
        draw.rounded_rectangle((cx - 40, cy - 20, cx + 40, cy + 20), 20, outline=col, width=3)
        x = cx + (18 if on else -18)
        draw.ellipse((x - 13, cy - 13, x + 13, cy + 13), fill=col)
    elif k == 1:  # dial
        draw.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), outline=col, width=3)
        ang = t * 1.5 + i
        draw.line((cx, cy, cx + 26 * math.cos(ang), cy + 26 * math.sin(ang)), fill=col, width=3)
    elif k == 2:  # dots
        for j in range(3):
            r = 7 + 4 * math.sin(t * 4 - j)
            draw.ellipse((cx - 30 + j * 30 - r, cy - r, cx - 30 + j * 30 + r, cy + r), fill=col)
    elif k == 3:  # progress ring
        p = (t * 0.4 + i * 0.1) % 1
        draw.arc((cx - 32, cy - 32, cx + 32, cy + 32), -90, -90 + 360 * p, fill=col, width=4)
    elif k == 4:  # bars
        for j in range(5):
            h = 10 + 22 * abs(math.sin(t * 3 + j * 0.7))
            draw.rectangle((cx - 40 + j * 18, cy - h, cx - 32 + j * 18, cy + h), fill=col)
    elif k == 5:  # slider
        draw.line((cx - 44, cy, cx + 44, cy), fill=col, width=3)
        x = cx + 40 * math.sin(t * 1.2 + i)
        draw.ellipse((x - 11, cy - 11, x + 11, cy + 11), fill=col)
    elif k == 6:  # stars
        for j in range(5):
            x = cx - 44 + j * 22
            on = j <= int((t * 2 + i) % 6)
            draw.ellipse((x - 7, cy - 7, x + 7, cy + 7), fill=col if on else None, outline=col, width=2)
    else:  # wave
        pts = [(cx - 50 + x, cy + 16 * math.sin(x / 10 + t * 3)) for x in range(0, 101, 4)]
        draw.line(pts, fill=col, width=3)

NAMES = ['墨滴开关', '刻度旋钮', '融合水滴', '下载进度环', '纸张折叠', '档位滑块', '石子评分', '波形拖动', '信号回转']

# ---------- scenes ----------

def s_hook(t):
    fr = Frame()
    k1 = ease(seg(t, 0.1, 0.8)); k2 = ease(seg(t, 0.7, 1.4)); k3 = ease(seg(t, 1.4, 2.1))
    text_c(fr.g, W / 2, 330 - 20 * (1 - k1), '看到好看的动效', font(84), alpha(FG, k1))
    text_c(fr.g, W / 2, 450 - 20 * (1 - k2), '1 分钟搬进自己项目', font(84), alpha(FG, k2))
    text_c(fr.d, W / 2, 620, '复制一段提示词就够了', font(40), alpha(FG3, k3))
    loader(fr.g, W / 2, 800, 70, t, a=k3, width=5)
    return fr

def grid_layout():
    cw, ch, gap = 270, 230, 30
    x0 = (W - (3 * cw + 2 * gap)) / 2
    y0 = 190
    return [(x0 + (i % 3) * (cw + gap), y0 + (i // 3) * (ch + gap), cw, ch) for i in range(9)]

def draw_gallery(fr, t, a=1.0, hi=0.0):
    fr.d.text((140, 145 - 40), '', font=font(20))
    for i, (x, y, cw, ch) in enumerate(grid_layout()):
        k = ease(seg(t, 0.05 * i, 0.05 * i + 0.6)) * a
        if k <= 0: continue
        lift = 8 * hi if i == 4 else 0
        y -= lift
        border = mix(LINE, FG, hi) if i == 4 else LINE
        fr.d.rounded_rectangle((x, y, x + cw, y + ch), 22, fill=alpha(SURF, k), outline=alpha(border, k), width=2)
        if i == 4:
            if hi > 0:
                fr.g.rounded_rectangle((x, y, x + cw, y + ch), 22, outline=alpha(FG, hi * 0.6 * k), width=2)
            loader(fr.g, x + cw / 2, y + ch / 2 - 18, 56, t, a=k, width=4)
        else:
            glyph(fr.d, i, x + cw / 2, y + ch / 2 - 18, t, k)
        fr.d.text((x + 22, y + ch - 50), NAMES[i], font=font(26), fill=alpha(FG2 if i != 4 else FG, k))

def s_gallery(t):
    fr = Frame()
    caption(fr, t, 0, 5.5, '1', '在 UI Moments 挑一个动效')
    hi = ease(seg(t, 2.6, 3.2))
    draw_gallery(fr, t, hi=hi)
    # cursor path to the center card
    x, y, cw, ch = grid_layout()[4]
    p = ease_io(seg(t, 0.8, 2.6))
    cx = 980 + (x + cw / 2 + 30 - 980) * p
    cy = 1020 + (y + ch / 2 + 10 - 1020) * p
    press = seg(t, 4.0, 4.6)
    cursor(fr, cx, cy, press if press > 0 else 0)
    return fr

def detail_panel(fr, t, open_k, copied):
    px, py, pw, ph = 150, 170, 780, 820
    oy = 60 * (1 - open_k)
    fr.d.rounded_rectangle((px, py + oy, px + pw, py + ph + oy), 30, fill=alpha(SURF, open_k), outline=alpha(LINE, open_k), width=2)
    # preview area
    fr.d.rounded_rectangle((px + 30, py + 30 + oy, px + pw - 30, py + 430 + oy), 22, fill=alpha(BG, open_k))
    loader(fr.g, px + pw / 2, py + 230 + oy, 130, t, a=open_k, width=7)
    fr.d.text((px + 40, py + 470 + oy), '纸张折叠 · Paper Fold', font=font(46), fill=alpha(FG, open_k))
    fr.d.text((px + 40, py + 540 + oy), '原创加载动效 · 可调尺寸、颜色、时长', font=font(28), fill=alpha(FG3, open_k))
    # button
    bx, by, bw, bh = px + 40, py + 640 + oy, 340, 86
    label = '已复制提示词' if copied > 0 else '复制提示词'
    fr.d.rounded_rectangle((bx, by, bx + bw, by + bh), 43, fill=alpha(FG, open_k))
    if copied > 0:
        fr.g.rounded_rectangle((bx, by, bx + bw, by + bh), 43, outline=alpha(FG, (1 - copied) * open_k), width=6)
    text_c(fr.d, bx + bw / 2, by + 22, label, font(38), alpha(BG, open_k))
    fr.d.rounded_rectangle((bx + bw + 24, by, bx + bw + 24 + 300, by + bh), 43, outline=alpha(LINE, open_k), width=2)
    text_c(fr.d, bx + bw + 24 + 150, by + 24, '打开源文件', font(34), alpha(FG2, open_k))
    return (bx + bw / 2, by + bh / 2)

def s_detail(t):
    fr = Frame()
    caption(fr, t, 0, 5.0, '2', '点「复制提示词」')
    k = ease(seg(t, 0.0, 0.6))
    copied = seg(t, 2.6, 3.6) if t >= 2.6 else 0
    bx, by = detail_panel(fr, t, k, copied)
    p = ease_io(seg(t, 0.8, 2.3))
    cx = 600 + (bx - 600) * p
    cy = 900 + (by - 900) * p
    cursor(fr, cx, cy, seg(t, 2.5, 3.1) if t >= 2.5 else 0)
    if t > 2.8:
        kk = ease(seg(t, 2.8, 3.3)) * (1 - seg(t, 4.4, 4.9))
        text_c(fr.g, W / 2, 1010 - 10 * kk, '提示词已在剪贴板', font(30), alpha(FG, kk))
    return fr

PROMPT = [
    ('> ', 'Implement the Paper Fold loader in the'),
    ('  ', 'current workspace and run a local demo.'),
    ('  ', 'Preview: guanmo-ai.github.io/ui-moments'),
    ('  ', 'Check the project layout, stack, and'),
    ('  ', 'style conventions first.'),
    ('  ', 'Standalone HTML  ```html …```'),
    ('  ', 'React usage      ```jsx …```'),
]
RESULT = ['读取项目结构和样式约定', '新建 components/PaperFold.jsx', '支持 prefers-reduced-motion', '本地预览已启动']
SANS = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

def s_agent(t):
    fr = Frame()
    caption(fr, t, 0, 8.0, '3', '粘贴给你的 AI 编程助手')
    k = ease(seg(t, 0, 0.5))
    x0, y0, w, h = 90, 170, 900, 830
    fr.d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 24, fill=alpha((16, 16, 18), k), outline=alpha(LINE, k), width=2)
    for j, c in enumerate([(90, 90, 96), (90, 90, 96), (90, 90, 96)]):
        fr.d.ellipse((x0 + 28 + j * 30, y0 + 24, x0 + 44 + j * 30, y0 + 40), fill=alpha(c, k))
    text_c(fr.d, x0 + w / 2, y0 + 20, '~/my-app', font(24, mono=True), alpha(FG3, k))
    fr.d.line((x0, y0 + 62, x0 + w, y0 + 62), fill=alpha(LINE, k), width=2)
    f = font(28, mono=True)
    total = sum(len(s) for _, s in PROMPT)
    shown = int(total * ease_io(seg(t, 0.7, 2.2)))  # pasted fast, like a paste
    y = y0 + 96
    for pre, s in PROMPT:
        n = max(0, min(len(s), shown)); shown -= len(s)
        if n == 0 and shown < 0: break
        fr.d.text((x0 + 36, y), pre, font=f, fill=alpha(FG, k))
        fr.d.text((x0 + 36 + fr.d.textlength(pre, font=f), y), s[:n], font=f, fill=alpha(FG2, k))
        y += 46
    if t > 2.6:
        fr.d.line((x0 + 36, y + 12, x0 + w - 36, y + 12), fill=alpha(LINE, k), width=1)
        y += 40
        for j, line in enumerate(RESULT):
            kk = ease(seg(t, 3.0 + j * 0.9, 3.4 + j * 0.9))
            if kk <= 0:
                if j == 0 or t > 3.0 + (j - 1) * 0.9:
                    dots = '.' * (1 + int(t * 4) % 3)
                    fr.d.text((x0 + 36, y), '正在生成' + dots, font=font(30), fill=alpha(FG3, k))
                break
            fr.g.text((x0 + 36, y - 2), '\u2713', font=ImageFont.truetype(SANS, 34), fill=alpha(FG, kk))
            fr.g.text((x0 + 80, y), line, font=font(32), fill=alpha(FG, kk))
            y += 54
    # blinking caret
    if t < 2.6 and int(t * 2) % 2 == 0:
        fr.d.rectangle((x0 + 36, y + 4, x0 + 50, y + 34), fill=alpha(FG, k))
    return fr

def s_result(t):
    fr = Frame()
    caption(fr, t, 0, 5.0, '4', '同款动效，跑在你的项目里')
    k = ease(seg(t, 0, 0.6))
    x0, y0, w, h = 110, 180, 860, 800
    fr.d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 24, fill=mix(BG, (24, 24, 27), k), outline=alpha(LINE, k), width=2)
    fr.d.rounded_rectangle((x0 + 120, y0 + 18, x0 + w - 120, y0 + 52), 17, fill=alpha(SURF2, k))
    text_c(fr.d, x0 + w / 2, y0 + 21, 'localhost:5173', font(24, mono=True), alpha(FG3, k))
    s = 1 + 0.08 * ease(seg(t, 0.4, 1.4))
    loader(fr.g, W / 2, y0 + 360, 170 * s, t, a=k, width=9)
    text_c(fr.d, W / 2, y0 + 560, '正在加载…', font(38), alpha(FG2, k))
    text_c(fr.d, W / 2, y0 + 640, '尺寸 · 颜色 · 时长都能调', font(30), alpha(FG3, k))
    return fr

def s_cta(t):
    fr = Frame()
    k1 = ease(seg(t, 0.1, 0.7)); k2 = ease(seg(t, 0.6, 1.2)); k3 = ease(seg(t, 1.1, 1.7))
    loader(fr.g, W / 2, 300, 90, t, a=k1, width=6)
    text_c(fr.g, W / 2, 420, 'UI Moments 界面图鉴', font(80), alpha(FG, k1))
    text_c(fr.d, W / 2, 560, '144 个精选 · 181 个示例', font(44), alpha(FG2, k2))
    text_c(fr.d, W / 2, 630, '每个都能一键复制提示词 · MIT 开源', font(36), alpha(FG3, k2))
    fr.d.rounded_rectangle((W / 2 - 330, 760, W / 2 + 330, 840), 40, outline=alpha(FG, k3 * 0.5), width=2)
    text_c(fr.g, W / 2, 780, 'github.com/guanmo-ai/ui-moments', font(32, mono=True), alpha(FG, k3))
    return fr

SCENES = [(0.0, 3.2, s_hook), (3.2, 8.7, s_gallery), (8.7, 13.7, s_detail), (13.7, 21.7, s_agent), (21.7, 26.7, s_result), (26.7, 31.0, s_cta)]

def render(i):
    t = i / FPS
    for a, b, fn in SCENES:
        if a <= t < b or (fn is s_cta and t >= a):
            lt = t - a
            fade = min(1.0, lt / 0.25, (b - t) / 0.25) if fn is not s_cta else min(1.0, lt / 0.25, (TOTAL - t) / 0.6 + 0.0001)
            img = fn(lt).finish(fade=max(0.0, fade))
            img.save(os.path.join(OUT, f'f{i:04d}.png'), compress_level=1)
            return

if __name__ == '__main__':
    OUT = sys.argv[1] if len(sys.argv) > 1 else 'frames'
    os.makedirs(OUT, exist_ok=True)
    n = int(TOTAL * FPS)
    only = sys.argv[2:]  # optional frame numbers for previews
    with Pool(os.cpu_count()) as p:
        p.map(render, [int(x) for x in only] if only else range(n), chunksize=8)
else:
    OUT = os.environ.get('OUT', 'frames')
