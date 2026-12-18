"""Round 6: PLUROPLEX with a cracked-earth texture across the letters (our own procedural cracks, no third-party font).

Cracks are branching random walks drawn into a mask and cut out of the heavy Impact letters.
"""
import math, os, random
from PIL import Image, ImageChops, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
W, K = (255, 255, 255, 255), (0, 0, 0, 255)
SS = 3
LEVELS = {'light': dict(n=55, length=(25, 70), width=(1, 2)),
          'medium': dict(n=120, length=(30, 95), width=(1, 3)),
          'heavy': dict(n=230, length=(35, 120), width=(1, 4))}


def base(h=300):
    f = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', h * SS)
    w = int(f.getlength('PLUROPLEX')) + h * SS
    m = Image.new('L', (w, h * SS * 2), 0)
    ImageDraw.Draw(m).text((h * SS // 2, h * SS), 'PLUROPLEX', font=f, fill=255, anchor='ls')
    return m.crop(m.getbbox())


def cracks(size, n, length, width, seed=11):
    rnd = random.Random(seed); w, h = size; scale = h / 300
    cut = Image.new('L', size, 0); d = ImageDraw.Draw(cut)

    def walk(x, y, ang, steps, wd, depth):
        pts = [(x, y)]
        for i in range(steps):
            ang += rnd.uniform(-0.6, 0.6)
            st = rnd.uniform(5, 11) * scale
            x += math.cos(ang) * st; y += math.sin(ang) * st; pts.append((x, y))
            if depth < 2 and rnd.random() < 0.10:       # branch
                walk(x, y, ang + rnd.choice((-1, 1)) * rnd.uniform(0.6, 1.3), max(3, steps // 2), max(1, wd - 1), depth + 1)
        d.line(pts, fill=255, width=max(1, int(wd * scale)), joint='curve')

    for _ in range(n):
        walk(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0, 2 * math.pi),
             int(rnd.uniform(*length) / 8), rnd.randint(*width), 0)
    return cut


NET = {'light': [(0.55, 2.2, 0.45)], 'medium': [(0.36, 2.4, 0.35), (0.20, 1.2, 0.55)],
       'heavy': [(0.26, 2.8, 0.25), (0.14, 1.4, 0.45)]}   # (cell size / letter height, line width, share of edges dropped)


def network(size, cell, lw, drop, seed):
    """Cracked-earth network: a jittered triangle mesh with some edges removed (merging cells), each edge wobbly."""
    rnd = random.Random(seed); w, h = size; s = h * cell
    cut = Image.new('L', size, 0); d = ImageDraw.Draw(cut)
    rows = int(h / (s * 0.866)) + 3; cols = int(w / s) + 3
    P = {}
    for r in range(-1, rows):
        for c in range(-1, cols):
            x = (c + (0.5 if r % 2 else 0)) * s + rnd.uniform(-0.35, 0.35) * s
            y = r * s * 0.866 + rnd.uniform(-0.35, 0.35) * s
            P[(r, c)] = (x, y)
    def edge(a, b):
        (x1, y1), (x2, y2) = a, b; pts = [a]
        for t in (0.25, 0.5, 0.75):
            j = s * 0.09
            pts.append((x1 + (x2 - x1) * t + rnd.uniform(-j, j), y1 + (y2 - y1) * t + rnd.uniform(-j, j)))
        pts.append(b); d.line(pts, fill=255, width=max(1, int(lw * h / 300)), joint='curve')
    for (r, c), p in P.items():
        nb = [(r, c + 1), (r + 1, c + (r % 2)), (r + 1, c - 1 + (r % 2))]
        for q in nb:
            if q in P and rnd.random() > drop: edge(p, P[q])
    return cut


def make(level, out_h=300, fg=W, seed=11):
    m = base()
    for i, (cell, lw, drop) in enumerate(NET[level]):
        m = ImageChops.subtract(m, network(m.size, cell, lw, drop, seed + i))
    im = Image.new('RGBA', m.size, fg[:3] + (0,)); im.putalpha(m)
    return im.resize((int(m.width * out_h / m.height), out_h), Image.LANCZOS)


def profile(level, n=1080):
    im = Image.new('RGBA', (n, n), K); m = make(level, 400)
    s = min(n * 0.80 / m.width, n * 0.40 / m.height); m = m.resize((int(m.width * s), int(m.height * s)), Image.LANCZOS)
    im.alpha_composite(m, ((n - m.width) // 2, (n - m.height) // 2)); return im


if __name__ == '__main__':
    lab = ImageFont.truetype('C:/Windows/Fonts/ariblk.ttf', 30)
    tiles = []
    for i, lvl in enumerate(LEVELS):
        t = Image.new('RGBA', (1200, 400), (24, 24, 30, 255)); d = ImageDraw.Draw(t)
        d.text((24, 14), f"{'ABC'[i]}  {lvl} cracks", font=lab, fill=W)
        pr = profile(lvl)
        for sz, xy in ((280, (24, 70)), (70, (330, 280))):
            p = pr.resize((sz, sz), Image.LANCZOS); msk = Image.new('L', (sz, sz), 0)
            ImageDraw.Draw(msk).ellipse([0, 0, sz - 1, sz - 1], fill=255); t.paste(p, xy, msk)
        big = make(lvl, 150); big = big.resize((min(big.width, 740), int(big.height * min(big.width, 740) / big.width)))
        t.alpha_composite(big, (430, 80))
        bd = Image.new('RGBA', (220, 56), K); sm = make(lvl, 26); bd.alpha_composite(sm, ((220 - sm.width) // 2, 15))
        t.alpha_composite(bd, (430, 290))
        d.text((670, 302), '<- card badge', font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 22), fill=(170, 170, 170, 255))
        tiles.append(t)
    sheet = Image.new('RGBA', (1200, 400 * len(tiles)), (24, 24, 30, 255))
    for i, t in enumerate(tiles): sheet.alpha_composite(t, (0, i * 400))
    sheet.convert('RGB').save(os.path.join(OUT, 'logo_v6_options.jpg'), quality=90)
    print('ok')


# ---- stacked: PLURO over PLEX, same width, same crack network ----
def base_stack(h=300, gap=0.10):
    f = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', h * SS)
    rows = []
    for word in ('PLURO', 'PLEX'):
        m = Image.new('L', (int(f.getlength(word)) + h * SS, h * SS * 2), 0)
        ImageDraw.Draw(m).text((h * SS // 2, h * SS), word, font=f, fill=255, anchor='ls')
        rows.append(m.crop(m.getbbox()))
    W = max(r.width for r in rows)
    rows = [r.resize((W, int(r.height * W / r.width)), Image.LANCZOS) for r in rows]   # PLEX stretched to PLURO's width
    g = int(rows[0].height * gap)
    out = Image.new('L', (W, rows[0].height + g + rows[1].height), 0)
    out.paste(rows[0], (0, 0)); out.paste(rows[1], (0, rows[0].height + g))
    return out


def make_stack(level='medium', out_h=600, fg=W, seed=11):
    m = base_stack()
    unit = m.height / 2.2   # crack cells sized to one line of letters, like the one-line logo
    for i, (cell, lw, drop) in enumerate(NET[level]):
        cut = network((m.width, int(unit)), cell, lw, drop, seed + i)   # same crack scale as the one-line logo
        full = Image.new('L', m.size, 0)
        for y in range(0, m.height, cut.height): full.paste(cut, (0, y))
        m = ImageChops.subtract(m, full)
    im = Image.new('RGBA', m.size, fg[:3] + (0,)); im.putalpha(m)
    return im.resize((int(m.width * out_h / m.height), out_h), Image.LANCZOS)


def profile_stack(level='medium', n=1080):
    im = Image.new('RGBA', (n, n), K); m = make_stack(level, 700)
    s = min(n * 0.60 / m.width, n * 0.56 / m.height); m = m.resize((int(m.width * s), int(m.height * s)), Image.LANCZOS)
    im.alpha_composite(m, ((n - m.width) // 2, (n - m.height) // 2)); return im
