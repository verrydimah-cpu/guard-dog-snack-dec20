#!/usr/bin/env python3
"""World's Worst Guard Dog: The Snack Heist.

A wordless comedy picture, drawn deterministically with nothing but the
Python standard library: a tiny software rasteriser (scanline polygon
fills, spline blobs, capsule limbs) renders the scene at 2x and box-
downsamples it to a 1024x1024 PNG written to /output/entry.png.

The gag: a big, dopey guard dog in a tilted guard cap proudly shoves
the cookie jar across the kitchen counter toward a tiny raccoon, who
sits in the lamplight hugging a stack of cookies with its cheeks
stuffed. No words anywhere; the faces and poses carry the joke.
"""

import math
import os
import struct
import sys
import zlib

S = 2                      # supersampling factor
W = H = 1024
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)


def C(hexstr):
    return bytes.fromhex(hexstr)


OUT = C("4a2f23")          # warm dark-brown outline used everywhere


# ---------------------------------------------------------------- raster
def hline(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW, x1)
    if x1 <= x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0) * 3] = col * (x1 - x0)


def hline_alpha(y, x0, x1, col, a):
    """Blend col over the buffer with alpha a (0..256)."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW, x1)
    ia = 256 - a
    r, g, b = col[0], col[1], col[2]
    i = (y * SW + x0) * 3
    for _ in range(x0, x1):
        buf[i] = (buf[i] * ia + r * a) >> 8
        buf[i + 1] = (buf[i + 1] * ia + g * a) >> 8
        buf[i + 2] = (buf[i + 2] * ia + b * a) >> 8
        i += 3


def fill_poly(pts, col, alpha=None):
    """Scanline even-odd fill; pts are supersampled coordinates."""
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(SH - 1, int(math.ceil(max(ys))))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) / (yy2 - yy1) * (x2 - x1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            a = int(xs[i] + 0.5)
            b = int(xs[i + 1] + 0.5)
            if alpha is None:
                hline(y, a, b, col)
            else:
                hline_alpha(y, a, b, col, alpha)


def poly(pts, col, alpha=None):
    fill_poly([(x * S, y * S) for x, y in pts], col, alpha)


def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=None):
    if n is None:
        n = max(16, min(72, int(max(rx, ry) * 1.1)))
    ca, sa = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    return pts


def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=None):
    poly(ellipse_pts(cx, cy, rx, ry, rot), col, alpha)


def circle(cx, cy, r, col, alpha=None):
    ellipse(cx, cy, r, r, col, 0.0, alpha)


def seg(p1, p2, w, col):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * w / 2, dx / length * w / 2
    poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
          (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], col)
    circle(p1[0], p1[1], w / 2, col)
    circle(p2[0], p2[1], w / 2, col)


def stroke(pts, w, col, closed=False):
    count = len(pts) if closed else len(pts) - 1
    for i in range(count):
        seg(pts[i], pts[(i + 1) % len(pts)], w, col)


def spline(pts, closed=True, per=8):
    """Catmull-Rom spline through pts."""
    out = []
    n = len(pts)
    idx = range(n) if closed else range(n - 1)
    for i in idx:
        if closed:
            p0, p1 = pts[(i - 1) % n], pts[i]
            p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        else:
            p0, p1 = pts[max(i - 1, 0)], pts[i]
            p2, p3 = pts[i + 1], pts[min(i + 2, n - 1)]
        for j in range(per):
            t = j / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    if not closed:
        out.append(pts[-1])
    return out


def blob(pts, col, ow=7, ocol=OUT, alpha=None):
    sp = spline(pts, True, 8)
    poly(sp, col, alpha)
    if ow:
        stroke(sp, ow, ocol, closed=True)


def oellipse(cx, cy, rx, ry, col, ow=7, rot=0.0, ocol=OUT):
    pts = ellipse_pts(cx, cy, rx, ry, rot, 56)
    poly(pts, col)
    if ow:
        stroke(pts, ow, ocol, closed=True)


def limb(pts, w, col, ow=7):
    """An outlined capsule along a spline: arms, legs, tails."""
    sp = spline(pts, False, 8)
    if ow:
        stroke(sp, w + 2 * ow, OUT)
    stroke(sp, w, col)


def rrect(x, y, w, h, r, col, ow=0, ocol=OUT):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(7):
            t = math.radians(a0 + i * 15)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    poly(pts, col)
    if ow:
        stroke(pts, ow, ocol, closed=True)


def rect(x, y, w, h, col, alpha=None):
    poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, alpha)


def arc_pts(cx, cy, r, a0, a1, n=24, ry=None):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + (ry or r) * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def heart(cx, cy, s, col):
    pts = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s, cy - y * s))
    poly(pts, col)
    stroke(pts, 4, OUT, closed=True)


def sparkle(cx, cy, r, col):
    pts = []
    for i in range(8):
        ang = math.pi / 4 * i - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    poly(pts, col)


def cookie(cx, cy, r, rot=0.0):
    oellipse(cx, cy, r, r * 0.94, C("c98a4b"), ow=5, rot=rot)
    chips = [(-0.42, -0.3), (0.1, -0.48), (0.45, -0.08),
             (-0.15, 0.08), (0.28, 0.38), (-0.45, 0.42), (0.02, 0.55)]
    ca, sa = math.cos(rot), math.sin(rot)
    for fx, fy in chips:
        ex, ey = fx * r, fy * r
        circle(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca,
               max(3.0, r * 0.13), C("6b4226"))


def crumbs(spots):
    for x, y, r in spots:
        circle(x, y, r, C("b57a3e"))


def paw_print(cx, cy, s, rot, col):
    ca, sa = math.cos(rot), math.sin(rot)

    def place(fx, fy, rx, ry):
        ex, ey = fx * s, fy * s
        ellipse(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca,
                rx * s, ry * s, col, rot)

    place(0, 0.25, 0.52, 0.42)
    for fx, fy in ((-0.62, -0.28), (-0.22, -0.52), (0.22, -0.52), (0.62, -0.28)):
        place(fx, fy, 0.2, 0.27)


# ---------------------------------------------------------------- scene
def draw():
    # ---- wall (warm vertical gradient) and floor
    top, bot = C("f9e8c9"), C("eed09e")
    for y in range(0, 884):
        t = y / 884
        col = bytes(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        hline(y * S, 0, SW, col)
        hline(y * S + 1, 0, SW, col)
    rect(0, 880, 1024, 144, C("cf9663"))
    for y in (922, 968):
        rect(0, y, 1024, 4, C("b57a4a"))
    for x, y in ((180, 880), (520, 880), (860, 880), (340, 926),
                 (700, 926), (120, 972), (470, 972), (810, 972)):
        rect(x, y, 4, 42, C("b57a4a"))
    rect(0, 862, 448, 18, C("e8cfa8"))            # baseboard

    # ---- night window, top left
    rrect(52, 48, 204, 224, 14, C("8a5a3b"), ow=6)
    rrect(68, 64, 172, 192, 8, C("22355e"))
    circle(196, 116, 30, C("f7e9b8"))
    circle(182, 106, 26, C("22355e"))             # crescent bite
    for x, y in ((96, 92), (128, 140), (92, 196), (150, 216), (216, 196),
                 (120, 238), (206, 150)):
        sparkle(x, y, 7, C("f7e9b8"))
    rect(148, 64, 10, 192, C("8a5a3b"))
    rect(68, 152, 172, 10, C("8a5a3b"))
    rrect(40, 268, 228, 16, 6, C("a06a42"), ow=5)

    # ---- tiled backsplash behind the counter
    rect(430, 392, 594, 198, C("b7d3c6"))
    for row in range(4):
        y = 392 + row * 50
        rect(430, y, 594, 4, C("9dbfab"))
        off = 42 if row % 2 else 0
        for x in range(430 + off, 1024, 84):
            rect(x, y, 4, 50, C("9dbfab"))

    # ---- hanging lamp and its cone of light over the counter
    rect(708, 0, 7, 96, C("4a2f23"))
    poly([(712, 150), (880, 592), (548, 592)], C("ffe9b0"), alpha=70)
    blob([(648, 150), (662, 98), (712, 84), (762, 98), (776, 150),
          (712, 162)], C("c94f42"), ow=6)
    circle(712, 152, 17, C("ffe9a8"))

    # ---- counter and cabinets
    rect(448, 616, 576, 264, C("2e7d74"))
    rect(448, 842, 576, 38, C("25665e"))
    for i in range(3):
        x = 472 + i * 186
        rrect(x, 640, 158, 182, 10, C("359184"), ow=5, ocol=C("25665e"))
        circle(x + 79, 664, 10, C("f2c14e"))
        stroke(ellipse_pts(x + 79, 664, 10, 10, 0, 24), 4, OUT, closed=True)
    poly([(424, 584), (1024, 584), (1024, 606), (424, 606)], C("fff3e0"))
    poly([(424, 606), (1024, 606), (1024, 622), (424, 622)], C("e8cfa8"))
    stroke([(424, 584), (1024, 584)], 6, OUT)
    stroke([(424, 584), (424, 622), (1024, 622)], 6, OUT)
    ellipse(716, 592, 210, 12, C("ffe9b0"), alpha=90)   # pool of light

    # shadows
    ellipse(305, 968, 215, 26, C("8a5a30"), alpha=110)
    ellipse(800, 594, 118, 13, C("8a5a30"), alpha=90)
    ellipse(650, 596, 82, 11, C("8a5a30"), alpha=90)

    # tiny raccoon paw prints sneaking along the counter
    for x, y, r in ((470, 598, -0.2), (516, 592, 0.25), (560, 599, -0.2)):
        paw_print(x, y, 13, r + math.pi / 2, C("c9a06a"))
    # dog paw prints on the floor
    for x, y in ((52, 1002), (118, 972), (96, 932)):
        paw_print(x, y, 17, 0.5, C("a8743f"))

    # ============================================================ the dog
    # wagging tail (behind the body) with motion arcs
    limb([(185, 765), (100, 695), (70, 595), (92, 515)], 56, C("e8a94e"))
    limb([(82, 548), (88, 528), (92, 515)], 46, C("fbe8c8"), ow=0)
    for r in (52, 82, 112):
        stroke(arc_pts(135, 555, r, 140, 215, 20), 7, C("b57a4a"))

    # hind legs and big feet
    limb([(255, 800), (248, 900)], 92, C("e8a94e"))
    limb([(385, 800), (398, 900)], 92, C("e8a94e"))
    oellipse(242, 954, 80, 31, C("e8a94e"), ow=7, rot=0.05)
    oellipse(420, 954, 80, 31, C("e8a94e"), ow=7, rot=-0.05)
    for fx in (196, 242, 288, 374, 420, 466):
        stroke([(fx, 938), (fx, 952)], 5, C("b57a2e"))
    for r in (30, 52):                            # happy foot-tap arcs
        stroke(arc_pts(492, 940, r, -55, 25, 16), 6, C("b57a4a"))

    # body and cream belly
    blob([(330, 468), (438, 522), (468, 672), (440, 838), (348, 900),
          (225, 892), (158, 812), (152, 648), (196, 528), (262, 472)],
         C("e8a94e"), ow=8)
    ellipse(322, 718, 104, 162, C("fbe8c8"), rot=0.04)

    # far arm, paw planted on hip in proud supervisor pose
    limb([(232, 592), (140, 674), (186, 758)], 62, C("d18a35"))
    oellipse(192, 762, 37, 33, C("d18a35"), ow=6, rot=0.4)
    for fx in (-14, 4, 22):
        stroke([(192 + fx, 742), (196 + fx, 760)], 5, C("9c6220"))

    # near arm stretched out, shoving the jar toward the raccoon
    limb([(428, 590), (512, 600), (578, 532)], 66, C("e8a94e"))

    # collar with a blank gold tag
    collar = spline([(252, 470), (330, 512), (418, 472)], False, 10)
    stroke(collar, 44, OUT)
    stroke(collar, 30, C("d64541"))
    oellipse(340, 530, 23, 23, C("f2c14e"), ow=6)
    circle(340, 530, 11, C("f7d98a"))

    # ============================================================ the jar
    # tilted toward the raccoon, lid flipped open, cookies escaping
    cx, cy, ang = 652, 500, math.radians(17)
    ca, sa = math.cos(ang), math.sin(ang)

    def jar_pt(fx, fy):
        return (cx + fx * ca - fy * sa, cy + fx * sa + fy * ca)

    body_pts = [jar_pt(-72, -78), jar_pt(72, -78), jar_pt(78, 60),
                jar_pt(58, 88), jar_pt(-58, 88), jar_pt(-78, 60)]
    poly(spline(body_pts, True, 6), C("d7edf2"))
    for fx, fy, r in ((-34, 42, 34), (30, 52, 36), (2, 6, 32), (-44, -6, 28)):
        x, y = jar_pt(fx, fy)
        cookie(x, y, r, ang)
    poly(spline(body_pts, True, 6), C("bfe3ee"), alpha=80)   # glass sheen
    stroke(spline(body_pts, True, 6), 7, OUT, closed=True)
    rim = [jar_pt(72 * math.cos(t), -80 + 15 * math.sin(t))
           for t in [2 * math.pi * i / 40 for i in range(40)]]
    poly(rim, C("9fc6d4"))
    stroke(rim, 6, OUT, closed=True)
    # lid flipped back on its hinge, still attached to the rim
    lx, ly = jar_pt(-84, -90)
    oellipse(lx, ly, 54, 15, C("d64541"), ow=6, rot=ang - 1.05)
    kx, ky = lx - 11, ly - 12
    circle(kx, ky, 11, C("f2c14e"))
    stroke(ellipse_pts(kx, ky, 11, 11, 0, 24), 4, OUT, closed=True)
    crumbs([(700, 452, 6), (742, 478, 5), (712, 500, 5), (770, 500, 6)])

    # dog's paw pressed on the jar, fingers splayed with effort
    oellipse(588, 524, 41, 35, C("e8a94e"), ow=7, rot=0.35)
    for fx, fy in ((-18, -20), (2, -28), (22, -18)):
        stroke([(588 + fx, 524 + fy), (594 + fx, 504 + fy)], 5, C("b57a2e"))

    # ======================================================== the raccoon
    # big striped tail curling up behind
    tail = spline([(858, 562), (948, 528), (968, 428), (926, 344),
                   (892, 326)], False, 10)
    stroke(tail, 88, OUT)
    bands = [C("8d99ae"), C("4a5568")]
    for i in range(len(tail) - 1):
        seg(tail[i], tail[i + 1], 74, bands[(i // 6) % 2])

    # ears, then head
    for ex, flip in ((742, -1), (858, 1)):
        blob([(ex - 34 * flip, 330), (ex - 26 * flip, 262),
              (ex + 30 * flip, 288), (ex + 36 * flip, 338)], C("6b7686"), ow=6)
        blob([(ex - 16 * flip, 318), (ex - 12 * flip, 284),
              (ex + 16 * flip, 300), (ex + 18 * flip, 326)], C("f2b8c6"), ow=0)

    # body, belly, feet
    blob([(800, 448), (872, 478), (894, 556), (852, 592), (748, 592),
          (706, 552), (728, 478)], C("8d99ae"), ow=7)
    ellipse(800, 540, 58, 50, C("e8ecf1"))
    oellipse(720, 586, 44, 18, C("4a5568"), ow=6, rot=0.28)
    oellipse(880, 586, 44, 18, C("4a5568"), ow=6, rot=-0.28)
    for fx in (700, 722, 878, 900):
        stroke([(fx, 574), (fx, 590)], 4, C("2f3644"))

    # head with the bandit mask
    blob([(800, 292), (866, 316), (884, 384), (850, 448), (800, 462),
          (750, 448), (716, 384), (734, 316)], C("9aa7ba"), ow=7)
    blob([(722, 356), (762, 332), (838, 332), (878, 356), (866, 402),
          (800, 416), (734, 402)], C("3f4756"), ow=0)
    # stuffed cheeks and snout
    circle(746, 430, 27, C("e8ecf1"))
    circle(854, 430, 27, C("e8ecf1"))
    ellipse(800, 424, 46, 34, C("e8ecf1"))
    oellipse(800, 408, 16, 12, C("2f3644"), ow=0)
    circle(795, 404, 4, C("ffffff"))
    # gleeful eyes, pupils slid toward the cookie stack
    for ex in (764, 836):
        oellipse(ex, 370, 18, 22, C("ffffff"), ow=4)
        circle(ex - 4, 378, 9, C("2f3644"))
        circle(ex - 7, 374, 3.5, C("ffffff"))
    # a cookie already in its mouth
    cookie(800, 456, 27, 0.3)

    # arms hugging the stack of cookies
    cookie(800, 552, 36, 0.2)
    cookie(784, 520, 33, -0.5)
    cookie(816, 492, 30, 0.7)
    limb([(736, 492), (752, 548), (792, 560)], 40, C("7c889c"))
    limb([(864, 492), (848, 548), (808, 560)], 40, C("7c889c"))
    oellipse(796, 562, 20, 16, C("4a5568"), ow=5)
    oellipse(806, 562, 20, 16, C("4a5568"), ow=5)

    # loot sack beside the raccoon, overflowing
    blob([(918, 512), (972, 512), (988, 566), (962, 592), (922, 592),
          (900, 562)], C("b08954"), ow=6)
    cookie(932, 506, 24, 0.4)
    cookie(962, 500, 21, -0.6)
    stroke(spline([(912, 526), (945, 540), (980, 526)], False, 8), 7,
           C("8a6a3e"))

    # spilled snacks and crumbs across the counter
    oellipse(700, 596, 34, 13, C("c98a4b"), ow=5)
    oellipse(908, 600, 30, 12, C("c98a4b"), ow=5)
    crumbs([(668, 600, 6), (736, 604, 5), (880, 606, 5), (640, 606, 5),
            (756, 596, 4), (560, 964, 6), (612, 986, 5), (520, 990, 5)])
    cookie(566, 952, 26, 0.9)                     # one got away, on the floor

    # cookies still flying out of the jar toward the raccoon
    cookie(692, 372, 29, 0.5)
    cookie(732, 410, 25, -0.4)
    for r in (42, 64):
        stroke(arc_pts(692, 372, r, 140, 215, 14), 6, C("b57a4a"))

    # ===================================================== the dog's head
    # far ear peeking out on the right
    blob([(438, 228), (492, 258), (498, 356), (462, 420), (430, 340)],
         C("c47a2e"), ow=7)
    # head
    blob([(335, 202), (438, 232), (480, 332), (452, 440), (362, 488),
          (256, 466), (200, 380), (212, 272), (262, 216)], C("e8a94e"), ow=8)
    # near floppy ear
    blob([(246, 222), (176, 258), (158, 396), (198, 480), (258, 436),
          (272, 306)], C("c47a2e"), ow=7)
    blob([(228, 282), (196, 320), (192, 408), (216, 442), (240, 380)],
         C("a86424"), ow=0)
    # muzzle, nose, huge grin, lolling tongue
    ellipse(424, 410, 94, 70, C("fbe8c8"), rot=-0.14)
    # wide open grin set into the muzzle, thin tooth strip, lolling tongue
    blob([(386, 428), (462, 416), (496, 442), (472, 486), (418, 492),
          (386, 462)], C("7a3b2e"), ow=6)
    blob([(398, 432), (456, 424), (480, 440), (450, 444), (408, 444)],
         C("ffffff"), ow=0)
    blob([(438, 480), (472, 478), (480, 540), (456, 572), (434, 544)],
         C("f28ba8"), ow=6)
    stroke(spline([(458, 494), (458, 530), (456, 558)], False, 6), 5,
           C("d96a8c"))
    stroke(spline([(392, 434), (368, 442), (356, 428)], False, 6), 6, OUT)
    oellipse(500, 380, 31, 24, C("4a2f23"), ow=0, rot=-0.2)
    ellipse(490, 371, 10, 6, C("ffffff"), rot=-0.4, alpha=200)
    stroke(spline([(486, 402), (478, 424), (486, 440)], False, 6), 6, OUT)
    # eyes locked proudly on the raccoon, brows up
    for ex, ey in ((298, 332), (396, 322)):
        oellipse(ex, ey, 27, 33, C("ffffff"), ow=6)
        circle(ex + 12, ey - 8, 13.5, C("3a2418"))
        circle(ex + 16, ey - 13, 5, C("ffffff"))
        stroke(arc_pts(ex, ey - 44, 31, 200, 340, 16, ry=17), 8, C("8a5a24"))
        stroke(arc_pts(ex, ey + 30, 24, 25, 155, 14, ry=11), 5, C("c47a2e"))
    ellipse(258, 414, 30, 19, C("f6a58a"), alpha=170)     # blush

    # guard cap, tilted at a jaunty angle, blank gold badge
    blob([(236, 264), (256, 182), (348, 146), (436, 178), (454, 252),
          (362, 220), (272, 240)], C("2b3a67"), ow=7)
    oellipse(456, 240, 80, 20, C("22304f"), ow=6, rot=0.16)
    oellipse(348, 194, 21, 21, C("f2c14e"), ow=5)
    circle(348, 194, 10, C("f7d98a"))
    stroke(spline([(252, 248), (348, 214), (448, 240)], False, 10), 8,
           C("1d2947"))

    # pride hearts and sparkles floating between the partners in crime
    heart(566, 292, 1.5, C("f28ba8"))
    heart(622, 222, 1.1, C("f6a5bc"))
    heart(896, 238, 1.2, C("f28ba8"))
    sparkle(540, 196, 20, C("f2c14e"))
    sparkle(660, 300, 15, C("f2c14e"))
    sparkle(940, 330, 16, C("f2c14e"))


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(W * H * 3)
    row = SW * 3
    for y in range(H):
        r0 = 2 * y * row
        r1 = r0 + row
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3] + 2) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4]
                          + buf[i1 + 1] + buf[i1 + 4] + 2) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5]
                          + buf[i1 + 2] + buf[i1 + 5] + 2) >> 2
            o += 3
    return out


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    size = write_png(path, downsample())
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
