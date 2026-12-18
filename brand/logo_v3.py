"""Round 3 of PLUROPLEX logo directions. Black and white, symbol + one-word lowercase wordmark.

A orbit     - a ring (one culture) with a solid moon on it (a world): 'many worlds, one culture'
B asterisk  - an 8-spoke burst: many directions from one centre; also reads as a footnote/news mark
C quad      - four tiles, each a different shape: many worlds in one place
"""
import math, os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
BLK = 'C:/Windows/Fonts/ariblk.ttf'
W, K = (255, 255, 255, 255), (0, 0, 0, 255)
SS = 4  # supersample for smooth edges


def canvas(n=1000):
    return Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 0))


def done(im, n=1000):
    return im.resize((n, n), Image.LANCZOS)


def orbit(fg=W, n=1000):
    im = canvas(n); d = ImageDraw.Draw(im); s = n * SS
    r = s * 0.36; c = s / 2; w = int(s * 0.085)
    d.ellipse([c - r, c - r, c + r, c + r], outline=fg, width=w)
    a = math.radians(-40); mr = s * 0.13
    mx, my = c + r * math.cos(a), c + r * math.sin(a)
    d.ellipse([mx - mr - w * 0.6, my - mr - w * 0.6, mx + mr + w * 0.6, my + mr + w * 0.6], fill=(0, 0, 0, 0) if fg == W else W)
    im2 = canvas(n); im2.alpha_composite(im)
    # cut a gap around the moon, then draw the moon
    gap = Image.new('L', im.size, 0); ImageDraw.Draw(gap).ellipse(
        [mx - mr - w * 0.55, my - mr - w * 0.55, mx + mr + w * 0.55, my + mr + w * 0.55], fill=255)
    im2.putalpha(Image.composite(Image.new('L', im.size, 0), im2.getchannel('A'), gap))
    ImageDraw.Draw(im2).ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=fg)
    return done(im2, n)


def asterisk(fg=W, n=1000):
    im = canvas(n); d = ImageDraw.Draw(im); s = n * SS; c = s / 2
    L, w = s * 0.40, s * 0.12
    for k in range(4):
        a = math.radians(k * 45 + 22.5)
        dx, dy = math.cos(a) * L, math.sin(a) * L
        px, py = -math.sin(a) * w / 2, math.cos(a) * w / 2
        d.polygon([(c - dx + px, c - dy + py), (c + dx + px, c + dy + py), (c + dx - px, c + dy - py), (c - dx - px, c - dy - py)], fill=fg)
    hole = s * 0.07
    d.ellipse([c - hole, c - hole, c + hole, c + hole], fill=(0, 0, 0, 0))
    return done(im, n)


def quad(fg=W, n=1000):
    im = canvas(n); d = ImageDraw.Draw(im); s = n * SS
    g = s * 0.05; t = (s - g * 3) / 2; o = g
    boxes = [(o, o), (o + t + g, o), (o, o + t + g), (o + t + g, o + t + g)]
    x, y = boxes[0]; d.rectangle([x, y, x + t, y + t], fill=fg)                       # square
    x, y = boxes[1]; d.ellipse([x, y, x + t, y + t], fill=fg)                         # circle
    x, y = boxes[2]; d.polygon([(x, y + t), (x + t / 2, y), (x + t, y + t)], fill=fg)   # triangle
    x, y = boxes[3]; lw = int(t * 0.16); d.rectangle([x + lw / 2, y + lw / 2, x + t - lw / 2, y + t - lw / 2], outline=fg, width=lw)  # open square
    return done(im, n)


def wordmark(height=160, fg=W):
    f = ImageFont.truetype(BLK, height)
    w = int(f.getlength('pluroplex')) + 10
    im = Image.new('RGBA', (w, int(height * 1.35)), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, height * 0.65), 'pluroplex', font=f, fill=fg, anchor='lm')
    return im.crop(im.getbbox())


def preview(name, mark_fn):
    tile = Image.new('RGBA', (1100, 720), (24, 24, 30, 255)); d = ImageDraw.Draw(tile)
    d.text((30, 20), name, font=ImageFont.truetype(BLK, 40), fill=W)
    prof = Image.new('RGBA', (1080, 1080), K); m = mark_fn(n=600)
    prof.alpha_composite(m, (240, 240))
    for sz, xy in ((300, (30, 90)), (70, (145, 420))):
        p = prof.resize((sz, sz), Image.LANCZOS); msk = Image.new('L', (sz, sz), 0)
        ImageDraw.Draw(msk).ellipse([0, 0, sz - 1, sz - 1], fill=255); tile.paste(p, xy, msk)
    card = Image.new('RGBA', (400, 500), (98, 90, 84, 255))
    ImageDraw.Draw(card).text((24, 400), 'HEADLINE HERE', font=ImageFont.truetype(BLK, 28), fill=W)
    badge = Image.new('RGBA', (70, 70), (0, 0, 0, 235)); bm = mark_fn(n=48); badge.alpha_composite(bm, (11, 11))
    card.alpha_composite(badge, (400 - 70 - 18, 500 - 70 - 18)); tile.alpha_composite(card, (360, 90))
    lk_m = mark_fn(n=120); wm = wordmark(96)
    lk = Image.new('RGBA', (120 + 30 + wm.width, 120), (0, 0, 0, 0)); lk.alpha_composite(lk_m, (0, 0))
    lk.alpha_composite(wm, (150, (120 - wm.height) // 2))
    scale = 300 / lk.width; lk = lk.resize((300, int(lk.height * scale)), Image.LANCZOS)
    tile.alpha_composite(lk, (780, 140))
    wb = Image.new('RGBA', (200, 200), W); wb.alpha_composite(mark_fn(fg=K, n=150), (25, 25)); tile.alpha_composite(wb, (830, 320))
    d.text((800, 540), 'on white', font=ImageFont.truetype(BLK, 22), fill=(180, 180, 180, 255))
    return tile


if __name__ == '__main__':
    opts = [('A  orbit', orbit), ('B  asterisk', asterisk), ('C  quad', quad)]
    sheet = Image.new('RGBA', (1100, 720 * 3), (24, 24, 30, 255))
    for i, (nm, fn) in enumerate(opts):
        sheet.alpha_composite(preview(nm, fn), (0, i * 720))
        fn(n=1000).save(os.path.join(OUT, f'v3_{nm.split()[1]}.png'))
    sheet.convert('RGB').save(os.path.join(OUT, 'logo_v3_options.jpg'), quality=88)
    print('ok')
