"""Real photos for the covers, only from sources the page can legally use:

1. press/ folder: official stills and posters you got from studios/PR or their press kits (credit from a .txt sidecar).
2. The Wikipedia lead photo of the people/places in the story, when it is a free-licence file on Wikimedia Commons
   (CC0 / public domain / CC BY / CC BY-SA), credited on the card and in the caption.
3. A Wikimedia Commons search.
Agency and news-site photos (Getty, PTI, Backgrid, other pages' posts) are never used: those get pages struck down.
"""
import glob, os, re, time, requests
from gather import UA

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = 'https://en.wikipedia.org/w/api.php'
COMMONS = 'https://commons.wikimedia.org/w/api.php'
OK = ('cc0', 'public domain', 'pd', 'cc by', 'cc-by')


def _clean(html):
    return re.sub(r'<[^>]+>', '', html or '').strip()


def _free(md):
    lic = _clean(md.get('LicenseShortName', {}).get('value', ''))
    low = lic.lower()
    return lic if low.startswith(OK) and '-nc' not in low and ' nc' not in low and '-nd' not in low and ' nd' not in low else None


def _get_json(url, params, tries=4):
    """Wikimedia throttles bursts: pace requests and back off on 429/5xx instead of failing the slot."""
    for i in range(tries):
        time.sleep(1.0)
        try:
            r = requests.get(url, params=params, headers=UA, timeout=30)
            if r.status_code == 200 and r.text.lstrip().startswith('{'): return r.json()
        except requests.RequestException:
            pass
        time.sleep(5 * (i + 1))
    return {}


def _fetch(url):
    for i in range(3):
        r = requests.get(url, headers=UA, timeout=60)
        if r.status_code == 200: return r.content
        time.sleep(5 * (i + 1))
    raise RuntimeError(f'image download failed: {r.status_code}')


def _commons_file(name, min_width):
    js = _get_json(COMMONS, {'action': 'query', 'format': 'json', 'titles': 'File:' + name, 'prop': 'imageinfo',
                             'iiprop': 'url|size|extmetadata|mime', 'iiurlwidth': 1280})
    pg = next(iter(js.get('query', {}).get('pages', {}).values()), {})
    ii = (pg.get('imageinfo') or [None])[0]
    if not ii or ii.get('width', 0) < min_width or ii.get('mime') not in ('image/jpeg', 'image/png'): return None
    lic = _free(ii.get('extmetadata', {}))
    if not lic: return None
    artist = _clean(ii['extmetadata'].get('Artist', {}).get('value', ''))[:40] or 'Wikimedia Commons'
    return {'data': _fetch(ii.get('thumburl') or ii['url']), 'credit': f'Photo: {artist} / {lic} via Wikimedia Commons',
            'page': ii.get('descriptionurl')}


def from_press(words):
    """press/<anything>.jpg whose file name shares a word with the story, e.g. press/iffk-2026-opening.jpg."""
    want = {w for w in re.findall(r'[a-z0-9]+', ' '.join(words).lower()) if len(w) > 3}
    for f in sorted(glob.glob(os.path.join(ROOT, 'press', '*.*'))):
        if not f.lower().endswith(('.jpg', '.jpeg', '.png')): continue
        name = set(re.findall(r'[a-z0-9]+', os.path.basename(f).lower()))
        if want & name:
            side = os.path.splitext(f)[0] + '.txt'
            credit = open(side, encoding='utf-8').read().strip() if os.path.exists(side) else 'Image: official promotional still'
            return {'data': open(f, 'rb').read(), 'credit': credit, 'page': f}
    return None


def from_wikipedia(title, min_width=700):
    try:
        js = _get_json(WIKI, {'action': 'query', 'format': 'json', 'titles': title, 'prop': 'pageimages',
                              'piprop': 'name', 'redirects': 1})
        name = next(iter(js.get('query', {}).get('pages', {}).values()), {}).get('pageimage')
        return _commons_file(name, min_width) if name else None
    except Exception as e:
        print('wiki image failed:', title, e); return None


def search_commons(query, min_width=900):
    try:
        pages = _get_json(COMMONS, {'action': 'query', 'format': 'json', 'generator': 'search',
                                    'gsrsearch': f'{query} filetype:bitmap', 'gsrnamespace': 6, 'gsrlimit': 8}
                          ).get('query', {}).get('pages', {})
    except Exception as e:
        print('commons search failed:', e); return None
    for pg in sorted(pages.values(), key=lambda x: x.get('index', 99))[:4]:
        try:
            got = _commons_file(pg['title'].split(':', 1)[1], min_width)
        except Exception as e:
            print('commons file failed:', e); got = None
        if got: return got
    return None


def find(subjects, headline='', exclude=()):
    """subjects: Wikipedia titles of the real people/places in the story, most important first."""
    subjects = [s for s in (subjects or []) if s]
    tries = [lambda: from_press(subjects + [headline])] + [lambda s=s: from_wikipedia(s) for s in subjects]         + [lambda s=s: search_commons(s) for s in subjects[:2]]
    for t in tries:
        try:
            hit = t()
        except Exception as e:
            print('photo lookup failed:', e); hit = None
        if hit and hit.get('page') not in exclude: return hit   # never the same photo twice in a slot
    return None
