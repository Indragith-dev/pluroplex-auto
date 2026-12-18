"""PLUROPLEX identity: the 'echo P' monogram (one P, many worlds behind it) + a one-word lowercase wordmark.

Writes brand/logo_mark.png (transparent), brand/profile.png (1080 square for Instagram),
brand/lockup.png (mark + wordmark) and brand/logo_final.jpg (preview sheet).
"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
BLK = 'C:/Windows/Fonts/ariblk.ttf'
for cand in (os.path.join(OUT, '..', 'fonts', 'heavy.ttf'), BLK):
    if os.path.exists(cand): BLK = cand; break
W, K = (255, 255, 255, 255), (0, 0, 0, 255)


def mark(size=1000, fg=W, bg=K, echoes=2):
    """Solid P in front, outlined copies stepping back to the upper-left: layered 'worlds'."""
    from PIL import ImageChops, ImageFilter
    f = ImageFont.truetype(BLK, int(size * 0.74))
    step = int(size * 0.075)
    line = max(3, int(size * 0.016)) | 1          # echo outline thickness (odd for MaxFilter)
    gap = max(3, int(size * 0.022)) | 1           # black gap that separates each layer from the one behind

    def glyph(dx):
        m = Image.new('L', (size, size), 0)
        ImageDraw.Draw(m).text((size * 0.55 + dx, size * 0.55 + dx), 'P', font=f, anchor='mm', fill=255)
        return m

    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    for i in range(echoes, -1, -1):              # back to front; i == 0 is the solid front P
        m = glyph(-step * i)
        holes = ImageChops.invert(m); ImageDraw.floodfill(holes, (0, 0), 0)   # the P's counter only
        hull = ImageChops.lighter(m, holes)                                  # glyph with its hole filled
        im.paste(bg, (0, 0), hull.filter(ImageFilter.MaxFilter(gap)))  # clear what's behind this layer
        shape = m if i == 0 else ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(line)))
        im.paste(fg, (0, 0), shape)
    return im.crop(im.getbbox())


def profile(size=1080):
    im = Image.new('RGBA', (size, size), K)
    m = mark(1000); scale = size * 0.58 / max(m.size)
    m = m.resize((int(m.width * scale), int(m.height * scale)), Image.LANCZOS)
    im.alpha_composite(m, ((size - m.width) // 2, (size - m.height) // 2))
    return im


def lockup(height=200):
    m = mark(1000); m = m.resize((int(m.width * height / m.height), height), Image.LANCZOS)
    f = ImageFont.truetype(BLK, int(height * 0.62))
    word = 'pluroplex'
    tw = int(f.getlength(word))
    im = Image.new('RGBA', (m.width + int(height * 0.3) + tw, height), (0, 0, 0, 0))
    im.alpha_composite(m, (0, 0))
    ImageDraw.Draw(im).text((m.width + int(height * 0.3), height * 0.55), word, font=f, fill=W, anchor='lm')
    return im


if __name__ == '__main__':
    mk = mark(1000); mk.save(os.path.join(OUT, 'logo_mark.png'))
    pr = profile(); pr.convert('RGB').save(os.path.join(OUT, 'profile.png'))
    lk = lockup(); lk.save(os.path.join(OUT, 'lockup.png'))
    # preview: profile circle large + small, corner badge on a photo-like card, lockup, and a white-background test
    sheet = Image.new('RGBA', (1900, 760), (24, 24, 30, 255)); d = ImageDraw.Draw(sheet)
    c = pr.resize((320, 320), Image.LANCZOS); msk = Image.new('L', (320, 320), 0)
    ImageDraw.Draw(msk).ellipse([0, 0, 319, 319], fill=255); sheet.paste(c, (30, 40), msk)
    s = pr.resize((70, 70), Image.LANCZOS); ms = Image.new('L', (70, 70), 0)
    ImageDraw.Draw(ms).ellipse([0, 0, 69, 69], fill=255); sheet.paste(s, (155, 400), ms)
    card = Image.new('RGBA', (520, 650), (92, 84, 78, 255))
    badge = Image.new('RGBA', (84, 84), (0, 0, 0, 235)); bm = mark(300)
    bm = bm.resize((int(bm.width * 60 / bm.height), 60), Image.LANCZOS)
    badge.alpha_composite(bm, ((84 - bm.width) // 2, 12)); card.alpha_composite(badge, (520 - 84 - 24, 650 - 84 - 24))
    ImageDraw.Draw(card).text((28, 520), 'HEADLINE GOES HERE', font=ImageFont.truetype(BLK, 30), fill=W)
    sheet.alpha_composite(card, (400, 40))
    sheet.alpha_composite(lk.resize((int(lk.width * 0.75), 150)), (960, 80))
    inv = mark(400, fg=K, bg=W); wb = Image.new('RGBA', (300, 300), W)
    inv = inv.resize((int(inv.width * 200 / inv.height), 200)); wb.alpha_composite(inv, ((300 - inv.width) // 2, 50))
    sheet.alpha_composite(wb, (960, 300))
    d.text((1290, 330), 'works in reverse\n(white background)', font=ImageFont.truetype(BLK, 26), fill=(200, 200, 200, 255))
    sheet.convert('RGB').save(os.path.join(OUT, 'logo_final.jpg'), quality=90)
    print('ok')
