"""Collect what is trending now and rank candidate stories by relevance.

Sources (all free, and usable for a commercial page as tips we rewrite in our own words):
- Google Trends daily trending searches for India (signal + linked news items)
- Wikipedia most-viewed articles yesterday, English and Malayalam (signal)
- GDELT DOC API article lists per topic (candidates; free and open with attribution)
Google News RSS is NOT used: its feed terms forbid any non-personal use.
"""
import datetime as dt, math, os, re, time, xml.etree.ElementTree as ET
import requests

UA = {'User-Agent': 'pluroplex-trends/1.0 (Instagram news page; contact via instagram.com/pluroplex)'}
HT = '{https://trends.google.com/trending/rss}'
STOP = set('the a an and or of to in on for with at by from is are was were be has have its it as this that new after over into '
           'about how why what who will can not but his her their they he she you your our more than up out off vs'.split())


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9ഀ-ൿ]+", (text or '').lower()) if w not in STOP and len(w) > 2]


# ---------- signals ----------

def google_trends(geo='IN'):
    out = []
    try:
        r = requests.get(f'https://trends.google.com/trending/rss?geo={geo}', headers=UA, timeout=30)
        root = ET.fromstring(r.content)
        for it in root.iter('item'):
            q = it.findtext('title') or ''
            traffic = (it.findtext(HT + 'approx_traffic') or '0').replace('+', '').replace(',', '')
            news = [{'title': n.findtext(HT + 'news_item_title') or '', 'url': n.findtext(HT + 'news_item_url') or '',
                     'source': n.findtext(HT + 'news_item_source') or ''} for n in it.findall(HT + 'news_item')]
            out.append({'query': q, 'traffic': int(traffic) if traffic.isdigit() else 0, 'news': news,
                        'published': it.findtext('pubDate')})
    except Exception as e:
        print('google trends failed:', e)
    return out


def wiki_top(project='en.wikipedia', limit=60):
    day = now_utc() - dt.timedelta(days=1)
    url = f'https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{project}/all-access/{day:%Y/%m/%d}'
    try:
        arts = requests.get(url, headers=UA, timeout=30).json()['items'][0]['articles']
    except Exception as e:
        print('wiki top failed:', project, e); return []
    skip = ('Main_Page', 'Special:', 'Wikipedia:', 'Portal:', 'File:', 'Help:', 'Deaths_in')
    return [a['article'].replace('_', ' ') for a in arts if not a['article'].startswith(skip)][:limit]


# ---------- candidates ----------

def gdelt(query, timespan="12h", maxrecords=40, tries=int(os.environ.get("GDELT_TRIES", 3))):
    url = 'https://api.gdeltproject.org/api/v2/doc/doc'
    p = {'query': query, 'mode': 'artlist', 'maxrecords': str(maxrecords), 'timespan': timespan,
         'format': 'json', 'sort': 'hybridrel'}
    for i in range(tries):
        try:
            r = requests.get(url, params=p, headers=UA, timeout=25)
            if r.status_code == 200 and r.text.lstrip().startswith('{'):
                arts = r.json().get('articles', [])
                return [{'title': a.get('title', ''), 'url': a.get('url', ''), 'source': a.get('domain', ''),
                         'published': dt.datetime.strptime(a['seendate'], '%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc)
                         if a.get('seendate') else now_utc(), 'lang': a.get('language', '')} for a in arts]
        except Exception as e:
            print('gdelt error:', e)
        time.sleep(6 * (i + 1))  # GDELT asks for one request every 5 seconds
    print('gdelt gave up:', query[:60]); return []


def classify(title, cfg):
    t = (title or '').lower(); best, score = None, 0
    for name, tp in cfg['topics'].items():
        s = sum(1 for k in tp['keywords'] if re.search(r'(?<![a-z0-9])' + re.escape(k) + r'(?![a-z0-9])', t))
        if s > score: best, score = name, s
    return best


def wiki_summary(title, lang='en'):
    try:
        js = requests.get(f'https://{lang}.wikipedia.org/api/rest_v1/page/summary/{requests.utils.quote(title.replace(" ", "_"))}',
                          headers=UA, timeout=20).json()
        return js.get('description', ''), js.get('extract', '')
    except Exception:
        return '', ''


def wiki_candidates(cfg, titles, limit=25):
    """Most-viewed Wikipedia pages that fit our topics become candidates, with the CC BY-SA summary as the fact base."""
    out = []
    for t in titles[:limit]:
        if t.startswith(('List of', 'Timeline of', '20')) or t.endswith('(disambiguation)'): continue
        desc, extract = wiki_summary(t)
        topic = classify(f'{t} {desc}', cfg) or classify(extract[:200], cfg)
        if not topic or not extract: continue
        out.append({'title': f'{t}: {desc}' if desc else t, 'url': f'https://en.wikipedia.org/wiki/{t.replace(" ", "_")}',
                    'source': 'Wikipedia', 'published': now_utc(), 'topic': topic, 'facts': extract[:700],
                    'trend_traffic': 5000})
    return out


CULTURE = re.compile(r'\b(film|actor|actress|director|filmmaker|singer|composer|musician|rapper|band|album|song|'
                     r'television|series|show|festival|cricketer|footballer|athlete|chess|player|comedian|'
                     r'influencer|youtuber|model|dancer|screenwriter|producer)\b', re.I)


def ml_candidates(cfg, ml_titles, limit=40):
    """Most-read Malayalam Wikipedia pages = what Kerala is looking up today. Kept only when the English article
    is a film, a person in entertainment/sport or a cultural event; the English summary is the fact base."""
    out, titles = [], [t for t in ml_titles[:limit] if ':' not in t or t.count(':') == 1 and not t.startswith(('പ്രത്യേകം', 'വിക്കി'))]
    js = {}
    for attempt in range(4):   # Wikipedia sometimes answers with an error page; wait and retry
        try:
            js = requests.get('https://ml.wikipedia.org/w/api.php', headers=UA, timeout=30, params={
                'action': 'query', 'format': 'json', 'prop': 'langlinks', 'lllang': 'en', 'lllimit': 'max',
                'titles': '|'.join(titles[:50])}).json()
            break
        except Exception as e:
            print('ml langlinks retry:', e); time.sleep(5 * (attempt + 1))
    skip = [w.lower() for w in cfg.get('skip_words', [])]
    for pg in js.get('query', {}).get('pages', {}).values():
        en = (pg.get('langlinks') or [{}])[0].get('*')
        if not en or en.startswith(('List of', '20')): continue
        desc, extract = wiki_summary(en)
        text = f'{en} {desc}'
        if not extract or not CULTURE.search(desc) or any(w in text.lower() for w in skip): continue
        topic = classify(text, cfg) or classify(extract[:300], cfg) or 'kerala_india'
        out.append({'title': f'{en}: {desc}', 'url': f'https://en.wikipedia.org/wiki/{en.replace(" ", "_")}',
                    'source': 'Wikipedia (trending in Kerala)', 'published': now_utc(), 'topic': topic,
                    'facts': extract[:700], 'trend_traffic': 5000, 'kerala_trend': True})
    return out


def collect(cfg):
    trends = []
    for geo in cfg.get('trend_geos', ['IN-KL', 'IN', 'US']):
        for t in google_trends(geo):
            t['geo'] = geo; trends.append(t)
    wiki_en = wiki_top('en.wikipedia')
    wiki_ml = wiki_top('ml.wikipedia', 40)
    signal = [t['query'] for t in trends] + wiki_en + wiki_ml
    cands = wiki_candidates(cfg, wiki_en) + ml_candidates(cfg, wiki_ml)
    for name, tp in cfg['topics'].items():
        for q in tp['gdelt']:
            for a in gdelt(q):
                a['topic'] = name; cands.append(a)
            time.sleep(6)
    for t in trends:  # trending searches that come with news stories
        for n in t['news'][:2]:
            if n['title']:
                topic = classify(n['title'] + ' ' + t['query'], cfg)
                if not topic and re.search(r'\s(vs\.?|v)\s', ' ' + t['query'] + ' ' + n['title'] + ' ', re.I): topic = 'sports'   # 'lecce vs inter'
                if not topic and t['geo'] == 'IN-KL': topic = 'kerala_india'   # trending in Kerala is relevant by itself
                cands.append({'title': n['title'], 'url': n['url'], 'source': n['source'], 'published': now_utc(),
                              'topic': topic, 'trend_query': t['query'], 'trend_traffic': t['traffic'] or 1000,
                              'kerala_trend': t['geo'] == 'IN-KL'})
    return cands, signal


# ---------- ranking ----------

def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / max(1, len(a | b))


def rank(cands, signal, cfg, history_titles=()):
    skip = [w.lower() for w in cfg.get('skip_words', [])]
    sig_tokens = [set(tokens(s)) for s in signal if s]
    hist = [tokens(h) for h in history_titles]
    # English or Malayalam headlines only (the writer turns Malayalam into English); no other languages
    other = re.compile(r'[ऀ-೿඀-෿]|[äöüßàèìòù]|\b(der|die|und|heute|il|della|dei|und|nach|gegen)\b', re.I)
    cands = [c for c in cands if c.get('title') and c.get('lang', 'English') in ('', 'English', 'Malayalam')
             and re.search(r'[a-zA-Zഀ-ൿ]', c['title']) and not other.search(c['title'])]
    clusters = []
    for c in cands:
        tk = tokens(c['title'])
        if not tk: continue
        tl = c['title'].lower()
        if any(w in tl for w in skip): continue
        if any(jaccard(tk, h) > 0.5 for h in hist): continue  # already posted
        c['topic'] = c.get('topic') or classify(c['title'], cfg)
        if not c['topic']: continue
        for cl in clusters:
            if jaccard(tk, cl['tokens']) > 0.45:
                cl['sources'].add(c['source']); cl['items'].append(c); break
        else:
            clusters.append({'tokens': tk, 'sources': {c['source']}, 'items': [c], 'lead': c})
    out = []
    now = now_utc()
    for cl in clusters:
        lead = max(cl['items'], key=lambda x: len(x['title']) if 40 < len(x['title']) < 120 else 0)
        tk = set(cl['tokens'])
        age_h = max(0.0, (now - min(i['published'] for i in cl['items'])).total_seconds() / 3600)
        fresh = math.exp(-age_h / 10)                               # halves roughly every 7 h
        trend = sum(1 for s in sig_tokens if s and len(s & tk) >= max(1, min(2, len(s))))
        kw = sum(1 for k in cfg['topics'][lead['topic']]['keywords'] if k in lead['title'].lower())
        traffic = max((i.get('trend_traffic', 0) for i in cl['items']), default=0)
        score = 3 * fresh + 2.0 * min(len(cl['sources']), 5) + 2.5 * min(trend, 4) + 1.0 * min(kw, 3) \
            + (1.5 if traffic >= 10000 else 0.8 if traffic >= 2000 else 0) \
            + (2.0 if any(i.get('kerala_trend') for i in cl['items']) else 0)
        out.append({**lead, 'score': round(score, 2), 'n_sources': len(cl['sources']), 'trend_hits': trend,
                    'other_sources': sorted(cl['sources'] - {lead['source']})[:4], 'age_hours': round(age_h, 1)})
    out.sort(key=lambda x: -x['score'])
    return out


def pick_by_mix(ranked, n, mix, extra=2):
    """Take the top items per topic so the slot follows the 70/20/10 mix, plus a few spares for the writer to reject."""
    want = {t: max(0, round(n * share)) for t, share in mix.items()}
    while sum(want.values()) < n: want[max(mix, key=mix.get)] += 1
    while sum(want.values()) > n: want[max(want, key=want.get)] -= 1
    picked = []
    for t, k in want.items():
        picked += [r for r in ranked if r['topic'] == t][:k + extra]
    return picked, want
