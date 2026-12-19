"""PLUROPLEX card renderer: feed covers, text slides, the carousel end slide and stories.

Every card carries the PLUROPLEX logo badge in the bottom-right corner.
Output is JPEG, because Instagram's publishing API only accepts JPEG images.
"""
import io, os, textwrap
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POST = (1080, 1350)   # 4:5 feed
STORY = (1080, 1920)  # 9:16 story

# Bundled OFL fonts first (needed on the Linux runner), then local fallbacks.
_HEAVY = [os.path.join(ROOT, 'fonts', 'heavy.ttf'), 'C:/Windows/Fonts/ariblk.ttf',
          '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
_BOLD = [os.path.join(ROOT, 'fonts', 'bold.ttf'), 'C:/Windows/Fonts/arialbd.ttf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
_REG = [os.path.join(ROOT, 'fonts', 'regular.ttf'), 'C:/Windows/Fonts/arial.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']


def _font(paths, size):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def heavy(s): return _font(_HEAVY, s)
def bold(s): return _font(_BOLD, s)
def reg(s): return _font(_REG, s)


def _hex(c):
    c = c.lstrip('#'); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


class Brand:
    def __init__(self, cfg):
        col = cfg.get('colors', {})
        self.bg = _hex(col.get('bg', '#0A0A0C')); self.text = _hex(col.get('text', '#FFFFFF'))
        self.accent = _hex(col.get('accent', '#C6FF00')); self.muted = _hex(col.get('muted', '#9A9AA5'))
        self.handle = cfg.get('handle', '@pluroplex'); self.name = cfg.get('brand', 'PLUROPLEX')
        self.tagline = cfg.get('tagline', 'Many worlds. One culture.')


# ---------- logo ----------

def _wordmark():
    """One-line cracked PLUROPLEX wordmark for the small badge (brand/wordmark.png, made by brand/logo_v6.py)."""
    global _WORD
    if '_WORD' not in globals():
        _WORD = Image.open(os.path.join(ROOT, 'brand', 'wordmark.png')).convert('RGBA')
    return _WORD


def _stack():
    """Stacked PLURO / PLEX cracked logo (brand/stack.png, made by brand/logo_v6.py)."""
    global _STACK
    if '_STACK' not in globals():
        _STACK = Image.open(os.path.join(ROOT, 'brand', 'stack.png')).convert('RGBA')
    return _STACK


def _scaled(img, h):
    return img.resize((max(1, int(img.width * h / img.height)), h), Image.LANCZOS)


def logo_badge(brand, height=64):
    """Wordmark on a black rounded tag."""
    m = _scaled(_wordmark(), int(height * 0.42))
    tile = Image.new('RGBA', (m.width + int(height * 0.6), height), (0, 0, 0, 0))
    ImageDraw.Draw(tile).rounded_rectangle([0, 0, tile.width - 1, height - 1], radius=int(height * 0.14), fill=(0, 0, 0, 235))
    tile.alpha_composite(m, ((tile.width - m.width) // 2, (height - m.height) // 2))
    return tile


def stamp_logo(img, brand, margin=36, height=70):
    badge = logo_badge(brand, height)
    img.alpha_composite(badge, (img.width - badge.width - margin, img.height - badge.height - margin)) \
        if img.mode == 'RGBA' else img.paste(badge, (img.width - badge.width - margin, img.height - badge.height - margin), badge)
    return img


# ---------- helpers ----------

def faces(photo):
    """Face boxes (x, y, w, h), largest first. Uses OpenCV's bundled face model (free, offline)."""
    try:
        import cv2, numpy as np
    except ImportError:
        return []
    g = cv2.cvtColor(np.array(photo.convert('RGB')), cv2.COLOR_RGB2GRAY)
    g = cv2.equalizeHist(g)
    mn = max(40, min(g.shape) // 14)
    for model in ('haarcascade_frontalface_default.xml', 'haarcascade_profileface.xml'):   # front, then side-on
        det = cv2.CascadeClassifier(cv2.data.haarcascades + model)
        found = det.detectMultiScale(g, scaleFactor=1.1, minNeighbors=6, minSize=(mn, mn))
        if len(found): return sorted((tuple(int(v) for v in f) for f in found), key=lambda f: -f[2] * f[3])
    return []


def main_face(photo):
    """The one clear subject: a face big enough to read and clearly bigger than any other face; else None."""
    fs = faces(photo)
    if not fs: return None
    big = fs[0]
    if big[2] < min(photo.size) * 0.12: return None                    # tiny face in a crowd or wide shot
    if len(fs) > 1 and fs[1][2] * fs[1][3] > big[2] * big[3] * 0.55: return None   # group shot: who is it?
    return big


def person_photo_ok(photo):
    """Usable for a people story: one clear face, or a tall portrait crop with no competing faces."""
    if main_face(photo): return True
    return not faces(photo) and photo.height >= photo.width * 1.15


def _framed(photo, size, f):
    """Shrink a tight close-up so head to chin sits in the top part of the card, over a blurred, darkened
    copy of the same photo; the edges fade into it so there is no hard box."""
    tw, th = size
    rgb = photo.convert('RGB')
    bg = ImageOps.fit(rgb, size, Image.LANCZOS, centering=(0.5, 0.3)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new('RGB', size, (10, 10, 12)), 0.45)
    s = th * 0.36 / f[3]                                   # face box = 36% of the card height
    pw, ph = int(photo.size[0] * s), int(photo.size[1] * s)
    fg = rgb.resize((pw, ph), Image.LANCZOS)
    cx = (f[0] + f[2] / 2) * s
    x = int(tw / 2 - cx); y = int(th * 0.07 - (f[1] - f[3] * 0.15) * s)
    mask = Image.new('L', (pw, ph), 255)
    feather = int(min(pw, ph) * 0.08)
    d = ImageDraw.Draw(mask)
    for i in range(feather):   # soft edges on all four sides
        a = int(255 * i / feather)
        d.rectangle((i, i, pw - 1 - i, ph - 1 - i), outline=a)
    bg.paste(fg, (x, y), mask)
    return bg


def _cover(photo, size):
    """Crop to the card, keeping the main face in frame (eyes about a third of the way down)."""
    f = main_face(photo)
    if not f:
        return ImageOps.fit(photo.convert('RGB'), size, Image.LANCZOS, centering=(0.5, 0.35))
    W, H = photo.size; tw, th = size
    s = max(tw / W, th / H)
    if f[3] * s > th * 0.40:   # tight close-up: the face would fill the card and sit under the headline
        return _framed(photo, size, f)
    cw, ch = tw / s, th / s                               # crop box in photo pixels
    cx, cy = f[0] + f[2] / 2, f[1] + f[3] / 2
    x0 = min(max(0, cx - cw / 2), W - cw); y0 = min(max(0, cy - ch * 0.32), H - ch)
    y0 = max(0, min(y0, f[1] - f[3] * 0.4))              # keep the whole head: never cut into hair or forehead
    return photo.convert('RGB').crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize(size, Image.LANCZOS)


def _gradient(size, start_frac, color, max_alpha=245):
    w, h = size
    g = Image.new('L', (1, h), 0)
    s = int(h * start_frac)
    for y in range(s, h):
        t = (y - s) / max(1, h - s)
        g.putpixel((0, y), int(max_alpha * min(1, t * 1.35)))
    g = g.resize((w, h))
    layer = Image.new('RGBA', size, color + (0,)); layer.putalpha(g)
    return layer


def _typo_background(size, brand, word):
    """Used when there is no free-to-use photo: dark field with a huge faded keyword."""
    im = Image.new('RGBA', size, brand.bg + (255,))
    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    word = (word or brand.name).upper()[:14]
    f = heavy(10)
    for s in range(520, 60, -10):
        f = heavy(s)
        if f.getlength(word) < size[0] * 1.6: break
    for i, y in enumerate(range(-80, size[1], int(f.size * 1.05))):
        d.text((-120 + (i % 2) * 160, y), word, font=f, fill=(255, 255, 255, 22))
    im.alpha_composite(layer)
    ImageDraw.Draw(im).rectangle([0, 0, size[0], 14], fill=brand.accent + (255,))
    return im


def _wrap_lines(text, font, max_w):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if font.getlength(t) <= max_w: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines


def _fit_headline(text, max_w, max_h, start=118, min_size=54):
    for s in range(start, min_size - 1, -4):
        f = heavy(s); lines = _wrap_lines(text, f, max_w)
        if len(lines) * s * 1.08 <= max_h: return f, lines
    f = heavy(min_size); return f, _wrap_lines(text, f, max_w)


def _draw_headline(d, x, y, lines, f, brand, highlight):
    hl = {w.strip('.,!?:;\'"').upper() for w in (highlight or '').split()}
    lh = int(f.size * 1.08)
    for i, line in enumerate(lines):
        cx = x
        for j, word in enumerate(line.split()):
            col = brand.accent if word.strip('.,!?:;\'"').upper() in hl else brand.text
            d.text((cx, y + i * lh), word, font=f, fill=col)
            cx += f.getlength(word + ' ')
    return y + len(lines) * lh


def _pill(d, x, y, text, brand, size=34):
    f = heavy(size); w = f.getlength(text)
    pad = int(size * 0.5)
    d.rectangle([x, y, x + w + pad * 2, y + size + pad], fill=brand.accent)
    d.text((x + pad, y + pad * 0.45), text, font=f, fill=brand.bg)
    return y + size + pad


def _credit(d, x, y, text, brand, size=24, max_w=700):
    if not text: return
    if reg(size).getlength(text) > max_w: text = text.replace(' via Wikimedia Commons', '')   # full credit stays in the caption
    while size > 18 and reg(size).getlength(text) > max_w: size -= 1
    f = reg(size)
    if f.getlength(text) > max_w:
        while f.getlength(text + '...') > max_w and len(text) > 10: text = text[:-1]
        text += '...'
    d.text((x, y), text, font=f, fill=brand.muted)


def save_jpeg(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.convert('RGB').save(path, 'JPEG', quality=92, optimize=True, progressive=True)
    return path


# ---------- cards ----------

def _inset(im, photo, brand, story):
    """Small second photo in the top-right corner: rounded, accent border, soft shadow."""
    w, h = im.size
    side = 300 if not story else 330
    m, top = 44, (44 if not story else 200)          # stories keep clear of Instagram's top bar
    f = main_face(photo)
    if f:   # centre on the face
        cx, cy = f[0] + f[2] / 2, f[1] + f[3] / 2; W, H = photo.size
        half = min(W, H, max(f[2], f[3]) * 2.6) / 2
        x0 = min(max(0, cx - half), W - 2 * half); y0 = min(max(0, cy - half * 0.9), H - 2 * half)
        sq = photo.convert('RGB').crop((int(x0), int(y0), int(x0 + 2 * half), int(y0 + 2 * half)))
    else:
        sq = ImageOps.fit(photo.convert('RGB'), (side, side), Image.LANCZOS, centering=(0.5, 0.4))
    sq = sq.resize((side, side), Image.LANCZOS)
    r, bw = 28, 7
    mask = Image.new('L', (side, side), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, side - 1, side - 1), r, fill=255)
    x, y = w - m - side, top
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x - bw + 6, y - bw + 10, x + side + bw + 6, y + side + bw + 10), r + bw, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    ImageDraw.Draw(im).rounded_rectangle((x - bw, y - bw, x + side + bw - 1, y + side + bw - 1), r + bw, fill=brand.accent + (255,))
    im.paste(sq, (x, y), mask)


def cover(brand, headline, tag, highlight='', photo=None, credit='', size=POST, keyword='', inset=None):
    """Feed cover / story: photo (or typographic field), gradient, tag pill, headline, credit, logo.
    inset: optional second photo shown small in the top-right corner."""
    w, h = size
    im = _cover(photo, size).convert('RGBA') if photo else _typo_background(size, brand, keyword or tag)
    im.alpha_composite(_gradient(size, 0.30 if photo else 0.45, brand.bg))
    if inset is not None and photo is not None:
        _inset(im, inset, brand, h > 1500)
    d = ImageDraw.Draw(im)
    side = 64
    story = h > 1500
    max_h = int(h * (0.30 if story else 0.33))
    f, lines = _fit_headline(headline.upper(), w - side * 2, max_h)
    block_h = len(lines) * int(f.size * 1.08)
    bottom = h - (330 if story else 150)
    y0 = bottom - block_h
    _pill(d, side, y0 - 84, tag.upper(), brand)
    _draw_headline(d, side, y0, lines, f, brand, highlight)
    _credit(d, side, h - (230 if story else 70) + (0 if story else 6), credit, brand, max_w=w - side * 2 - 220)
    stamp_logo(im, brand, margin=side - 28 if not story else side, height=72)
    return im


def text_slide(brand, title, bullets, idx=None, total=None):
    """Carousel inside slide: our own summary points on the brand background."""
    w, h = POST
    im = Image.new('RGBA', POST, brand.bg + (255,))
    d = ImageDraw.Draw(im)
    side = 72
    d.rectangle([0, 0, w, 14], fill=brand.accent)
    y = 150
    tf = heavy(66)
    for line in _wrap_lines(title.upper(), tf, w - side * 2):
        d.text((side, y), line, font=tf, fill=brand.accent); y += 76
    y += 60
    bf = bold(50)
    for b in bullets[:5]:
        lines = _wrap_lines(b, bf, w - side * 2 - 50)
        d.rectangle([side, y + 20, side + 18, y + 38], fill=brand.accent)
        for ln in lines:
            d.text((side + 50, y), ln, font=bf, fill=brand.text); y += 64
        y += 40
        if y > h - 220: break
    if idx and total:
        d.text((side, h - 100), f'{idx}/{total}', font=bold(28), fill=brand.muted)
    stamp_logo(im, brand, margin=36, height=72)
    return im


def end_slide(brand, size=POST):
    """Last carousel slide: the PLUROPLEX sign-off (wordmark, tagline, follow)."""
    w, h = size
    im = Image.new('RGBA', size, brand.bg + (255,))
    d = ImageDraw.Draw(im)
    m = _stack(); m = _scaled(m, int(h * 0.30))
    y = int(h * 0.27)
    im.alpha_composite(m, ((w - m.width) // 2, y))
    y += m.height + 60
    tf = bold(44); tg = brand.tagline
    d.text(((w - tf.getlength(tg)) / 2, y), tg, font=tf, fill=brand.muted)
    bf = heavy(40); label = f'FOLLOW {brand.handle.upper()}'
    bw = bf.getlength(label) + 90; bx = (w - bw) / 2; by = h - 230
    d.rounded_rectangle([bx, by, bx + bw, by + 96], radius=48, outline=brand.text, width=4)
    d.text((bx + 45, by + 22), label, font=bf, fill=brand.text)
    return im


def load_photo(data):
    if not data: return None
    try:
        return Image.open(io.BytesIO(data))
    except Exception:
        return None
