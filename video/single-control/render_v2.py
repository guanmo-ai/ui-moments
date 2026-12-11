#!/usr/bin/env python3
"""Paper Plane close-up, v2: English, gallery look, rim-light glow, 60fps.

    python3 video/single-control/render_v2.py --frame 0 out.png   # one frame
    python3 video/single-control/render_v2.py out.mp4             # full video

Timings and curves follow the Paper Plane button in gallery/originals/actions.html.
Fonts: Geist static instances in ~/.fonts (see README.md next to this file).
"""
import math
import subprocess
import sys

import cairo
import numpy as np
from PIL import Image, ImageFilter

W = H = 1080
FPS = 60

PAGE = (11 / 255, 11 / 255, 12 / 255)
CARD = (20 / 255, 20 / 255, 22 / 255)
WHITE = (250 / 255, 250 / 255, 250 / 255)
INK = (11 / 255, 11 / 255, 12 / 255)
RAISED = (35 / 255, 35 / 255, 38 / 255)
MUTED = (0.56, 0.56, 0.60)
VIOLET = (0.62, 0.52, 1.0)
BLUE = (0.42, 0.66, 1.0)


def font(ctx, weight, size):
    ctx.select_font_face(f"Geist {weight}", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def text(ctx, s, x, y, weight, size, colour, alpha=1.0, align="left", tracking=0.0):
    font(ctx, weight, size)
    adv = ctx.text_extents(s).x_advance + tracking * (len(s) - 1)
    if align == "center":
        x -= adv / 2
    elif align == "right":
        x -= adv
    ctx.set_source_rgba(*colour, alpha)
    if tracking:
        for ch in s:
            ctx.move_to(x, y)
            ctx.show_text(ch)
            x += ctx.text_extents(ch).x_advance + tracking
    else:
        ctx.move_to(x, y)
        ctx.show_text(s)


def rounded(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def plane_path(ctx):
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


def grid_icon(ctx, x, y, s, alpha):
    g = s * .14
    c = (s - g) / 2
    for i in range(2):
        for j in range(2):
            rounded(ctx, x + i * (c + g), y + j * (c + g), c, c, c * .32)
    ctx.set_line_width(s * .085)
    ctx.set_source_rgba(*WHITE, alpha)
    ctx.stroke()


# layout
CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R = 150, 214, 780, 580, 40
BTN_CX, BTN_CY = W / 2, CARD_Y + 262
S = 4.4


def draw_button(ctx, colour=0.0, scale=1.0, slot=1.0, swap=0.0, swap_op=0.0, plane=(0, 0, 0, 1, 1)):
    bg = tuple(WHITE[i] + (RAISED[i] - WHITE[i]) * colour for i in range(3))
    fg = tuple(INK[i] + (WHITE[i] - INK[i]) * colour for i in range(3))
    bw, bh, textw = 120, 46, 33
    ctx.save()
    ctx.translate(BTN_CX, BTN_CY)
    ctx.scale(S * scale, S * scale)
    rounded(ctx, -bw / 2, -bh / 2, bw, bh, 23)
    ctx.set_source_rgb(*bg)
    ctx.fill_preserve()
    ctx.set_line_width(1 / S * 1.6)
    ctx.set_source_rgba(*WHITE, 1)
    ctx.stroke()

    slotw = 27 * slot
    x0 = -(slotw + textw) / 2
    pcx = x0 + 9 - 9 * (1 - slot)
    dx, dy, rot, sc, op = plane
    ctx.save()
    ctx.translate(pcx + dx, dy)
    ctx.rotate(math.radians(rot))
    ctx.scale(sc, sc)
    plane_path(ctx)
    ctx.set_line_width(1.7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(*fg, op)
    ctx.stroke()
    ctx.restore()

    lh = 22.4
    tx = x0 + slotw
    ctx.save()
    ctx.rectangle(tx - 2, -lh / 2, textw + 6, lh)
    ctx.clip()
    font(ctx, "SemiBold", 14)
    ctx.set_source_rgba(*fg, 1 - swap_op)
    ctx.move_to(tx, 5 - 1.1 * lh * swap)
    ctx.show_text("Send")
    ctx.set_source_rgba(*fg, swap_op)
    ctx.move_to(tx, 5 + 1.1 * lh * (1 - swap))
    ctx.show_text("Sent")
    ctx.restore()
    ctx.restore()


def glow_layer(T):
    """Rim light around the card plus a soft halo under the button, blurred."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    # rotating gradient: violet -> white -> blue, slowly breathing
    ang = -0.6 + 0.35 * math.sin(T * 2 * math.pi / 6)
    cx, cy = W / 2, CARD_Y + CARD_H / 2
    r = 620
    g = cairo.LinearGradient(cx - r * math.cos(ang), cy - r * math.sin(ang), cx + r * math.cos(ang), cy + r * math.sin(ang))
    g.add_color_stop_rgba(0.00, *VIOLET, 1.0)
    g.add_color_stop_rgba(0.30, *VIOLET, 0.55)
    g.add_color_stop_rgba(0.50, *WHITE, 0.12)
    g.add_color_stop_rgba(0.72, *BLUE, 0.55)
    g.add_color_stop_rgba(1.00, *BLUE, 1.0)
    rounded(ctx, CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R)
    ctx.set_source(g)
    ctx.set_line_width(9)
    ctx.stroke()
    # halo under the button
    breath = 0.5 + 0.5 * math.sin(T * 2 * math.pi / 4)
    hg = cairo.RadialGradient(BTN_CX, BTN_CY, 0, BTN_CX, BTN_CY, 300)
    hg.add_color_stop_rgba(0, 1, 1, 1, 0.10 + 0.04 * breath)
    hg.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(hg)
    ctx.paint()
    surf.flush()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4).copy()
    img = Image.fromarray(a[:, :, :3][:, :, ::-1])  # premultiplied BGR -> RGB
    wide = np.asarray(img.filter(ImageFilter.GaussianBlur(34)), np.float32)
    tight = np.asarray(img.filter(ImageFilter.GaussianBlur(7)), np.float32)
    return wide * 2.6 + tight * 1.4


def rim_line(ctx, T):
    ang = -0.6 + 0.35 * math.sin(T * 2 * math.pi / 6)
    cx, cy = W / 2, CARD_Y + CARD_H / 2
    r = 620
    g = cairo.LinearGradient(cx - r * math.cos(ang), cy - r * math.sin(ang), cx + r * math.cos(ang), cy + r * math.sin(ang))
    g.add_color_stop_rgba(0.0, *VIOLET, 0.95)
    g.add_color_stop_rgba(0.5, *WHITE, 0.35)
    g.add_color_stop_rgba(1.0, *BLUE, 0.95)
    rounded(ctx, CARD_X + .75, CARD_Y + .75, CARD_W - 1.5, CARD_H - 1.5, CARD_R)
    ctx.set_source(g)
    ctx.set_line_width(2)
    ctx.stroke()


def compose(T, state=None):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(*PAGE)
    ctx.paint()

    # card body
    rounded(ctx, CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R)
    ctx.set_source_rgb(*CARD)
    ctx.fill()
    surf.flush()

    base = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4)[:, :, :3][:, :, ::-1].astype(np.float32)
    glow = glow_layer(T)
    out = np.clip(base + glow, 0, 255).astype(np.uint8)
    bgr = np.ascontiguousarray(np.dstack([out[:, :, ::-1], np.full((H, W), 255, np.uint8)]))
    surf2 = cairo.ImageSurface.create_for_data(bytearray(bgr.tobytes()), cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf2)

    # re-fill the card interior so the glow only spills outward and softly inward
    rounded(ctx, CARD_X + 1, CARD_Y + 1, CARD_W - 2, CARD_H - 2, CARD_R - 1)
    ctx.clip()
    ig = cairo.LinearGradient(0, CARD_Y, 0, CARD_Y + CARD_H)
    ig.add_color_stop_rgba(0, *CARD, 0.55)
    ig.add_color_stop_rgba(1, *CARD, 0.75)
    ctx.set_source(ig)
    ctx.paint()
    # button halo inside card
    breath = 0.5 + 0.5 * math.sin(T * 2 * math.pi / 4)
    hg = cairo.RadialGradient(BTN_CX, BTN_CY, 0, BTN_CX, BTN_CY, 330)
    hg.add_color_stop_rgba(0, 1, 1, 1, 0.07 + 0.03 * breath)
    hg.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(hg)
    ctx.paint()
    ctx.reset_clip()
    rim_line(ctx, T)

    draw_button(ctx, **(state or {}))

    # card caption, like the gallery cards
    text(ctx, "Paper Plane", CARD_X + 44, CARD_Y + CARD_H - 74, "SemiBold", 32, WHITE)
    text(ctx, "Action feedback", CARD_X + 44, CARD_Y + CARD_H - 38, "Regular", 22, MUTED)
    text(ctx, "Tap to send", CARD_X + CARD_W - 44, CARD_Y + CARD_H - 38, "Regular", 22, MUTED, align="right")

    # header
    grid_icon(ctx, 72, 66, 34, 0.95)
    text(ctx, "UI Moments", 122, 93, "SemiBold", 30, WHITE)
    text(ctx, "@guanmo_ai", W - 72, 93, "Regular", 24, MUTED, align="right")

    # headline
    text(ctx, "One button. Four tiny details.", W / 2, 902, "Bold", 56, WHITE, align="center", tracking=-1.2)
    text(ctx, "Watch the paper plane, slowed down 4×", W / 2, 958, "Regular", 27, MUTED, align="center")
    surf2.flush()
    return surf2


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--frame":
        compose(float(sys.argv[2])).write_to_png(sys.argv[3])
    else:
        sys.exit("video render comes after the first frame is approved")
