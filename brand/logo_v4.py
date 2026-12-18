"""Round 4: wordmark-only logos, clean like a media brand, but each built differently from Complex's
wide bold caps: condensed caps / heavy lowercase / tracked caps."""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
W, K = (255, 255, 255, 255), (0, 0, 0, 255)


def bahn(size, style):
    f = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', size)
    f.set_variation_by_name(style); return f


STYLES = {
    'A_condensed': dict(text='PLUROPLEX', font=lambda s: bahn(s, 'Bold Condensed'), track=0.0),
    'B_lowercase': dict(text='pluroplex', font=lambda s: ImageFont.truetype('C:/Windows/Fonts/ariblk.ttf', s), track=-0.03),
    'C_tracked':   dict(text='PLUROPLEX', font=lambda s: bahn(s, 'Bold'), track=0.22),
}


def wordmark(style, height=200, fg=W):
    st = STYLES[style]; f = st['font'](height); tr = int(height * st['track'])
    widths = [f.getlength(ch) for ch in st['text']]
    w = int(sum(widths) + tr * (len(st['text']) - 1)) + height
    im = Image.new('RGBA', (w, height * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = height // 2
    for ch, cw in zip(st['text'], widths):
        d.text((x, height), ch, font=f, fill=fg, anchor='ls'); x += cw + tr
    return im.crop(im.getbbox())


def fit(img, max_w, max_h):
    s = min(max_w / img.width, max_h / img.height)
    return img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)


def profile(style, n=1080):
    im = Image.new('RGBA', (n, n), K); m = fit(wordmark(style, 400), n * 0.80, n * 0.40)
    im.alpha_composite(m, ((n - m.width) // 2, (n - m.height) // 2)); return im


def badge(style, h=56):
    m = fit(wordmark(style, 200), 10_000, h * 0.42)
    b = Image.new('RGBA', (m.width + int(h * 0.6), h), (0, 0, 0, 0))
    ImageDraw.Draw(b).rounded_rectangle([0, 0, b.width - 1, h - 1], radius=int(h * 0.14), fill=(0, 0, 0, 235))
    b.alpha_composite(m, ((b.width - m.width) // 2, (h - m.height) // 2)); return b


def preview(style):
    tile = Image.new('RGBA', (1100, 600), (24, 24, 30, 255)); d = ImageDraw.Draw(tile)
    d.text((30, 18), style.replace('_', '  '), font=ImageFont.truetype('C:/Windows/Fonts/ariblk.ttf', 36), fill=W)
    pr = profile(style)
    for sz, xy in ((300, (30, 80)), (70, (145, 410))):
        p = pr.resize((sz, sz), Image.LANCZOS); msk = Image.new('L', (sz, sz), 0)
        ImageDraw.Draw(msk).ellipse([0, 0, sz - 1, sz - 1], fill=255); tile.paste(p, xy, msk)
    card = Image.new('RGBA', (400, 500), (98, 90, 84, 255))
    ImageDraw.Draw(card).text((24, 380), 'HEADLINE HERE', font=ImageFont.truetype('C:/Windows/Fonts/ariblk.ttf', 28), fill=W)
    bd = badge(style); card.alpha_composite(bd, (400 - bd.width - 18, 500 - bd.height - 18)); tile.alpha_composite(card, (360, 70))
    big = fit(wordmark(style, 300), 300, 90); tile.alpha_composite(big, (790, 120))
    wb = Image.new('RGBA', (300, 140), W); bk = fit(wordmark(style, 300, K), 250, 70)
    wb.alpha_composite(bk, ((300 - bk.width) // 2, (140 - bk.height) // 2)); tile.alpha_composite(wb, (780, 300))
    return tile


if __name__ == '__main__':
    sheet = Image.new('RGBA', (1100, 600 * len(STYLES)), (24, 24, 30, 255))
    for i, s in enumerate(STYLES):
        sheet.alpha_composite(preview(s), (0, i * 600))
    sheet.convert('RGB').save(os.path.join(OUT, 'logo_v4_options.jpg'), quality=88)
    print('ok')
