#!/usr/bin/env python3
"""Single-control close-up: Paper Plane send button (gallery/originals/actions.html).

Renders the button's real timings and curves frame by frame with Cairo and pipes
raw frames to ffmpeg. No browser needed.

    python3 video/single-control/render.py out.mp4 [--frame SECONDS out.png]
"""
import math
import subprocess
import sys

import cairo

W = H = 1080
FPS = 30
DURATION = 17.0

LATIN = "Inter"
CJK = "WenQuanYi Zen Hei"

# Dark theme tokens from actions.html
PAGE = (0x0B / 255, 0x0B / 255, 0x0C / 255)
ACCENT = (0xFA / 255, 0xFA / 255, 0xFA / 255)
ON_ACCENT = (0x0B / 255, 0x0B / 255, 0x0C / 255)
RAISED = (0x23 / 255, 0x23 / 255, 0x26 / 255)
MUTED = (0.55, 0.55, 0.58)


# ---------- easing ----------
def bezier(x1, y1, x2, y2):
    def sample(a1, a2, t):
        return 3 * a1 * t * (1 - t) ** 2 + 3 * a2 * t * t * (1 - t) + t ** 3

    def solve(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if sample(x1, x2, mid) < x:
                lo = mid
            else:
                hi = mid
        return sample(y1, y2, (lo + hi) / 2)

    return solve


SPRING = bezier(.3, 1.45, .5, 1)      # --spring
EASE = bezier(.25, .1, .25, 1)        # CSS "ease"
FLY_OUT = bezier(.5, 0, .75, 0)       # plane exit
FLY_BACK = bezier(.2, .8, .3, 1.15)   # plane return
SMOOTH = bezier(.16, 1, .3, 1)        # --ease


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(lerp(a, b, t) for a, b in zip(c1, c2))


def prog(t, start, dur, ease):
    return ease(clamp((t - start) / dur))


# ---------- button state at local time t (ms after click; press starts at -120) ----------
def button_state(t):
    s = {}
    # press: .pill:active scale .95 over .1s, release springs back over .3s
    if t < -120:
        scale = 1.0
    elif t < 0:
        scale = lerp(1, .95, EASE(clamp((t + 120) / 100)))
    else:
        scale = lerp(.95, 1, SPRING(clamp(t / 300)))
    s["scale"] = scale

    done = 0 <= t < 1600
    if t < 0:
        flip = 0.0
    elif t < 1600:
        flip = 1.0
    else:
        flip = 0.0
    # colour transition .3s ease
    if t < 0:
        c = 0.0
    elif t < 1600:
        c = EASE(clamp(t / 300))
    else:
        c = 1 - EASE(clamp((t - 1600) / 300))
    s["bg"] = mix(ACCENT, RAISED, c)
    s["fg"] = mix(ON_ACCENT, ACCENT, c)
    s["colour"] = c

    # plane slot width (18 + 9 gap) collapses with spring .35s
    if t < 0:
        slot = 1.0
    elif t < 1600:
        slot = 1 - SPRING(clamp(t / 350))
    else:
        slot = SPRING(clamp((t - 1600) / 350))
    s["slot"] = slot

    # text swap: translate .4s spring, opacity .25s
    if t < 0:
        sw, so = 0.0, 0.0
    elif t < 1600:
        sw, so = SPRING(clamp(t / 400)), EASE(clamp(t / 250))
    else:
        sw, so = 1 - SPRING(clamp((t - 1600) / 400)), 1 - EASE(clamp((t - 1600) / 250))
    s["swap"] = sw
    s["swap_op"] = so

    # plane keyframes
    def plane_out(tt):
        k = FLY_OUT(clamp(tt / 560))
        if k < .2:
            f = k / .2
            return (lerp(0, -4, f), lerp(0, 3, f), lerp(0, 8, f), 1.0, 1.0)
        f = (k - .2) / .8
        return (lerp(-4, 70, f), lerp(3, -46, f), lerp(8, -14, f), lerp(1, .5, f), lerp(1, 0, f))

    if t < 0:
        plane = (0, 0, 0, 1, 1)
    elif t < 1600:
        plane = plane_out(t)
    else:
        k = FLY_BACK(clamp((t - 1600) / 480))
        plane = (lerp(-60, 0, k), lerp(18, 0, k), lerp(10, 0, k), lerp(.6, 1, k), clamp(lerp(0, 1, k)))
    s["plane"] = plane
    s["plane_fn"] = plane_out
    s["done"] = done
    s["flip"] = flip
    return s


# ---------- drawing helpers ----------
def rounded(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def plane_path(ctx):
    # svg path "M17.5 2.5 9 11M17.5 2.5l-5 15-3.5-6.5L2.5 7.5l15-5Z" in a 20 box drawn at 18px
    k = 18 / 20
    ctx.save()
    ctx.translate(-9, -9)
    ctx.scale(k, k)
    ctx.move_to(17.5, 2.5)
    ctx.line_to(9, 11)
    ctx.move_to(17.5, 2.5)
    ctx.line_to(12.5, 17.5)
    ctx.line_to(9, 11)
    ctx.line_to(2.5, 7.5)
    ctx.line_to(17.5, 2.5)
    ctx.close_path()
    ctx.restore()


def text(ctx, s, x, y, size, colour, alpha=1.0, font=CJK, weight=cairo.FONT_WEIGHT_NORMAL, align="left"):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, weight)
    ctx.set_font_size(size)
    ext = ctx.text_extents(s)
    if align == "center":
        x -= ext.x_advance / 2
    elif align == "right":
        x -= ext.x_advance
    ctx.set_source_rgba(*colour, alpha)
    ctx.move_to(x, y)
    ctx.show_text(s)
    return ext.x_advance


def glow(ctx, cx, cy, radius, colour, alpha):
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, radius)
    g.add_color_stop_rgba(0, *colour, alpha)
    g.add_color_stop_rgba(.45, *colour, alpha * .35)
    g.add_color_stop_rgba(1, *colour, 0)
    ctx.set_source(g)
    ctx.paint()


S = 4.2  # zoom: button css px -> video px
CX, CY = W / 2, H / 2 + 10


def draw_button(ctx, t, trail=False, glow_boost=0.0):
    st = button_state(t)
    bw, bh = 120, 46
    textw = 31  # "Send"/"Sent" at 14px weight 620

    # ambient glow behind the button (the "lit" look), brighter on click
    pulse = 0.0
    if 0 <= t < 900:
        pulse = math.exp(-t / 260) * 1.0
    base = lerp(.16, .07, st["colour"]) + glow_boost
    glow(ctx, CX, CY, 520, (1, 1, 1), base + pulse * .22)

    ctx.save()
    ctx.translate(CX, CY)
    ctx.scale(S * st["scale"], S * st["scale"])

    # soft outer halo layers
    for i in range(10, 0, -1):
        rounded(ctx, -bw / 2 - i * 1.6, -bh / 2 - i * 1.6, bw + i * 3.2, bh + i * 3.2, 23 + i * 1.6)
        ctx.set_source_rgba(1, 1, 1, (.012 + pulse * .02) * (1 - st["colour"] * .6))
        ctx.fill()

    rounded(ctx, -bw / 2, -bh / 2, bw, bh, 23)
    ctx.set_source_rgb(*st["bg"])
    ctx.fill_preserve()
    ctx.set_line_width(1)
    ctx.set_source_rgba(*ACCENT, 1)
    ctx.stroke()

    slotw = 27 * st["slot"]
    content = slotw + textw
    x0 = -content / 2
    plane_cx = x0 + 9 - 9 * (1 - st["slot"])  # svg centre while its slot collapses
    text_x = x0 + slotw

    # plane + motion trail
    def draw_plane(p, alpha_mul, width=1.7):
        dx, dy, rot, sc, op = p
        if op * alpha_mul <= 0.003:
            return
        ctx.save()
        ctx.translate(plane_cx + dx, dy)
        ctx.rotate(math.radians(rot))
        ctx.scale(sc, sc)
        plane_path(ctx)
        ctx.set_line_width(width)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_source_rgba(*st["fg"], op * alpha_mul)
        ctx.stroke()
        ctx.restore()

    if trail and 0 <= t < 560:
        for i in range(1, 9):
            tt = t - i * 22
            if tt < 0:
                break
            p = st["plane_fn"](tt)
            ctx.save()
            # trail drawn in white so it reads against both fills
            dx, dy, rot, sc, op = p
            ctx.translate(plane_cx + dx, dy)
            ctx.rotate(math.radians(rot))
            ctx.scale(sc, sc)
            plane_path(ctx)
            ctx.set_line_width(1.7)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.set_source_rgba(1, 1, 1, op * .22 * (1 - i / 9))
            ctx.stroke()
            ctx.restore()
    draw_plane(st["plane"], 1.0)

    # swap text, clipped to its line box
    lh = 22.4
    ctx.save()
    ctx.rectangle(text_x - 2, -lh / 2, textw + 6, lh)
    ctx.clip()
    ctx.select_font_face(LATIN, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(14)
    base_y = 5
    sw = st["swap"]
    ctx.set_source_rgba(*st["fg"], 1 - st["swap_op"])
    ctx.move_to(text_x, base_y - 1.1 * lh * sw)
    ctx.show_text("Send")
    ctx.set_source_rgba(*st["fg"], st["swap_op"])
    ctx.move_to(text_x, base_y + 1.1 * lh * (1 - sw))
    ctx.show_text("Sent")
    ctx.restore()

    ctx.restore()
    return st


def tap_ring(ctx, t):
    # finger tap indicator, centred on the button
    if -160 <= t < 520:
        k = clamp((t + 160) / 680)
        r = lerp(30, 150, SMOOTH(k))
        a = (1 - k) * .55
        ctx.arc(CX, CY, r, 0, 2 * math.pi)
        ctx.set_line_width(3)
        ctx.set_source_rgba(1, 1, 1, a)
        ctx.stroke()
    if -160 <= t < 120:
        a = 1 - clamp((t + 160) / 280)
        ctx.arc(CX, CY, 26, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, .28 * a)
        ctx.fill()


# ---------- timeline ----------
CLICK1 = 1.2                 # 1x
SLOW_START = 4.6             # 0.25x, local t=0 at this second
SLOW = .25
CLICK3 = 13.7                # 1x again
END = 15.6

CALLOUTS = [  # (local ms from, to, text)
    (-120, 0, "按下：整颗按钮缩到 0.95"),
    (0, 150, "① 飞机先往后缩、偏 8°，像在蓄力"),
    (150, 560, "② 再加速冲向右上，边飞边缩小、变淡"),
    (560, 1600, "③ Send 上滑成 Sent，按钮同时反色"),
    (1600, 2150, "④ 飞机从左下飞回，落位时带一点回弹"),
]


def chip(ctx, label, alpha):
    if alpha <= 0:
        return
    ctx.select_font_face(CJK, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(30)
    w = ctx.text_extents(label).x_advance + 48
    x, y = W / 2 - w / 2, 860
    rounded(ctx, x, y, w, 58, 29)
    ctx.set_source_rgba(1, 1, 1, .08 * alpha)
    ctx.fill_preserve()
    ctx.set_line_width(1.5)
    ctx.set_source_rgba(1, 1, 1, .22 * alpha)
    ctx.stroke()
    text(ctx, label, W / 2, y + 39, 30, ACCENT, alpha, align="center")


def frame(ctx, T):
    ctx.set_source_rgb(*PAGE)
    ctx.paint()

    intro = SMOOTH(clamp(T / .7))
    outro = 1 - SMOOTH(clamp((T - END) / .6))
    scene = intro * outro

    # header
    text(ctx, "UI MOMENTS", 80, 108, 26, MUTED, .9 * scene, font=LATIN, weight=cairo.FONT_WEIGHT_BOLD)
    text(ctx, "一个发送按钮，藏了 4 个细节", 80, 172, 50, ACCENT, scene)

    if T < SLOW_START - .8:
        local = (T - CLICK1) * 1000
        trail = False
        mode = "1× 原速"
    elif T < CLICK3 - 1.0:
        local = (T - SLOW_START) * 1000 * SLOW
        trail = True
        mode = "0.25× 慢放"
    else:
        local = (T - CLICK3) * 1000
        trail = False
        mode = "再看一次原速"

    ctx.push_group()
    draw_button(ctx, local, trail=trail)
    tap_ring(ctx, local)
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(scene)

    # mode chip fades between sections
    edges = [SLOW_START - .8, CLICK3 - 1.0]
    fade = 1.0
    for e in edges:
        d = abs(T - e)
        if d < .25:
            fade = min(fade, d / .25)
    chip(ctx, mode, fade * scene)

    # callouts + timecode during slow motion
    if SLOW_START - .8 <= T < CLICK3 - 1.0:
        for a, b, label in CALLOUTS:
            if a <= local < b:
                k_in = SMOOTH(clamp((local - a) / 40))
                k_out = clamp((b - local) / 30)
                al = k_in * k_out
                text(ctx, label, W / 2, 790 + (1 - k_in) * 16, 38, ACCENT, al, align="center")
        if local >= -120:
            ms = max(0, int(local))
            text(ctx, f"{ms:>4d} ms", W - 80, 108, 26, MUTED, .9, font=LATIN, align="right")

    # end card
    if T >= END - .1:
        k = SMOOTH(clamp((T - END) / .6))
        glow(ctx, W / 2, H / 2, 460, (1, 1, 1), .12 * k)
        text(ctx, "UI Moments", W / 2, H / 2 - 10, 84, ACCENT, k, font=LATIN, weight=cairo.FONT_WEIGHT_BOLD, align="center")
        text(ctx, "144 个可以直接上手的交互 · 观默", W / 2, H / 2 + 62, 34, MUTED, k, align="center")


def render_png(T, path):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    frame(cairo.Context(surf), T)
    surf.write_to_png(path)


def render_video(path):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", path,
    ], stdin=subprocess.PIPE)
    for i in range(int(DURATION * FPS)):
        frame(ctx, i / FPS)
        surf.flush()
        ff.stdin.write(bytes(surf.get_data()))
    ff.stdin.close()
    ff.wait()
    return ff.returncode


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[2] == "--frame":
        render_png(float(sys.argv[3]), sys.argv[1])
    else:
        sys.exit(render_video(sys.argv[1]))
