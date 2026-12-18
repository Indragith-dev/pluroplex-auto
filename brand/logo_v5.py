"""Round 5: heavier condensed PLUROPLEX with a thin 'crack' cut through the letters."""
import os, random
from PIL import Image, ImageChops, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
W, K = (255, 255, 255, 255), (0, 0, 0, 255)
SS = 3


def bahn(size, style):
    f = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', size); f.set_variation_by_name(style); return f


FONTS = {'impact': lambda s: ImageFont.truetype('C:/Windows/Fonts/impact.ttf', s),
         'bahn': lambda s: bahn(s, 'Bold Condensed')}


def base(font, h=300):
    f = FONTS[font](h * SS)
    w = int(f.getlength('PLUROPLEX')) + h * SS
    m = Image.new('L', (w, h * SS * 2), 0)
    ImageDraw.Draw(m).text((h * SS // 2, h * SS), 'PLUROPLEX', font=f, fill=255, anchor='ls')
    return m.crop(m.getbbox())


def crack(mask, kind, width_frac=0.045):
    w, h = mask.size; cut = Image.new('L', mask.size, 0); d = ImageDraw.Draw(cut); lw = max(2, int(h * width_frac))
    if kind == 'slice':        # one clean slanted cut through the whole word
        d.line([(0, h * 0.62), (w, h * 0.40)], fill=255, width=lw)
    elif kind == 'split':      # a horizontal crack that steps once, like a fault line
        x1 = w * 0.47
        d.line([(0, h * 0.55), (x1, h * 0.55)], fill=255, width=lw)
        d.line([(x1, h * 0.55), (x1 + h * 0.12, h * 0.42)], fill=255, width=lw)
        d.line([(x1 + h * 0.12, h * 0.42), (w, h * 0.42)], fill=255, width=lw)
    elif kind == 'jagged':     # an irregular crack zig-zagging across
        rnd = random.Random(7); pts = []; x = 0
        while x < w:
            pts.append((x, h * (0.50 + rnd.uniform(-0.10, 0.10)))); x += h * rnd.uniform(0.18, 0.32)
        pts.append((w, h * 0.48)); d.line(pts, fill=255, width=lw, joint='curve')
    return ImageChops.subtract(mask, cut)


def render(mask, fg=W, out_h=300):
    im = Image.new('RGBA', mask.size, fg[:3] + (0,)); im.putalpha(mask)
    return im.resize((int(mask.width * out_h * 1.0 / mask.height), out_h), Image.LANCZOS)


def make(font, kind, out_h=300, fg=W):
    return render(crack(base(font), kind), fg, out_h)


def profile(font, kind, n=1080):
    im = Image.new('RGBA', (n, n), K); m = make(font, kind, 400)
    s = min(n * 0.80 / m.width, n * 0.40 / m.height); m = m.resize((int(m.width * s), int(m.height * s)), Image.LANCZOS)
    im.alpha_composite(m, ((n - m.width) // 2, (n - m.height) // 2)); return im


if __name__ == '__main__':
    combos = [('impact', 'slice'), ('impact', 'split'), ('impact', 'jagged'), ('bahn', 'slice')]
    tiles = []
    lab = ImageFont.truetype('C:/Windows/Fonts/ariblk.ttf', 30)
    for i, (fo, ki) in enumerate(combos):
        t = Image.new('RGBA', (1000, 400), (24, 24, 30, 255)); d = ImageDraw.Draw(t)
        d.text((24, 14), f"{'ABCD'[i]}  {ki}  ({'Impact' if fo == 'impact' else 'Bahnschrift'})", font=lab, fill=W)
        pr = profile(fo, ki)
        for sz, xy in ((280, (24, 70)), (70, (330, 280))):
            p = pr.resize((sz, sz), Image.LANCZOS); msk = Image.new('L', (sz, sz), 0)
            ImageDraw.Draw(msk).ellipse([0, 0, sz - 1, sz - 1], fill=255); t.paste(p, xy, msk)
        big = make(fo, ki, 120); t.alpha_composite(big, (440, 90))
        bd = Image.new('RGBA', (220, 56), (0, 0, 0, 255)); sm = make(fo, ki, 26); bd.alpha_composite(sm, ((220 - sm.width) // 2, 15))
        t.alpha_composite(bd, (440, 260)); d.text((680, 272), '<- card badge', font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 22), fill=(170, 170, 170, 255))
        tiles.append(t)
    sheet = Image.new('RGBA', (1000, 400 * len(tiles)), (24, 24, 30, 255))
    for i, t in enumerate(tiles): sheet.alpha_composite(t, (0, i * 400))
    sheet.convert('RGB').save(os.path.join(OUT, 'logo_v5_options.jpg'), quality=90)
    print('ok')
