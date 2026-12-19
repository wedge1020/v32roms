#!/usr/bin/env python3
"""FOUR ON THE FLOOR art generator, hand-drawn pass.
Run from the game folder:  python3 tools/make_art.py
Writes assets/sheet.png, assets/dancers.png, src/regions.lua, /tmp/art_preview2.png.
Everything is drawn with code at 4x (masks, seeded low-frequency wobble, brush-pen ink) and downsampled
with LANCZOS. No network, deterministic."""
import math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
S = 4
INK = (0x1B, 0x12, 0x30, 255)
CREAM = (0xFF, 0xF1, 0xD6, 255)
CORAL = (0xFF, 0x5A, 0x4A, 255)
MARI = (0xFF, 0xB6, 0x2E, 255)
MINT = (0x3F, 0xD6, 0xA6, 255)
COBALT = (0x3B, 0x6B, 0xFF, 255)
LBLUE = (0x7C, 0x9B, 0xFF, 255)
WHITE = (255, 255, 255, 255)
GL = (0xC8, 0xC8, 0xC8, 255)
GD = (0x50, 0x50, 0x50, 255)

FDIR = "/usr/share/fonts/truetype/google-fonts/ofl/"
F_ANTON = FDIR + "anton/Anton-Regular.ttf"
F_ARCH = FDIR + "archivoblack/ArchivoBlack-Regular.ttf"
F_COMIC = FDIR + "comicrelief/ComicRelief-Bold.ttf"
F_DM = FDIR + "dmsans/DMSans[opsz,wght].ttf"
F_FIRA = FDIR + "firasans/FiraSans-ExtraBold.ttf"
CAP = {F_ANTON: .86, F_ARCH: .69, F_COMIC: .70, F_FIRA: .69}


# ---------------------------------------------------------------- small geometry
def rot(v, a_deg):
    a = math.radians(a_deg)
    c, s = math.cos(a), math.sin(a)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)

def add(a, b): return (a[0] + b[0], a[1] + b[1])
def sub(a, b): return (a[0] - b[0], a[1] - b[1])
def mul(a, k): return (a[0] * k, a[1] * k)
def norm(a):
    l = math.hypot(*a) or 1.0
    return (a[0] / l, a[1] / l)
def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def lerpc(a, b, t): return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(4))
def mix(c, o, t): return lerpc(c, o, t)

def hull(pts):
    pts = sorted(set((round(x, 4), round(y, 4)) for x, y in pts))
    if len(pts) < 3: return pts
    def cr(o, a, b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]

def circ_pts(c, r, n=36, ry=None):
    ry = r if ry is None else ry
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]

def capsule(p0, r0, p1, r1):
    return hull(circ_pts(p0, r0) + circ_pts(p1, r1))

def ribbon(pts, widths):
    """polygon around a centre polyline with per-point half widths"""
    L, R = [], []
    n = len(pts)
    for i in range(n):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        d = norm(sub(b, a)); nn = (-d[1], d[0])
        L.append(add(pts[i], mul(nn, widths[i]))); R.append(sub(pts[i], mul(nn, widths[i])))
    return L + R[::-1]

def bez(p0, p1, p2, n=12):
    return [add(add(mul(p0, (1-t)**2), mul(p1, 2*t*(1-t))), mul(p2, t*t)) for t in [i/(n-1) for i in range(n)]]


# ---------------------------------------------------------------- fills
class Fill:
    """painterly fill: tone c1 -> c2 along `angle` (deg, 0 = toward +x, 90 = toward +y), optional streaks"""
    def __init__(self, c1, c2=None, angle=90, streak=0.0, seed=0, freq=0.35):
        self.c1, self.c2, self.angle, self.streak, self.seed, self.freq = c1, c2 or c1, angle, streak, seed, freq

def fill_image(f, size, box, bbox_m):
    """RGBA image of `size` (crop) for Fill f; bbox_m is the (x0,y0,x1,y1) of the shape inside the crop."""
    W, H = size
    if isinstance(f, tuple):
        return Image.new("RGBA", size, f)
    if f.c1 == f.c2 and f.streak == 0:
        return Image.new("RGBA", size, f.c1)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = math.radians(f.angle)
    ca, sa = math.cos(a), math.sin(a)
    cx = (bbox_m[0] + bbox_m[2]) / 2; cy = (bbox_m[1] + bbox_m[3]) / 2
    ext = (abs(bbox_m[2] - bbox_m[0]) * abs(ca) + abs(bbox_m[3] - bbox_m[1]) * abs(sa)) or 1
    t = ((xx - cx) * ca + (yy - cy) * sa) / ext + 0.5
    if f.streak:
        rng = np.random.RandomState(f.seed + 11)
        u = (-(xx - cx) * sa + (yy - cy) * ca) / S          # perpendicular, final px
        n = rng.randn(256).astype(np.float32)
        n = np.convolve(np.concatenate([n, n[:8]]), np.ones(5) / 5, mode="same")[:256]
        idx = (u * f.freq + 128)
        i0 = np.floor(idx).astype(int) % 256; fr = idx - np.floor(idx)
        nz = n[i0] * (1 - fr) + n[(i0 + 1) % 256] * fr
        t = t + nz * f.streak
    t = np.clip(t, 0, 1)[..., None]
    c1 = np.array(f.c1, np.float32); c2 = np.array(f.c2, np.float32)
    out = (c1 * (1 - t) + c2 * t)
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBA")


def over(img, col, mask, alpha=1.0):
    """composite colour (tuple or RGBA image) through L mask onto img (in place)"""
    if isinstance(col, tuple):
        layer = Image.new("RGBA", img.size, col)
    else:
        layer = col.copy()
    m = mask
    if alpha != 1.0:
        m = m.point(lambda v: int(v * alpha))
    if layer.mode == "RGBA":
        la = ImageChops.multiply(layer.getchannel("A"), m)
    else:
        la = m
    layer.putalpha(la)
    img.alpha_composite(layer)


def dil(mask, r, n=28):
    rr = r * S
    if rr < 0.5: return mask
    res = mask
    for k in range(n):
        a = 2 * math.pi * k / n
        res = ImageChops.lighter(res, ImageChops.offset(mask, int(round(rr * math.cos(a))), int(round(rr * math.sin(a)))))
    if rr > 6:
        for k in range(n // 2):
            a = 2 * math.pi * (k + .5) / (n // 2)
            res = ImageChops.lighter(res, ImageChops.offset(mask, int(round(rr * .6 * math.cos(a))), int(round(rr * .6 * math.sin(a)))))
    return res

def erode(mask, r):
    return ImageChops.invert(dil(ImageChops.invert(mask), r))

def smooth_thresh(m, sigma, t=127):
    return m.filter(ImageFilter.GaussianBlur(sigma)).point(lambda v: 255 if v > t else 0)


def smooth_field(w, h, wl, seed, amp):
    rng = np.random.RandomState(seed)
    gw = int(w / wl) + 4; gh = int(h / wl) + 4
    g = rng.randn(gh, gw).astype(np.float32)
    im = Image.fromarray(g, "F").resize((w + 2 * int(wl), h + 2 * int(wl)), Image.BICUBIC)
    a = np.asarray(im)[int(wl):int(wl) + h, int(wl):int(wl) + w]
    a = a / (a.std() + 1e-6)
    return (a * amp).astype(np.float32)


# ---------------------------------------------------------------- canvas
class Cv:
    def __init__(self, w, h, seed=1, amp=1.0, wl=16.0, bg=None):
        self.w, self.h = w, h
        self.W, self.H = w * S, h * S
        self.im = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        self.seed = seed
        self.amp = amp
        # low-frequency wobble (std = amp px) + a tiny high-frequency tremor
        self.fx = smooth_field(self.W, self.H, wl * S, seed * 7 + 1, amp * S) + smooth_field(self.W, self.H, 5 * S, seed * 7 + 3, 0.12 * S)
        self.fy = smooth_field(self.W, self.H, wl * S, seed * 7 + 2, amp * S) + smooth_field(self.W, self.H, 5 * S, seed * 7 + 4, 0.12 * S)
        self.gate = smooth_field(self.W, self.H, 11 * S, seed * 7 + 5, 1.0)
        self.d_ = None

    # ---- masks
    def mpoly(self, polys):
        m = Image.new("L", (self.W, self.H), 0)
        d = ImageDraw.Draw(m)
        for pts in polys:
            d.polygon([(x * S, y * S) for x, y in pts], fill=255)
        return m

    def mstroke(self, pts, w, closed=False, taper=0.0, press=None):
        """brush stroke mask. width w (final px); taper 0..1 thins the ends; press = amplitude of width variation"""
        m = Image.new("L", (self.W, self.H), 0)
        d = ImageDraw.Draw(m)
        P = pts + ([pts[0]] if closed else [])
        # resample
        seg = []
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.6))
            for k in range(n): seg.append(lerp(a, b, k / n))
        seg.append(P[-1])
        N = len(seg)
        rng = np.random.RandomState(self.seed * 13 + int(w * 10) + N)
        wob = np.convolve(rng.randn(N + 12), np.ones(9) / 9, mode="same")[6:6 + N] * (1.0 if press is None else press)
        for i, (x, y) in enumerate(seg):
            t = i / max(1, N - 1)
            tp = 1.0 if (taper == 0 or closed) else (1 - taper) + taper * math.sin(math.pi * t) ** 0.6
            r = max(0.25, w / 2 * tp * (1 + 0.18 * wob[i]))
            d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=255)
        return m

    def mcirc(self, c, r, ry=None):
        return self.mpoly([circ_pts(c, r, 56, ry)])

    # ---- core painter
    def prep(self, m, wob=1.0, rnd=0.8, margin=0.0):
        box = m.getbbox()
        if box is None: return None
        mg = int((margin + 2.8 * wob * self.amp + rnd + 3) * S)
        box = (max(0, box[0] - mg), max(0, box[1] - mg), min(self.W, box[2] + mg), min(self.H, box[3] + mg))
        mc = m.crop(box)
        if rnd > 0:
            mc = smooth_thresh(mc, rnd * S)
        if wob > 0:
            a = np.asarray(mc)
            h, w = a.shape
            yy, xx = np.mgrid[0:h, 0:w]
            sx = np.clip((xx + self.fx[box[1]:box[3], box[0]:box[2]] * wob + 0.5).astype(np.int32), 0, w - 1)
            sy = np.clip((yy + self.fy[box[1]:box[3], box[0]:box[2]] * wob + 0.5).astype(np.int32), 0, h - 1)
            mc = Image.fromarray(a[sy, sx], "L")
        return box, mc

    def paint(self, m, fill, ow=2.5, wob=1.0, rnd=0.8, ink=INK, reg=(0.55, 0.45), thick=1.0, alpha=1.0):
        r = self.prep(m, wob, rnd, ow)
        if r is None: return None
        box, mc = r
        region = self.im.crop(box)
        bb = mc.getbbox() or (0, 0, 1, 1)
        if ow > 0:
            base = dil(mc, ow * 0.82 * thick)
            fat = dil(mc, ow * 1.32 * thick)
            gate = np.asarray(self.gate[box[1]:box[3], box[0]:box[2]])
            gm = Image.fromarray(((gate > 0.15) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(S * 1.5))
            fat = ImageChops.multiply(fat, gm)
            pen = ImageChops.offset(dil(mc, ow * 0.9 * thick), int(S * 0.5), int(S * 0.6))
            inkm = ImageChops.lighter(ImageChops.lighter(base, fat), pen)
            inkm = smooth_thresh(inkm, S * 0.8)
            over(region, ink, inkm)
        fm = ImageChops.offset(mc, int(round(reg[0] * S)), int(round(reg[1] * S))) if reg else mc
        if reg and ow > 0:
            fm = ImageChops.lighter(fm, erode(mc, 1.0))     # fill never leaves a hole in the middle
        fi = fill if isinstance(fill, Image.Image) and fill.size == (self.W, self.H) and False else None
        if isinstance(fill, Image.Image):
            fimg = fill.crop(box)
        else:
            fimg = fill_image(fill, mc.size, box, bb)
        over(region, fimg, fm, alpha)
        self.im.paste(region, box)
        return box, mc

    # ---- conveniences (shape-level)
    def poly(self, pts, fill, ow=2.5, **k): return self.paint(self.mpoly([pts]), fill, ow, **k)
    def group(self, polys, fill, ow=2.5, **k): return self.paint(self.mpoly(polys), fill, ow, **k)
    def circle(self, c, r, fill, ow=2.5, ry=None, **k): return self.paint(self.mcirc(c, r, ry), fill, ow, **k)
    def line(self, pts, w, col, taper=0.0, closed=False, ow=0, wob=0.6, **k):
        return self.paint(self.mstroke(pts, w, closed, taper), col, ow, wob=wob, rnd=0.2, reg=None, **k)
    def stroke(self, pts, w, col, closed=False, **k):
        return self.line(pts, w, col, closed=closed, **k)
    def rect(self, x0, y0, x1, y1, fill, ow=0, **k):
        return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, ow, **k)
    def dot(self, c, r, col, **k):
        return self.paint(self.mcirc(c, r), col, 0, wob=0.4, rnd=0.2, reg=None, **k)

    def out(self, size=None):
        return self.im.resize(size or (self.w, self.h), Image.LANCZOS)


def crop_alpha(img, margin=1):
    a = np.asarray(img.getchannel("A")) > 8
    ys, xs = np.where(a)
    x0, x1, y0, y1 = max(0, xs.min() - margin), min(img.width, xs.max() + 1 + margin), max(0, ys.min() - margin), min(img.height, ys.max() + 1 + margin)
    return img.crop((x0, y0, x1, y1)), (x0, y0)


# ---------------------------------------------------------------- text
_fc = {}
def font(path, size, var=None):
    k = (path, size, var)
    if k not in _fc:
        f = ImageFont.truetype(path, size)
        if var: f.set_variation_by_axes(list(var))
        _fc[k] = f
    return _fc[k]

def text_mask(cv, txt, path, cap, center=None, left=None, base=None, spacing=0.0, seed=0, rotj=3.0, bounce=1.2,
              hscale=1.0, var=None, slant=0.0, width=None):
    """mask of hand-lettered text: each letter slightly rotated and bounced. Positions in final px."""
    size = max(6, int(round(cap / CAP[path] * S)))
    f = font(path, size, var)
    rng = random.Random(seed * 31 + len(txt))
    adv = []
    for ch in txt:
        adv.append(f.getlength(ch) * hscale + spacing * S)
    total = sum(adv) - spacing * S
    if width is not None and total > 0:
        k = width * S / total
        adv = [a * k for a in adv]; total *= k
        hs = hscale * k
    else:
        hs = hscale
    m = Image.new("L", (cv.W, cv.H), 0)
    if center is not None:
        x = center[0] * S - total / 2
        by = center[1] * S + cap * S / 2 if base is None else base * S
    else:
        x = left[0] * S
        by = left[1] * S if base is None else base * S
    if base is not None and center is not None:
        by = base * S
    for ch, a in zip(txt, adv):
        if ch != " ":
            pad = size
            g = Image.new("L", (int(size * 2.2), int(size * 2.2)), 0)
            gd = ImageDraw.Draw(g)
            gx, gy = int(size * 0.5), int(size * 1.5)
            gd.text((gx, gy), ch, font=f, fill=255, anchor="ls")
            if hs != 1.0:
                g = g.resize((int(g.width * hs), g.height), Image.BICUBIC); gx = int(gx * hs)
            ang = rng.uniform(-rotj, rotj)
            if slant:
                g = g.transform(g.size, Image.AFFINE, (1, slant, -slant * gy, 0, 1, 0), Image.BICUBIC)
            gr = g.rotate(ang, resample=Image.BICUBIC, center=(gx + a / 2 / 1, gy), expand=False)
            dy = rng.uniform(-bounce, bounce) * S
            m.paste(255, (int(x - gx), int(by - gy + dy)), gr)
        x += a
    return m, total / S


def font_cell(path, size, ch, var=None):
    f = font(path, size, var)
    return f, f.getlength(ch)
# ================================================================ SPRITES
SPR = []   # [group, image, hotspot]
def addspr(group, img, hot=None):
    if hot is None: hot = (img.width // 2, img.height // 2)
    SPR.append([group, img, hot])

def overlay_streak(cv, res, pts, w, col, alpha, blur=1.4, taper=0.8):
    box, mc = res
    m = cv.mstroke(pts, w, taper=taper).crop(box)
    m = m.filter(ImageFilter.GaussianBlur(S * blur))
    m = ImageChops.multiply(m, mc)
    region = cv.im.crop(box)
    over(region, col, m, alpha)
    cv.im.paste(region, box)

# ---------------------------------------------------------------- arrows
ARROW_PTS = [(24, 3.8), (44.4, 27), (34, 27), (34, 44.2), (14, 44.2), (14, 27), (3.6, 27)]
ADIR = {0: 270, 1: 180, 2: 0, 3: 90}          # rotation (deg clockwise) of the "up" drawing
TIPANG = {0: 180, 1: 90, 2: -90, 3: 0}         # fill gradient direction toward the tip
ACOL = [(CORAL, (0xD8, 0x36, 0x32, 255), (0xFF, 0x9A, 0x82, 255)),
        (COBALT, (0x26, 0x46, 0xCC, 255), (0x82, 0xA4, 0xFF, 255)),
        (MARI, (0xE8, 0x8A, 0x0C, 255), (0xFF, 0xD8, 0x78, 255)),
        (MINT, (0x1C, 0xA6, 0x7E, 255), (0x92, 0xF5, 0xD6, 255))]

def arrow_pts(d, scale=1.0, c=(24, 24)):
    return [add(c, rot(mul(sub(p, (24, 24)), scale), ADIR[d])) for p in ARROW_PTS]

def make_arrow(ci, d):
    base, deep, light = ACOL[ci]
    cv = Cv(48, 48, seed=20 + ci * 4 + d, amp=0.55, wl=12)
    pts = arrow_pts(d)
    res = cv.poly(pts, Fill(deep, light, TIPANG[d], streak=0.10, seed=ci * 4 + d, freq=0.5), ow=2.5, rnd=1.7, wob=0.7)
    ax = rot((0, -1), ADIR[d])
    c = (24, 24)
    p0 = add(c, add(mul(ax, -2), mul((-ax[1], ax[0]), -5)))
    p1 = add(c, add(mul(ax, 15), mul((-ax[1], ax[0]), -3)))
    overlay_streak(cv, res, [p0, lerp(p0, p1, .5), p1], 4.5, (255, 255, 255, 255), 0.24)
    return cv.out()

for ci in range(4):
    for d in range(4):
        addspr("ARROW", make_arrow(ci, d))

def make_recep(d, white=False):
    cv = Cv(48, 48, seed=60 + d, amp=0.55, wl=12)
    pts = arrow_pts(d, 0.97)
    m = cv.mpoly([pts])
    box, mc = cv.prep(m, 0.7, 1.7)
    region = cv.im.crop(box)
    if white:
        over(region, WHITE, dil(mc, 1.5))
        cv.im.paste(region, box)
        return cv.out()
    outer = dil(mc, 2.6)
    cream = dil(mc, 1.5)
    mid = erode(mc, 1.5)
    inner = erode(mc, 2.5)
    over(region, INK, outer)
    over(region, CREAM, cream)
    over(region, INK, mid)
    over(region, INK, inner, 150 / 255)
    # the interior: translucent only (replace ink strip by translucent fill)
    cv.im.paste(region, box)
    # hand-inked: re-stroke the cream line unevenly
    return cv.out()

# the interior of RECEP should be translucent (alpha 150), not opaque: rebuild with direct alpha handling
def make_recep2(d):
    cv = Cv(48, 48, seed=60 + d, amp=0.55, wl=12)
    pts = arrow_pts(d, 0.97)
    box, mc = cv.prep(cv.mpoly([pts]), 0.7, 1.7)
    outer = dil(mc, 2.6); cream = dil(mc, 1.5); mid = erode(mc, 1.5); inner = erode(mc, 2.6)
    a = np.zeros((box[3] - box[1], box[2] - box[0], 4), np.uint8)
    def setc(mask, col, al=255):
        mm = np.asarray(mask) > 127
        a[mm] = (col[0], col[1], col[2], al)
    setc(outer, INK); setc(cream, CREAM); setc(mid, INK, 255)
    setc(inner, INK, 150)
    # thin ink edge inside the cream line, then translucent
    cv.im.paste(Image.fromarray(a, "RGBA"), box)
    return cv.out()

for d in range(4): addspr("RECEP", make_recep2(d))
for d in range(4): addspr("RECEPW", make_recep(d, True))
# ---------------------------------------------------------------- burst
def make_burst():
    rnd = random.Random(7)
    cv = Cv(80, 80, seed=31, amp=0.6, wl=14)
    c = (40, 40); n = 16
    pts = []
    for i in range(2 * n):
        a = math.pi * i / n + 0.05
        r = (38.0 if i % 2 == 0 else 25.0)
        if i % 2 == 0: r -= rnd.choice((0, 0, 3, 5))
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    m = cv.mpoly([pts])
    ImageDraw.Draw(m).ellipse([(40-16)*S, (40-16)*S, (40+16)*S, (40+16)*S], fill=0)
    ImageDraw.Draw(m).ellipse([(40-11)*S, (40-11)*S, (40+11)*S, (40+11)*S], fill=255)
    ImageDraw.Draw(m).ellipse([(40-6.5)*S, (40-6.5)*S, (40+6.5)*S, (40+6.5)*S], fill=0)
    d = ImageDraw.Draw(m)
    for i in range(n):
        a = math.pi * (2 * i + 1) / n + 0.05
        x, y = c[0] + 31.5 * math.cos(a), c[1] + 31.5 * math.sin(a)
        d.ellipse([(x-1.7)*S, (y-1.7)*S, (x+1.7)*S, (y+1.7)*S], fill=255)
    cv.paint(m, WHITE, 0, wob=0.8, rnd=0.7, reg=None)
    return cv.out()
addspr("BURST", make_burst())

# ---------------------------------------------------------------- hold strips (uniform in y; painterly cross-section)
def hold_profile(xf, seed=3):
    """returns (is_ink amount, rgb) for the interior at x position xf in 0..36 (final px)"""
    u = (xf - 18) / 15.0
    edge = min(1.0, abs(u)) ** 2
    g = 255 - 46 * edge
    # soft painterly tone bands
    g -= 7 * math.sin(xf * 0.9 + seed) + 5 * math.sin(xf * 2.3 + 1.7)
    return max(150, min(255, g))

def make_hold(cap):
    w, h = 36, (18 if cap else 8)
    sub = 4
    out = np.zeros((h * sub, w * sub, 4), np.float32)
    rng = np.random.RandomState(5)
    wn = np.convolve(rng.randn(h * sub + 8), np.ones(7) / 7, mode="same")[4:4 + h * sub]
    for sy in range(h * sub):
        yf = (sy + 0.5) / sub
        if cap:
            hw = 18.0 * math.sqrt(max(0.0, 1 - (yf / 18.0) ** 2))
            hw *= 1 + 0.035 * wn[sy] * (yf / 18.0)
        else:
            hw = 18.0
        for sx in range(w * sub):
            xf = (sx + 0.5) / sub
            d = hw - abs(xf - 18)
            if d <= 0: continue
            if d < 3.0 * (1 if not cap else (0.35 + 0.65 * min(1, hw / 6))) + (0.15 * math.sin(yf * 2.1) if cap else 0):
                out[sy, sx] = (0x1B, 0x12, 0x30, 255)
            else:
                if cap:
                    u = (xf - 18) / max(0.5, hw - 3.0)
                    xe = 18 + u * 15.0
                else:
                    xe = xf
                g = hold_profile(xe)
                out[sy, sx] = (g, g, min(255, g + 2), 255)
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
    # premultiplied-safe downsample
    a = out[..., 3:4] / 255.0
    pm = out[..., :3] * a
    bs = pm.reshape(h, sub, w, sub, 3).sum((1, 3)); asum = a.reshape(h, sub, w, sub, 1).sum((1, 3))
    rgb = np.where(asum > 0, bs / np.maximum(asum, 1e-6), 0)
    res = np.concatenate([rgb, asum / (sub * sub) * 255], -1)
    return Image.fromarray(np.clip(res + 0.5, 0, 255).astype(np.uint8), "RGBA")
addspr("HOLDBODY", make_hold(False), (0, 0))
addspr("HOLDCAP", make_hold(True), (0, 0))

# ---------------------------------------------------------------- judge / combo / bignum / banner
def shade(col, k=0.22): return mix(col, INK, k)

def word_sprite(txt, path, cap, col, ow, seed, spacing=0.6, maxw=190, w_=None, h_=None, rotj=2.6, bounce=1.0, rnd=0.9, col2=None):
    W = int(len(txt) * cap * 1.2 + 40) if w_ is None else w_
    H = int(cap * 2.2 + 30) if h_ is None else h_
    cv = Cv(W, H, seed=seed, amp=0.7, wl=14)
    m, tw = text_mask(cv, txt, path, cap, center=(W / 2, H / 2), spacing=spacing, seed=seed, rotj=rotj, bounce=bounce)
    cv.paint(m, Fill(col, col2 or shade(col, .2), 90, streak=0.05, seed=seed), ow=ow, rnd=rnd, wob=0.9)
    img, _ = crop_alpha(cv.out(), 1)
    if img.width > maxw:
        img = img.resize((maxw, img.height), Image.LANCZOS)
    return img

JUDGE = [("FLAWLESS", CREAM), ("PERFECT", MARI), ("GREAT", MINT), ("GOOD", LBLUE), ("MISS", CORAL), ("HELD", CREAM), ("DROPPED", CORAL)]
for i, (word, col) in enumerate(JUDGE):
    addspr("JUDGE", word_sprite(word, F_ARCH, 19.5, col, 3, 40 + i, spacing=0.5))
addspr("COMBO", word_sprite("COMBO", F_ARCH, 10.8, CREAM, 2, 50, spacing=0.9, rotj=2, bounce=0.5))

for i, dg in enumerate("0123456789"):
    cv = Cv(30, 40, seed=60 + i, amp=0.45, wl=12)
    m, _ = text_mask(cv, dg, F_ANTON, 30, center=(15, 20), seed=i, rotj=1.5, bounce=0.4)
    cv.paint(m, Fill(WHITE, (0xD8, 0xD8, 0xD8, 255), 90), ow=2.6, rnd=0.7, wob=0.7)
    addspr("BIGNUM", cv.out())

BAN = [("READY?", CREAM, COBALT), ("HIT THE FLOOR", MARI, CORAL), ("STAGE CLEAR", CREAM, MINT),
       ("FULL COMBO", MARI, CORAL), ("STAGE FAILED", CORAL, COBALT)]
for i, (word, col, bk) in enumerate(BAN):
    W, H = int(len(word) * 24 + 40), 84
    cv = Cv(W, H, seed=70 + i, amp=0.9, wl=18)
    m, tw = text_mask(cv, word, F_ANTON, 36, center=(W / 2 - 2, H / 2 - 2), spacing=1.4, seed=i, rotj=2.4, bounce=1.6)
    m2 = ImageChops.offset(m, int(4.5 * S), int(5 * S))
    cv.paint(m2, Fill(bk, shade(bk, .25), 90), ow=3, rnd=0.8, wob=1.0)
    cv.paint(m, Fill(col, shade(col, .18), 90, streak=0.05, seed=i), ow=3, rnd=0.8, wob=1.0)
    img, _ = crop_alpha(cv.out(), 1)
    addspr("BANNER", img)

# ---------------------------------------------------------------- grades
GR = [("S+", MARI, INK), ("S", CORAL, CREAM), ("A", MINT, INK), ("B", COBALT, CREAM), ("C", CREAM, COBALT), ("D", LBLUE, INK), ("F", INK, CORAL)]
for gi, (g, badge, lc) in enumerate(GR):
    cv = Cv(72, 72, seed=80 + gi, amp=0.8, wl=16)
    c = (36, 36)
    cv.circle(c, 32.2, Fill(mix(badge, WHITE, .12), mix(badge, INK, .14), 60, streak=0.04, seed=gi), ow=3.0, wob=0.55)
    cv.line(circ_pts(c, 26.5, 40), 1.6, (INK if badge != INK else CREAM), closed=True, wob=0.8)
    cv.line(circ_pts(c, 23.0, 40), 1.0, (CREAM if badge != CREAM else COBALT), closed=True, wob=0.8)
    cap = 26 if len(g) == 1 else 19
    m, _ = text_mask(cv, g, F_ARCH, cap, center=(36, 36), seed=gi, rotj=2, bounce=0.5, spacing=0)
    cv.paint(m, Fill(lc, shade(lc, .18) if lc != INK else lc, 90), ow=2.2, ink=(INK if lc != INK else CREAM), rnd=0.8, wob=0.7)
    addspr("GRADE", cv.out())

# ---------------------------------------------------------------- logo
def make_logo():
    W, H = 380, 150
    cv = Cv(W, H, seed=90, amp=1.0, wl=20)
    def tile(x, y, col, d):
        m = cv.mpoly([[(x + 3, y + 3), (x + 51, y + 3), (x + 51, y + 51), (x + 3, y + 51)]])
        cv.paint(m, Fill(mix(col, WHITE, .1), mix(col, INK, .15), 60), ow=3, rnd=5, wob=0.9)
        a = arrow_pts(d, 0.62, (x + 27, y + 27))
        cv.poly(a, CREAM, ow=1.8, rnd=1.0, wob=0.5)
    tile(2, 14, COBALT, 0); tile(2, 82, MINT, 1)
    tile(324, 14, MARI, 2); tile(324, 82, CORAL, 3)
    tw = 246
    for word, y, col, sp, sd in (("FOUR", 34, CREAM, 6, 1), ("FLOOR", 114, MARI, 1.5, 2)):
        m, _ = text_mask(cv, word, F_ARCH, 42, center=(W / 2, y), spacing=sp, seed=sd, rotj=2.6, bounce=1.6, width=tw)
        ex = Image.new("L", m.size, 0)
        for k in range(2, int(7 * S), 3):
            ex = ImageChops.lighter(ex, ImageChops.offset(m, int(k * 0.9), int(k * 0.9)))
        cv.paint(ex, Fill(CORAL, shade(CORAL, .25), 45), ow=3, rnd=0.9, wob=1.0)
        cv.paint(m, Fill(col, mix(col, CORAL if col == CREAM else (0xE8, 0x8A, 0x0C, 255), .28), 90, streak=0.04, seed=sd), ow=3.4, rnd=0.9, wob=1.0)
    # band
    band = cv.mpoly([[(72, 64), (308, 63), (309, 87), (71, 88)]])
    cv.paint(band, INK, 0, rnd=3, wob=1.0)
    m, _ = text_mask(cv, "ON THE", F_ARCH, 10.5, center=(190, 75.5), spacing=2.4, seed=5, rotj=3, bounce=0.8)
    cv.paint(m, CREAM, 0, rnd=0.5, wob=0.5)
    for sx in (86, 294):
        cv.poly([(sx, 69), (sx + 1.8, 73.6), (sx + 6, 75.5), (sx + 1.8, 77.4), (sx, 82), (sx - 1.8, 77.4), (sx - 6, 75.5), (sx - 1.8, 73.6)], MARI, ow=0, rnd=0.3, wob=0.3)
    return cv.out()
addspr("LOGO", make_logo())

# ---------------------------------------------------------------- floor
def make_floor():
    W, H = 640, 100
    yh, f = -80.0, 180.0
    zs = [1.0 + k * 0.25 for k in range(6)]
    ys = [yh + f / z for z in zs]
    vx = 320.0
    rng = random.Random(11)
    jit = {}
    def V(i, j):
        if (i, j) not in jit:
            jit[(i, j)] = (rng.uniform(-1.6, 1.6) * (1.3 - i * .15), rng.uniform(-1.1, 1.1) * (1.0 - i * .12))
        p = (vx + j * 80 / zs[i], ys[i])
        return (p[0] + jit[(i, j)][0], p[1] + jit[(i, j)][1])
    cvs = [Cv(W, H, seed=100, amp=1.1, wl=34), Cv(W, H, seed=100, amp=1.1, wl=34)]
    ms = []
    gaps = {}
    for par in (0, 1):
        m = Image.new("L", (W * S, H * S), 0)
        d = ImageDraw.Draw(m)
        for i in range(5):
            for j in range(-9, 9):
                if (i + j) % 2 != par: continue
                q = [V(i, j), V(i, j + 1), V(i + 1, j + 1), V(i + 1, j)]
                cx = sum(p[0] for p in q) / 4; cy = sum(p[1] for p in q) / 4
                r2 = random.Random(i * 31 + j * 7 + 3)
                ins = r2.uniform(0.55, 1.15)
                q = [(x + (cx - x) * ins / max(2, math.hypot(cx - x, cy - y)) * 1.0, y + (cy - y) * ins / max(2, math.hypot(cx - x, cy - y))) for x, y in q]
                d.polygon([(x * S, y * S) for x, y in q], fill=255)
        ms.append(m)
    out = []
    for par in (0, 1):
        cv = cvs[par]
        box, mc = cv.prep(ms[par], 1.0, 0.45)
        full = Image.new("L", (W * S, H * S), 0)
        full.paste(mc, box[:2])
        img = Image.new("RGBA", full.size, WHITE)
        img.putalpha(full)
        out.append(img.resize((W, H), Image.LANCZOS))
    return out
FL = make_floor()
addspr("FLOOR", FL[0], (0, 0)); addspr("FLOOR", FL[1], (0, 0))

# ---------------------------------------------------------------- ball
def make_ball():
    W = 96
    cv = Cv(W, W, seed=110, amp=0.6, wl=16)
    N = W * S
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float64)
    xx = xx + cv.fx * 0.8; yy = yy + cv.fy * 0.8
    cx, cy, R = 48 * S, 53 * S, 40 * S
    x = (xx - cx) / R; y = (yy - cy) / R
    r2 = x * x + y * y
    inside = r2 <= 1.0
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    lat = np.arcsin(np.clip(y, -1, 1)); lon = np.arctan2(x, z)
    nl, nn = 9, 16
    fl = (lat / (math.pi / 2) + 1) / 2 * nl; fo = (lon / math.pi + 1) / 2 * nn
    il = np.floor(fl).astype(int); io = np.floor(fo).astype(int)
    tab = np.random.RandomState(5).rand(nl + 2, nn + 2)
    lit = np.clip(0.5 - 0.55 * x - 0.55 * y + 0.35 * z, 0, 1)
    v = lit * 0.75 + tab[il.clip(0, nl), io.clip(0, nn)] * 0.45
    levels = np.array([0x60, 0x90, 0xB8, 0xDE, 0xFF])
    grey = levels[np.clip((v * 5).astype(int), 0, 4)].astype(np.uint8)
    fr_l = fl - np.floor(fl); fr_o = fo - np.floor(fo)
    line = (fr_l < .07) | (fr_l > .93) | (fr_o < .07) | (fr_o > .93)
    rgba = np.zeros((N, N, 4), np.uint8)
    rgba[..., 0] = grey; rgba[..., 1] = grey; rgba[..., 2] = grey; rgba[..., 3] = 255
    rgba[line] = (0x50, 0x50, 0x50, 255)
    rgba[~inside] = 0
    tex = Image.fromarray(rgba, "RGBA")
    cv.line([(48, 12), (48, 3)], 3.2, INK)
    cv.circle((48, 4), 3.4, (0, 0, 0, 0), ow=0) if False else None
    cv.line(circ_pts((48, 5.2), 3.0, 14), 1.8, INK, closed=True)
    m = cv.mcirc((48, 53), 40)
    cv.paint(m, tex, ow=2.8, rnd=0.5, wob=0.6)
    for gx, gy, gr in ((33, 38, 5), (60, 66, 3)):
        cv.poly([(gx, gy - gr), (gx + gr * .3, gy - gr * .3), (gx + gr, gy), (gx + gr * .3, gy + gr * .3), (gx, gy + gr), (gx - gr * .3, gy + gr * .3), (gx - gr, gy), (gx - gr * .3, gy - gr * .3)], WHITE, ow=0, rnd=0.2, wob=0.2)
    return cv.out()
addspr("BALL", make_ball())

# ---------------------------------------------------------------- wedge
def make_wedge():
    W, H = 440, 64
    cv = Cv(W, H, seed=120, amp=1.2, wl=60)
    m = cv.mpoly([[(0, 31), (0, 33), (W, H), (W, 0)]])
    box, mc = cv.prep(m, 1.0, 0.8)
    full = Image.new("L", (W * S, H * S), 0); full.paste(mc, box[:2])
    img = Image.new("RGBA", full.size, WHITE); img.putalpha(full)
    return img.resize((W, H), Image.LANCZOS)
addspr("WEDGE", make_wedge(), (0, 32))

# ---------------------------------------------------------------- small whites
def white_sprite(w, h, seed, fn, amp=0.35):
    cv = Cv(w, h, seed=seed, amp=amp, wl=8)
    m = fn(cv)
    cv.paint(m, WHITE, 0, wob=1.0, rnd=0.5, reg=None)
    return cv.out()

addspr("DOT", white_sprite(24, 24, 130, lambda cv: cv.mcirc((12, 12), 10.8)))
def star_m(cv):
    pts = [(12 + 11.5 * math.cos(2 * math.pi * i / 64) ** 3, 12 + 11.5 * math.sin(2 * math.pi * i / 64) ** 3) for i in range(64)]
    return cv.mpoly([pts])
addspr("STAR", white_sprite(24, 24, 131, star_m))
def note_m(cv):
    head = [add((8.2, 18.2), rot((5.8 * math.cos(2 * math.pi * i / 48), 4.2 * math.sin(2 * math.pi * i / 48)), -22)) for i in range(48)]
    stem = [(12.0, 3.0), (14.8, 3.0), (14.8, 18.6), (12.0, 18.6)]
    flag = bez((14.4, 3.0), (20.5, 6.5), (19.5, 13.5)) + bez((19.5, 13.5), (17.5, 9.5), (14.4, 9.0))
    return cv.mpoly([head, stem, flag])
addspr("NOTE", white_sprite(24, 24, 132, note_m))
def ring_m(cv):
    m = cv.mcirc((48, 48), 46.8)
    ImageDraw.Draw(m).ellipse([(48-40.8)*S, (48-40.8)*S, (48+40.8)*S, (48+40.8)*S], fill=0)
    return m
addspr("RING", white_sprite(96, 96, 133, ring_m, 0.8))
def shoe_m(cv):
    up = [(1.5, 1.5), (7, 1.5), (7.6, 5), (11, 6.5), (14.8, 8.2), (15, 9.4), (1.5, 9.4)]
    sole = [(0.8, 10.8), (15.2, 10.8), (15.2, 14.6), (11.5, 14.6), (10.6, 13.2), (5.2, 13.2), (4.6, 14.6), (0.8, 14.6)]
    return cv.mpoly([up, sole])
addspr("SHOE", white_sprite(16, 16, 134, shoe_m, 0.25), (0, 0))
def speaker_m(cv):
    box_ = [(1.5, 7), (5.5, 7), (5.5, 13), (1.5, 13)]
    cone = [(5.5, 7), (11.5, 2.5), (11.5, 17.5), (5.5, 13)]
    m = cv.mpoly([box_, cone])
    for r, a0 in ((5.0, 0), (8.2, 0)):
        pts = [(12.2 + r * math.cos(math.radians(t)), 10 + r * math.sin(math.radians(t))) for t in range(-48, 49, 8)]
        m = ImageChops.lighter(m, cv.mstroke(pts, 1.7, taper=0.4))
    return m
addspr("SPEAKER", white_sprite(20, 20, 135, speaker_m, 0.25), (0, 0))

# ---------------------------------------------------------------- panel edges
def make_edge(kind):
    L, T = 256, 8
    sub = 4
    rng = np.random.RandomState(40 + kind)
    n1 = smooth_field(L * sub, 1, 38 * sub, 40 + kind, 1.0)[0]
    n2 = smooth_field(L * sub, 1, 9 * sub, 50 + kind, 1.0)[0]
    a = np.zeros((T * sub, L * sub), np.float32)
    xs = (np.arange(L * sub) + .5) / sub
    ends = np.minimum(np.clip(xs / 16, 0, 1), np.clip((L - xs) / 16, 0, 1))
    ends = ends * ends * (3 - 2 * ends)
    depth = 2.0 + (3.4 + 1.5 * n1 + 0.5 * n2) * ends
    depth = np.clip(depth, 2.0, 7.8)
    yy = (np.arange(T * sub) + .5) / sub
    dist = (T - yy)[:, None]            # distance from the inner side (bottom, y=T)
    a = (dist <= depth[None, :]).astype(np.float32)
    a = a.reshape(T, sub, L, sub).mean((1, 3))
    if kind == 1: a = a[::-1]
    elif kind == 2: a = a.T[:, ::-1].T if False else a
    if kind in (2, 3):
        a = np.rot90(a, 1 if kind == 2 else -1)       # kind 2: left edge (inner on the right); 3: right edge
        a = a.copy()
    img = Image.new("RGBA", (a.shape[1], a.shape[0]), WHITE)
    img.putalpha(Image.fromarray((a * 255 + .5).astype(np.uint8), "L"))
    return img
for k in range(4): addspr("EDGE", make_edge(k), (0, 0))

# ---------------------------------------------------------------- lifebar
def make_lifebar():
    W, H = 216, 24
    cv = Cv(W, H, seed=140, amp=0.7, wl=22)
    m = cv.mpoly([[(3.4, 3.4), (W - 3.4, 3.4), (W - 3.4, H - 3.4), (3.4, H - 3.4)]])
    cv.paint(m, INK, 2.7, ink=CREAM, rnd=4.5, wob=0.8, thick=1.0, reg=None)
    for sx in (5.2, W - 5.2):
        pass
    return cv.out()
addspr("LIFEBAR", make_lifebar(), (0, 0))

# ---------------------------------------------------------------- ufo
def make_ufo():
    W, H = 120, 80
    cv = Cv(W, H, seed=150, amp=0.8, wl=18)
    cv.line([(60, 12), (60, 1.5)], 3.0, INK)
    cv.line([(60, 12), (60, 1.5)], 1.2, CREAM)
    cv.poly(bez((34, 38), (36, 6), (60, 8), 10) + bez((60, 8), (86, 6), (86, 38), 10)[1:], Fill(mix(MINT, WHITE, .55), mix(MINT, WHITE, .1), 70, streak=.03), ow=2.8, rnd=2.0)
    cv.poly(circ_pts((60, 54), 52, 60, 14), Fill(mix(COBALT, WHITE, .12), mix(COBALT, INK, .25), 80, streak=.04), ow=3.0, rnd=1.0, wob=0.9)
    cv.poly(circ_pts((60, 52), 40, 50, 6.5), Fill(mix(CREAM, WHITE, .3), CREAM), ow=0)
    for i, x in enumerate((20, 40, 60, 80, 100)):
        y = 56 + 3.6 * math.cos((x - 60) / 52 * 1.2)
        cv.circle((x, y), 4.0, [MARI, CORAL, MARI, CORAL, MARI][i], ow=2.0, wob=0.5)
    for x, a in ((34, -12), (86, 12)):
        cv.line([(x, 66), (x + a, 76)], 3.6, INK)
        cv.line([(x + a - 4, 77), (x + a + 4, 77)], 4.2, INK, taper=0)
    cv.line([(48, 18), (53, 14)], 3.0, WHITE, taper=0.6, alpha=0.8) if False else None
    cv.line([(47, 19), (52, 14.5)], 3.0, (255, 255, 255, 255), taper=0.6)
    return cv.out()
addspr("UFO", make_ufo())
# ================================================================ EMBLEMS
def emblem_base(bg, seed):
    cv = Cv(88, 88, seed=seed, amp=0.7, wl=14)
    cv.im.paste(Image.new("RGBA", cv.im.size, bg), (0, 0))
    return cv

def emblem_finish(cv, bg_tone=None):
    M = Image.new("L", (cv.W, cv.H), 0)
    ImageDraw.Draw(M).rounded_rectangle([2.0 * S, 2.0 * S, 86.0 * S, 86.0 * S], radius=8 * S, fill=255)
    box, mc = cv.prep(M, 0.9, 0.5)
    full = Image.new("L", M.size, 0); full.paste(mc, box[:2])
    ring = ImageChops.subtract(dil(full, 1.9), erode(full, 1.3))
    outer = dil(full, 1.9)
    a = np.array(cv.im)
    inside = np.asarray(full) > 127
    a[~inside] = 0
    img = Image.fromarray(a, "RGBA")
    # slightly uneven ink border
    gate = np.asarray(cv.gate) > 0.1
    border = ImageChops.subtract(outer, erode(full, 1.3))
    ink = Image.new("RGBA", img.size, INK)
    ink.putalpha(border)
    img.alpha_composite(ink)
    return img.resize((88, 88), Image.LANCZOS)

def star4(cv, c, r, fill, ow=1.8):
    pts = [(c[0] + r * math.cos(2 * math.pi * i / 48) ** 3, c[1] + r * math.sin(2 * math.pi * i / 48) ** 3) for i in range(48)]
    cv.poly(pts, fill, ow=ow, rnd=0.4, wob=0.5)

def crescent_m(cv, c, r, off, r2):
    return ImageChops.subtract(cv.mcirc(c, r), cv.mcirc((c[0] + off[0], c[1] + off[1]), r2))

def tone(c, a=0.18): return Fill(mix(c, WHITE, a * .6), mix(c, INK, a), 70)

def em0():
    cv = emblem_base(COBALT, 201)
    for i in range(-2, 6):
        cv.poly([(i * 22, 0), (i * 22 + 10, 0), (i * 22 + 10 - 40, 88), (i * 22 - 40, 88)], LBLUE, ow=0, rnd=1)
    dia = [(44, 14), (78, 44), (44, 74), (10, 44)]
    cv.poly(dia, CREAM, ow=3, rnd=1.5)
    q = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    t, r_, b_, l_ = dia; c = (44, 44)
    mt, mr, mb, ml = q(t, r_), q(r_, b_), q(b_, l_), q(l_, t)
    cv.poly([t, mt, c, ml], tone(MARI), ow=1.6, rnd=0.7)
    cv.poly([mt, r_, mr, c], tone(MINT), ow=1.6, rnd=0.7)
    cv.poly([c, mr, b_, mb], tone(MARI), ow=1.6, rnd=0.7)
    cv.poly([ml, c, mb, l_], tone(MINT), ow=1.6, rnd=0.7)
    star4(cv, (66, 22), 11, WHITE, 1.8)
    star4(cv, (24, 66), 6, WHITE, 1.4)
    return emblem_finish(cv)

def em1():
    cv = emblem_base(MINT, 202)
    c = (44, 42)
    cv.line([(44, 58), (43, 84)], 5.5, COBALT, ow=0)
    cv.line([(44, 58), (43, 84)], 8, INK, ow=0) if False else None
    cv.poly([(44, 76), (62, 64), (60, 80)], tone(COBALT), ow=2, rnd=1.2)
    cv.poly([(44, 70), (26, 60), (28, 74)], tone(COBALT), ow=2, rnd=1.2)
    pet = [circ_pts((c[0] + 20 * math.cos(2 * math.pi * i / 8 + .2), c[1] + 20 * math.sin(2 * math.pi * i / 8 + .2)), 11.5, 32) for i in range(8)]
    cv.group(pet, Fill(mix(MARI, WHITE, .25), mix(MARI, CORAL, .25), 90, streak=.05), ow=2.5, rnd=1.0)
    cv.circle(c, 11, tone(CORAL), ow=2.5)
    cv.circle(c, 4.5, MARI, ow=0)
    return emblem_finish(cv)

def em2():
    cv = emblem_base(COBALT, 203)
    cv.paint(crescent_m(cv, (44, 30), 24, (9, -5), 20), tone(CREAM), ow=2.5, rnd=0.6)
    star4(cv, (70, 18), 5, MARI, 1.4)
    star4(cv, (18, 46), 4, CREAM, 1.2)
    cv.rect(0, 74, 88, 88, INK)
    for x, y, col in ((10, 58, CORAL), (34, 58, MARI), (58, 58, MINT), (22, 38, MINT), (46, 38, CORAL)):
        cv.poly([(x, y), (x + 20, y), (x + 20, y + 20), (x, y + 20)], tone(col), ow=2.5, rnd=1.2)
    return emblem_finish(cv)

def em3():
    cv = emblem_base(MARI, 204)
    m = Image.new("L", (cv.W, cv.H), 0)
    d = ImageDraw.Draw(m)
    def el(c, rx, ry): d.ellipse([(c[0]-rx)*S, (c[1]-ry)*S, (c[0]+rx)*S, (c[1]+ry)*S], fill=255)
    el((44, 27), 19, 18); el((44, 66), 14, 15)
    d.polygon([(30*S, 36*S), (58*S, 36*S), (55*S, 60*S), (33*S, 60*S)], fill=255)
    m = m.rotate(24, resample=Image.BICUBIC, center=(44*S, 44*S))
    res = cv.paint(m, tone(CORAL), ow=3, rnd=1.0)
    bars = Image.new("L", m.size, 0)
    bd = ImageDraw.Draw(bars)
    for y in (16, 24, 32, 40, 48, 58, 65, 72):
        bd.line([(20*S, y*S), (68*S, y*S)], fill=255, width=int(3.2*S))
    bars = ImageChops.multiply(bars.rotate(24, resample=Image.BICUBIC, center=(44*S, 44*S)), erode(m, 1.5))
    cv.paint(bars, CREAM, ow=0, rnd=0.6, wob=1.0, reg=None)
    star4(cv, (70, 70), 6, CREAM, 1.4)
    return emblem_finish(cv)

def em4():
    cv = emblem_base(MINT, 205)
    for x in range(6):
        px = 24 + x * 8.4
        for yy_ in (16, 66):
            cv.poly([(px, yy_), (px + 4.4, yy_), (px + 4.4, yy_ + 7), (px, yy_ + 7)], CREAM, ow=1.4, rnd=0.4, wob=0.5)
    for y in range(6):
        py = 24 + y * 8.4
        for xx_ in (16, 66):
            cv.poly([(xx_, py), (xx_ + 7, py), (xx_ + 7, py + 4.4), (xx_, py + 4.4)], CREAM, ow=1.4, rnd=0.4, wob=0.5)
    cv.poly([(22, 22), (66, 22), (66, 66), (22, 66)], tone(COBALT), ow=3, rnd=2)
    cv.stroke([(28, 28), (60, 28), (60, 60), (28, 60)], 1.4, CREAM, closed=True)
    cv.poly([(49, 24), (33, 47), (42, 47), (37, 66), (56, 40), (46, 40), (52, 24)], tone(MARI, .25), ow=2.4, rnd=0.8)
    return emblem_finish(cv)

def em5():
    cv = emblem_base(MARI, 206)
    for i in range(14):
        a = 2 * math.pi * i / 14
        cv.poly([(44 + 20 * math.cos(a - .12), 30 + 20 * math.sin(a - .12)), (44 + 33 * math.cos(a), 30 + 33 * math.sin(a)), (44 + 20 * math.cos(a + .12), 30 + 20 * math.sin(a + .12))], CORAL, ow=0, rnd=0.5)
    cv.circle((44, 30), 17, tone(CORAL), ow=2.5)
    cv.circle((44, 30), 9, CREAM, ow=0)
    cv.rect(0, 78, 88, 88, INK)
    cv.poly([(27, 40), (61, 40), (63, 74), (25, 74)], tone(COBALT), ow=2.8, rnd=1.5)
    cv.poly([(31, 28), (57, 28), (59, 42), (29, 42)], tone(MINT), ow=2.6, rnd=1.3)
    cv.poly([(34, 32), (54, 32), (55, 39), (33, 39)], CREAM, ow=1.5, rnd=0.6)
    cv.poly([(31, 47), (43, 47), (43, 58), (31, 58)], CREAM, ow=1.5, rnd=0.6)
    cv.poly([(45, 47), (57, 47), (57, 58), (45, 58)], CREAM, ow=1.5, rnd=0.6)
    cv.circle((44, 66), 4.6, MARI, ow=1.8)
    cv.poly([(22, 80), (66, 80), (62, 74), (26, 74)], CORAL, ow=2.0, rnd=0.8)
    cv.poly([(38, 22), (50, 22), (50, 28), (38, 28)], INK, ow=0, rnd=0.6)
    for sgn, c in ((-1, (14, 56)), (1, (74, 56))):
        h0 = (c[0] + sgn * 7, c[1] + 18)
        cv.line([c, h0], 5.4, INK); cv.line([c, h0], 2.6, CREAM)
        cv.circle(c, 8, tone(CORAL if sgn < 0 else MINT), ow=2.2)
        cv.circle((c[0] - 2.5, c[1] - 2.5), 2.0, CREAM, ow=0)
    return emblem_finish(cv)

def em6():
    cv = emblem_base(CORAL, 207)
    cv.group([capsule((38, 50), 5.4, (36, 75), 4.4)], CREAM, ow=2.4, rnd=0.8)
    cv.group([capsule((29, 78), 3.4, (46, 78), 3.4)], INK, ow=1.6, rnd=0.8)
    cv.group([capsule((50, 46), 5.8, (63, 40), 4.8), capsule((63, 40), 4.8, (73, 25), 4.0)], CREAM, ow=2.4, rnd=0.8)
    cv.group([capsule((73, 24), 4.4, (80, 17), 3.4)], INK, ow=1.4, rnd=0.8)
    sk = [(29, 29), (59, 29), (72, 55), (16, 55)]
    cv.group([sk] + [circ_pts((16 + 56 / 6 * (i + .5), 55), 5.2, 24) for i in range(6)], tone(COBALT), ow=2.6, rnd=0.8)
    cv.poly([(29, 29), (59, 29), (60.5, 36), (27.5, 36)], tone(MARI), ow=2.2, rnd=0.8)
    for i in range(6):
        cv.line([(19.5 + 56 / 6 * i, 46), (21 + 56 / 6 * i, 58)], 1.8, CREAM, taper=0.5)
    for x, y in ((74, 74), (14, 20), (52, 14)):
        star4(cv, (x, y), 5, CREAM, 1.2)
    return emblem_finish(cv)

def em7():
    cv = emblem_base(COBALT, 208)
    cv.circle((70, 20), 8, tone(MARI), ow=2)
    cv.poly([(0, 78), (26, 46), (54, 78)], tone(CORAL), ow=2.6, rnd=1.2)
    cv.poly([(14, 80), (44, 34), (76, 80)], tone(MINT), ow=2.8, rnd=1.2)
    cv.poly([(44, 34), (34.5, 49), (39.5, 46), (44, 53), (48.5, 46), (54, 49)], CREAM, ow=1.8, rnd=0.6)
    cv.rect(0, 78, 88, 88, INK)
    cv.poly([(34, 32), (34, 12), (39.5, 20), (44, 9), (48.5, 20), (54, 12), (54, 32)], tone(MARI), ow=2.5, rnd=0.8)
    cv.poly([(34, 26), (54, 26), (54, 32), (34, 32)], CORAL, ow=1.6, rnd=0.5)
    for x, y in ((34, 12), (44, 9), (54, 12)):
        cv.circle((x, y - 1), 2.2, CREAM, ow=1.4)
    return emblem_finish(cv)

def em8():
    cv = emblem_base(COBALT, 209)
    cv.rect(0, 0, 88, 22, INK)
    for x, y, r in ((12, 12, 3), (30, 26, 2), (74, 40, 3), (58, 10, 2)):
        star4(cv, (x, y), r + 2, CREAM, 0)
    cv.paint(crescent_m(cv, (46, 24), 20, (8, -4), 17), tone(MARI), ow=2.5, rnd=0.6)
    x0, y0, w, h = 6, 48, 76, 36
    cv.poly([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], CREAM, ow=3, rnd=1.0)
    kw = w / 7
    for i in range(1, 7):
        cv.line([(x0 + i * kw, y0), (x0 + i * kw, y0 + h)], 1.6, INK)
    for i in (1, 2, 4, 5, 6):
        bx = x0 + i * kw - 3.4
        cv.poly([(bx, y0), (bx + 6.8, y0), (bx + 6.8, y0 + 21), (bx, y0 + 21)], INK, ow=0, rnd=0.8)
    return emblem_finish(cv)

def em9():
    cv = emblem_base(CORAL, 210)
    hs = [26, 36, 48, 56, 48, 36, 26]
    for i, hh in enumerate(hs):
        pw = 10.4; px = 7 + i * 10.6; top = 76 - hh
        cv.poly([(px, top), (px + pw, top), (px + pw, 76), (px, 76)], Fill(CREAM, mix(CREAM, MARI, .35), 0), ow=2.2, rnd=0.8)
        cv.poly([(px + 2, top + 5), (px + pw - 2, top + 5), (px + pw - 2, top + 11), (px + 2, top + 11)], INK, ow=0, rnd=0.5)
        cv.line([(px + 2, top + 16), (px + pw - 2, top + 16)], 1.2, GL)
    cv.poly([(2, 75), (86, 75), (86, 88), (2, 88)], tone(MARI), ow=2.6, rnd=0.8)
    star4(cv, (44, 12), 6, MARI, 1.5)
    return emblem_finish(cv)

def em10():
    cv = emblem_base(MINT, 211)
    for c in ((15, 36), (73, 36)):
        cv.circle(c, 12.5, tone(MARI), ow=2.5)
        cv.circle(c, 5, CORAL, ow=1.6)
        cv.circle(c, 1.6, INK, ow=0)
    cv.poly([(22, 48), (66, 48), (66, 74), (22, 74)], tone(COBALT), ow=3, rnd=1.0)
    zz = [(22 + 44 * i / 8, 50 if i % 2 == 0 else 72) for i in range(9)]
    cv.line(zz, 3.4, INK); cv.line(zz, 1.8, CREAM)
    cv.circle((44, 48), 22, Fill(CREAM, GL, 90), ow=2.4, ry=7)
    cv.paint(crescent_m(cv, (44, 24), 13, (5, -3), 11), tone(MARI), ow=2.2, rnd=0.6)
    star4(cv, (52, 22), 4, CORAL, 1.2)
    return emblem_finish(cv)

def em11():
    cv = emblem_base(CORAL, 212)
    lay = Cv(88, 88, seed=213, amp=0.7, wl=14)
    lay.poly([(40.5, 4), (47.5, 4), (47.5, 40), (40.5, 40)], CREAM, ow=2.2, rnd=0.6)
    lay.poly([(36, 2), (52, 2), (52, 14), (36, 14)], tone(MARI), ow=2.2, rnd=0.8)
    for y in (6, 10):
        lay.circle((34.5, y), 1.4, CREAM, ow=1.0); lay.circle((53.5, y), 1.4, CREAM, ow=1.0)
    lay.poly([(44, 34), (66, 76), (22, 76)], tone(MARI), ow=3, rnd=2.0)
    lay.circle((44, 60), 5.4, INK, ow=1.8)
    for dx in (-1.5, 0, 1.5):
        lay.line([(44 + dx, 12), (44 + dx * 3, 69)], 0.9, INK)
    im = lay.im.rotate(-28, resample=Image.BICUBIC, center=(44 * S, 46 * S))
    cv.im.alpha_composite(im)
    for x, y in ((14, 70), (72, 14)):
        star4(cv, (x, y), 5, CREAM, 1.3)
    return emblem_finish(cv)

for fn in (em0, em1, em2, em3, em4, em5, em6, em7, em8, em9, em10, em11):
    addspr("EMBLEM", fn())

# ================================================================ FONTS (hand-lettered, width-limited)
OLD_FW_S = [5, 6, 13, 9, 14, 12, 4, 7, 7, 8, 9, 4, 9, 5, 7, 11, 6, 9, 9, 10, 10, 10, 9, 10, 10, 5, 5, 9, 9, 9, 9, 16, 11, 10, 11, 11, 9, 9, 12, 11, 5, 9, 10, 9, 13, 11, 12, 10, 12, 10, 9, 9, 11, 11, 15, 10, 10, 9, 6, 7, 6, 10, 11, 4, 9, 10, 9, 10, 9, 6, 9, 10, 5, 5, 9, 5, 14, 10, 10, 10, 10, 7, 8, 7, 10, 9, 12, 9, 9, 8, 8, 5, 8, 9]
OLD_FW_B = [7, 12, 15, 13, 28, 15, 7, 9, 9, 13, 10, 7, 9, 7, 12, 14, 10, 14, 14, 14, 14, 14, 14, 14, 14, 7, 7, 9, 9, 9, 14, 23, 14, 13, 13, 14, 12, 11, 14, 14, 7, 13, 13, 11, 20, 14, 14, 13, 14, 13, 13, 11, 13, 13, 20, 14, 13, 12, 9, 12, 9, 13, 11, 9, 14, 14, 14, 14, 14, 8, 14, 14, 7, 8, 14, 7, 21, 14, 14, 14, 14, 10, 13, 9, 14, 13, 19, 13, 13, 11, 10, 7, 10, 14]
OLD_SP_S, OLD_SP_B = 4, 8

def glyph_cells(path, size, cellh, base, old, digits_adv, seed=0, warp=0.30, hsq=1.0, thicken=0, var=None):
    big = 4
    f = font(path, size * big, var)
    cells, adv = [], []
    rng = random.Random(seed)
    for code in range(33, 127):
        ch = chr(code)
        oldw = old[code - 33]
        if 48 <= code <= 57: oldw = digits_adv
        g = Image.new("L", ((oldw + 10) * big, cellh * big), 0)
        ImageDraw.Draw(g).text((4 * big, base * big), ch, font=f, fill=255, anchor="ls")
        if thicken:
            g = g.filter(ImageFilter.MaxFilter(3))
        a = np.asarray(g)
        cols = np.where(a.max(0) > 40)[0]
        x0, x1 = (cols[0], cols[-1] + 1) if len(cols) else (0, 1)
        g = g.crop((x0, 0, x1, cellh * big))
        inkw = (x1 - x0) / big
        limit = oldw - 0.5
        if inkw * hsq > limit:
            g = g.resize((max(1, int(limit * big)), cellh * big), Image.LANCZOS)
        elif hsq != 1.0:
            g = g.resize((max(1, int(g.width * hsq)), cellh * big), Image.LANCZOS)
        ww, hh = g.size
        yy, xx = np.mgrid[0:hh, 0:ww]
        ph = rng.uniform(0, 6.28)
        sx = np.clip((xx + warp * big * np.sin(yy / (big * 4.5) + ph)).astype(int), 0, ww - 1)
        sy = np.clip((yy + warp * big * 0.7 * np.sin(xx / (big * 5.0) + ph * 1.7)).astype(int), 0, hh - 1)
        g = Image.fromarray(np.asarray(g)[sy, sx], "L")
        cell = Image.new("L", (oldw * big, cellh * big), 0)
        off = int(round((oldw * big - ww) / 2))
        cell.paste(g, (max(0, off), 0))
        small = cell.resize((oldw, cellh), Image.LANCZOS)
        # crisp: nudge contrast
        small = small.point(lambda v: min(255, int(v * 1.25)))
        rgba = Image.new("RGBA", (oldw, cellh), WHITE); rgba.putalpha(small)
        cells.append(rgba); adv.append(oldw)
    return cells, adv

fs_cells, FW_S = glyph_cells(F_COMIC, 14, 18, 13, OLD_FW_S, 9, seed=3, warp=0.25, thicken=0)
fb_cells, FW_B = glyph_cells(F_ANTON, 26, 34, 26, OLD_FW_B, 13, seed=4, warp=0.35, thicken=0)
FW_S_SPACE, FW_B_SPACE = OLD_SP_S, OLD_SP_B
for c in fs_cells: addspr("FONTS", c, (0, 0))
for c in fb_cells: addspr("FONTB", c, (0, 0))
# ================================================================ DANCERS (shared skeleton)
CW, CH = 208, 226          # dancer canvas
CXD = 104
YO = 14
GY = 186                   # ground line (bottom of shoes)
THIGH, SHIN = 38.0, 36.0
UARM, FARM = 27.0, 25.0
TORSO = 46.0

SKIN = (0x9E, 0x66, 0x40, 255); SKIN_L = (0xBC, 0x84, 0x5A, 255); SKIN_D = (0x7A, 0x4A, 0x2E, 255)
HAIR = (0x2E, 0x1C, 0x26, 255); HAIR_L = (0x57, 0x3A, 0x48, 255)
SUIT = (0xFF, 0xF1, 0xD6, 255); SUIT_D = (0xE3, 0xCB, 0x9C, 255)
SHIRT = CORAL; SHIRT_D = (0xD6, 0x3E, 0x36, 255)

def up(a): return (math.sin(math.radians(a)), -math.cos(math.radians(a)))
def ell(c, rx, ry, ang=0.0, n=36):
    return [add(c, rot((rx * math.cos(2 * math.pi * i / n), ry * math.sin(2 * math.pi * i / n)), ang)) for i in range(n)]

def foot(ax, th=0.0, f=1, ty=GY): return (ax + 14 * f, ty, th, f)
def footA(ax, ay, ang, f):
    v = rot((-14 * f, -17), ang * f)
    return (ax - v[0], ay - v[1], ang, f)
def foot_ankle(spec):
    tx, ty, th, f = spec
    v = rot((-14 * f, -17), th * f)
    return (tx + v[0], ty + v[1])

def shoe_polys(spec, scale=1.0):
    tx, ty, th, f = spec
    a = th * f
    def T(p): return add((tx, ty), rot((p[0] * f * scale, p[1] * scale), a))
    upper = [(-28, -16), (-10, -16), (-3.5, -11), (-0.6, -6.5), (0, -3), (0, 0), (-28, 0)]
    sole = [(-28, -5.5), (-0.2, -5.5), (0, -3), (0, 0), (-28, 0)]
    return [T(p) for p in upper], [T(p) for p in sole]

def ik(h, a, l1, l2, side):
    d = math.hypot(a[0] - h[0], a[1] - h[1])
    d = max(4.0, min(d, l1 + l2 - 0.01))
    u = norm(sub(a, h))
    ca = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    ang = math.degrees(math.acos(max(-1, min(1, ca))))
    c1 = add(h, mul(rot(u, ang), l1)); c2 = add(h, mul(rot(u, -ang), l1))
    return c1 if side * c1[0] >= side * c2[0] else c2

def bell_poly(k, a, kw=8.0, flare=8.0):
    u = norm(sub(a, k)); n = (-u[1], u[0])
    L = math.hypot(a[0] - k[0], a[1] - k[1])
    st = [(0, kw), (0.45, kw + .8), (0.75, kw + 3.0), (0.92, kw + 5.8), (1.0, kw + flare - .6), (1.1, kw + flare)]
    left = [add(add(k, mul(u, t * L)), mul(n, w)) for t, w in st]
    right = [add(add(k, mul(u, t * L)), mul(n, -w)) for t, w in st]
    return left + right[::-1]

def arm_fk(sh, a1, a2, L1=UARM, L2=FARM):
    el = add(sh, (L1 * math.sin(math.radians(a1)), L1 * math.cos(math.radians(a1))))
    wr = add(el, (L2 * math.sin(math.radians(a2)), L2 * math.cos(math.radians(a2))))
    return el, wr

def far_col(c, far): return mix(c, INK, 0.26) if far else c

# ---------------------------------------------------------------- human parts
def h_leg(cv, hip, foot_, side, far):
    a = foot_ankle(foot_)
    k = ik(hip, a, THIGH, SHIN, side)
    up_, sl = shoe_polys(foot_)
    sh_f = Fill(mix(INK, WHITE, .12), INK, 60)
    cv.poly(up_, sh_f, ow=2.5, rnd=1.0, wob=0.7)
    cv.poly(sl, Fill(MARI, (0xE0, 0x86, 0x10, 255), 90), ow=0, rnd=0.6, wob=0.4)
    cv.line([sl[0], sl[1]], 1.3, INK)
    c1 = far_col(SUIT, far); c2 = far_col(SUIT_D, far)
    cv.group([capsule(hip, 10.5, k, 8.4), bell_poly(k, a, 8.2), circ_pts(k, 8.4)], Fill(c1, c2, 20, streak=0.06, seed=3), ow=2.7, rnd=0.9, wob=0.8)
    dv = norm(sub(a, k))
    cv.line([add(k, mul(dv, 9)), sub(a, mul(dv, 5))], 1.1, far_col(SUIT_D, far) if True else SUIT_D, taper=0.5)
    return k, a

def h_hand(cv, wr, dv, kind, far, tone=None):
    col = far_col(SKIN, far); col2 = far_col(SKIN_D, far)
    nrm = (-dv[1], dv[0])
    ang = math.degrees(math.atan2(dv[1], dv[0])) - 90
    if kind == "point":
        tip = add(wr, mul(dv, 11))
        cv.group([capsule(wr, 2.5, tip, 1.9)], Fill(col, col2, 20), ow=2.0, rnd=0.4, wob=0.4)
    if kind == "fist":
        cv.group([ell(add(wr, mul(dv, 3)), 5.8, 5.4, ang)], Fill(col, col2, 30), ow=2.4, rnd=0.7, wob=0.5)
        for s in (-1.8, 1.8):
            p = add(add(wr, mul(dv, 6.2)), mul(nrm, s))
            cv.line([p, add(p, mul(dv, -3.2))], 0.9, INK)
    else:
        cv.group([ell(add(wr, mul(dv, 3.2)), 4.7, 6.2, ang)], Fill(col, col2, 30), ow=2.4, rnd=0.6, wob=0.5)
        th = add(add(wr, mul(dv, 1.5)), mul(nrm, 4.8 if (dv[0] >= 0) else -4.8))
        cv.group([circ_pts(th, 2.3, 14)], Fill(col, col2, 30), ow=1.8, rnd=0.3, wob=0.3)

def h_arm(cv, sh, a1, a2, far, kind):
    el, wr = arm_fk(sh, a1, a2)
    dv = norm(sub(wr, el))
    sl = Fill(far_col(SUIT, far), far_col(SUIT_D, far), 25, streak=0.06, seed=5)
    cv.group([capsule(sh, 7.6, el, 5.8), capsule(el, 5.6, sub(wr, mul(dv, 3.5)), 4.4)], sl, ow=2.6, rnd=0.9, wob=0.7)
    # cuff stripe
    nrm = (-dv[1], dv[0]); p = sub(wr, mul(dv, 6.0))
    cv.line([add(p, mul(nrm, 4.3)), sub(p, mul(nrm, 4.3))], 2.4, far_col(SHIRT, far), wob=0.4)
    h_hand(cv, wr, dv, kind, far)
    return el, wr

def torso_pts(P, t0, t1, tl=TORSO, sw=1.0):
    w = add(P, mul(up(t0), 17))
    s = add(w, mul(up(t1), tl - 17))
    m = lerp(w, s, 0.5)
    return w, m, s

def h_torso(cv, P, t0, t1, shtilt, tl, sw):
    w, m, s = torso_pts(P, t0, t1, tl, sw)
    base = add(P, mul(up(t0), -5))
    body = ribbon([base, P, w, m, s], [14.8 * sw, 15.2 * sw, 11.6 * sw, 15.5 * sw, 17.2 * sw])
    sa = t1 + shtilt
    shl = add(s, rot((-16.5 * sw, 4.0), sa)); shr = add(s, rot((16.5 * sw, 4.0), sa))
    cv.group([body, circ_pts(shl, 7.4, 24), circ_pts(shr, 7.4, 24)], Fill(SUIT, SUIT_D, 15, streak=0.05, seed=9), ow=2.8, rnd=1.0, wob=0.8)
    # belt
    a0 = t0
    b = [add(P, rot((-15.2 * sw, -1.0), a0)), add(P, rot((15.2 * sw, -1.0), a0)), add(P, rot((15.0 * sw, 6.2), a0)), add(P, rot((-15.0 * sw, 6.2), a0))]
    cv.poly(b, INK, ow=1.0, rnd=0.6, wob=0.5)
    cv.poly([add(P, rot((-3.0, -0.2), a0)), add(P, rot((3.0, -0.2), a0)), add(P, rot((3.0, 5.4), a0)), add(P, rot((-3.0, 5.4), a0))], MARI, ow=1.0, rnd=0.5, wob=0.3)
    return w, m, s, shl, shr, sa

def h_shirt(cv, s, t1, sa, sw):
    def F(u, v): return add(add(s, rot((u * sw, 0), t1)), mul(up(t1), v))
    cv.poly([F(-11.5, 3.0), F(11.5, 3.0), F(0, -20)], Fill(SHIRT, SHIRT_D, 90), ow=1.6, rnd=0.7, wob=0.6)
    cv.circle(F(0, -13.5), 2.9, MARI, ow=1.2, wob=0.3)

def h_collar(cv, s, t1, sw):
    def F(u, v): return add(add(s, rot((u * sw, 0), t1)), mul(up(t1), v))
    for sg in (-1, 1):
        pts = [F(sg * 6.5, 4.5), F(sg * 21, -2.0), F(sg * 12.5, -17.5), F(sg * 6.0, -7.0)]
        cv.poly(pts, Fill(SUIT, SUIT_D, 60), ow=2.5, rnd=0.7, wob=0.6)

def h_neck(cv, s, ha, hdrop=0.0):
    hv = up(ha)
    cv.group([capsule(add(s, mul(up(ha), -2)), 5.6, add(s, mul(hv, 12 + hdrop)), 5.4)], Fill(SKIN_D, SKIN_D), ow=2.2, rnd=0.6, wob=0.4)

def h_head(cv, s, ha, expr="smile", look=0.0, brows=0.0, hdrop=0.0, shades=COBALT):
    hv = up(ha); hn = (math.cos(math.radians(ha)), math.sin(math.radians(ha)))
    Hc = add(s, mul(hv, 20.0 + hdrop))
    def L(u, v): return add(add(Hc, mul(hn, u)), mul(hv, v))
    AC = L(0, 5.0)
    polys = [circ_pts(AC, 18.5, 56)]
    for i in range(11):
        a = 2 * math.pi * i / 11 + 0.15
        polys.append(circ_pts(add(AC, (15.6 * math.cos(a), 15.6 * math.sin(a))), 7.8, 28))
    cv.group(polys, Fill(HAIR_L, HAIR, 100), ow=2.8, rnd=1.0, wob=0.9)
    # curl strokes
    for i in range(7):
        a0 = 2 * math.pi * i / 7 + 0.6
        cc = add(AC, (11.0 * math.cos(a0), 10.0 * math.sin(a0) - 2))
        st0 = (30 + 40 * i) % 90
        pts = [(cc[0] + 3.2 * math.cos(math.radians(t)), cc[1] + 3.2 * math.sin(math.radians(t))) for t in range(st0, st0 + 220, 20)]
        cv.line(pts, 1.1, HAIR_L, wob=0.3)
    # face
    fc = L(0, -4.5 + look)
    for sg in (-1, 1):
        cv.group([circ_pts(L(sg * 10.2, -4.5 + look), 2.6, 12)], Fill(SKIN, SKIN_D, 0), ow=1.6, rnd=0.2, wob=0.3)
    cv.group([ell(fc, 10.4, 11.6, ha, 40)], Fill(SKIN_L, SKIN, 70, streak=0.04, seed=2), ow=2.5, rnd=1.0, wob=0.6)
    # nose
    cv.line([L(0.6, -4.6 + look), L(1.8, -8.2 + look), L(-0.4, -8.6 + look)], 1.0, SKIN_D, wob=0.3)
    # shades
    for sg in (-1, 1):
        c = L(sg * 4.9, -3.5 + look)
        cv.group([ell(c, 4.2, 3.4, ha, 20)], INK, ow=1.0, rnd=0.4, wob=0.3)
        cv.line([add(c, rot((-2.4, -1.2), ha)), add(c, rot((0.4, -1.8), ha))], 1.0, shades, wob=0.2)
    cv.line([L(-1.0, -3.3 + look), L(1.0, -3.3 + look)], 1.4, INK, wob=0.2)
    for sg in (-1, 1):
        cv.line([L(sg * 9.0, -3.1 + look), L(sg * 10.5, -2.4 + look)], 1.0, INK, wob=0.2)
    # brows
    for sg in (-1, 1):
        cv.line([L(sg * 2.6, 1.6 + look + brows * sg * -0.3), L(sg * 7.4, 2.3 + look + brows * sg * 0.3)], 1.3, HAIR, taper=0.3, wob=0.2)
    # mouth
    my = -11.0 + look
    if expr == "smile":
        cv.line(bez(L(-3.6, my + 1.0), L(0, my - 2.4), L(3.6, my + 1.0), 7), 1.4, INK, taper=0.5, wob=0.2)
    elif expr == "grin":
        cv.group([ [L(-4.4, my + 1.4), L(4.4, my + 1.4), L(3.0, my - 2.6), L(0, my - 3.4), L(-3.0, my - 2.6)] ], CREAM, ow=1.4, rnd=0.6, wob=0.3)
    elif expr == "open":
        cv.group([ell(L(0, my - 0.8), 3.3, 3.0, ha, 20)], Fill(INK, INK), ow=1.0, rnd=0.4, wob=0.2)
        cv.group([ell(L(0, my - 2.2), 2.0, 1.2, ha, 12)], CORAL, ow=0, rnd=0.2, wob=0.1)
    elif expr == "flat":
        cv.line([L(-3, my), L(3, my - 0.2)], 1.5, INK, wob=0.2)
    elif expr == "sad":
        cv.line(bez(L(-3.4, my - 1.2), L(0, my + 1.6), L(3.4, my - 1.2), 7), 1.4, INK, taper=0.5, wob=0.2)
    elif expr == "smirk":
        cv.line(bez(L(-3.0, my), L(1.0, my - 0.8), L(4.2, my + 1.6), 7), 1.4, INK, taper=0.5, wob=0.2)
    elif expr == "o":
        cv.group([ell(L(0, my - 0.4), 2.2, 2.6, ha, 14)], INK, ow=0.8, rnd=0.3, wob=0.1)
    return Hc

def make_human(p, seed):
    cv = Cv(CW, CH, seed=seed, amp=0.5, wl=13)
    P = (p["P"][0] + CXD - 85, p["P"][1] + YO)
    t0 = p.get("t0", 0.0); t1 = p.get("t1", 0.0); shtilt = p.get("shtilt", 0.0)
    sw = p.get("sw", 1.0); tl = p.get("tl", TORSO)
    far = p.get("far", "R"); sides = {"L": -1, "R": 1}
    hips = {"L": add(P, rot((-9, 4), t0)), "R": add(P, rot((9, 4), t0))}
    w, m, s = torso_pts(P, t0, t1, tl, sw)
    sa = t1 + shtilt
    shoulders = {"L": add(s, rot((-16.5 * sw, 4.0), sa)), "R": add(s, rot((16.5 * sw, 4.0), sa))}
    nearS = "L" if far == "R" else "R"
    feet = {k: (p["foot" + k][0] + CXD - 85, p["foot" + k][1] + YO) + tuple(p["foot" + k][2:]) for k in "LR"}
    arms = p["arms"]; hands = p.get("hands", {"L": "mitt", "R": "mitt"})
    h_arm(cv, shoulders[far], arms[far][0], arms[far][1], True, hands[far])
    h_leg(cv, hips[far], feet[far], sides[far], True)
    h_leg(cv, hips[nearS], feet[nearS], sides[nearS], False)
    w, m, s, shl, shr, sa = h_torso(cv, P, t0, t1, shtilt, tl, sw)
    ha = p.get("ha", t1 * 0.5)
    h_neck(cv, s, ha, p.get("hdrop", 0.0))
    h_shirt(cv, s, t1, sa, sw)
    h_collar(cv, s, t1, sw)
    h_arm(cv, shoulders[nearS], arms[nearS][0], arms[nearS][1], False, hands[nearS])
    h_head(cv, s, ha, p.get("mouth", "smile"), p.get("look", 0.0), p.get("brows", 0.0), p.get("hdrop", 0.0))
    ground = (P[0], GY + YO + 2)
    img = cv.out()
    return img, ground
# ---------------------------------------------------------------- poses (shared by the human and the alien)
def A(l, r): return {"L": l, "R": r}
POSES = [
 # 0 idle A
 dict(P=(85, 103), t0=3, t1=-3, shtilt=1, ha=3, arms=A((-16, -6), (18, 10)), hands=A("mitt", "mitt"),
      footL=foot(67, 0, -1), footR=foot(103, 0, 1), far="R", mouth="smile"),
 # 1 idle B  weight shift, finger snap
 dict(P=(82, 100), t0=-5, t1=4, shtilt=-5, ha=-9, arms=A((-30, -14), (40, 112)), hands=A("fist", "point"),
      footL=foot(65, 0, -1), footR=foot(104, 10, 1), far="R", mouth="smirk", brows=1.0),
 # 2 step left
 dict(P=(91, 106), t0=-9, t1=-16, shtilt=-9, ha=-20, arms=A((-60, -84), (52, 146)), hands=A("fist", "mitt"),
      footL=foot(44, 0, -1), footR=foot(90, 28, 1), far="R", mouth="grin"),
 # 3 step down (squat)
 dict(P=(85, 134), t0=0, t1=9, shtilt=5, ha=12, arms=A((-24, -8), (24, 10)), hands=A("fist", "fist"),
      footL=foot(48, 0, -1), footR=foot(122, 0, 1), far="R", mouth="open", look=-1.0),
 # 4 step up
 dict(P=(85, 98), t0=-2, t1=5, shtilt=-7, ha=9, arms=A((-46, -12), (154, 170)), hands=A("fist", "mitt"),
      footL=foot(70, 38, -1), footR=foot(102, 0, 1), far="L", mouth="open", look=1.0, brows=-1.0),
 # 5 step right
 dict(P=(79, 106), t0=9, t1=16, shtilt=9, ha=20, arms=A((-52, -146), (60, 84)), hands=A("mitt", "fist"),
      footL=foot(80, 28, -1), footR=foot(126, 0, 1), far="L", mouth="grin"),
 # 6 point to the sky
 dict(P=(85, 102), t0=-6, t1=-11, shtilt=-11, ha=9, arms=A((-48, 40), (148, 150)), hands=A("fist", "point"),
      footL=foot(70, 0, -1), footR=foot(106, 10, 1), far="L", mouth="grin", look=1.0),
 # 7 arms wide spin
 dict(P=(85, 104), t0=-4, t1=7, shtilt=4, ha=-8, sw=0.78, arms=A((-102, -106), (102, 108)), hands=A("mitt", "mitt"),
      footL=foot(80, 0, -1), footR=foot(94, 42, 1), far="R", mouth="open"),
 # 8 cheer
 dict(P=(85, 101), t0=0, t1=-4, shtilt=0, ha=-5, arms=A((-150, -170), (150, 172)), hands=A("fist", "fist"),
      footL=foot(62, 0, -1), footR=foot(110, 0, 1), far="L", mouth="grin", look=2.0, brows=-1.0),
 # 9 slumped
 dict(P=(85, 121), t0=-10, t1=-22, shtilt=-10, ha=-34, hdrop=-5, tl=42, arms=A((-8, -2), (14, 10)), hands=A("mitt", "mitt"),
      footL=foot(73, 0, 1), footR=foot(104, 0, -1), far="R", mouth="sad", look=-3.0),
 # 10 arm roll A
 dict(P=(85, 103), t0=0, t1=4, shtilt=0, ha=5, arms=A((-34, 62), (34, -62)), hands=A("fist", "fist"),
      footL=foot(70, 0, -1), footR=foot(100, 0, 1), far="R", mouth="smile"),
 # 11 arm roll B
 dict(P=(85, 101), t0=0, t1=-5, shtilt=0, ha=-6, arms=A((-44, 124), (44, -124)), hands=A("fist", "fist"),
      footL=foot(66, 0, -1), footR=foot(104, 0, 1), far="L", mouth="grin"),
 # 12 hip bump, hands on hips
 dict(P=(93, 104), t0=-7, t1=-15, shtilt=6, ha=-10, arms=A((-42, 36), (42, -36)), hands=A("fist", "fist"),
      footL=foot(66, 0, -1), footR=foot(110, 14, 1), far="R", mouth="smirk"),
 # 13 high kick
 dict(P=(80, 108), t0=-6, t1=-13, shtilt=-8, ha=-6, arms=A((-84, -104), (62, 150)), hands=A("fist", "mitt"),
      footL=foot(70, 0, -1), footR=footA(158, 98, -34, 1), far="L", mouth="open", brows=-1.0),
 # 14 backward glide, leaning back
 dict(P=(90, 104), t0=10, t1=19, shtilt=8, ha=22, arms=A((-26, -64), (42, 64)), hands=A("mitt", "fist"),
      footL=foot(64, 0, -1), footR=foot(114, 44, 1), far="R", mouth="smirk", look=1.0),
 # 15 jump
 dict(P=(85, 93), t0=0, t1=-4, shtilt=0, ha=-4, arms=A((-142, -166), (142, 168)), hands=A("fist", "fist"),
      footL=footA(68, 142, 24, -1), footR=footA(104, 136, 16, 1), far="L", mouth="grin", look=2.0),
 # 16 low split, one hand on the floor
 dict(P=(88, 156), t0=-14, t1=-24, shtilt=-10, ha=-14, tl=44, arms=A((-14, -8), (150, 164)), hands=A("mitt", "fist"),
      footL=foot(24, 0, -1), footR=foot(112, 0, 1), far="R", mouth="open"),
 # 17 stiff robot arms
 dict(P=(85, 100), t0=0, t1=0, shtilt=-5, ha=-13, arms=A((-90, 180), (90, 0)), hands=A("fist", "fist"),
      footL=foot(70, 0, -1), footR=foot(100, 0, 1), far="R", mouth="flat"),
]
# ================================================================ ALIEN
AL = (0x45, 0xD9, 0xAC, 255); AL_L = (0x86, 0xEE, 0xCC, 255); AL_D = (0x22, 0xA9, 0x82, 255)
BOOT = COBALT; BOOT_D = (0x24, 0x44, 0xC0, 255)
TROUS = CORAL; TROUS_D = (0xD0, 0x38, 0x34, 255)

ALIEN_EXPR = [
 ("open", "smile", 0), ("smug", "smirk", 1), ("open", "grin", 0), ("open", "tongue", -1), ("wide", "o", -1),
 ("open", "grin", 0), ("wink", "grin", 0), ("dizzy", "o", 0), ("wide", "grin", -1), ("sad", "sad", 2),
 ("open", "tongue", 0), ("open", "smile", 0), ("smug", "smirk", 1), ("wide", "o", -1), ("smug", "flat", 1),
 ("wide", "grin", -1), ("square", "teeth", 1), ("square", "flat", 0),
]

def a_leg(cv, hip, foot_, side, far):
    a = foot_ankle(foot_)
    k = ik(hip, a, THIGH, SHIN, side)
    up_, sl = shoe_polys(foot_, 1.12)
    cv.poly(up_, Fill(mix(BOOT, WHITE, .15), BOOT_D, 60), ow=2.6, rnd=1.4, wob=0.7)
    cv.poly(sl, Fill(CREAM, SUIT_D, 90), ow=0, rnd=0.6, wob=0.4)
    cv.line([sl[0], sl[1]], 1.3, INK)
    c1 = far_col(TROUS, far); c2 = far_col(TROUS_D, far)
    cv.group([capsule(hip, 10.0, k, 8.2), bell_poly(k, a, 8.0, 9.0), circ_pts(k, 8.2)], Fill(mix(c1, WHITE, .12), c2, 25, streak=0.05, seed=4), ow=2.7, rnd=1.0, wob=0.8)
    dv = norm(sub(a, k))
    cv.line([add(k, mul(dv, 10)), sub(a, mul(dv, 6))], 1.2, c2, taper=0.5)
    return k, a

def a_hand(cv, wr, dv, kind, far):
    col = far_col(AL, far); col2 = far_col(AL_D, far)
    nrm = (-dv[1], dv[0])
    ang = math.degrees(math.atan2(dv[1], dv[0])) - 90
    if kind == "point":
        tip = add(wr, mul(dv, 12))
        cv.group([capsule(wr, 2.4, tip, 1.8)], Fill(col, col2, 20), ow=1.8, rnd=0.4, wob=0.3)
        cv.group([circ_pts(add(wr, mul(dv, 2)), 4.6, 20)], Fill(col, col2, 30), ow=2.2, rnd=0.5, wob=0.4)
        return
    for sgn in (-1, 0, 1):
        tp = add(add(wr, mul(dv, 8.4 - abs(sgn) * 1.2)), mul(nrm, sgn * 3.2))
        cv.group([capsule(add(wr, mul(dv, 3)), 1.6, tp, 1.5)], Fill(col, col2, 30), ow=1.6, rnd=0.3, wob=0.3)
    cv.group([circ_pts(add(wr, mul(dv, 2.2)), 4.8, 20)], Fill(col, col2, 30), ow=2.3, rnd=0.5, wob=0.4)

def a_arm(cv, sh, a1, a2, far, kind, thick=1.0):
    el, wr = arm_fk(sh, a1, a2, 24.0, 22.0)
    dv = norm(sub(wr, el))
    cv.group([capsule(sh, 5.8 * thick, el, 4.8 * thick), capsule(el, 4.7 * thick, wr, 3.9 * thick)], Fill(far_col(AL_L, far), far_col(AL_D, far), 30, streak=0.05, seed=6), ow=2.3, rnd=0.8, wob=0.7)
    a_hand(cv, wr, dv, kind, far)
    return el, wr

def a_antenna(cv, base, ang, length, droop, seed):
    d = up(ang)
    tip = add(base, mul(d, length))
    mid = add(add(base, mul(d, length * 0.55)), (0, droop * 7))
    tip = add(tip, (0, droop * 12))
    pts = bez(base, mid, tip, 18)
    # coil wiggle
    out = []
    for i, p in enumerate(pts):
        t = i / (len(pts) - 1)
        nn = (-d[1], d[0])
        out.append(add(p, mul(nn, math.sin(t * 9.4 + seed) * 2.0 * (1 - 0.3 * t))))
    cv.line(out, 2.4, AL_D, ow=1.0, taper=0.0, wob=0.4)
    cv.circle(tip, 4.5, Fill(MARI, (0xE8, 0x8A, 0x0C, 255), 60), ow=1.9, wob=0.4)
    cv.circle(add(tip, (-1.1, -1.2)), 1.1, WHITE, ow=0, wob=0.1)

def a_head(cv, s, ha, expr, tilt_sway, droop, hdrop, tl_scale=1.0):
    eyes, mouth, brow = expr
    hv = up(ha); hn = (math.cos(math.radians(ha)), math.sin(math.radians(ha)))
    Hc = add(s, mul(hv, 19.5 + hdrop))
    def L(u, v): return add(add(Hc, mul(hn, u)), mul(hv, v))
    # antennae (behind head)
    sway = tilt_sway
    base_ang = 24
    a_antenna(cv, L(-11, 10.5), -base_ang - ha * 0.4 + sway + (-70 * droop), 27 - 5 * droop, droop, 0.5)
    a_antenna(cv, L(11, 10.5), base_ang - ha * 0.4 + sway + (70 * droop), 27 - 5 * droop, droop, 2.1)
    # head
    cv.group([ell(L(0, 0), 21.5, 15.0, ha, 48)], Fill(AL_L, AL, 70, streak=0.04, seed=3), ow=2.8, rnd=1.2, wob=0.8)
    # eyes
    pos = [(-11.0, -1.0, 5.2), (0, 2.6, 5.9), (11.0, -1.0, 5.2)]
    for i, (u, v, r) in enumerate(pos):
        c = L(u, v)
        if eyes == "wide": r += 0.9
        if eyes in ("smug", "sad"):
            cv.group([ell(c, r, r, ha, 20)], WHITE, ow=1.8, rnd=0.3, wob=0.3)
            cv.group([ell(add(c, (0.4 * (1 if i != 1 else 0), 1.2)), r * 0.52, r * 0.52, ha, 14)], INK, ow=0, rnd=0.2, wob=0.1)
            lid = [L(u - r - .5, v + 0.2), L(u + r + .5, v + 0.2), L(u + r + .5, v + r + 1.5), L(u - r - .5, v + r + 1.5)]
            cv.poly(lid, AL, ow=1.0, rnd=0.2, wob=0.2)
        elif eyes == "wink" and i == 1:
            cv.line(bez(L(u - r, v), L(u, v - 3.0), L(u + r, v), 7), 1.8, INK, wob=0.2)
        elif eyes == "dizzy":
            cv.group([ell(c, r, r, ha, 20)], WHITE, ow=1.8, rnd=0.3, wob=0.3)
            sp = [(c[0] + (0.55 + 0.11 * k) * r * math.cos(k * 0.9 + i), c[1] + (0.55 + 0.11 * k) * r * math.sin(k * 0.9 + i)) for k in range(0, 9)]
            sp = [(c[0] + (k / 9.0) * (r - 0.8) * math.cos(k * 0.9 + i), c[1] + (k / 9.0) * (r - 0.8) * math.sin(k * 0.9 + i)) for k in range(0, 10)]
            cv.line(sp, 1.0, INK, wob=0.1)
        elif eyes == "square":
            cv.poly([(c[0] - r, c[1] - r), (c[0] + r, c[1] - r), (c[0] + r, c[1] + r), (c[0] - r, c[1] + r)], WHITE, ow=1.8, rnd=0.4, wob=0.3)
            cv.poly([(c[0] - 1.5, c[1] - 1.5), (c[0] + 1.5, c[1] - 1.5), (c[0] + 1.5, c[1] + 1.5), (c[0] - 1.5, c[1] + 1.5)], INK, ow=0, rnd=0.2, wob=0.1)
        else:
            cv.group([ell(c, r, r, ha, 20)], WHITE, ow=1.8, rnd=0.3, wob=0.3)
            dy = -0.6 if eyes != "wide" else 0
            cv.group([ell(add(c, (0.3 * (i - 1), dy)), r * (0.58 if eyes == "wide" else 0.5), r * (0.58 if eyes == "wide" else 0.5), ha, 14)], INK, ow=0, rnd=0.2, wob=0.1)
            cv.dot(add(c, (-0.8 + 0.3 * (i - 1), -1.6)), 0.9, WHITE)
    # brows
    if eyes == "sad":
        cv.line([L(-12, 5.2), L(-5.8, 3.4)], 1.4, INK, taper=0.4, wob=0.2); cv.line([L(12, 5.2), L(5.8, 3.4)], 1.4, INK, taper=0.4, wob=0.2)
    # mouth
    my = -9.6
    if mouth == "smile":
        cv.line(bez(L(-4.5, my + 1.2), L(0, my - 2.6), L(4.5, my + 1.2), 8), 1.5, INK, taper=0.5, wob=0.2)
    elif mouth == "grin":
        cv.group([[L(-6.5, my + 1.6), L(6.5, my + 1.6), L(4.6, my - 3.2), L(0, my - 4.6), L(-4.6, my - 3.2)]], CREAM, ow=1.5, rnd=0.8, wob=0.3)
        cv.line([L(-4.4, my - 0.6), L(4.4, my - 0.6)], 0.8, INK, wob=0.1)
    elif mouth == "tongue":
        cv.line(bez(L(-4.5, my + 1.2), L(0, my - 2.6), L(4.5, my + 1.2), 8), 1.5, INK, taper=0.5, wob=0.2)
        cv.group([ell(L(1.6, my - 2.8), 2.1, 2.9, ha, 12)], CORAL, ow=1.2, rnd=0.4, wob=0.2)
    elif mouth == "o":
        cv.group([ell(L(0, my - 1.4), 2.8, 3.2, ha, 16)], INK, ow=1.0, rnd=0.4, wob=0.2)
    elif mouth == "flat":
        cv.line([L(-4, my), L(4, my - 0.2)], 1.6, INK, wob=0.2)
    elif mouth == "sad":
        cv.line(bez(L(-4.2, my - 1.6), L(0, my + 2.2), L(4.2, my - 1.6), 8), 1.5, INK, taper=0.5, wob=0.2)
    elif mouth == "smirk":
        cv.line(bez(L(-3.6, my), L(1.2, my - 1.0), L(5.2, my + 2.0), 8), 1.5, INK, taper=0.5, wob=0.2)
    elif mouth == "teeth":
        cv.group([[L(-5, my + 1.4), L(5, my + 1.4), L(5, my - 2.6), L(-5, my - 2.6)]], CREAM, ow=1.4, rnd=0.4, wob=0.2)
        for u in (-2.5, 0, 2.5): cv.line([L(u, my + 1.4), L(u, my - 2.6)], 0.8, INK, wob=0.1)
    return Hc

def make_alien(p, seed, idx):
    cv = Cv(CW, CH, seed=seed, amp=0.5, wl=13)
    P = (p["P"][0] + CXD - 85, p["P"][1] + YO)
    t0 = p.get("t0", 0.0); t1 = p.get("t1", 0.0); shtilt = p.get("shtilt", 0.0)
    sw = p.get("sw", 1.0); tl = min(p.get("tl", TORSO), 40) - (0 if p.get("tl") is None else 3)
    tl = 36 if p.get("tl") is None else 33
    far = p.get("far", "R"); sides = {"L": -1, "R": 1}
    hips = {"L": add(P, rot((-9, 4), t0)), "R": add(P, rot((9, 4), t0))}
    w, m, s = torso_pts(P, t0, t1, tl, sw)
    sa = t1 + shtilt
    sh1 = {"L": add(s, rot((-10.5 * sw, 3.0), sa)), "R": add(s, rot((10.5 * sw, 3.0), sa))}
    low = add(s, mul(up(t1), -13))
    sh2 = {"L": add(low, rot((-13.0 * sw, 0), sa)), "R": add(low, rot((13.0 * sw, 0), sa))}
    nearS = "L" if far == "R" else "R"
    feet = {k: (p["foot" + k][0] + CXD - 85, p["foot" + k][1] + YO) + tuple(p["foot" + k][2:]) for k in "LR"}
    arms = p["arms"]; hands = p.get("hands", {"L": "mitt", "R": "mitt"})
    arms2 = {}
    for k, sg in (("L", -1), ("R", 1)):
        a1, a2 = arms[k]
        arms2[k] = (0.5 * a1 + sg * 22, 0.5 * a2 + sg * 14)
    if idx == 16:
        arms2 = {"L": (-30, -16), "R": (118, 100)}
    kinds = lambda k: ("point" if hands[k] == "point" else ("fist" if hands[k] == "fist" else "mitt"))
    a_arm(cv, sh2[far], arms2[far][0], arms2[far][1], True, "mitt", 0.92)
    a_arm(cv, sh1[far], arms[far][0], arms[far][1], True, kinds(far))
    a_leg(cv, hips[far], feet[far], sides[far], True)
    a_leg(cv, hips[nearS], feet[nearS], sides[nearS], False)
    # pear body
    base = add(P, mul(up(t0), -6))
    body = ribbon([base, P, w, m, s], [20.5 * sw, 22.0 * sw, 15.0 * sw, 12.0 * sw, 10.5 * sw])
    cv.group([body], Fill(AL_L, AL_D, 35, streak=0.05, seed=8), ow=2.9, rnd=1.6, wob=0.9)
    belly = [add(add(P, mul(up(t0), 9)), rot(q, t0)) for q in ell((0, 0), 12.0 * sw, 12.5, 0, 28)]
    cv.group([belly], Fill(mix(AL_L, CREAM, .5), mix(AL_L, CREAM, .2), 90), ow=0, rnd=0.8, wob=0.5)
    # trousers waistband
    wb = [add(P, rot((-19 * sw, 4.0), t0)), add(P, rot((19 * sw, 4.0), t0)), add(P, rot((18 * sw, 10.5), t0)), add(P, rot((-18 * sw, 10.5), t0))]
    cv.poly(wb, Fill(TROUS, TROUS_D, 90), ow=1.8, rnd=0.7, wob=0.5)
    # star medallion
    sc = add(P, mul(up(t0), 21))
    pts = []
    for i in range(10):
        r = 7.2 if i % 2 == 0 else 3.1
        a = math.radians(-90 + 36 * i + t0)
        pts.append((sc[0] + r * math.cos(a), sc[1] + r * math.sin(a)))
    cv.poly(pts, Fill(MARI, (0xE8, 0x8A, 0x0C, 255), 60), ow=1.7, rnd=0.6, wob=0.4)
    a_arm(cv, sh2[nearS], arms2[nearS][0], arms2[nearS][1], False, "mitt", 0.92)
    a_arm(cv, sh1[nearS], arms[nearS][0], arms[nearS][1], False, kinds(nearS))
    ha = p.get("ha", t1 * 0.5)
    expr = ALIEN_EXPR[idx]
    sway = -ha * 0.9 - t1 * 0.35
    droop = 1.0 if idx == 9 else 0.0
    a_head(cv, s, ha, expr, sway, droop, p.get("hdrop", 0.0) * 0.6)
    return cv.out(), (P[0], GY + YO + 2)
# ================================================================ DANCER / ALIEN sprites (own sheet)
DSPR = []
def build_dancers():
    items = []
    for i, p in enumerate(POSES):
        img, g = make_human(p, 300 + i)
        items.append(("DANCER", img, g))
    for i, p in enumerate(POSES):
        img, g = make_alien(p, 500 + i, i)
        items.append(("ALIEN", img, g))
    out = []
    for grp, img, g in items:
        c, (x0, y0) = crop_alpha(img, 1)
        out.append([grp, c, (int(round(g[0] - x0)), int(round(g[1] - y0)))])
    return out
DSPR = build_dancers()

# ================================================================ PACK
class MaxRects:
    def __init__(self, W, H): self.free = [(0, 0, W, H)]
    def _split(self, fr, used):
        x, y, w, h = fr; ux, uy, uw, uh = used
        if ux >= x + w or ux + uw <= x or uy >= y + h or uy + uh <= y: return [fr]
        out = []
        if ux > x: out.append((x, y, ux - x, h))
        if ux + uw < x + w: out.append((ux + uw, y, x + w - ux - uw, h))
        if uy > y: out.append((x, y, w, uy - y))
        if uy + uh < y + h: out.append((x, uy + uh, w, y + h - uy - uh))
        return out
    def reserve(self, x, y, w, h):
        nf = []
        for fr in self.free: nf += self._split(fr, (x, y, w, h))
        self.free = self._prune(nf)
    def _prune(self, fl):
        out = []
        for i, a in enumerate(fl):
            dom = False
            for j, b in enumerate(fl):
                if i != j and a[0] >= b[0] and a[1] >= b[1] and a[0]+a[2] <= b[0]+b[2] and a[1]+a[3] <= b[1]+b[3] and (a != b or j < i):
                    dom = True; break
            if not dom: out.append(a)
        return out
    def insert(self, w, h):
        best = None
        for (x, y, fw, fh) in self.free:
            if w <= fw and h <= fh:
                sc = (min(fw - w, fh - h), max(fw - w, fh - h), y, x)
                if best is None or sc < best[0]: best = (sc, x, y)
        if best is None: return None
        self.reserve(best[1], best[2], w, h)
        return best[1], best[2]

def pack_try(sprs, H, floor_first):
    mr = MaxRects(1025, H + 1)
    pos = {}
    y = 0
    if floor_first:
        for i, s in enumerate(sprs):
            if s[0] == "FLOOR":
                pos[i] = (0, y); mr.reserve(0, y, 641, s[1].height + 1); y += s[1].height + 1
    rest = [i for i in range(len(sprs)) if i not in pos]
    rest.sort(key=lambda i: (-(max(sprs[i][1].size)), -sprs[i][1].width * sprs[i][1].height))
    for i in rest:
        w, h = sprs[i][1].size
        r = mr.insert(w + 1, h + 1)
        if r is None: return None
        pos[i] = r
    return pos

def pack_min(sprs, floor_first):
    area = sum((s[1].width + 1) * (s[1].height + 1) for s in sprs)
    H = max(8, (int(area / 1024) // 8) * 8)
    while True:
        pos = pack_try(sprs, H, floor_first)
        if pos is not None:
            used = max(pos[i][1] + sprs[i][1].height for i in pos)
            return pos, ((used + 7) // 8) * 8
        H += 8
        if H > 2048: sys.exit("does not pack")

def make_sheet(sprs, pos, H):
    sh = Image.new("RGBA", (1024, H), (0, 0, 0, 0))
    for i, s in enumerate(sprs): sh.paste(s[1], pos[i])
    return sh

pos_m, H_m = pack_min(SPR, True)
pos_d, H_d = pack_min(DSPR, False)
sheet = make_sheet(SPR, pos_m, H_m)
dsheet = make_sheet(DSPR, pos_d, H_d)

# font width checks against the old tables
assert all(FW_S[i] <= OLD_FW_S[i] for i in range(94) if not 15 <= i < 25)
assert all(FW_B[i] <= OLD_FW_B[i] + 0 for i in range(94) if not 15 <= i < 25)
assert sum(FW_S[c-33] for c in range(48, 58)) <= sum(OLD_FW_S[c-33] for c in range(48, 58))
assert sum(FW_B[c-33] for c in range(48, 58)) <= sum(OLD_FW_B[c-33] for c in range(48, 58))

os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "src"), exist_ok=True)

order = ["ARROW", "RECEP", "RECEPW", "BURST", "HOLDBODY", "HOLDCAP", "JUDGE", "COMBO", "BIGNUM", "BANNER", "GRADE", "LOGO",
         "FLOOR", "BALL", "WEDGE", "DOT", "STAR", "NOTE", "RING", "SHOE", "EMBLEM", "EDGE", "LIFEBAR", "UFO", "SPEAKER", "FONTS", "FONTB"]
lines = ["-- GENERATED by tools/make_art.py - do not edit by hand"]
def emit(sprs, pos, groups, first_id=1):
    nid = first_id
    names, regs = [], []
    for g in groups:
        idx = [i for i, s in enumerate(sprs) if s[0] == g]
        assert idx, g
        names.append("%s = %d" % (g, (nid - 33) if g in ("FONTS", "FONTB") else nid))
        for k, i in enumerate(idx):
            im = sprs[i][1]; x0, y0 = pos[i]; hx, hy = sprs[i][2]
            regs.append("    reg(%d, %d, %d, %d, %d, %d, %d)" % (nid + k, x0, y0, x0 + im.width - 1, y0 + im.height - 1, x0 + hx, y0 + hy))
        nid += len(idx)
    assert nid < 4096
    return names, regs, nid - 1
n1, r1, last1 = emit(SPR, pos_m, order)
n2, r2, last2 = emit(DSPR, pos_d, ["DANCER", "ALIEN"])
lines += n1 + n2
lines.append("FW_S = {" + ", ".join(str(v) for v in FW_S) + "}")
lines.append("FW_S_SPACE = %d" % FW_S_SPACE)
lines.append("FW_B = {" + ", ".join(str(v) for v in FW_B) + "}")
lines.append("FW_B_SPACE = %d" % FW_B_SPACE)
lines.append("function define_regions()")
lines.append("    ioports.gpu.texture = SHEET")
lines += r1
lines.append("    ioports.gpu.texture = DSHEET")
lines += r2
lines.append("    ioports.gpu.texture = SHEET")
lines.append("end")
sheet.save(os.path.join(ROOT, "assets", "sheet.png"))
dsheet.save(os.path.join(ROOT, "assets", "dancers.png"))
with open(os.path.join(ROOT, "src", "regions.lua"), "w") as fh:
    fh.write("\n".join(lines) + "\n")

# ================================================================ preview
def preview():
    BH = 450
    out = Image.new("RGB", (1700, 4 * BH + 520), (0, 0, 0))
    yy = 0
    for bg in (CORAL, INK):
        for grp in ("DANCER", "ALIEN"):
            band = Image.new("RGBA", (1700, BH), bg)
            ss = [s for s in DSPR if s[0] == grp]
            for k, s in enumerate(ss[:18]):
                c = s[1]
                col = k % 9; row = k // 9
                gx = 100 + col * 186; gy = 215 + row * 222
                band.alpha_composite(c, (int(gx - s[2][0]), int(gy - s[2][1])))
            out.paste(band.convert("RGB"), (0, yy)); yy += BH
    other = Image.new("RGBA", (1700, 520), CORAL)
    x = y = 4; rh = 0
    for s in SPR:
        if s[0] in ("FLOOR", "WEDGE", "FONTS", "FONTB", "EDGE"): continue
        c = s[1]
        if x + c.width > 1690: x = 4; y += rh + 4; rh = 0
        if y + c.height > 520: break
        other.alpha_composite(c, (x, y)); x += c.width + 4; rh = max(rh, c.height)
    out.paste(other.convert("RGB"), (0, yy))
    out.save("/tmp/art_preview2.png")
preview()
print("sheet %dx%d  dancers %dx%d  regions %d + %d" % (1024, H_m, 1024, H_d, last1, last2))
