"""Black-and-white PLUROPLEX logo options (deliberately unlike a plain boxed wordmark)."""
import os, sys
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
S = 1080
BLK, IMP, ARB = 'C:/Windows/Fonts/ariblk.ttf', 'C:/Windows/Fonts/impact.ttf', 'C:/Windows/Fonts/arialbd.ttf'
W, K = (255, 255, 255), (0, 0, 0)


def F(p, s): return ImageFont.truetype(p, s)


def fit(text, path, maxw, start=600):
    for s in range(start, 10, -4):
        f = F(path, s)
        if f.getlength(text) <= maxw: return f
    return F(path, 10)


def ctext(d, xy, text, f, fill, anchor='mm', **kw):
    d.text(xy, text, font=f, fill=fill, anchor=anchor, **kw)


def opt_a():
    """A - PX monogram: heavy P with an X cutting through its bowl, wordmark small underneath."""
    im = Image.new('RGB', (S, S), K); d = ImageDraw.Draw(im)
    f = F(BLK, 560)
    ctext(d, (S / 2 - 90, S / 2 - 40), 'P', f, W)
    fx = F(BLK, 470)
    ctext(d, (S / 2 + 120, S / 2 + 10), 'X', fx, K, stroke_width=26, stroke_fill=K)   # knock-out gap
    ctext(d, (S / 2 + 120, S / 2 + 10), 'X', fx, W)
    ctext(d, (S / 2, S / 2 + 330), 'PLUROPLEX', F(ARB, 64), W, spacing=0)
    return im


def opt_b():
    """B - Many worlds: three overlapping rings (the 'many'), PLUROPLEX across the middle."""
    im = Image.new('RGB', (S, S), K); d = ImageDraw.Draw(im)
    r, c = 250, (S / 2, S / 2)
    for dx, dy in ((-130, -75), (130, -75), (0, 150)):
        d.ellipse([c[0] + dx - r, c[1] + dy - r, c[0] + dx + r, c[1] + dy + r], outline=W, width=14)
    band = 150
    d.rectangle([0, S / 2 - band / 2 + 10, S, S / 2 + band / 2 + 10], fill=K)
    ctext(d, (S / 2, S / 2 + 12), 'PLUROPLEX', fit('PLUROPLEX', BLK, S * 0.82), W)
    return im


def opt_c():
    """C - Split weight: PLURO as an outline, PLEX solid, condensed type, offset to the right."""
    im = Image.new('RGB', (S, S), K); d = ImageDraw.Draw(im)
    f = fit('PLURO', IMP, S * 0.80, 520)
    d.text((S * 0.10, S * 0.18), 'PLURO', font=f, fill=K, stroke_width=8, stroke_fill=W)
    d.text((S * 0.10, S * 0.18 + f.size * 0.92), 'PLEX', font=f, fill=W)
    d.rectangle([S * 0.10 + f.getlength('PLEX') + 30, S * 0.18 + f.size * 1.62, S * 0.90, S * 0.18 + f.size * 1.62 + 34], fill=W)
    return im


def opt_d():
    """D - Lowercase with a cut: 'pluroplex' set tight, a white bar slicing a gap, a period as the full stop."""
    im = Image.new('RGB', (S, S), K); d = ImageDraw.Draw(im)
    f = fit('pluro', BLK, S * 0.70)
    ctext(d, (S / 2, S / 2 - f.size * 0.42), 'pluro', f, W)
    ctext(d, (S / 2, S / 2 + f.size * 0.48), 'plex.', f, W)
    return im


def badge_preview(img, label):
    """How the mark reads as a 72px corner badge and as the profile circle."""
    card = Image.new('RGB', (540, 675), (70, 70, 78)); cd = ImageDraw.Draw(card)
    cd.text((30, 560), 'HEADLINE GOES HERE', font=F(BLK, 30), fill=W)
    b = img.resize((80, 80), Image.LANCZOS); card.paste(b, (540 - 80 - 18, 675 - 80 - 18))
    circ = img.resize((300, 300), Image.LANCZOS); m = Image.new('L', (300, 300), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 299, 299], fill=255)
    tile = Image.new('RGB', (880, 760), (24, 24, 30)); td = ImageDraw.Draw(tile)
    tile.paste(circ, (20, 60), m); small = img.resize((80, 80), Image.LANCZOS)
    sm = Image.new('L', (80, 80), 0); ImageDraw.Draw(sm).ellipse([0, 0, 79, 79], fill=255)
    tile.paste(small, (130, 400), sm); tile.paste(card, (330, 60))
    td.text((20, 10), label, font=F(BLK, 34), fill=W)
    return tile


if __name__ == '__main__':
    opts = {'A_px_monogram': opt_a(), 'B_many_worlds': opt_b(), 'C_split_weight': opt_c(), 'D_lowercase': opt_d()}
    tiles = []
    for k, im in opts.items():
        im.save(os.path.join(OUT, f'logo_{k}.png'))
        tiles.append(badge_preview(im, k[0]))
    sheet = Image.new('RGB', (880 * 2, 760 * 2), (24, 24, 30))
    for i, t in enumerate(tiles): sheet.paste(t, ((i % 2) * 880, (i // 2) * 760))
    sheet.save(os.path.join(OUT, 'logo_options.jpg'), quality=88)
    print('ok')
